"""The plug-in point: an estimator turns echoes into gate positions.

To add one, write a function (power, RetrackConfig) -> Answer, put `@register("name")` above
it, and use that name in a configuration file. Nothing else in the package changes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .contracts import FATAL, FloatArray, RetrackConfig
from .filters import KERNELS, half_width
from .retrack import edge_fit_many, retrack

FILTERS = {
    "none": KERNELS["identity"],
    "three_gate": KERNELS["three_gate"],
    "five_gate": KERNELS["five_gate"],
}


@dataclass(frozen=True)
class Answer:
    """One entry per echo. A failed echo has gate NaN and a fatal flag."""

    gate: FloatArray
    peak_gate: FloatArray
    threshold_power: FloatArray
    noise: FloatArray
    flags: NDArray[np.uint32]

    @property
    def valid(self) -> NDArray[np.bool_]:
        return (self.flags & np.uint32(int(FATAL))) == 0


Method = Callable[[NDArray, RetrackConfig], Answer]
METHODS: dict[str, Method] = {}


def register(name: str) -> Callable[[Method], Method]:
    def add(method: Method) -> Method:
        if name in METHODS:
            raise ValueError(f"an estimator called {name!r} exists already")
        METHODS[name] = method
        return method

    return add


@register("threshold")
def threshold(power: NDArray, cfg: RetrackConfig) -> Answer:
    """Half-power crossing on the edge of the chosen peak, joined by a line between two gates."""
    r = retrack(power, cfg)
    return Answer(r.gate, r.peak_gate, r.threshold_power, r.noise, r.flags)


@register("edge_fit")
def fitted_edge(power: NDArray, cfg: RetrackConfig) -> Answer:
    """Straight line through the edge samples between 20 % and 80 %, read at the threshold.

    A local line, nothing more: not MLE4, not Adaptive, not a physical SAR retracker.
    """
    r, fit = retrack(power, cfg), edge_fit_many(power, cfg)
    return Answer(fit["gate"], r.peak_gate, r.threshold_power, r.noise, fit["flags"])


@dataclass(frozen=True)
class Estimator:
    """One side of a comparison: a method with its settings."""

    label: str
    method: str
    cfg: RetrackConfig

    def run(self, power: NDArray) -> Answer:
        return METHODS[self.method](power, self.cfg)

    @property
    def reach(self) -> int:
        """Gates that the filter looks beyond a window, on each side."""
        return half_width(self.cfg.kernel)


def build(side: Mapping, retracker: Mapping) -> Estimator:
    """From the [a] or [b] table of a configuration, on top of the shared [retracker] table."""
    if side["estimator"] not in METHODS:
        raise KeyError(f"unknown estimator {side['estimator']!r}; known: {sorted(METHODS)}")
    r = {**retracker, **side.get("retracker", {})}
    cfg = RetrackConfig(
        noise_gates=tuple(r["noise_gates"]),
        usable_gates=tuple(r["usable_gates"]),
        kernel=FILTERS[side["filter"]],
        threshold=r["threshold"],
        peak_min_fraction=r["peak_min_fraction"],
        peak_min_snr=r["peak_min_snr"],
    )
    return Estimator(side["label"], side["estimator"], cfg)
