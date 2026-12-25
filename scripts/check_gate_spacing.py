"""Do real echoes move one gate when the published epoch moves one gate spacing?

The range equation uses the epoch in seconds, so it cannot test the gate spacing or the
direction of the gate axis. This does: it finds each echo's half-power crossing in gates and
fits it against the published epoch in seconds. The slope should be 1 / spacing.

usage: python scripts/check_gate_spacing.py L1B.nc L2.nc
"""

from __future__ import annotations

import argparse

import netCDF4
import numpy as np


def column(group, name: str) -> np.ndarray:
    return np.ma.filled(group[name][:].astype("f8"), np.nan)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("l1b")
    parser.add_argument("l2")
    args = parser.parse_args()
    with netCDF4.Dataset(args.l1b) as f1, netCDF4.Dataset(args.l2) as f2:
        a, b = f1["data_20/ku"], f2["data_20/ku"]
        ok = (
            (column(b, "surface_classification_flag") == 0)
            & (column(b, "range_ocean_qual") == 1)
            & (column(b, "waveform_qual") == 0)
            & (np.abs(column(b, "swh_ocean") - 2.0) < 0.5)
        )
        index = np.flatnonzero(ok)
        power = np.ma.filled(a["power_waveform"][index, :], 0).astype("f8")
        epoch_s = column(b, "epoch_ocean")[index]
        expected = 1 / (
            int(f1["global/ku/range_oversampling_factor"][...])
            * float(np.nanmedian(column(a, "altimeter_clock")))
        )
    power /= power.max(axis=1, keepdims=True)
    row = np.arange(index.size)
    before_peak = np.arange(power.shape[1]) < power.argmax(axis=1)[:, None]
    low = power.shape[1] - 1 - np.argmax(((power < 0.5) & before_peak)[:, ::-1], axis=1)
    gate = low + (0.5 - power[row, low]) / (power[row, low + 1] - power[row, low])
    slope, intercept = np.polyfit(epoch_s, gate, 1)
    keep = np.ones(gate.size, bool)
    for _ in range(5):  # drop gross outliers, then refit
        r = gate - (slope * epoch_s + intercept)
        keep = np.abs(r - np.median(r)) < 5 * 1.4826 * np.median(np.abs(r - np.median(r)))
        slope, intercept = np.polyfit(epoch_s[keep], gate[keep], 1)
    lo, hi = np.percentile(epoch_s / expected, [1, 99])
    print(f"echoes {gate.size}, kept {keep.sum()}, wave height 1.5 to 2.5 m")
    print(f"epoch spans {lo:.1f} to {hi:.1f} gates (1st to 99th percentile)")
    print(f"spacing from the file   {expected * 1e9:.5f} ns")
    print(f"spacing from the echoes {1e9 / slope:.5f} ns, ratio {1 / slope / expected:.4f}")
    print(
        f"crossing when epoch is 0: gate {intercept:.2f} (reference gate 256, less the offset "
        "between a half-power crossing and the epoch)"
    )


if __name__ == "__main__":
    main()
