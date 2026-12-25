"""Survey the sea states of randomly drawn passes, using published L2 files only.

Draws passes from the inventory with a fixed seed, equally from each half-year, downloads
their L2 files and counts usable open-ocean echoes in 0.5 m steps of wave height. No echo is
opened and no retracker is run, so choosing passes from this table reveals no study result.

usage: python scripts/survey_passes.py [--per-half 15] [--seed 6]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import random
from pathlib import Path

import netCDF4
import numpy as np

from s6retrack.download import Downloaded, Request, download_many

COLLECTION = "JASON_CS_S6A_L2_ALT_HR_STD_OST_NTC_G01"
EDGES_M = np.arange(0, 10.5, 0.5)


def draw(inventory: Path, per_half: int, seed: int) -> list[dict]:
    with gzip.open(inventory, "rt", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if float(r["time_overlap_s"]) > 3300]
    halves: dict[str, list[dict]] = {}
    for r in rows:
        half = f"{r['start'][:4]}H{1 if int(r['start'][5:7]) <= 6 else 2}"
        halves.setdefault(half, []).append(r | {"half": half})
    rng, used, chosen = random.Random(seed), {18}, []  # track 18 was used for rehearsal
    for half in sorted(halves):
        pool = sorted(halves[half], key=lambda r: r["l2_id"])
        rng.shuffle(pool)
        taken = 0
        for r in pool:
            if taken == per_half:
                break
            if int(r["pass"]) not in used:  # never the same ground track twice
                used.add(int(r["pass"]))
                chosen.append(r)
                taken += 1
    return chosen


def survey(path: Path) -> dict:
    with netCDF4.Dataset(path) as f:
        g = f["data_20/ku"]

        def col(name: str) -> np.ndarray:
            return np.ma.filled(g[name][:].astype("f8"), np.nan)

        ocean = col("surface_classification_flag") == 0
        good = ocean & (col("range_ocean_qual") == 1) & (col("waveform_qual") == 0)
        good &= col("distance_to_coast") > 20e3
        swh = col("swh_ocean")
        counts = np.histogram(swh[good], EDGES_M)[0]
        return {
            "records": swh.size,
            "open_ocean": int(ocean.sum()),
            "usable": int(good.sum()),
            "swh_median_m": round(float(np.nanmedian(swh[good])), 3) if good.any() else "",
            **{f"swh_{a:.1f}": int(n) for a, n in zip(EDGES_M[:-1], counts, strict=True)},
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-half", type=int, default=15)
    parser.add_argument("--seed", type=int, default=6)
    parser.add_argument("--inventory", type=Path, default=Path("data/inventory/pairs.csv.gz"))
    parser.add_argument("--out", type=Path, default=Path("data/selection/survey.csv"))
    args = parser.parse_args()
    rows = draw(args.inventory, args.per_half, args.seed)
    requests = [Request(r["l2_url"], COLLECTION, r["l2_id"], f"md5:{r['l2_md5']}") for r in rows]
    out = []
    for r, got in zip(rows, download_many(requests), strict=True):
        if not isinstance(got, Downloaded):
            print("FAILED", r["l2_id"], got)
            continue
        out.append(
            {k: r[k] for k in ("half", "cycle", "pass", "start", "l1b_id", "l2_id")}
            | survey(got.path)
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(out[0]))
        writer.writeheader()
        writer.writerows(out)
    total = sum(np.array([o[f"swh_{a:.1f}"] for a in EDGES_M[:-1]]) for o in out)
    print(
        f"{len(out)} of {len(rows)} passes surveyed, {sum(o['usable'] for o in out)} usable echoes"
    )
    for a, n in zip(EDGES_M[:-1], total, strict=True):
        passes = sum(o[f"swh_{a:.1f}"] >= 200 for o in out)
        print(f"  {a:4.1f} m  {n:8d} echoes, {passes:3d} passes with 200 or more")


if __name__ == "__main__":
    main()
