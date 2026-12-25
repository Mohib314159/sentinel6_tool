"""One real echo: gate to metres, term by term, beside the published L2 range.

The noise gates here are PROVISIONAL and this is not the study's retracker. It is the
arithmetic check for Gate A.

usage: python scripts/first_echo.py L1B.nc L2.nc OUT_STEM
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import netCDF4
import numpy as np

C_M_PER_S = 299_792_458.0
NOISE_GATES = (30, 60)  # provisional, half-open, 0-based
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"


def column(group, name: str) -> np.ndarray:
    return np.ma.filled(group[name][:].astype("f8"), np.nan)


def pick(b) -> int:
    """Screened open ocean, wave height nearest the pass median, then the middle one."""
    ok = (
        (column(b, "surface_classification_flag") == 0)
        & (column(b, "range_ocean_qual") == 1)
        & (column(b, "swh_ocean_qual") == 1)
        & (column(b, "waveform_qual") == 0)
        & (column(b, "distance_to_coast") > 50e3)
        & (np.abs(column(b, "latitude")) < 50)
    )
    swh = column(b, "swh_ocean")
    near = np.flatnonzero(ok & (np.abs(swh - np.nanmedian(swh[ok])) < 0.02))
    return int(near[near.size // 2])


def compute(l1b: str, l2: str) -> tuple[dict, np.ndarray]:
    with netCDF4.Dataset(l1b) as f1, netCDF4.Dataset(l2) as f2:
        a, b = f1["data_20/ku"], f2["data_20/ku"]
        i = pick(b)
        assert int(a["l1b_record_counter"][i]) == int(b["l1b_record_counter"][i])
        power = np.ma.filled(a["power_waveform"][i, :], 0).astype("f8")
        clock_hz = float(a["altimeter_clock"][i])
        factor = int(f1["global/ku/range_oversampling_factor"][...])
        tracker_m = float(a["tracker_range_calibrated"][i])
        epoch_s = float(b["epoch_ocean"][i])
        l2_range_m = float(b["range_ocean"][i])
        info = {
            "baseline": f1.source.split()[-1],
            "cycle": int(f1.cycle_number),
            "pass": int(f1.pass_number),
            "l1b_file": Path(l1b).name,
            "l2_file": Path(l2).name,
            "record_index": i,
            "l1b_record_counter": int(a["l1b_record_counter"][i]),
            "time_utc": str(
                np.datetime64("2000-01-01")
                + np.timedelta64(round(float(a["time"][i]) * 1000), "ms")
            ),
            "latitude_deg": float(a["latitude"][i]),
            "longitude_deg": float(a["longitude"][i]),
            "l2_swh_m": float(b["swh_ocean"][i]),
        }
    spacing_s = 1 / (factor * clock_hz)
    reference_gate = power.size / 2
    noise = power[slice(*NOISE_GATES)].mean()
    peak = int(power.argmax())
    level = noise + 0.5 * (power[peak] - noise)
    lower = peak
    while power[lower] >= level:
        lower -= 1
    gate = lower + (level - power[lower]) / (power[lower + 1] - power[lower])
    shift_s = (gate - reference_gate) * spacing_s
    shift_m = C_M_PER_S * shift_s / 2
    info |= {
        "altimeter_clock_hz": clock_hz,
        "range_oversampling_factor": factor,
        "gate_spacing_s": spacing_s,
        "gate_spacing_one_way_m": C_M_PER_S * spacing_s / 2,
        "reference_gate_0_based": reference_gate,
        "noise_counts": noise,
        "peak_gate": peak,
        "peak_counts": power[peak],
        "threshold_counts": level,
        "crossing_gate": gate,
        "two_way_shift_s": shift_s,
        "one_way_shift_m": shift_m,
        "tracker_range_m": tracker_m,
        "threshold_range_m": tracker_m + shift_m,
        "l2_epoch_s": epoch_s,
        "l2_epoch_gate": reference_gate + epoch_s / spacing_s,
        "l2_range_m": l2_range_m,
        "threshold_minus_l2_cm": (tracker_m + shift_m - l2_range_m) * 100,
    }
    return info, power


def draw(info: dict, power: np.ndarray, out: Path) -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
        }
    )
    scaled = power / power.max()
    gates = np.arange(power.size)
    fig, (full, zoom) = plt.subplots(1, 2, figsize=(11, 4.6), width_ratios=[1.25, 1])
    for ax in (full, zoom):
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(length=0)
        ax.set_xlabel("gate (0-based)")
    used = np.flatnonzero(power > 0)
    for start, stop in ((0, used[0]), (used[-1], power.size - 1)):
        full.axvspan(start, stop, color="#f3f3f3", lw=0)
    full.text(390, 0.5, "all zeros in the file:\nnot usable as noise", ha="center", color=MUTED)
    full.plot(gates, scaled, color=BLUE, lw=1.6)
    ref = info["reference_gate_0_based"]
    full.axvline(ref, color=INK, lw=1, ls=(0, (4, 3)))
    full.text(ref + 5, 0.93, "tracker range\nrefers to gate 256", va="top", color=INK)
    full.set(ylim=(0, 1.05), xlim=(0, 511), ylabel="power (fraction of peak)")
    full.set_title("Whole echo", loc="left", color=INK, fontsize=11)

    gate, epoch = info["crossing_gate"], info["l2_epoch_gate"]
    lo, hi = int(gate) - 14, int(gate) + 18
    level = info["threshold_counts"] / power.max()
    zoom.plot(gates[lo:hi], scaled[lo:hi], color=BLUE, lw=1.6, marker="o", ms=4.5)
    zoom.plot([lo, gate], [level, level], color=MUTED, lw=1, ls=(0, (4, 3)))
    zoom.axvline(epoch, color=ORANGE, lw=1.8)
    zoom.plot(gate, level, "o", ms=9, mfc="white", mec=INK, mew=1.8, zorder=5)
    zoom.text(gate - 1.2, level + 0.03, f"50% crossing\ngate {gate:.2f}", ha="right", color=INK)
    zoom.text(epoch + 0.7, 0.05, f"L2 epoch\ngate {epoch:.2f}", color=INK)
    zoom.set(ylim=(0, 1.05), xlim=(lo, hi - 1))
    zoom.set_title("Leading edge", loc="left", color=INK, fontsize=11)
    fig.text(
        0.008,
        0.012,
        f"Sentinel-6A L1B HR, baseline {info['baseline']}, cycle {info['cycle']} pass {info['pass']}, record "
        f"{info['l1b_record_counter']}, wave height {info['l2_swh_m']:.2f} m. "
        f"Contains modified Copernicus Sentinel data {info['time_utc'][:4]}.",
        color=MUTED,
        fontsize=8.5,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, dpi=170)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("l1b")
    parser.add_argument("l2")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    info, power = compute(args.l1b, args.l2)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(info, indent=2) + "\n")
    draw(info, power, args.out.with_suffix(".png"))
    for key, value in info.items():
        print(f"{key:28s} {value}")


if __name__ == "__main__":
    main()
