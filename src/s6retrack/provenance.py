"""Manifest recording which files were used, where they came from and how to credit them."""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import netCDF4

from . import __version__
from .download import file_digest, public_url, read_record
from .schema import attributes


class ProvenanceError(Exception):
    """The manifest cannot be written truthfully."""


def git_commit() -> str | None:
    """Commit of the tool's own checkout ("-dirty" if modified); None outside a checkout."""
    here = Path(__file__).resolve().parent

    def run(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(here), *args], capture_output=True, text=True, check=True, timeout=30
        ).stdout.strip()

    try:
        commit = run("rev-parse", "HEAD")
        return commit + ("-dirty" if run("status", "--porcelain") else "")
    except (OSError, subprocess.SubprocessError):
        return None


def processing_baseline(path: Path, attribute: str | None = None) -> dict:
    """Baseline as the file states it.

    The attribute name is not assumed: either the caller names it, or every global
    attribute with "baseline" in its name is copied. `value` is set only when unambiguous.
    """
    with netCDF4.Dataset(str(path), "r") as dataset:
        found = attributes(dataset)
    if attribute is not None:
        if attribute not in found:
            raise ProvenanceError(f"{Path(path).name} has no global attribute {attribute!r}")
        matches = {attribute: found[attribute]}
    else:
        matches = {name: value for name, value in found.items() if "baseline" in name.lower()}
    value = next(iter(matches.values())) if len(matches) == 1 else None
    return {"value": value, "global_attributes": matches}


def build_manifest(
    files: Sequence[Path],
    *,
    collection: str,
    concept_id: str,
    doi: str,
    version: str,
    citation: str,
    attribution: str,
    source_url: str | None = None,
    granule_id: str | None = None,
    baseline_attribute: str | None = None,
) -> dict:
    required = {
        "collection": collection,
        "concept_id": concept_id,
        "doi": doi,
        "version": version,
        "citation": citation,
        "attribution": attribution,
    }
    empty = [name for name, value in required.items() if not value.strip()]
    if empty:
        raise ProvenanceError(f"must not be empty: {', '.join(empty)}")
    if len(files) > 1 and (source_url or granule_id):
        raise ProvenanceError("a source URL or granule ID can only be given for a single file")

    granules = []
    for item in files:
        path = Path(item)
        digest = file_digest(path)
        record = read_record(path)
        if record and record.get("sha256") != digest:
            raise ProvenanceError(f"{path.name} has changed since it was downloaded")
        record = record or {}
        url = public_url(source_url) if source_url else record.get("source_url")
        if not url:
            raise ProvenanceError(f"{path.name} has no download record; give its source URL")
        granules.append(
            {
                "granule_id": granule_id or path.stem,
                "file_name": path.name,
                "source_url": url,
                "sha256": digest,
                "size": path.stat().st_size,
                "download_time_utc": record.get("downloaded_utc"),
                "processing_baseline": processing_baseline(path, baseline_attribute),
            }
        )
    return {
        "collection": {
            "short_name": collection,
            "concept_id": concept_id,
            "doi": doi,
            "version": version,
        },
        "data_citation": citation,
        "attribution": attribution,
        "tool": {"name": "s6retrack", "version": __version__, "git_commit": git_commit()},
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "granules": granules,
    }


def write_manifest(manifest: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    temporary.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)
