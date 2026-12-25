#!/usr/bin/env python3
"""Inventory Sentinel-6A HR L1B and L2 granules from NASA CMR (metadata only, no login)."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

CMR = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"
USER_AGENT = "s6-inventory/0.1"
TIMEOUT_S = 25
MAX_WORKERS = 6
PAGE_SIZE = 500
GZIP_OVER_BYTES = 5_000_000
COLLECTIONS = {"l1b": "C3332203783-POCLOUD", "l2": "C3332203810-POCLOUD"}

STAMP = r"\d{8}T\d{6}"
L1B_RE = re.compile(
    rf"^S6A_P4_1B_HR_+{STAMP}_{STAMP}_(?P<created>{STAMP})_\d{{4}}_(?P<cycle>\d{{3}})_(?P<pass>\d{{3}})_"
)
L2_RE = re.compile(rf"^S6A_P4_2__HR_STD__NT_(?P<cycle>\d{{3}})_(?P<pass>\d{{3}})_{STAMP}_{STAMP}_")

FIELDS = [
    "cycle",
    "pass",
    "start",
    "end",
    "l1b_id",
    "l2_id",
    "l1b_url",
    "l2_url",
    "l1b_mb",
    "l2_mb",
    "l1b_created",
    "time_overlap_s",
    "dup_count",
    "l1b_md5",
    "l2_md5",
]

Key = tuple[int, int]


@dataclass(frozen=True)
class Granule:
    """The metadata kept for one granule."""

    gid: str
    cycle: int
    orbit_pass: int
    start: datetime
    end: datetime
    created: datetime
    url: str
    mb: float
    md5: str


def parse_time(text: str) -> datetime:
    """Parse an ISO date or timestamp as UTC."""
    value = datetime.fromisoformat(text)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def iso(value: datetime) -> str:
    """Format a UTC time to whole seconds."""
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url: str, search_after: str | None) -> tuple[dict[str, Any], str | None]:
    """GET one CMR page, retrying once; return the body and the next search-after token."""
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    if search_after:
        headers["CMR-Search-After"] = search_after
    for attempt in (1, 2):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body), response.headers.get("CMR-Search-After")
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(1)
    raise AssertionError("unreachable")


def parse_item(level: str, item: dict[str, Any]) -> Granule | None:
    """Turn a UMM-G item into a Granule, or None if it cannot be parsed."""
    umm = item["umm"]
    gid = umm["GranuleUR"]
    match = (L1B_RE if level == "l1b" else L2_RE).match(gid)
    suffix = ".measurement.nc" if level == "l1b" else ".nc"
    url = next(
        (
            r["URL"]
            for r in umm.get("RelatedUrls", [])
            if r.get("Type") == "GET DATA"
            and r["URL"].startswith("https://")
            and r["URL"].endswith(suffix)
        ),
        "",
    )
    if not match or not url:
        return None
    files = umm.get("DataGranule", {}).get("ArchiveAndDistributionInformation", [])
    info = next((f for f in files if f.get("Name", "").endswith(suffix)), {})
    span = umm["TemporalExtent"]["RangeDateTime"]
    created = match.groupdict().get("created") or umm["DataGranule"]["ProductionDateTime"]
    return Granule(
        gid=gid,
        cycle=int(match["cycle"]),
        orbit_pass=int(match["pass"]),
        start=parse_time(span["BeginningDateTime"]),
        end=parse_time(span["EndingDateTime"]),
        created=parse_time(created),
        url=url,
        mb=round(info.get("SizeInBytes", 0) / 1_048_576, 3),
        md5=info.get("Checksum", {}).get("Value", ""),
    )


def query_window(level: str, start: datetime, end: datetime) -> tuple[str, list[Granule], int]:
    """Page through one collection for one time window."""
    params = urllib.parse.urlencode(
        {
            "collection_concept_id": COLLECTIONS[level],
            "temporal": f"{iso(start)},{iso(end)}",
            "page_size": PAGE_SIZE,
            "sort_key": "start_date",
        }
    )
    granules: list[Granule] = []
    skipped = 0
    token: str | None = None
    while True:
        body, token = fetch(f"{CMR}?{params}", token)
        for item in body["items"]:
            granule = parse_item(level, item)
            if granule:
                granules.append(granule)
            else:
                skipped += 1
        if not token or len(body["items"]) < PAGE_SIZE:
            return level, granules, skipped


def windows(start: datetime, end: datetime, days: int = 31) -> list[tuple[datetime, datetime]]:
    """Split a range into windows that can be fetched in parallel."""
    out = []
    while start < end:
        stop = min(start + timedelta(days=days), end)
        out.append((start, stop))
        start = stop
    return out


def overlap_s(a: Granule, b: Granule) -> float:
    """Seconds shared by the two granules' time spans."""
    return max(0.0, (min(a.end, b.end) - max(a.start, b.start)).total_seconds())


