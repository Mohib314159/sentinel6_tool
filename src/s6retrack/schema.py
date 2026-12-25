"""Report everything a NetCDF file actually contains. No field name is assumed."""

from __future__ import annotations

import json
import math
from pathlib import Path

import netCDF4
import numpy as np

STATS_BLOCK = 1_000_000  # elements read at a time for 1-D statistics


def jsonable(value):
    """Plain JSON types. Non-finite floats become strings, because JSON has none."""
    if isinstance(value, np.ndarray):
        return [jsonable(item) for item in value.tolist()]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="backslashreplace")
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def attributes(item) -> dict:
    return {name: jsonable(item.getncattr(name)) for name in item.ncattrs()}


def _statistics(variable) -> dict | None:
    """min, max and fill count of a 1-D numeric variable, read in blocks."""
    dtype = variable.dtype
    if not isinstance(dtype, np.dtype) or dtype.kind not in "iuf":
        return None
    names = variable.ncattrs()
    declared = [name for name in ("_FillValue", "missing_value") if name in names]
    fills = [np.ravel(variable.getncattr(name)) for name in declared]
    source = ", ".join(declared) or "none"
    if not declared and dtype.itemsize > 1:
        fills = [np.ravel(netCDF4.default_fillvals[f"{dtype.kind}{dtype.itemsize}"])]
        source = "netCDF default"
    low = high = None
    fill_count = nan_count = 0
    size = variable.shape[0]
    for start in range(0, size, STATS_BLOCK):
        block = np.asarray(variable[start : start + STATS_BLOCK])
        is_fill = np.zeros(block.shape, dtype=bool)
        for fill in fills:
            is_fill |= np.isin(block, fill)
        is_nan = np.isnan(block) if dtype.kind == "f" else np.zeros(block.shape, dtype=bool)
        fill_count += int(is_fill.sum())
        nan_count += int((is_nan & ~is_fill).sum())
        good = block[~is_fill & ~is_nan]
        if good.size:
            low = good.min() if low is None else min(low, good.min())
            high = good.max() if high is None else max(high, good.max())
    stats = {
        "count": size,
        "fill_count": fill_count,
        "fill_source": source,
        "nan_count": nan_count,
        "min_raw": jsonable(low),
        "max_raw": jsonable(high),
    }
    if low is not None and ("scale_factor" in names or "add_offset" in names):
        scale = float(variable.getncattr("scale_factor")) if "scale_factor" in names else 1.0
        offset = float(variable.getncattr("add_offset")) if "add_offset" in names else 0.0
        ends = sorted((float(low) * scale + offset, float(high) * scale + offset))
        stats["min_scaled"], stats["max_scaled"] = jsonable(ends[0]), jsonable(ends[1])
    return stats


def _variable(variable) -> dict:
    variable.set_auto_maskandscale(False)
    variable.set_auto_chartostring(False)
    out = {
        "dtype": str(variable.dtype),
        "dimensions": list(variable.dimensions),
        "shape": list(variable.shape),
        "chunking": jsonable(variable.chunking()),
        "attributes": attributes(variable),
    }
    enum = getattr(variable.datatype, "enum_dict", None)
    if enum:
        out["enum"] = jsonable_dict(enum)
    if variable.ndim == 1:
        try:
            stats = _statistics(variable)
        except (OSError, RuntimeError, ValueError, TypeError) as error:
            stats = {"error": f"{type(error).__name__}: {error}"}
        if stats is not None:
            out["statistics"] = stats
    return out


def jsonable_dict(mapping) -> dict:
    return {str(key): jsonable(value) for key, value in mapping.items()}


def _group(group) -> dict:
    return {
        "attributes": attributes(group),
        "dimensions": {
            name: {"size": len(dim), "unlimited": dim.isunlimited()}
            for name, dim in group.dimensions.items()
        },
        "variables": {name: _variable(var) for name, var in group.variables.items()},
        "groups": {name: _group(child) for name, child in group.groups.items()},
    }


def dump_schema(path: Path) -> dict:
    with netCDF4.Dataset(str(path), "r") as dataset:
        return {
            "file": Path(path).name,
            "size_bytes": Path(path).stat().st_size,
            "data_model": dataset.data_model,
            "root": _group(dataset),
        }


def to_json(schema: dict) -> str:
    return json.dumps(schema, indent=2, allow_nan=False) + "\n"


def _value(value) -> str:
    # a JSON literal keeps newlines on one line and shows the type unambiguously
    return "`" + json.dumps(value, ensure_ascii=False).replace("`", "\\u0060") + "`"


def _render(group: dict, path: str, lines: list[str]) -> None:
    lines += ["", f"## Group `{path}`"]
    if group["attributes"]:
        lines += ["", "Attributes:", ""]
        lines += [f"- `{name}`: {_value(value)}" for name, value in group["attributes"].items()]
    if group["dimensions"]:
        lines += ["", "Dimensions:", ""]
        for name, dim in group["dimensions"].items():
            unlimited = " (unlimited)" if dim["unlimited"] else ""
            lines.append(f"- `{name}`: {dim['size']}{unlimited}")
    for name, var in group["variables"].items():
        lines += ["", f"### `{path.rstrip('/')}/{name}`", ""]
        for key in ("dtype", "dimensions", "shape", "chunking", "enum"):
            if key in var:
                lines.append(f"- {key}: {_value(var[key])}")
        for key, value in var["attributes"].items():
            lines.append(f"- attribute `{key}`: {_value(value)}")
        for key, value in var.get("statistics", {}).items():
            lines.append(f"- statistic {key}: {_value(value)}")
    for name, child in group["groups"].items():
        _render(child, f"{path.rstrip('/')}/{name}", lines)


def to_markdown(schema: dict) -> str:
    lines = [
        f"# Schema of `{schema['file']}`",
        "",
        f"- size: {schema['size_bytes']} bytes",
        f"- data model: {schema['data_model']}",
    ]
    _render(schema["root"], "/", lines)
    return "\n".join(lines) + "\n"
