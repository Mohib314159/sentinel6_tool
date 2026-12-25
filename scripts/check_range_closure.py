"""Does the published L2 range equal tracker range + epoch? Test it on a real matched pair.

usage: python scripts/check_range_closure.py L1B.nc L2.nc
"""

from __future__ import annotations

import argparse

import netCDF4
import numpy as np

C_M_PER_S = 299_792_458.0


def column(group, name: str) -> np.ndarray:
    return np.ma.filled(group[name][:].astype("f8"), np.nan)


def line(name: str, metres: np.ndarray) -> None:
    x = metres[np.isfinite(metres)] * 100
    mid = np.median(x)
    spread = 1.4826 * np.median(np.abs(x - mid))
    lo, hi = np.percentile(x, [0.5, 99.5])
    print(
        f"{name:46s} n={x.size:6d}  median={mid:10.4f}  spread={spread:8.4f}  "
        f"0.5%={lo:10.4f}  99.5%={hi:10.4f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("l1b")
    parser.add_argument("l2")
    args = parser.parse_args()
    with netCDF4.Dataset(args.l1b) as f1, netCDF4.Dataset(args.l2) as f2:
        a, b = f1["data_20/ku"], f2["data_20/ku"]
        dt_us = np.abs(column(a, "time") - column(b, "time")) * 1e6
        print("records", a["time"].size, b["time"].size)
        print(
            "same L1B record counter:",
            np.array_equal(a["l1b_record_counter"][:], b["l1b_record_counter"][:]),
        )
        print(f"largest time difference: {np.nanmax(dt_us):.2f} us")
        tracker_l1b = column(a, "tracker_range_calibrated")
        tracker_l2 = column(b, "tracker_range_calibrated")
        half_epoch = C_M_PER_S * column(b, "epoch_ocean") / 2
        published = column(b, "range_ocean")
        net = column(b, "net_instr_cor_range_ocean")
        doppler = column(b, "range_cor_doppler") - column(a, "range_cor_doppler")
    print("\nall values below in cm")
    line("L2 range - L2 tracker - c*epoch/2", published - tracker_l2 - half_epoch)
    line("same, but sign of epoch reversed", published - tracker_l2 + half_epoch)
    line("same, net instrument correction added again", published - tracker_l2 - half_epoch - net)
    line("L2 tracker - L1B tracker", tracker_l2 - tracker_l1b)
    line("L2 Doppler - L1B Doppler", doppler)
    line("trackers after removing that difference", tracker_l2 - tracker_l1b - doppler)


if __name__ == "__main__":
    main()
