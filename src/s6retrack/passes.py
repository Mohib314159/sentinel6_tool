"""Read one matched pass, check that its conventions are the ones we rely on, define who is in.

`load_pass` refuses a file whose gate axis, baseline or range equation is not what
docs/research/L1B_CONVENTIONS.md describes. Those checks use the file's own numbers.

Who is in the study ("population") depends on place, never on the echo: open ocean, away from
the coast, no sea ice. A strange echo in the open ocean therefore stays in the denominator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import netCDF4
import numpy as np
from numpy.typing import NDArray

from .contracts import C_M_PER_S, FloatArray, GateGeometry
from .match import match_records, segments

BASELINE = "Processing Baseline G01"
N_GATES, REF_GATE, OVERSAMPLING, CLOCK_HZ = 512, 256.0, 2, 395e6
OCOG_THRESHOLD = 0.80
TIME_TOL_US, DISTANCE_TOL_M = 5.0, 5.0
STEP_TOL_S = 0.005
SWH_WINDOW, SWH_MIN_VALID = 21, 11  # records, about 1.1 s or 6 km
SEA_ICE_GUARD = 1  # neighbouring 1 Hz points that must also be free of ice
OPEN_OCEAN = 0

GEOMETRY = GateGeometry(
    n_gates=N_GATES,
    spacing_s=1.0 / (OVERSAMPLING * CLOCK_HZ),
    ref_gate=REF_GATE,
    source="docs/research/L1B_CONVENTIONS.md sections 2 and 3; checked per file by load_pass",
)
CM_PER_GATE = GEOMETRY.spacing_s * C_M_PER_S / 2 * 100


class ConventionError(RuntimeError):
    """The file does not follow the conventions that the range formula relies on."""


@dataclass(frozen=True)
class PassData:
    """All arrays have one entry per matched record, in time order."""

    cycle: int
    number: int
    files: dict[str, str]
    power: NDArray[np.uint16]
    time_s: FloatArray  # UTC seconds since 2000-01-01, as in the product
    latitude: FloatArray
    longitude: FloatArray
    tracker_range_m: FloatArray
    altitude_m: FloatArray
    mean_sea_surface_m: FloatArray
    l2_range_m: FloatArray
    l2_range_nr_m: FloatArray
    l2_usable: NDArray[np.bool_]
    swh_20hz_m: FloatArray
    swh_m: FloatArray  # running median of swh_20hz_m, the value used for binning
    swh_model_m: FloatArray  # wave model, does not come from this echo
    coast_m: FloatArray
    rain: NDArray[np.bool_]
    raw_mode: NDArray[np.bool_]
    record_counter: NDArray[np.int64]
    population: NDArray[np.bool_]
    segments: NDArray[np.int64]
    funnel: dict[str, int]
    checks: dict[str, float] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.cycle:03d}_{self.number:03d}"


def ocog_gate(power: NDArray) -> FloatArray:
    """Gate where the echo first exceeds 0.80 of its OCOG amplitude. NaN if undefined."""
    y = np.asarray(power, dtype=np.float64)
    square = y * y
    with np.errstate(invalid="ignore", divide="ignore"):
        level = OCOG_THRESHOLD * np.sqrt((square * square).sum(1) / square.sum(1))
    above = y > level[:, None]
    after = above.argmax(axis=1)
    ok = above.any(axis=1) & (after > 0)
    row, after = np.flatnonzero(ok), after[ok]
    before = y[row, after - 1]
    gate = np.full(y.shape[0], np.nan)
    gate[row] = after - 1 + (level[row] - before) / (y[row, after] - before)
    return gate


def running_median(x: FloatArray, seg: NDArray[np.int64], window: int, least: int) -> FloatArray:
    """Centred median of the valid values inside one uninterrupted segment, else NaN."""
    half = window // 2
    out = np.full(x.size, np.nan)
    for start, stop in seg:
        padded = np.pad(x[start:stop], half, constant_values=np.nan)
        view = np.lib.stride_tricks.sliding_window_view(padded, window)
        count = np.count_nonzero(~np.isnan(view), axis=1)
        ok = np.flatnonzero(count >= max(least, 1))
        ranked, n = np.sort(view[ok], axis=1), count[ok]  # NaN sorts last
        row = np.arange(ok.size)
        out[start + ok] = (ranked[row, (n - 1) // 2] + ranked[row, n // 2]) / 2
    return out


def _require(ok: bool, message: str) -> None:
    if not ok:
        raise ConventionError(message)


def _col(group: netCDF4.Group, name: str) -> FloatArray:
    return np.ma.filled(group[name][:].astype(np.float64), np.nan)


def load_pass(l1b: Path, l2: Path, *, min_coast_m: float = 20e3) -> PassData:
    with netCDF4.Dataset(l1b) as f1, netCDF4.Dataset(l2) as f2:
        a, b, hz1 = f1["data_20/ku"], f2["data_20/ku"], f2["data_01"]
        for f, name in ((f1, "L1B"), (f2, "L2")):
            _require(f.source == BASELINE, f"{name} is '{f.source}', expected '{BASELINE}'")
        _require(
            (int(f1.cycle_number), int(f1.pass_number))
            == (int(f2.cycle_number), int(f2.pass_number)),
            "L1B and L2 are different passes",
        )
        _require(
            int(f1["global/ku/range_oversampling_factor"][...]) == OVERSAMPLING
            and a["power_waveform"].shape[1] == N_GATES,
            "oversampling or number of gates differs",
        )
        _require(
            "sample ns/2 from 0" in a["tracker_range_calibrated"].comment,
            "the tracker range no longer refers to sample ns/2",
        )
        t1, t2 = _col(a, "time"), _col(b, "time")
        m = match_records(
            t1,
            _col(a, "latitude"),
            _col(a, "longitude"),
            t2,
            _col(b, "latitude"),
            _col(b, "longitude"),
            time_tol_us=TIME_TOL_US,
            distance_tol_m=DISTANCE_TOL_M,
        )
        i, j = m.index_a, m.index_b
        a["power_waveform"].set_auto_mask(False)
        power = a["power_waveform"][:][i]

        def l1(name: str) -> FloatArray:
            return _col(a, name)[i]

        def l2_(name: str) -> FloatArray:
            return _col(b, name)[j]

        tracker = l2_("tracker_range_calibrated")
        swap = tracker - l1("tracker_range_calibrated")
        swap -= l2_("range_cor_doppler") - l1("range_cor_doppler")
        closure = l2_("range_ocean") - tracker - l2_("epoch_ocean") * C_M_PER_S / 2
        ocog = ocog_gate(power) - (REF_GATE + l2_("epoch_ocog") / GEOMETRY.spacing_s)
        checks = {
            "tracker_minus_doppler_swap_max_m": float(np.nanmax(np.abs(swap))),
            "l2_closure_max_m": float(np.nanmax(np.abs(closure))),
            "ocog_gate_p999": float(np.nanpercentile(np.abs(ocog), 99.9)),
            "ocog_records": int(np.count_nonzero(~np.isnan(ocog))),
            "clock_offset_hz": float(np.nanmax(np.abs(l1("altimeter_clock") - CLOCK_HZ))),
        }
        _require(checks["tracker_minus_doppler_swap_max_m"] < 1.5e-4, "tracker ranges disagree")
        _require(checks["l2_closure_max_m"] < 2e-4, "the L2 range equation does not close")
        _require(checks["ocog_gate_p999"] < 1e-5, "the OCOG gate is not reproduced")
        _require(checks["clock_offset_hz"] < 100, "the clock is far from nominal")

        # 1 Hz values, taken at the 1 Hz point nearest in time
        t = t2[j]
        near = _nearest(_col(hz1, "time"), t)
        ice = np.nan_to_num(_col(hz1, "amr_sea_ice_flag"), nan=1.0) != 0
        for _ in range(SEA_ICE_GUARD):
            ice = ice | np.r_[ice[1:], False] | np.r_[False, ice[:-1]]
        rain = _col(hz1, "amr_rain_flag")[near] == 1
        swh_model = _col(hz1, "significant_wave_height")[near]

        ocean = l2_("surface_classification_flag") == OPEN_OCEAN
        away = l2_("distance_to_coast") > min_coast_m
        no_ice = ~ice[near]
        seg = segments(t, float(np.median(np.diff(t))), STEP_TOL_S)
        usable = (l2_("range_ocean_qual") == 1) & (l2_("waveform_qual") == 0)
        usable &= ~np.isnan(l2_("range_ocean"))
        swh20 = l2_("swh_ocean")
        good_swh = np.where((l2_("swh_ocean_qual") == 1) & ocean, swh20, np.nan)
        swh = running_median(good_swh, seg, SWH_WINDOW, SWH_MIN_VALID)
        place = ocean & away & no_ice
        population = place & ~np.isnan(swh)
        return PassData(
            cycle=int(f2.cycle_number),
            number=int(f2.pass_number),
            files={"l1b": Path(l1b).name, "l2": Path(l2).name},
            power=power,
            time_s=t,
            latitude=l2_("latitude"),
            longitude=l2_("longitude"),
            tracker_range_m=tracker,
            altitude_m=l2_("altitude"),
            mean_sea_surface_m=l2_("mean_sea_surface_sol1"),
            l2_range_m=l2_("range_ocean"),
            l2_range_nr_m=l2_("range_ocean_nr"),
            l2_usable=usable,
            swh_20hz_m=swh20,
            swh_m=swh,
            swh_model_m=swh_model,
            coast_m=l2_("distance_to_coast"),
            rain=rain,
            raw_mode=l2_("telemetry_type_flag") == 2,
            record_counter=l1("l1b_record_counter").astype(np.int64),
            population=population,
            segments=seg,
            funnel={
                "l1b_records": int(t1.size),
                "matched": int(i.size),
                "open_ocean": int(ocean.sum()),
                "away_from_coast": int((ocean & away).sum()),
                "no_sea_ice": int(place.sum()),
                "wave_height_known": int(population.sum()),
                "of_these_l2_usable": int((population & usable).sum()),
            },
            checks=checks,
        )


def _nearest(sorted_t: FloatArray, t: FloatArray) -> NDArray[np.int64]:
    right = np.clip(np.searchsorted(sorted_t, t), 1, sorted_t.size - 1)
    return np.where(t - sorted_t[right - 1] <= sorted_t[right] - t, right - 1, right)
