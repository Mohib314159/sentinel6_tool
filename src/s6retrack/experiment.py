"""Run configuration A and B on the same echoes of one pass and reduce the pass to numbers.

Terms used in every result
--------------------------
attempted  echoes in the study area: open ocean, away from the coast, no ice, wave height known
valid      the estimator returned a gate
steady     the published range is usable here, is not an outlier among its neighbours, and the
           neighbours themselves scatter by less than `steady_max_spread_cm`. This removes
           rain cells, slicks and ice edges. A and B play no part in it.
kept       steady, valid, and not an outlier in this configuration's own sea level.
common     kept by A and by B. The paired comparison uses these, so B cannot look better just
           because it lost the difficult echoes.
An outlier is more than `edit_limit` robust spreads from the median of `edit_records` records.
shift      range of B minus range of A for the same echo. It says how much the processing
           choice matters. It does not say which one is right.
scatter    standard deviation of the mean of n neighbours, straight line removed per window.
           It contains real sea-level structure as well as noise, the same for A and B.
"""

from __future__ import annotations

import time
from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from .averaging import averaging_curve, remove_line, window_rows
from .contracts import FATAL, Flag, FloatArray
from .estimators import Answer, Estimator
from .filters import padding_to_nan, smooth
from .match import great_circle_distance_m
from .metrics import MAD_TO_SIGMA, p95_abs_cm, robust_spread_cm
from .passes import CM_PER_GATE, REF_GATE, PassData, running_median

BoolArray = NDArray[np.bool_]
EPOCH = np.datetime64("2000-01-01T00:00:00", "ms")  # zero of the product's UTC time
JUMP_CM = 30.0
"""A pair this far apart has chosen different parts of the echo, not refined the same edge."""


def band_of(swh_m: FloatArray, edges_m: list[float]) -> NDArray[np.int64]:
    """Index of the band with edge <= wave height < next edge; -1 outside or unknown."""
    k = np.searchsorted(edges_m, swh_m, side="right") - 1
    return np.where(np.isnan(swh_m) | (k >= len(edges_m) - 1), -1, k)


def range_cm(gate: FloatArray, tracker_range_m: FloatArray) -> FloatArray:
    """Tracker range plus the distance from the reference gate. Later echo, longer range."""
    return tracker_range_m * 100 + (gate - REF_GATE) * CM_PER_GATE


def sea_level_cm(data: PassData, range_: FloatArray) -> FloatArray:
    """Altitude minus range minus mean sea surface. No atmospheric or tide correction.

    Those are smooth over a window and the same for A and B. Not a sea-level product.
    """
    return (data.altitude_m - data.mean_sea_surface_m) * 100 - range_


def keep_mask(
    level_cm: FloatArray,
    seg: NDArray[np.int64],
    limit: float,
    records: int,
    max_spread_cm: float = np.inf,
) -> BoolArray:
    """Hampel rule: at most `limit` local robust spreads away from the local median.

    Where the neighbourhood is wild, five spreads allow almost anything, so `max_spread_cm`
    can rule such places out altogether. A quarter of the neighbours is enough, so the rule
    also works at the end of a segment.
    """
    least = records // 4
    away = np.abs(level_cm - running_median(level_cm, seg, records, least))
    spread = MAD_TO_SIGMA * running_median(away, seg, records, least)
    with np.errstate(invalid="ignore"):
        return (away <= limit * spread) & (spread <= max_spread_cm)


def _windows(mask: BoolArray, rows: NDArray, band: NDArray, a: Mapping, k: int) -> NDArray:
    """Windows with enough usable records whose middle wave height lies in band k."""
    enough = mask[rows].mean(axis=1) >= a["min_valid"]
    return rows[enough & (band == k)]


def _curve(x: FloatArray, mask: BoolArray, rows: NDArray, n_values: list[int]) -> dict:
    return averaging_curve(remove_line(np.where(mask, x, np.nan)[rows]), n_values)


def run_pair(data: PassData, a: Estimator, b: Estimator, cfg: Mapping) -> dict:
    """Everything per echo that later steps need. Echoes outside the study area stay NaN."""
    inside = np.flatnonzero(data.population)
    e = cfg["averaging"]
    published = np.where(data.l2_usable, sea_level_cm(data, data.l2_range_m * 100), np.nan)
    steady = data.population & keep_mask(
        published, data.segments, e["edit_limit"], e["edit_records"], e["steady_max_spread_cm"]
    )
    out: dict = {"a": {}, "b": {}, "steady": steady}
    for side, estimator in (("a", a), ("b", b)):
        start = time.process_time()
        answer = estimator.run(data.power[inside])
        cpu = time.process_time() - start
        full = {}
        for name in ("gate", "peak_gate", "threshold_power", "noise"):
            full[name] = np.full(data.time_s.size, np.nan)
            full[name][inside] = getattr(answer, name)
        flags = np.zeros(data.time_s.size, dtype=np.uint32)
        flags[inside] = answer.flags
        level = sea_level_cm(data, range_cm(full["gate"], data.tracker_range_m))
        out[side] = {
            "answer": Answer(**full, flags=flags),
            "level_cm": level,
            "valid": data.population & ~np.isnan(full["gate"]),
            "kept": steady & keep_mask(level, data.segments, e["edit_limit"], e["edit_records"]),
            "kernel": estimator.cfg.kernel,
            "cpu_us_per_echo": cpu * 1e6 / max(inside.size, 1),
        }
    out["shift_cm"] = (out["b"]["answer"].gate - out["a"]["answer"].gate) * CM_PER_GATE
    out["common"] = out["a"]["kept"] & out["b"]["kept"]
    out["band"] = np.where(data.population, band_of(data.swh_m, cfg["bands"]["edges_m"]), -1)
    return out


