"""Choose the study passes from the survey and split them, by a fixed rule.

1. From each half-year take 5 passes, adding one at a time whichever best fills the bands of
   wave height that the fewest chosen passes cover so far.
2. Split each half-year 3 test and 2 development. Of all such splits take the one whose test
   passes cover the rarest band best; ties are broken by total coverage, then by a fixed seed.

A pass covers a band if it has at least 300 usable echoes there. Only published wave heights
are used. No two passes share a ground track.

usage: python scripts/select_passes.py
"""

from __future__ import annotations

import csv
import itertools
import random
from pathlib import Path

import numpy as np

BANDS_M = [(0.5, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 10)]
ENOUGH = 300
PER_HALF, TEST_PER_HALF, SEED = 5, 3, 6
SURVEY, OUT = Path("data/selection/survey.csv"), Path("data/selection/passes.csv")


def covers(row: dict) -> np.ndarray:
    def total(lo: float, hi: float) -> int:
        return sum(int(row[f"swh_{x:.1f}"]) for x in np.arange(lo, hi, 0.5))

    return np.array([total(lo, hi) >= ENOUGH for lo, hi in BANDS_M], dtype=int)


def main() -> None:
    with open(SURVEY, newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if int(r["usable"]) > 0]
    halves = sorted({r["half"] for r in rows})
    chosen, have = {h: [] for h in halves}, np.zeros(len(BANDS_M), dtype=int)
    for _ in range(PER_HALF):
        for h in halves:
            pool = [r for r in rows if r["half"] == h and r not in chosen[h]]
            best = max(pool, key=lambda r: (float((covers(r) / (1 + have)).sum()), r["l2_id"]))
            chosen[h].append(best)
            have += covers(best)

    options = [list(itertools.combinations(range(PER_HALF), TEST_PER_HALF)) for _ in halves]
    tie = random.Random(SEED)
    best_key, best_split = None, None
    table = {h: np.array([covers(r) for r in chosen[h]]) for h in halves}
    for split in itertools.product(*options):
        test = sum(table[h][list(s)].sum(axis=0) for h, s in zip(halves, split, strict=True))
        dev = have - test
        key = (min(test.min(), 2 * dev.min()), int(test.sum()), tie.random())
        if best_key is None or key > best_key:
            best_key, best_split = key, split

    out = []
    for h, split in zip(halves, best_split, strict=True):
        for i, r in enumerate(chosen[h]):
            role = "test" if i in split else "development"
            out.append(
                {"role": role}
                | {
                    k: r[k]
                    for k in (
                        "half",
                        "cycle",
                        "pass",
                        "start",
                        "usable",
                        "swh_median_m",
                        "l1b_id",
                        "l2_id",
                    )
                }
            )
    out.sort(key=lambda r: (r["role"], r["start"]))
    with open(OUT, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(out[0]))
        writer.writeheader()
        writer.writerows(out)
    by_id = {r["l2_id"]: r for r in rows}
    for role in ("development", "test"):
        mine = [r for r in out if r["role"] == role]
        print(
            f"{role}: {len(mine)} passes, {len({r['cycle'] for r in mine})} cycles, "
            f"{sum(int(r['usable']) for r in mine)} usable echoes"
        )
        print(
            "  passes covering each band:",
            dict(
                zip(
                    [f"{a:g}-{b:g} m" for a, b in BANDS_M],
                    sum(covers(by_id[r["l2_id"]]) for r in mine).tolist(),
                    strict=True,
                )
            ),
        )


if __name__ == "__main__":
    main()
