"""CPU cost per waveform of the retrackers, and proof that the fast one gives the same answers.

Processor time (time.process_time), not wall-clock time, so other programs on the machine
disturb it less. The best of several repeats is the least disturbed one and the median says
what a typical run costs. These are timings of this Python code on one computer. They say
nothing about the cost of an operational processor.
"""

from __future__ import annotations

import platform
import time
import tracemalloc
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike

from .contracts import RetrackConfig
from .filters import KERNELS
from .recovery import plain
from .retrack import edge_fit, retrack, retrack_one


def cpu_model() -> str:
    """CPU name as Linux reports it, or "unknown"."""
    path = Path("/proc/cpuinfo")
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return "unknown"


def time_per_waveform(run: Callable[[], object], n_waveforms: int, repeats: int) -> dict:
    """Best and median CPU time of `run()`, in microseconds per waveform."""
    run()  # not timed: the first call also pays for filling the caches
    seconds = []
    for _ in range(repeats):
        start = time.process_time()
        run()
        seconds.append(time.process_time() - start)
    micro = np.array(seconds) * 1e6 / n_waveforms
    return {"best_us": np.min(micro), "median_us": np.median(micro)}


def peak_extra_memory(run: Callable[[], object]) -> int:
    """Largest number of bytes allocated at any moment during `run()`, its result included.

    Measured in a separate run, because tracing slows the code down. Memory that already
    existed, such as the input echoes, is not counted.
    """
    tracemalloc.start()
    try:
        run()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def parity(power: np.ndarray, cfg: RetrackConfig) -> dict:
    """Compare `retrack_one` with `retrack` on the same echoes."""
    single = [retrack_one(echo, cfg) for echo in power]
    batch = retrack(power, cfg)
    one_gate = np.array([r["gate"] for r in single])
    one_flags = np.array([int(r["flags"]) for r in single])
    both = ~np.isnan(one_gate) & ~np.isnan(batch.gate)
    return {
        "flags_identical": np.array_equal(one_flags, batch.flags),
        "same_echoes_failed": np.array_equal(np.isnan(one_gate), np.isnan(batch.gate)),
        "n_compared": np.sum(both),
        "max_gate_difference": np.max(np.abs(one_gate - batch.gate)[both], initial=0.0),
    }


def run_bench(
    power: ArrayLike,
    cfg: RetrackConfig,
    kernels: Mapping[str, tuple[float, ...]] = KERNELS,
    *,
    repeats: int = 5,
) -> dict:
    """Time every method with every kernel on the same echoes, shape (echoes, gates).

    `cfg` supplies all rules except the kernel. Expect the loop over `retrack_one` to take
    nearly all of the time. About 1,000 echoes keep a full run well under 30 seconds.
    """
    x = np.asarray(power, dtype=np.float64)  # converted once, so no method pays for it
    n = x.shape[0]
    if x.ndim != 2 or n == 0:
        raise ValueError("power must have shape (echoes, gates) with at least one echo")

    results = {}
    for name, kernel in kernels.items():
        c = replace(cfg, kernel=tuple(kernel))
        methods = {
            "retrack_one_loop": lambda c=c: [retrack_one(echo, c) for echo in x],
            "retrack": lambda c=c: retrack(x, c),
            "edge_fit_loop": lambda c=c: [edge_fit(echo, c) for echo in x],
        }
        entry = {
            method: time_per_waveform(run, n, repeats)
            | {"peak_extra_memory_bytes": peak_extra_memory(run)}
            for method, run in methods.items()
        }
        entry["speedup_best"] = entry["retrack_one_loop"]["best_us"] / entry["retrack"]["best_us"]
        entry["parity"] = parity(x, c)
        results[name] = entry

    return plain(
        {
            "n_waveforms": n,
            "n_gates": x.shape[1],
            "repeats": repeats,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "cpu": cpu_model(),
            "kernels": results,
        }
    )
