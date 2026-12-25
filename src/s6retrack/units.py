"""Gate, delay and range conversions.

Four quantities that must not be confused, each with its own name here:

* two-way delay [s]: time for the pulse to go down and come back;
* one-way range [m]: satellite to surface, c * delay / 2;
* altitude [m]: satellite above the reference ellipsoid;
* sea-surface height [m]: altitude minus corrected range.

No product constant lives in this file. Gate spacing and the reference gate come from a
GateGeometry whose `source` names a document or a file attribute; "UNSET" is refused.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from .contracts import C_M_PER_S, FloatArray, GateGeometry

# Limits that catch the wrong variable or the wrong unit. They are not physics and no result
# depends on them. A range from orbit is over a thousand km, so a sea-surface height, a value
# in km, a value in mm and an unmasked fill value all fall outside.
PLAUSIBLE_RANGE_M = (1.0e6, 2.0e6)
PLAUSIBLE_ABS_CORRECTION_M = 100.0
PLAUSIBLE_ABS_SEA_SURFACE_HEIGHT_M = 200.0
PLAUSIBLE_MAX_GATE_SPACING_S = 1.0e-6  # catches ns, or one-way metres, given as seconds

_NOT_A_RANGE_CORRECTION = {"altitude", "height", "ssh", "ssha", "sla", "mss", "geoid"}


class UnresolvedConventionError(RuntimeError):
    """A product convention has no citation yet, so the calculation must not run."""


@dataclass(frozen=True)
class RangeTerm:
    """One line of the worked example. It contributes sign * value to the total."""

    name: str
    value: float | FloatArray
    unit: str
    sign: int
    how: str


def one_way_range_m_from_two_way_delay_s(two_way_delay_s: ArrayLike) -> float | FloatArray:
    """c * dt / 2. The half is there because the pulse travels the distance twice."""
    return _plain(C_M_PER_S * np.asarray(two_way_delay_s, dtype=np.float64) / 2.0)


def two_way_delay_s_from_one_way_range_m(one_way_range_m: ArrayLike) -> float | FloatArray:
    """2 * R / c."""
    return _plain(2.0 * np.asarray(one_way_range_m, dtype=np.float64) / C_M_PER_S)


def require_resolved(geom: GateGeometry) -> None:
    """Refuse a gate axis that has no cited source or that cannot be a gate axis."""
    if geom.source.strip().upper() in {"", "UNSET"}:
        raise UnresolvedConventionError(
            "GateGeometry.source is UNSET: gate spacing and reference gate need a document "
            "section or a NetCDF attribute before any gate is turned into metres"
        )
    if geom.n_gates < 1:
        raise ValueError(f"n_gates must be positive, got {geom.n_gates}")
    if not 0.0 < geom.spacing_s < PLAUSIBLE_MAX_GATE_SPACING_S:
        raise ValueError(f"spacing_s={geom.spacing_s!r} is not a two-way gate spacing in seconds")
    if not np.isfinite(geom.ref_gate):
        raise ValueError("ref_gate must be finite")


def one_way_m_from_gate_displacement(
    displacement_gates: ArrayLike, geom: GateGeometry
) -> float | FloatArray:
    """Gates to one-way metres. Positive gates (later echo) give positive metres (longer range)."""
    require_resolved(geom)
    delay_s = np.asarray(displacement_gates, dtype=np.float64) * geom.spacing_s
    return one_way_range_m_from_two_way_delay_s(delay_s)


def gate_displacement_from_one_way_m(
    one_way_m: ArrayLike, geom: GateGeometry
) -> float | FloatArray:
    """Inverse of one_way_m_from_gate_displacement."""
    require_resolved(geom)
    return _plain(np.asarray(two_way_delay_s_from_one_way_range_m(one_way_m)) / geom.spacing_s)


def range_from_gate(
    tracker_range_m: ArrayLike,
    gate: ArrayLike,
    geom: GateGeometry,
    corrections: Mapping[str, ArrayLike],
    signs: Mapping[str, int] | None = None,
) -> tuple[float | FloatArray, list[RangeTerm]]:
    """One-way range for a retracked gate, with every term listed.

        range = tracker_range + (c / 2) * spacing_s * (gate - ref_gate) + sum(sign * correction)

    `corrections` maps a name to metres, one-way, one value or one per record. Each is ADDED
    unless `signs` gives -1 for that name, so a subtraction shows in the breakdown instead of
    hiding in a negated input. Pass `{}` to say explicitly that nothing is corrected.

    A NaN gate (failed estimate) gives a NaN range. Returns (total_range_m, terms), and the
    total is exactly the signed sum of the terms.
    """
    require_resolved(geom)
    tracker = _satellite_distance_m(tracker_range_m, "tracker_range_m")
    gate_arr = np.asarray(gate, dtype=np.float64)
    inside = (gate_arr >= 0.0) & (gate_arr <= geom.n_gates - 1)
    if np.any(~inside & ~np.isnan(gate_arr)):
        raise ValueError(f"gate outside the 0-based window [0, {geom.n_gates - 1}]")
    shape = _common_shape({"tracker_range_m": tracker, "gate": gate_arr})

    signs = dict(signs or {})
    if unknown := set(signs) - set(corrections):
        raise ValueError(f"signs given for corrections that are not present: {sorted(unknown)}")

    terms = [
        RangeTerm("tracker_range", _plain(tracker), "m", +1, "from the product"),
        RangeTerm(
            "gate_offset",
            one_way_m_from_gate_displacement(gate_arr - geom.ref_gate, geom),
            "m",
            +1,
            f"c/2 * {geom.spacing_s!r} s * (gate - {geom.ref_gate!r}); {geom.source}",
        ),
    ]
    for name, raw in corrections.items():
        sign = signs.get(name, +1)
        if sign not in (-1, +1):
            raise ValueError(f"sign of {name!r} must be +1 or -1, got {sign!r}")
        value = _range_correction_m(raw, name)
        if value.ndim and value.shape != shape:
            raise ValueError(f"correction {name!r} has shape {value.shape}, records have {shape}")
        terms.append(RangeTerm(name, _plain(value), "m", sign, "correction, one-way"))

    total = np.zeros(shape)
    for term in terms:
        total = total + term.sign * np.asarray(term.value)
    return _plain(total), terms


def sea_surface_height_m_from_altitude_and_range(
    altitude_m: ArrayLike, corrected_range_m: ArrayLike
) -> float | FloatArray:
    """Altitude minus corrected range, both named so that neither is passed for the other.

    Altitude and range have almost the same size, so size alone cannot tell them apart. Two
    checks are possible and both are made: the inputs may not be the same array, and the
    height must be one the sea can have. A swap of the two only flips the sign, which this
    cannot detect.
    """
    altitude = _satellite_distance_m(altitude_m, "altitude_m")
    range_m = _satellite_distance_m(corrected_range_m, "corrected_range_m")
    _common_shape({"altitude_m": altitude, "corrected_range_m": range_m})
    if altitude.shape == range_m.shape and np.array_equal(altitude, range_m, equal_nan=True):
        raise ValueError("altitude and range are identical: one variable was passed as both")
    height = altitude - range_m
    if np.any(np.abs(height) > PLAUSIBLE_ABS_SEA_SURFACE_HEIGHT_M):
        raise ValueError(
            "altitude minus range is not a possible sea-surface height; "
            "check that both are in metres and belong to the same record"
        )
    return _plain(height)


def _satellite_distance_m(value: ArrayLike, name: str) -> FloatArray:
    arr = np.asarray(value)
    if arr.dtype in (np.float32, np.float16):
        # float32 resolves only 0.125 m at 1.3e6 m
        raise TypeError(f"{name} is {arr.dtype}: too coarse for cm work, read it as float64")
    arr = arr.astype(np.float64)
    low, high = PLAUSIBLE_RANGE_M
    if np.any(~np.isnan(arr) & ~((arr >= low) & (arr <= high))):
        raise ValueError(
            f"{name} has values outside {low:g} to {high:g} m: a sea-surface height, another "
            "unit, or an unmasked fill value is not a satellite range"
        )
    return arr


def _range_correction_m(value: ArrayLike, name: str) -> FloatArray:
    if bad := _NOT_A_RANGE_CORRECTION & set(re.split(r"[^a-z0-9]+", name.lower())):
        raise ValueError(f"{name!r} names a height ({', '.join(sorted(bad))}), not a range term")
    arr = np.asarray(value, dtype=np.float64)
    if np.any(~np.isnan(arr) & ~(np.abs(arr) <= PLAUSIBLE_ABS_CORRECTION_M)):
        raise ValueError(
            f"correction {name!r} exceeds {PLAUSIBLE_ABS_CORRECTION_M:g} m: "
            "wrong variable, wrong unit, or an unmasked fill value"
        )
    return arr


def _common_shape(arrays: Mapping[str, FloatArray]) -> tuple[int, ...]:
    """Scalars go with anything; two arrays must have the same shape (no silent N x N)."""
    shapes = {a.shape for a in arrays.values() if a.ndim}
    if len(shapes) > 1:
        raise ValueError(f"shapes differ: { {k: v.shape for k, v in arrays.items()} }")
    return shapes.pop() if shapes else ()


def _plain(arr: FloatArray) -> float | FloatArray:
    arr = np.asarray(arr)
    return float(arr) if arr.ndim == 0 else arr