def group(granules: dict[str, Granule]) -> dict[Key, list[Granule]]:
    """Group by (cycle, pass), newest creation time first."""
    out: dict[Key, list[Granule]] = defaultdict(list)
    for g in granules.values():
        out[(g.cycle, g.orbit_pass)].append(g)
    for items in out.values():
        items.sort(key=lambda g: (g.created, g.gid), reverse=True)
    return out


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> Path:
    """Write a CSV, gzipping it when it exceeds the size limit."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buffer.getvalue().encode()
    packed = path.with_name(path.name + ".gz")
    path.unlink(missing_ok=True)
    packed.unlink(missing_ok=True)
    if len(data) > GZIP_OVER_BYTES:
        path, data = packed, gzip.compress(data, mtime=0)
    path.write_bytes(data)
    return path


def main() -> int:
    """Query, pair, write the CSV files and print a summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start", action="append", help="UTC start, inclusive; repeatable (default 2024-01-01)"
    )
    parser.add_argument(
        "--end", action="append", help="UTC end, exclusive; one per --start (default 2024-01-11)"
    )
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "inventory"
    )
    parser.add_argument(
        "--workers", type=int, default=MAX_WORKERS, choices=range(1, MAX_WORKERS + 1)
    )
    args = parser.parse_args()
    starts = args.start or ["2024-01-01"]
    ends = args.end or ["2024-01-11"]
    if len(starts) != len(ends):
        parser.error("give one --end for every --start")
    ranges = [(parse_time(s), parse_time(e)) for s, e in zip(starts, ends)]
    if any(s >= e for s, e in ranges):
        parser.error("--start must be before --end")

    found: dict[str, dict[str, Granule]] = {level: {} for level in COLLECTIONS}
    skipped = 0
    began = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = [
            pool.submit(query_window, level, *w)
            for start, end in ranges
            for w in windows(start, end)
            for level in COLLECTIONS
        ]
        for job in jobs:
            level, granules, bad = job.result()
            skipped += bad
            found[level].update({g.gid: g for g in granules})

    l1b, l2 = group(found["l1b"]), group(found["l2"])
    rows: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    counts: dict[str, int] = defaultdict(int)
    for key in sorted(l1b.keys() | l2.keys()):
        ones, twos = l1b.get(key, []), l2.get(key, [])
        first = min(g.start for g in ones + twos)
        # temporal queries return boundary granules; assign each pass to the range it starts in
        if not any(s <= first < e for s, e in ranges):
            continue
        for level, items in (("l1b", ones), ("l2", twos)):
            if len(items) > 1:
                counts[f"dup_{level}"] += 1
                duplicates += [
                    {
                        "cycle": key[0],
                        "pass": key[1],
                        "level": level,
                        "id": g.gid,
                        "created": iso(g.created),
                        "start": iso(g.start),
                        "end": iso(g.end),
                        "url": g.url,
                        "preferred": int(i == 0),
                    }
                    for i, g in enumerate(items)
                ]
        if not ones or not twos:
            level, items = ("l1b", ones) if ones else ("l2", twos)
            counts[f"unmatched_{level}"] += 1
            unmatched.append(
                {
                    "cycle": key[0],
                    "pass": key[1],
                    "level": level,
                    "id": items[0].gid,
                    "start": iso(items[0].start),
                    "end": iso(items[0].end),
                    "url": items[0].url,
                }
            )
            continue
        a = ones[0]
        b = max(twos, key=lambda g: (overlap_s(a, g), g.created))
        shared = overlap_s(a, b)
        if shared < 0.9 * (a.end - a.start).total_seconds():
            counts["low_overlap"] += 1
        rows.append(
            {
                "cycle": key[0],
                "pass": key[1],
                "start": iso(a.start),
                "end": iso(a.end),
                "l1b_id": a.gid,
                "l2_id": b.gid,
                "l1b_url": a.url,
                "l2_url": b.url,
                "l1b_mb": a.mb,
                "l2_mb": b.mb,
                "l1b_created": iso(a.created),
                "time_overlap_s": round(shared, 1),
                "dup_count": len(ones),
                "l1b_md5": a.md5,
                "l2_md5": b.md5,
            }
        )

    args.out.mkdir(parents=True, exist_ok=True)
    written = [
        write_csv(args.out / "pairs.csv", FIELDS, rows),
        write_csv(
            args.out / "unmatched.csv",
            ["cycle", "pass", "level", "id", "start", "end", "url"],
            unmatched,
        ),
        write_csv(
            args.out / "duplicates.csv",
            ["cycle", "pass", "level", "id", "created", "start", "end", "url", "preferred"],
            duplicates,
        ),
    ]
    print(f"ranges: {', '.join(f'[{iso(s)}, {iso(e)})' for s, e in ranges)}")
    print(f"granules fetched: L1B {len(found['l1b'])}, L2 {len(found['l2'])}, unparsed {skipped}")
    print(f"pairs found: {len(rows)}")
    print(f"unmatched L1B passes: {counts['unmatched_l1b']}")
    print(f"unmatched L2 passes: {counts['unmatched_l2']}")
    print(f"passes with duplicate L1B: {counts['dup_l1b']}; with duplicate L2: {counts['dup_l2']}")
    print(f"pairs with overlap below 90% of L1B span: {counts['low_overlap']}")
    print(f"wrote: {', '.join(str(p) for p in written)}")
    print(f"elapsed: {time.monotonic() - began:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
