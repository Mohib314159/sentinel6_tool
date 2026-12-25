"""Shared types. Every module imports these; nobody redefines them.

Conventions used everywhere in this package
-------------------------------------------
* Gate positions are 0-based floats: the centre of the first sample is 0.0.
  Product documents may count from 1; the conversion happens once, in io.py.
* A positive gate displacement means a LATER echo, so a LARGER range.
* Delays are two-way times. One-way range = c * dt / 2.
* `range` is satellite to surface. It is never called height. Altitude, range and
  sea-surface height are three different variables with three different names.
* Failed estimates are NaN with a flag. They are never dropped silently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntFlag

import numpy as np
from numpy.typing import NDArray

C_M_PER_S = 299_792_458.0
"""Speed of light in vacuum, exact by definition of the metre."""

FloatArray = NDArray[np.float64]


class Flag(IntFlag):
    """Estimator diagnostics. FATAL flags mean gate is NaN; the rest are warnings."""

    OK = 0
    MISSING_SAMPLES = 1 << 0  # NaN or fill inside the waveform
    INVALID_POWER = 1 << 1  # negative or infinite power, or an all-zero echo
    NOISE_UNDEFINED = 1 << 2  # noise gates unusable
    LOW_SNR = 1 << 3  # peak not credibly above noise
    NO_PEAK = 1 << 4  # no peak passes the significance rule
    NO_CROSSING = 1 << 5  # threshold not crossed inside the search window
    EDGE_OF_WINDOW = 1 << 6  # crossing or peak touches the usable window boundary
    # warnings from here on
    MULTI_PEAK = 1 << 16  # another peak rivals the chosen one
    WIDE_EDGE = 1 << 17  # leading edge longer than the configured credible width
    NON_MONOTONIC_EDGE = 1 << 18  # power falls between crossing and peak
    NOISY_FLOOR = 1 << 19  # noise gates scatter more than configured


FATAL = (
    Flag.MISSING_SAMPLES
    | Flag.INVALID_POWER
    | Flag.NOISE_UNDEFINED
    | Flag.LOW_SNR
    | Flag.NO_PEAK
    | Flag.NO_CROSSING
    | Flag.EDGE_OF_WINDOW
)


@dataclass(frozen=True)
class RetrackConfig:
    """All tunable rules. Tuned on development passes only, then frozen."""

    noise_gates: tuple[int, int]  # half-open [start, stop), 0-based
    usable_gates: tuple[int, int]  # half-open; gates outside are never searched
    kernel: tuple[float, ...] = (1.0,)  # symmetric, odd length, sums to 1
    threshold: float = 0.5  # fraction of (peak - noise) above noise
    interpolate: bool = True  # False gives the nearest-gate baseline
    peak_min_fraction: float = 0.5  # first peak must reach this fraction of the echo maximum
    peak_min_snr: float = 5.0  # (peak - noise) / noise scatter
    max_edge_gates: float = 60.0
    rival_fraction: float = 0.8
    noisy_floor_ratio: float = 0.1  # noise scatter / (peak - noise)


@dataclass
class RetrackResult:
    """One entry per echo, same order as the input, failures included."""

    gate: FloatArray
    noise: FloatArray
    noise_scatter: FloatArray
    peak_gate: FloatArray
    peak_power: FloatArray
    threshold_power: FloatArray
    edge_width: FloatArray  # gates from crossing to peak
    flags: NDArray[np.uint32]

    @property
    def valid(self) -> NDArray[np.bool_]:
        return (self.flags & np.uint32(int(FATAL))) == 0


@dataclass(frozen=True)
class GateGeometry:
    """Gate axis of one product. Filled from file attributes or cited documents only."""

    n_gates: int
    spacing_s: float  # two-way delay between neighbouring samples
    ref_gate: float  # 0-based gate that the tracker range refers to
    source: str = field(default="UNSET")  # document and section, or NetCDF attribute