def flag_counts(flags: NDArray[np.uint32], *, fatal: bool) -> dict[str, int]:
    """How many echoes carry each flag. One echo can carry several."""
    chosen = [f for f in Flag if f and bool(f & FATAL) == fatal]
    counts = {f.name.lower(): int(np.count_nonzero(flags & np.uint32(int(f)))) for f in chosen}
    return {name: n for name, n in counts.items() if n}


def _band_row(data: PassData, run: dict, rows: NDArray, rows_band: NDArray, cfg, k: int) -> dict:
    inside, common = run["band"] == k, run["common"]
    ra, rb = run["a"], run["b"]
    both_valid, both = inside & ra["valid"] & rb["valid"], inside & common
    shift = run["shift_cm"]
    row = {
        "band": k,
        "attempted": int(inside.sum()),
        "steady": int((inside & run["steady"]).sum()),
        "common": int(both.sum()),
        "swh_mean_m": float(data.swh_m[inside].mean()) if inside.any() else None,
        "shift_mean_cm": float(shift[both].mean()) if both.any() else None,
        "shift_median_cm": float(np.median(shift[both])) if both.any() else None,
        "shift_spread_cm": robust_spread_cm(shift[both]),
        "shift_p95_abs_cm": p95_abs_cm(shift[both]),
        "all_valid": {
            "n": int(both_valid.sum()),
            "shift_median_cm": float(np.median(shift[both_valid])) if both_valid.any() else None,
            "shift_p95_abs_cm": p95_abs_cm(shift[both_valid]),
            "share_jumped": float((np.abs(shift[both_valid]) > JUMP_CM).mean())
            if both_valid.any()
            else None,
        },
    }
    for side in ("a", "b"):
        r = run[side]
        row[side] = {
            "valid": int((inside & r["valid"]).sum()),
            "kept": int((inside & r["kept"]).sum()),
            "fatal": flag_counts(r["answer"].flags[inside], fatal=True),
            "warnings": flag_counts(r["answer"].flags[inside], fatal=False),
        }

    e = cfg["averaging"]
    n_values, need = e["records"], e["min_windows"]
    chosen = _windows(common, rows, rows_band, e, k)
    row["windows"] = len(chosen)
    # The shift for the switching score: over every common echo of the qualifying windows, also
    # those in blocks that are too empty to enter the measured scatter. A window belongs to the
    # band of its median wave height, so some of its echoes lie outside that band.
    used = common[chosen]
    row["window_shift_mean_cm"] = float(shift[chosen][used].mean()) if used.any() else None
    row["window_share_in_band"] = float(inside[chosen][used].mean()) if used.any() else None
    if len(chosen) >= need:
        row["curves"] = {
            "a": _curve(ra["level_cm"], common, chosen, n_values),
            "b": _curve(rb["level_cm"], common, chosen, n_values),
            "shift": _curve(shift, common, chosen, n_values),
        }
        published = sea_level_cm(data, data.l2_range_m * 100)
        row["curves"]["l2"] = _curve(published, common, chosen, n_values)
    # The same scatter when each configuration keeps its own echoes, and when nobody edits.
    row["other_support"] = {}
    for name, mask_a, mask_b in (
        ("own_editing", ra["kept"], rb["kept"]),
        ("no_editing", ra["valid"] & rb["valid"], ra["valid"] & rb["valid"]),
    ):
        wa, wb = (_windows(m, rows, rows_band, e, k) for m in (mask_a, mask_b))
        if min(len(wa), len(wb)) >= need:
            row["other_support"][name] = {
                "a": _curve(ra["level_cm"], mask_a, wa, n_values)["measured"],
                "b": _curve(rb["level_cm"], mask_b, wb, n_values)["measured"],
            }
    return row


