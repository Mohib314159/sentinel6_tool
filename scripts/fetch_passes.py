"""Download the echo (L1B) and range (L2) files of one role in data/selection/passes.csv.

usage: python scripts/fetch_passes.py development
       python scripts/fetch_passes.py test        (only after the pre-registration is committed)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import subprocess
from pathlib import Path

from s6retrack.download import Downloaded, Request, download_many

L1B, L2 = "JASON_CS_S6A_L1B_ALT_HR_NTC_G01", "JASON_CS_S6A_L2_ALT_HR_STD_OST_NTC_G01"
RULES = Path("docs/PREREGISTRATION.md")


def rules_are_committed() -> bool:
    """True if the pre-registration is in the last commit and unchanged since."""
    inside = subprocess.run(
        ["git", "cat-file", "-e", f"HEAD:{RULES}"], check=False, capture_output=True
    )
    same = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(RULES)], check=False)
    return inside.returncode == 0 and same.returncode == 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["development", "test"])
    args = parser.parse_args()
    if args.role == "test" and not rules_are_committed():
        raise SystemExit(f"refusing to fetch test passes: {RULES} is not committed")
    with open("data/selection/passes.csv", newline="") as handle:
        wanted = {r["l1b_id"] for r in csv.DictReader(handle) if r["role"] == args.role}
    with gzip.open("data/inventory/pairs.csv.gz", "rt", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["l1b_id"] in wanted]
    results = download_many(
        [
            Request(r[f"{level}_url"], collection, r[f"{level}_id"], f"md5:{r[f'{level}_md5']}")
            for r in rows
            for level, collection in (("l1b", L1B), ("l2", L2))
        ]
    )
    bad = [r for r in results if not isinstance(r, Downloaded)]
    print(f"{args.role}: {len(results) - len(bad)} of {2 * len(wanted)} files, checksums match")
    for r in bad:
        print("FAILED", r)
    raise SystemExit(bool(bad) or len(results) != 2 * len(wanted))


if __name__ == "__main__":
    main()
