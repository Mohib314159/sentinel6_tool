"""Configuration files: a small [a] and [b] on top of shared settings."""

from __future__ import annotations

import hashlib
import json
import tomllib
from collections.abc import Mapping
from pathlib import Path


def _merge(low: Mapping, high: Mapping) -> dict:
    out = dict(low)
    for key, value in high.items():
        both = isinstance(value, Mapping) and isinstance(out.get(key), Mapping)
        out[key] = _merge(out[key], value) if both else value
    return out


def load_config(path: Path) -> dict:
    """The file, merged onto the one it extends. A .json file is one exported by a bundle."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    here = json.loads(text) if path.suffix == ".json" else tomllib.loads(text)
    parent = here.pop("extends", None)
    return _merge(load_config(path.parent / parent), here) if parent else here


def fingerprint(config: Mapping) -> str:
    """SHA-256 of the merged settings, whatever the order or comments in the files."""
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def flat(config: Mapping, prefix: str = "") -> dict[str, object]:
    out = {}
    for key, value in config.items():
        name = f"{prefix}{key}"
        out |= flat(value, name + ".") if isinstance(value, Mapping) else {name: value}
    return out


def difference(one: Mapping, two: Mapping) -> list[dict]:
    """Every setting that is not the same on both sides."""
    a, b = flat(one), flat(two)
    return [
        {"setting": k, "a": a.get(k), "b": b.get(k)}
        for k in sorted(a.keys() | b.keys())
        if a.get(k) != b.get(k)
    ]
