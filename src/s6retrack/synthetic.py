"""Analytic test signals and a simple, NON-physical echo generator.

Nothing in this file is a Sentinel-6 model. It exists so that the delay engine and
the estimators can be checked against signals whose answer is known exactly, without
touching mission data.

Three groups:

1. Analytic signals that can be evaluated at any real gate position. Shifting one
   means evaluating the formula at ``gate - shift``; no interpolation is involved.
2. ``sar_like_echoes``: noise floor, a leading edge whose width follows wave height,
   a decaying tail, and multiplicative speckle.
3. ``detected_pair``: complex speckle that is delayed BEFORE power detection. This
   gives an exact answer to "what would this noisy echo have looked like delta gates
   later?", which is what the interpolation in delay.py tries to reproduce.

Gate positions are 0-based floats and a positive shift means a later echo, as in
contracts.py.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import fft as sfft
from scipy.special import erfc, erfcx, ndtr

from .contracts import C_M_PER_S, FloatArray

# ---------------------------------------------------------------------------
# 1. Analytic signals
# ---------------------------------------------------------------------------


def sinusoid_sum(
    gates: ArrayLike,
    shift: float = 0.0,
    *,
    frequencies: ArrayLike,
    amplitudes: ArrayLike,
    phases: ArrayLike,
) -> FloatArray:
    """Sum of cosines. Frequencies are in cycles per gate and must be below 0.5."""
    f = np.asarray(frequencies, dtype=float)
    if np.any(np.abs(f) >= 0.5):
        raise ValueError("frequencies must be below 0.5 cycles per gate (Nyquist)")
    t = np.asarray(gates, dtype=float)[..., None] - shift
    a = np.asarray(amplitudes, dtype=float)
    return np.sum(a * np.cos(2 * np.pi * f * t + np.asarray(phases, dtype=float)), axis=-1)


def gaussian_pulse(
    gates: ArrayLike, shift: float = 0.0, *, centre: float, sigma: float
) -> FloatArray:
    """Unit-height Gaussian. Effectively band-limited once sigma is above about 1.5 gates."""
    u = (np.asarray(gates, dtype=float) - shift - centre) / sigma
    return np.exp(-0.5 * u**2)


def erf_edge_decay(
    gates: ArrayLike,
    shift: float = 0.0,
    *,
    epoch: float,
    sigma: float,
    decay: float,
    tail_fraction: float = 0.0,
) -> FloatArray:
    """Error-function leading edge followed by an exponential decay to a plateau.

    This is a unit step at ``epoch``, multiplied by
    ``(1 - tail_fraction) * exp(-(t - epoch)/decay) + tail_fraction``, convolved with a
    Gaussian of standard deviation ``sigma``. The convolution has a closed form, so the
    signal is smooth everywhere and exact at any real gate. With ``decay=inf`` it is a
    plain error-function step. All lengths are in the unit of ``gates``.
    """
    if not sigma > 0 or not decay > 0:
        raise ValueError("sigma and decay must be positive")
    if not 0.0 <= tail_fraction <= 1.0:
        raise ValueError("tail_fraction must lie in [0, 1]")
    u = np.asarray(gates, dtype=float) - shift - epoch
    step = ndtr(u / sigma)
    if math.isinf(decay):
        return step
    z = (sigma / decay - u / sigma) / math.sqrt(2.0)
    # Two forms of the same expression; each is used where it cannot overflow.
    ahead = z >= 0
    decaying = np.empty_like(u)
    decaying[ahead] = 0.5 * np.exp(-0.5 * (u[ahead] / sigma) ** 2) * erfcx(z[ahead])
    decaying[~ahead] = (
        0.5 * np.exp(0.5 * (sigma / decay) ** 2 - u[~ahead] / decay) * erfc(z[~ahead])
    )
    return (1.0 - tail_fraction) * decaying + tail_fraction * step


# ---------------------------------------------------------------------------
# 2. SAR-like echo generator (NON-physical)
# ---------------------------------------------------------------------------


def edge_sigma_s(swh_m: float, ptr_sigma_s: float) -> float:
    """Leading-edge standard deviation in seconds of two-way delay.

    sigma_t^2 = sigma_ptr^2 + (2 sigma_h / c)^2,   sigma_h = SWH / 4

    This is the standard textbook relation (Gaussian sea surface, Gaussian
    approximation of the point target response). CITATION STILL NEEDED: the document
    and section have not been added yet, so treat it as an assumption of the synthetic
    test, not as a statement about any product.
    """
    if swh_m < 0 or ptr_sigma_s < 0:
        raise ValueError("swh_m and ptr_sigma_s must not be negative")
    return math.hypot(ptr_sigma_s, 2.0 * (swh_m / 4.0) / C_M_PER_S)


def gamma_speckle(
    n_echoes: int,
    n_gates: int,
    *,
    looks: float,
    oversampling: float | None = None,
    rng: np.random.Generator,
) -> FloatArray:
    """Unit-mean multiplicative speckle with variance 1/looks.

    ``oversampling=None`` draws independent gamma values per gate, for any ``looks``.

    ``oversampling=r`` (r >= 1) averages the power of ``looks`` complex Gaussian signals
    that fill only 1/r of the sampled band. Neighbouring gates are then correlated by
    about sinc(1/r)^2 while each gate still has the same gamma distribution. This needs
    a whole number of looks. The power is alias-free on the gate grid only if r >= 2,
    because detection doubles the bandwidth.
    """
    if not looks > 0:
        raise ValueError("looks must be positive")
    if oversampling is None:
        return rng.gamma(shape=looks, scale=1.0 / looks, size=(n_echoes, n_gates))
    if not oversampling >= 1.0:
        raise ValueError("oversampling must be at least 1")
    if looks != int(looks):
        raise ValueError("correlated speckle needs a whole number of looks")
    period = 2 * n_gates  # twice the record, so its two ends are not neighbours
    occupied = max(1, round(period / oversampling))
    total = np.zeros((n_echoes, n_gates))
    for _ in range(int(looks)):
        total += _power(sfft.fft(_complex_normal(rng, (n_echoes, occupied)), n=period))[:, :n_gates]
    return total / (occupied * looks)


def sar_like_echoes(
    *,
    n_echoes: int,
    n_gates: int,
    epoch_gate: float,
    swh_m: float,
    spacing_s: float,
    looks: float,
    ptr_sigma_s: float,
    decay_s: float,
    tail_fraction: float,
    noise_floor: float,
    oversampling: float | None = None,
    seed: int,
) -> tuple[FloatArray, FloatArray]:
    """NON-physical SAR-like echoes. Returns ``(power, mean_power)``.

    ``mean_power`` has shape (n_gates,): the noise floor plus ``erf_edge_decay`` with
    the edge width from ``edge_sigma_s``. ``power`` has shape (n_echoes, n_gates): the
    mean times unit-mean speckle. ``looks=inf`` returns the mean unchanged.

    The sampling interval, number of looks and point-target width have no defaults on
    purpose, so that no value here can be mistaken for a Sentinel-6 parameter.

    What it leaves out: antenna pattern, delay-Doppler geometry, mispointing, skewness,
    sea-state bias, range-varying looks, and the fact that speckle is formed before the
    range response is applied rather than multiplied on afterwards.
    """
    if not spacing_s > 0:
        raise ValueError("spacing_s must be positive")
    if noise_floor < 0:
        raise ValueError("noise_floor must not be negative")
    mean = noise_floor + erf_edge_decay(
        np.arange(n_gates),
        epoch=epoch_gate,
        sigma=edge_sigma_s(swh_m, ptr_sigma_s) / spacing_s,
        decay=decay_s / spacing_s,
        tail_fraction=tail_fraction,
    )
    if math.isinf(looks):
        return np.tile(mean, (n_echoes, 1)), mean
    rng = np.random.default_rng(seed)
    speckle = gamma_speckle(n_echoes, n_gates, looks=looks, oversampling=oversampling, rng=rng)
    return mean * speckle, mean


# ---------------------------------------------------------------------------
# 3. Delay before detection: the exact answer for a noisy echo
# ---------------------------------------------------------------------------


def detected_pair(
    profile: ArrayLike,
    delta_gates: float,
    *,
    looks: int,
    zero_padding: int,
    n_echoes: int,
    seed: int,
    band_fraction: float = 1.0,
) -> tuple[FloatArray, FloatArray]:
    """Multilooked power of one complex scene, undelayed and exactly delayed.

    ``profile`` is the mean power of n_cells range cells at critical complex sampling.
    Each look gives every cell a random complex Gaussian amplitude, goes to the n_cells
    pre-compression samples, and transforms back with ``zero_padding`` times as many
    gates before taking the squared magnitude. The delay is a phase ramp on the complex
    samples, so it is exact for either value of ``zero_padding``.

    ``band_fraction`` below 1 blanks the outer pre-compression samples, as when a chirp is
    narrower than the sampling rate. The power spectrum then ends at
    ``2 * band_fraction / zero_padding`` of the Nyquist frequency.

    Returns two arrays of shape (n_echoes, n_cells * zero_padding). ``delta_gates``
    counts output gates. The record is periodic. NON-physical apart from the sampling
    argument it is built to test.
    """
    if not 0.0 < band_fraction <= 1.0:
        raise ValueError("band_fraction must lie in (0, 1]")
    amplitude = np.sqrt(np.asarray(profile, dtype=float))
    n_cells = amplitude.shape[-1]
    n_gates = n_cells * int(zero_padding)
    sample = np.arange(n_cells) - n_cells // 2
    in_band = (np.abs(sample) <= band_fraction * n_cells / 2) / math.sqrt(band_fraction)
    # The gate transform below is exp(-2 pi i g t / n_gates), so a LATER echo needs +i here.
    ramp = in_band * np.exp(2j * np.pi * sample * delta_gates / n_gates)
    rng = np.random.default_rng(seed)
    before = np.zeros((n_echoes, n_gates))
    after = np.zeros((n_echoes, n_gates))
    for _ in range(int(looks)):
        cells = amplitude * _complex_normal(rng, (n_echoes, n_cells))
        samples = np.roll(sfft.ifft(cells), n_cells // 2, axis=-1)
        before += _power(sfft.fft(samples * in_band, n=n_gates))
        after += _power(sfft.fft(samples * ramp, n=n_gates))
    return before / looks, after / looks


def _complex_normal(rng: np.random.Generator, shape: tuple[int, int]) -> NDArray[np.complex128]:
    """Circular complex Gaussian with unit mean power."""
    return (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)) / math.sqrt(2.0)


def _power(z: NDArray[np.complex128]) -> FloatArray:
    return z.real**2 + z.imag**2