def reduce_pass(data: PassData, run: dict, cfg: Mapping) -> dict:
    """One pass as plain numbers: counts, shifts and averaging curves per sea-state band."""
    e, edges = cfg["averaging"], cfg["bands"]["edges_m"]
    rows = window_rows(data.segments, e["window"])
    swh = np.where(data.population, data.swh_m, np.nan)[rows]
    some = ~np.isnan(swh).all(axis=1)
    middle = np.full(len(rows), np.nan)
    middle[some] = np.nanmedian(swh[some], axis=1)
    rows_band = band_of(middle, edges)
    step = great_circle_distance_m(
        data.latitude[:-1], data.longitude[:-1], data.latitude[1:], data.longitude[1:]
    )
    return {
        "pass": data.key,
        "cycle": data.cycle,
        "number": data.number,
        "utc_year": int(str(EPOCH + np.timedelta64(int(data.time_s[0]), "s"))[:4]),
        "funnel": data.funnel,
        "checks": data.checks,
        "ground_step_m": float(np.median(step)),
        "record_step_s": float(np.median(np.diff(data.time_s))),
        "bands": [_band_row(data, run, rows, rows_band, cfg, k) for k in range(len(edges) - 1)],
        "cpu_us_per_echo": {s: run[s]["cpu_us_per_echo"] for s in ("a", "b")},
    }


# ----------------------------------------------------------------------- echoes to look at


def describe_echo(data: PassData, run: dict, i: int, cfg: Mapping, *, half: int = 60) -> dict:
    """One echo with both answers, every exclusion flag, and its neighbours along the track."""
    k = int(run["band"][i])
    sides = {}
    for side in ("a", "b"):
        r, ans = run[side], run[side]["answer"]
        names = [f.name.lower() for f in Flag if f and ans.flags[i] & np.uint32(int(f))]
        gate = float(ans.gate[i])
        # Exactly what the estimator looked at; NaN where the product has no echo.
        processed = smooth(padding_to_nan(data.power[i : i + 1].astype(float)), r["kernel"])
        sides[side] = {
            "gate": gate,
            "peak_gate": float(ans.peak_gate[i]),
            "threshold_power": float(ans.threshold_power[i]),
            "noise": float(ans.noise[i]),
            "gates_from_reference": gate - REF_GATE,
            "offset_m": (gate - REF_GATE) * CM_PER_GATE / 100,
            "range_m": float(range_cm(np.array(gate), data.tracker_range_m[i])) / 100,
            "processed_power": processed[0].tolist(),
            "valid": bool(r["valid"][i]),
            "kept": bool(r["kept"][i]),
            "flags": names,
        }
    seg = data.segments[np.searchsorted(data.segments[:, 0], i, side="right") - 1]
    lo, hi = max(int(seg[0]), i - half), min(int(seg[1]), i + half + 1)
    level = {s: run[s]["level_cm"][lo:hi] for s in ("a", "b")}
    zero = np.nanmedian(level["a"]) if np.isfinite(level["a"]).any() else 0.0
    return {
        "pass": data.key,
        "record": i,
        "l1b_record_counter": int(data.record_counter[i]),
        "files": data.files,
        "utc": str(EPOCH + np.timedelta64(round(data.time_s[i] * 1e3), "ms")),
        "latitude": float(data.latitude[i]),
        "longitude": float(data.longitude[i]),
        "swh_m": float(data.swh_m[i]),
        "swh_this_echo_m": float(data.swh_20hz_m[i]),
        "band": k,
        "tracker_range_m": float(data.tracker_range_m[i]),
        "l2_range_m": float(data.l2_range_m[i]),
        "shift_cm": float(run["shift_cm"][i]),
        "place": {
            "study_area": bool(data.population[i]),
            "coast_km": float(data.coast_m[i]) / 1e3,
            "rain_flag": bool(data.rain[i]),
            "l2_calls_it_usable": bool(data.l2_usable[i]),
            "steady_scene": bool(run["steady"][i]),
        },
        "a": sides["a"],
        "b": sides["b"],
        "power": data.power[i].tolist(),
        "track": {
            "records_from_echo": [lo - i, hi - i],
            "level_a_cm": (level["a"] - zero).tolist(),
            "level_b_cm": (level["b"] - zero).tolist(),
            "kept_a": run["a"]["kept"][lo:hi].tolist(),
            "kept_b": run["b"]["kept"][lo:hi].tolist(),
        },
    }


def typical_echo(run: dict, k: int) -> int | None:
    """The common echo in band k whose shift is closest to the band's median. No other choice."""
    index = np.flatnonzero(run["common"] & (run["band"] == k))
    if index.size == 0:
        return None
    shift = run["shift_cm"][index]
    return int(index[np.argmin(np.abs(shift - np.median(shift)))])


def worst_echoes(run: dict, how_many: int, *, only_common: bool) -> NDArray[np.int64]:
    """Largest |shift| first, over everything attempted or only over the common echoes."""
    among = run["common"] if only_common else run["band"] >= 0
    shift = np.nan_to_num(np.abs(np.where(among, run["shift_cm"], 0.0)))
    order = np.argsort(-shift, kind="stable")[:how_many]
    return order[shift[order] > 0]


def failed_echo(run: dict) -> int | None:
    """First attempted echo where A or B gave no answer at all."""
    failed = (run["band"] >= 0) & ~(run["a"]["valid"] & run["b"]["valid"])
    return int(np.argmax(failed)) if failed.any() else None
