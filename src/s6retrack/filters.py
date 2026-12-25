"""Symmetric smoothing along the gate axis, and two ways to say how wide it is.

A symmetric kernel that sums to 1 can be written as the original sample plus
weighted second differences:

    y[i] = x[i] + sum over k >= 1 of  w[k] * (x[i-k] - 2*x[i] + x[i+k])

That form is used in the code because it shows at a glance what the filter does.
A constant and a straight ramp have zero second difference, so they come out
unchanged. Only curvature is altered: tops are lowered and hollows are filled.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from .contracts import FloatArray

IDENTITY: tuple[float, ...] = (1.0,)
THREE_GATE: tuple[float, ...] = (1 / 4, 2 / 4, 1 / 4)
FIVE_GATE: tuple[float, ...] = (1 / 16, 4 / 16, 6 / 16, 4 / 16, 1 / 16)

KERNELS: dict[str, tuple[float, ...]] = {
    "identity": IDENTITY,
    "three_gate": THREE_GATE,
    "five_gate": FIVE_GATE,
}


def check_kernel(kernel: Sequence[float]) -> FloatArray:
    """Return the kernel as an array, or raise ValueError saying what is wrong with it."""
    w = np.asarray(kernel, dtype=np.float64)
    if w.ndim != 1 or w.size % 2 == 0:
        raise ValueError(f"kernel must be one-dimensional with odd length, got shape {w.shape}")
    if not np.isfinite(w).all() or (w < 0).any():
        raise ValueError("kernel weights must be finite and non-negative")
    if not np.array_equal(w, w[::-1]):
        raise ValueError("kernel must be symmetric, otherwise it moves the echo by itself")
    if abs(w.sum() - 1.0) > 1e-12:
        raise ValueError(f"kernel must sum to 1, got {w.sum()}")
    return w


def half_width(kernel: Sequence[float]) -> int:
    """Gates the kernel reaches on each side: 0, 1 and 2 for the three kernels above."""
    return len(kernel) // 2


def padding_to_nan(power: FloatArray) -> FloatArray:
    """Copy with the runs of exact zeros at either end of each echo replaced by NaN.

    Processors store a fixed number of gates and fill the unused ones at the ends with
    zeros. Those are not measurements of zero power: averaged with a real sample they
    would pull it down. As NaN they fall under the rule of `smooth`, so no output mixes
    padding with signal. A zero between non-zero samples is left alone. An echo that is
    zero everywhere has no signal block and is returned as it is, for the caller to reject.
    """
    x = np.array(power, dtype=np.float64)
    measured = x != 0
    last_gate = x.shape[-1] - 1
    first = measured.argmax(axis=-1)  # argmax of a mask is its first True
    last = last_gate - measured[..., ::-1].argmax(axis=-1)
    gates = np.arange(last_gate + 1)
    x[(gates < first[..., None]) | (gates > last[..., None])] = np.nan
    return x


def smooth(power: FloatArray, kernel: Sequence[float]) -> FloatArray:
    """Apply a symmetric kernel along the last axis. Same shape out as in.

    One rule covers edges and gaps: an output gate is defined only if every sample
    under the kernel exists. So the first and last half_width gates are NaN, and a
    NaN sample makes exactly the outputs that needed it NaN.

    Why not renormalise over the samples that exist? Near an edge that average is
    lopsided. A constant would survive, but the ramp x[i] = i would come out at gate
    0 as 1/3 (three-gate) or 6/11 (five-gate) instead of 0. That is a position error
    made by the filter, in a study about position errors.
    """
    x = np.asarray(power, dtype=np.float64)
    w = check_kernel(kernel)
    half = half_width(w)
    n = x.shape[-1]
    if n < w.size:
        raise ValueError(f"waveform of {n} gates is shorter than the {w.size}-gate kernel")
    if half == 0:
        return x.copy()

    y = np.full_like(x, np.nan)
    centre = x[..., half : n - half]
    total = centre.copy()
    for k in range(1, half + 1):
        earlier = x[..., half - k : n - half - k]
        later = x[..., half + k : n - half + k]
        total += w[half + k] * ((earlier - centre) + (later - centre))
    y[..., half : n - half] = total
    return y


def transfer_function(kernel: Sequence[float], cycles_per_gate: FloatArray) -> FloatArray:
    """Factor by which the kernel multiplies a sinusoid of the given frequency.

    H(f) = w[0] + 2 * sum over k >= 1 of  w[k] * cos(2*pi*f*k),  for 0 <= f <= 1/2.
    It is real because the kernel is symmetric: sinusoids are damped, never shifted.
    The three-gate kernel gives cos(pi*f)**2 and the five-gate one cos(pi*f)**4.
    """
    w = check_kernel(kernel)
    f = np.asarray(cycles_per_gate, dtype=np.float64)
    half = half_width(w)
    response = np.full_like(f, w[half])
    for k in range(1, half + 1):
        response += 2 * w[half + k] * np.cos(2 * np.pi * f * k)
    return response


def rms_width(kernel: Sequence[float]) -> float:
    """Standard deviation of the kernel in gates: 0, sqrt(1/2) and 1.

    Use this one against native resolution. Under convolution variances add, so a
    response of standard deviation s becomes sqrt(s**2 + rms_width**2).
    """
    w = check_kernel(kernel)
    k = np.arange(w.size) - half_width(w)
    return float(np.sqrt(np.sum(w * k**2)))


def effective_width(kernel: Sequence[float]) -> float:
    """Number of equally weighted independent gates giving the same noise reduction.

    1 / sum(w**2), which is 1, 8/3 and 128/35 gates. Averaging divides the variance
    of white noise by this number. If the product's gates are oversampled, their noise
    is correlated and the real reduction is smaller.
    """
    w = check_kernel(kernel)
    return float(1.0 / np.sum(w**2))
