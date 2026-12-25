"""Recompute the published OCOG epoch from the L1B echo, to test gate, spacing and sign.

OCOG is the simple retracker in the L2 product. Its rule is documented: amplitude
P = sqrt(sum(y^4) / sum(y^2)), then the first gate where the echo exceeds T * P, joined by a
straight line to the gate before (see docs/research/L1B_CONVENTIONS.md for the sections).
If our reading of the gate axis is right, gate = 256 + epoch * sampling rate with no freedom.

usage: python scripts/check_ocog.py L1B.nc L2.nc
"""

from __future__ import annotations

import argparse

import netCDF4
import numpy as np

THRESHOLD = 0.80


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("l1b")
    parser.add_argument("l2")
    args = parser.parse_args()
    with netCDF4.Dataset(args.l1b) as f1, netCDF4.Dataset(args.l2) as f2:
        a, b = f1["data_20/ku"], f2["data_20/ku"]
        y = np.ma.filled(a["power_waveform"][:], 0).astype("f8")
        epoch_s = np.ma.filled(b["epoch_ocog"][:].astype("f8"), np.nan)
    square = y * y
    with np.errstate(invalid="ignore", divide="ignore"):
        level = THRESHOLD * np.sqrt((square * square).sum(1) / square.sum(1))
    above = y > level[:, None]
    after = above.argmax(axis=1)
    ok = above.any(axis=1) & (after > 0) & np.isfinite(epoch_s)
    row, after = np.flatnonzero(ok), after[ok]
    y0, y1 = y[row, after - 1], y[row, after]
    gate = after - 1 + (level[row] - y0) / (y1 - y0)
    slope, intercept = np.polyfit(epoch_s[row], gate, 1)
    off = np.abs(gate - (256 + epoch_s[row] * 790e6))
    print(f"records {row.size} of {ok.size}")
    print(f"fitted: gate = {intercept:.7f} + epoch * {slope / 1e6:.7f} MHz")
    print(
        "distance from gate = 256 + epoch * 790 MHz, in gates: "
        f"median {np.median(off):.1e}, 99.9% {np.percentile(off, 99.9):.1e}, max {off.max():.1e}"
    )


if __name__ == "__main__":
    main()
