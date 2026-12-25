"""Controlled perturbation: move a copy of an echo by a known fraction of a gate.

Sign: a positive ``delta_gates`` moves the echo to LATER gates, so to a larger range
(contracts.py). In formulas, output(n) = input(n - delta).

What this measures: whether an estimator's answer moves by the amount that was injected.
What it does not measure: range noise. The speckle moves with the echo, so the same
noise is present before and after. See docs/METHOD_DELAY.md.

Two implementations live here. ``delay`` works in the Fourier domain on an extended
record. ``delay_crosscheck`` is a direct sum in the gate domain that uses recorded
samples only. They share no code, so their agreement is evidence.

Recorded block: a product may fill gates it did not record with zeros. The step from the
last recorded gate to zero is not part of the echo, so every shift works on an explicit
half-open ``block`` (start, stop) and never looks across its ends.
"""

from __future__ import annotations

import argparse
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import fft as sfft
from scipy.special import digamma, polygamma

from .contracts import FloatArray

BoolArray = NDArray[np.bool_]
Edge = Literal["reflect", "hold"]

DEFAULT_CONTAMINATION_TOL = 5e-3
"""Largest tolerated edge contamination, as a fraction of the echo's peak. A choice, not a
derived value: docs/METHOD_DELAY.md shows how the mask changes with it."""

ROUNDING = 1e-12
"""Fraction of the peak below which a negative output is floating-point noise, not power."""

# ---------------------------------------------------------------------------
# Main implementation: take the block, extend, phase ramp, crop
# ---------------------------------------------------------------------------


def recorded_block(waveforms: ArrayLike) -> NDArray[np.int64]:
    """Half-open [start, stop) of the non-zero gates of each echo, shape (..., 2).

    An all-zero echo gives (0, 0). A recorded gate whose power was rounded to zero at
    either end makes the block a little shorter than the true one, never longer.
    """
    recorded = np.asarray(waveforms) != 0
    n = recorded.shape[-1]
    start = np.argmax(recorded, axis=-1)
    stop = np.where(recorded.any(axis=-1), n - np.argmax(recorded[..., ::-1], axis=-1), 0)
    return np.stack([start, stop], axis=-1).astype(np.int64)


def shift_periodic(x: ArrayLike, delta_gates: ArrayLike) -> FloatArray:
    """Band-limited circular shift along the last axis. Exact for a periodic record.

    For an even length the Nyquist term (-1)^n cannot be told apart from its mirror
    image, so it is multiplied by the real number cos(pi * delta). That keeps the output
    real, and it means a half-gate shift removes that one term.
    """
    x = np.asarray(x, dtype=float)
    n = x.shape[-1]
    delta = np.asarray(delta_gates, dtype=float)[..., None]
    ramp = np.exp(-2j * np.pi * np.arange(n // 2 + 1) * delta / n)
    if n % 2 == 0:
        ramp[..., -1] = np.cos(np.pi * delta[..., 0])
    return sfft.irfft(sfft.rfft(x) * ramp, n=n)


def extend(record: ArrayLike, *, pad: int, edge: Edge) -> FloatArray:
    """Add ``pad`` invented gates to each end so that the record closes on itself.

    ``hold`` repeats the end sample; ``reflect`` continues each end with its own mirror
    image. Either way the continuation is faded, with a raised cosine that starts at the
    edge, into the mean of the two end samples. The far ends of the two pads therefore
    meet at the same level and the circular record has no step.
    """
    x = np.asarray(record, dtype=float)
    n = x.shape[-1]
    if pad < 1:
        raise ValueError("pad must be at least 1 gate")
    if edge == "hold":
        after = np.repeat(x[..., -1:], pad, axis=-1)
        before = np.repeat(x[..., :1], pad, axis=-1)
    elif edge == "reflect":
        if pad > n - 1:
            raise ValueError("edge='reflect' needs pad smaller than the recorded block")
        after = x[..., n - 1 - pad : n - 1][..., ::-1]
        before = x[..., 1 : pad + 1]  # nearest the edge first, like `after`
    else:
        raise ValueError(f"unknown edge rule: {edge!r}")
    fade = 0.5 * (1.0 + np.cos(np.pi * np.arange(1, pad + 1) / (pad + 1)))
    level = 0.5 * (x[..., :1] + x[..., -1:])
    after = level + fade * (after - level)
    before = level + fade * (before - level)
    return np.concatenate([before[..., ::-1], x, after], axis=-1)


def edge_contamination(
    record: ArrayLike, delta_gates: ArrayLike, *, edge_gates: int = 16
) -> FloatArray:
    """Upper estimate of the error at each gate from not knowing the echo beyond the record.

    ``record`` holds recorded gates only. A fractional shift also needs the samples beyond
    it. The ideal (sinc) interpolator gives the j-th missing sample the weight
    (-1)^j sin(pi delta) / (pi (j + a)), where a is the distance from the output point to
    the first missing gate. Two sums over the missing samples follow:

    * unrelated errors (speckle): root-sum-square weight  s * sqrt(trigamma(a))
    * a steady error in level:    signed sum              s * (psi((a+1)/2) - psi(a/2)) / 2

    with s = |sin(pi delta)| / pi. They are scaled by what the echo does in its own first
    and last ``edge_gates`` gates: 3 * sqrt(2) times the scatter about a straight line, and
    the full r.m.s. level. Gates that look back past the end of the record are infinite.

    It is an estimate, not a proof. It assumes the echo scatters outside about as much as
    just inside, and treats that scatter as independent from gate to gate, which overstates
    the error when neighbouring gates are correlated. A return hiding just outside the
    record breaks it.
    """
    x = np.asarray(record, dtype=float)
    n = x.shape[-1]
    if not 3 <= edge_gates <= n:
        raise ValueError("edge_gates must be between 3 and the record length")
    delta = np.asarray(delta_gates, dtype=float)[..., None]
    gate = np.arange(n)
    s = np.abs(np.sin(np.pi * delta)) / np.pi
    total: FloatArray | float = 0.0
    for a, end in (
        (gate - delta + 1.0, x[..., :edge_gates]),
        (n - gate + delta, x[..., -edge_gates:]),
    ):
        scatter, level = _scatter_and_level(end)
        reachable = a > 1.0 - 1e-9
        a_safe = np.where(reachable, a, 1.0)
        random_weight = s * np.sqrt(polygamma(1, a_safe))
        level_weight = s * 0.5 * (digamma((a_safe + 1.0) / 2.0) - digamma(a_safe / 2.0))
        part = 3.0 * math.sqrt(2.0) * scatter * random_weight + level * level_weight
        total = total + np.where(reachable, part, np.inf)
    return np.asarray(total, dtype=float)


def delay(
    waveforms: ArrayLike,
    delta_gates: ArrayLike,
    *,
    block: ArrayLike,
    pad: int,
    edge: Edge,
    contamination_tol: float = DEFAULT_CONTAMINATION_TOL,
    edge_gates: int = 16,
) -> tuple[FloatArray, BoolArray]:
    """Delay echoes by ``delta_gates``. Positive is later. Returns ``(shifted, valid)``.

    ``waveforms`` has gates on its last axis. ``delta_gates`` is a number, or an array that
    broadcasts against the leading axes, so ``delay(w[None], d[:, None], ...)`` sweeps.

    ``block`` is the recorded part, half-open (start, stop): one pair for all echoes, or one
    pair per echo with shape (..., 2) (see ``recorded_block``). Use (0, n_gates) when every
    gate was recorded. The extension starts from the ends of the block. Gates outside it are
    returned as they came and are never valid. The block does not move with the echo.

    ``valid`` is False where the invented samples beyond the block may have changed the
    result by more than ``contamination_tol`` times the echo's peak (``edge_contamination``).

    Nothing real is clipped. Interpolation can create small negative power, and hiding that
    would hide an artefact. Only negatives below ``ROUNDING`` of the peak, which appear where
    a recorded gate is exactly zero, are set back to zero. An echo that cannot be delayed comes back all NaN and all
    invalid: one with a non-finite sample inside its block, or whose own block is too short
    for ``edge_gates`` or for the edge rule. A single shared block that is too short raises.
    """
    x = np.asarray(waveforms, dtype=float)
    n = x.shape[-1]
    delta = np.asarray(delta_gates, dtype=float)
    blocks = np.asarray(block)
    if not np.all(np.isfinite(delta)):
        raise ValueError("delta_gates must be finite")
    if np.any(np.abs(delta) >= pad):
        raise ValueError("pad must be larger than the largest |delta_gates|")
    if not np.issubdtype(blocks.dtype, np.integer) or blocks.shape[-1:] != (2,):
        raise ValueError("block must be integer (start, stop), shape (2,) or (..., 2)")
    if np.any(blocks[..., 0] < 0) or np.any(blocks[..., 1] > n):
        raise ValueError("block must lie inside the window")
    shortest = max(2 * edge_gates, pad + 1 if edge == "reflect" else 0)

    def one_block(
        start: int, stop: int, w: FloatArray, d: FloatArray
    ) -> tuple[FloatArray, BoolArray, BoolArray]:
        """Shifted block, uncontaminated gates, and whether each echo could be delayed."""
        record = w[..., start:stop]
        usable = np.all(np.isfinite(record), axis=-1, keepdims=True)
        record = np.where(usable, record, 0.0)
        moved = shift_periodic(extend(record, pad=pad, edge=edge), d)[..., pad:-pad]
        peak = np.max(np.abs(record), axis=-1, keepdims=True)
        moved = np.where((moved < 0) & (moved > -ROUNDING * peak), 0.0, moved)
        clean = edge_contamination(record, d, edge_gates=edge_gates) <= contamination_tol * peak
        return moved, clean, usable

    lead = np.broadcast_shapes(x.shape[:-1], delta.shape, blocks.shape[:-1])
    shifted = np.broadcast_to(x, (*lead, n)).copy()
    valid = np.zeros((*lead, n), dtype=bool)

    if blocks.ndim == 1:
        start, stop = (int(b) for b in blocks)
        if stop - start < shortest:
            raise ValueError(f"block must hold at least {shortest} gates")
        moved, clean, usable = one_block(start, stop, x, delta)
        shifted[..., start:stop] = moved
        valid[..., start:stop] = clean
        usable = np.broadcast_to(usable, (*lead, 1))
        return np.where(usable, shifted, np.nan), valid & usable

    every_x = np.broadcast_to(x, (*lead, n))
    every_delta = np.broadcast_to(delta, lead)
    every_block = np.broadcast_to(blocks, (*lead, 2))
    for start, stop in np.unique(every_block.reshape(-1, 2), axis=0).tolist():
        echoes = np.all(every_block == (start, stop), axis=-1)
        if stop - start < shortest:
            shifted[echoes] = np.nan
            continue
        moved, clean, usable = one_block(start, stop, every_x[echoes], every_delta[echoes])
        whole = shifted[echoes]
        whole[:, start:stop] = moved
        shifted[echoes] = np.where(usable, whole, np.nan)
        mask = np.zeros_like(whole, dtype=bool)
        mask[:, start:stop] = clean & usable
        valid[echoes] = mask
    return shifted, valid


def _scatter_and_level(end: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Scatter about a straight-line fit, and r.m.s. level, of a few end gates."""
    k = end.shape[-1]
    t = np.arange(k) - (k - 1) / 2.0
    mean = np.mean(end, axis=-1, keepdims=True)
    slope = np.sum(end * t, axis=-1, keepdims=True) / np.sum(t**2)
    residual = end - mean - slope * t
    scatter = np.sqrt(np.sum(residual**2, axis=-1, keepdims=True) / (k - 2))
    return scatter, np.sqrt(np.mean(end**2, axis=-1, keepdims=True))


# ---------------------------------------------------------------------------
# Second implementation: used only as a cross-check
# ---------------------------------------------------------------------------


def delay_crosscheck(
    record: ArrayLike, delta_gates: float, *, half_width: int = 32, beta: float = 10.0
) -> FloatArray:
    """The same shift by direct summation with a Kaiser-windowed sinc.

    ``record`` holds recorded gates only. No Fourier transform, no padding, no invented
    samples: a gate whose kernel would reach outside the record is NaN. The kernel is
    scaled to sum to one.

    It must agree with ``delay`` for content away from the Nyquist frequency and will NOT
    agree next to it, because a finite kernel rolls off there. A disagreement on real
    echoes therefore says the echo has energy near Nyquist, where the answer is not unique.
    """
    x = np.asarray(record, dtype=float)
    n = x.shape[-1]
    whole = math.floor(delta_gates)
    # output(m) = sum over j of weight(j) * x[m - whole - j]
    j = np.arange(-half_width + 1, half_width + 1)
    distance = j - (delta_gates - whole)
    window = np.i0(beta * np.sqrt(np.clip(1.0 - (distance / half_width) ** 2, 0.0, None)))
    weight = np.sinc(distance) * window
    weight = weight / np.sum(weight)
    out = np.full(x.shape, np.nan)
    first = max(0, whole + int(j[-1]))
    last = min(n - 1, n - 1 + whole + int(j[0]))
    if last < first:
        return out
    centre = np.arange(first, last + 1) - whole
    out[..., first : last + 1] = sum(
        w * x[..., centre - offset] for offset, w in zip(j, weight, strict=True)
    )
    return out


# ---------------------------------------------------------------------------
# Artefacts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ArtefactRow:
    """Artefacts for one delay in one part of the block. All relative to each echo's peak.

    ``*_rms`` pools gates and echoes; ``*_max`` is the single worst gate.
    """

    delta_gates: float
    region: str  # "usable" or "edge"
    n_echoes: int
    roundtrip_rms: float  # +delta then -delta, against the input
    roundtrip_max: float
    composition_rms: float  # 0.4 delta then 0.6 delta, against delta in one step
    composition_max: float
    negative_max: float  # deepest power below zero that the input did not have
    negative_echo_fraction: float  # echoes given at least one new negative sample
    overshoot_max: float  # rise above the input maximum of the same echo and region
    edge_rule_max: float  # "hold" against "reflect"
    implementations_rms: float  # delay against delay_crosscheck
    implementations_max: float
    implementations_gates: int  # gates that could be compared; 0 gives NaN above
    masked_fraction: float  # share of gates that `delay` marks as contaminated
    near_nyquist_fraction: float  # share of input variance above 0.9 Nyquist; usable only


def artefact_report(
    waveforms: ArrayLike,
    deltas: Sequence[float],
    *,
    block: tuple[int, int],
    usable_gates: tuple[int, int],
    pad: int,
    edge: Edge,
    contamination_tol: float = DEFAULT_CONTAMINATION_TOL,
    edge_gates: int = 16,
    half_width: int = 32,
) -> list[ArtefactRow]:
    """Measure what the interpolation itself does to these echoes.

    ``block`` and ``usable_gates`` are half-open and 0-based in the full window, as in
    RetrackConfig. Block gates outside ``usable_gates`` are reported as "edge"; gates
    outside the block are not reported. Echoes with different blocks need separate calls.
    Echoes containing non-finite samples or no positive peak raise, because an artefact
    relative to an undefined peak means nothing.
    """
    start, stop = block
    if not start <= usable_gates[0] < usable_gates[1] <= stop:
        raise ValueError("usable_gates must lie inside the block")
    x = np.atleast_2d(np.asarray(waveforms, dtype=float))[:, start:stop]
    peak = np.max(x, axis=-1, keepdims=True)
    if not np.all(np.isfinite(x)) or np.any(peak <= 0):
        raise ValueError("artefact_report needs finite echoes with a positive peak")
    n = x.shape[-1]
    inside = np.zeros(n, dtype=bool)
    inside[usable_gates[0] - start : usable_gates[1] - start] = True
    other: Edge = "hold" if edge == "reflect" else "reflect"
    near_nyquist = _near_nyquist_fraction(x[:, inside])

    def shift(w: FloatArray, d: float, rule: Edge = edge) -> tuple[FloatArray, BoolArray]:
        return delay(
            w,
            d,
            block=(0, n),
            pad=pad,
            edge=rule,
            contamination_tol=contamination_tol,
            edge_gates=edge_gates,
        )

    rows = []
    for d in deltas:
        moved, valid = shift(x, d)
        round_trip = (shift(moved, -d)[0] - x) / peak
        composed = (shift(shift(x, 0.4 * d)[0], 0.6 * d)[0] - moved) / peak
        rule_gap = (shift(x, d, other)[0] - moved) / peak
        method_gap = (delay_crosscheck(x, d, half_width=half_width) - moved) / peak
        new_negative = np.clip(np.minimum(x, 0.0) - moved, 0.0, None) / peak
        for region, gates in (("usable", inside), ("edge", ~inside)):
            if not gates.any():
                continue
            gap = method_gap[:, gates]
            gap = gap[np.isfinite(gap)]
            rise = np.max(moved[:, gates], axis=-1) - np.max(x[:, gates], axis=-1)
            rows.append(
                ArtefactRow(
                    delta_gates=float(d),
                    region=region,
                    n_echoes=x.shape[0],
                    roundtrip_rms=_rms(round_trip[:, gates]),
                    roundtrip_max=_worst(round_trip[:, gates]),
                    composition_rms=_rms(composed[:, gates]),
                    composition_max=_worst(composed[:, gates]),
                    negative_max=float(np.max(new_negative[:, gates])),
                    negative_echo_fraction=float(
                        np.mean(np.any(new_negative[:, gates] > 0, axis=-1))
                    ),
                    overshoot_max=float(max(0.0, np.max(rise / peak[:, 0]))),
                    edge_rule_max=_worst(rule_gap[:, gates]),
                    implementations_rms=_rms(gap),
                    implementations_max=_worst(gap),
                    implementations_gates=int(gap.size),
                    masked_fraction=float(np.mean(~valid[:, gates])),
                    near_nyquist_fraction=near_nyquist if region == "usable" else math.nan,
                )
            )
    return rows


def _near_nyquist_fraction(x: FloatArray) -> float:
    """Variance above 0.9 Nyquist over all variance, echoes pooled after scaling to peak."""
    scaled = x / np.max(x, axis=-1, keepdims=True)
    energy = _tapered_spectrum(scaled - np.mean(scaled, axis=-1, keepdims=True))
    f = np.arange(energy.size) / (x.shape[-1] / 2.0)
    return float(np.sum(energy[f >= 0.9]) / np.sum(energy[1:]))


def _tapered_spectrum(x: FloatArray) -> FloatArray:
    """Mean periodogram over echoes with a Hann taper, so that end mismatch does not leak."""
    n = x.shape[-1]
    taper = 0.5 - 0.5 * np.cos(2 * np.pi * (np.arange(n) + 0.5) / n)
    return np.mean(np.abs(sfft.rfft(x * taper)) ** 2, axis=0)


def _rms(e: FloatArray) -> float:
    return float(np.sqrt(np.mean(e**2))) if e.size else math.nan


def _worst(e: FloatArray) -> float:
    return float(np.max(np.abs(e))) if e.size else math.nan


# ---------------------------------------------------------------------------
# Is the power waveform sampled finely enough to interpolate at all?
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SamplingDiagnostic:
    """Spectrum of the part of the echo that changes from one echo to the next (speckle)."""

    frequency: FloatArray  # as a fraction of the Nyquist frequency, 0 to 1
    psd: FloatArray  # scaled so the reference band (0.45 to 0.55) averages 1
    tail_ratio: float  # mean of 0.9 to 1.0 over mean of 0.45 to 0.55
    lag1_correlation: float  # between neighbouring gates
    n_echoes: int
    n_gates: int
    verdict: str  # "adequate", "aliased" or "undetermined"


def sampling_diagnostic(
    waveforms: ArrayLike,
    *,
    gates: tuple[int, int],
    adequate_below: float = 0.2,
    aliased_above: float = 0.6,
) -> SamplingDiagnostic:
    """Decide from the echoes whether detected power is adequately sampled.

    ``waveforms`` are at least two CONSECUTIVE echoes and ``gates`` is a half-open range
    inside the recorded block. Each echo is divided by its mean over ``gates`` and
    neighbours are subtracted, which removes the average shape and leaves speckle. For
    uniformly weighted samples the speckle spectrum is

    * flat when the complex signal was critically sampled before detection
      (tail_ratio about 1, neighbouring gates uncorrelated): the power is ALIASED;
    * a triangle that reaches zero at Nyquist when the gate spacing was halved by factor-2
      zero-padding (tail_ratio about 0.1, lag-1 correlation about 0.41), or sooner when the
      signal did not fill the sampled band: ADEQUATE.

    The two limits on tail_ratio are this package's choice, placed between those cases.
    An "adequate" verdict is necessary, not sufficient: smoothing the power after detection
    also empties the top of the spectrum and would hide earlier aliasing.
    """
    x = np.atleast_2d(np.asarray(waveforms, dtype=float))[:, gates[0] : gates[1]]
    x = x[np.all(np.isfinite(x), axis=-1)]
    n = x.shape[-1]
    if x.shape[0] < 2 or n < 40:
        raise ValueError("need at least two complete echoes and 40 gates")
    if np.any(np.all(x == 0, axis=0)):
        raise ValueError("gates include some that are zero in every echo: stay inside the block")
    mean = np.mean(x, axis=-1, keepdims=True)
    if np.any(mean <= 0):
        raise ValueError("mean power must be positive")
    change = np.diff(x / mean, axis=0)
    if not np.any(change):
        raise ValueError("consecutive echoes are identical, so there is no speckle to examine")
    psd = _tapered_spectrum(change)
    f = np.arange(psd.size) / (n / 2.0)
    psd = psd / np.mean(psd[(f >= 0.45) & (f <= 0.55)])
    tail = float(np.mean(psd[f >= 0.9]))
    lag1 = float(np.sum(change[:, 1:] * change[:, :-1]) / np.sum(change**2) * n / (n - 1))
    if tail <= adequate_below:
        verdict = "adequate"
    elif tail >= aliased_above:
        verdict = "aliased"
    else:
        verdict = "undetermined"
    return SamplingDiagnostic(f, psd, tail, lag1, x.shape[0], n, verdict)


# ---------------------------------------------------------------------------
# Tables for docs/METHOD_DELAY.md
#   python -m s6retrack.delay              synthetic echoes
#   python -m s6retrack.delay FILE.nc      the same measurements on a real L1B HR file
# ---------------------------------------------------------------------------

_WINDOW, _BLOCK, _USABLE = 512, (20, 264), (40, 224)
_PAD, _EDGE = 122, "hold"  # half the block


def method_tables() -> str:
    """Artefact tables on synthetic echoes, as Markdown. The document holds this output.

    The window, the recorded block and the peak position copy the shape of ocean echoes in
    one S6A L1B HR file (baseline F06). Looks, edge width, decay and noise floor are
    arbitrary round numbers and not Sentinel-6 values.
    """
    from . import synthetic

    period, first = 1024, 256  # a long periodic record, and where the window sits in it
    start, stop = _BLOCK
    inside = np.zeros(_WINDOW, dtype=bool)
    inside[slice(*_USABLE)] = True
    recorded = np.zeros(_WINDOW, dtype=bool)
    recorded[start:stop] = True

    def mean_echo(gate: FloatArray) -> FloatArray:
        return 0.01 + synthetic.erf_edge_decay(
            gate - first, epoch=100.3, sigma=3.0, decay=40.0, tail_fraction=0.07
        )

    def pair(zero_padding: int, band_fraction: float, d: float) -> tuple[FloatArray, FloatArray]:
        """The long record and its exact delayed version. zero_padding 0 means no speckle."""
        if zero_padding == 0:
            gate = np.arange(period, dtype=float)
            return mean_echo(gate)[None], mean_echo(gate - d)[None]
        return synthetic.detected_pair(
            mean_echo(np.arange(period // zero_padding) * float(zero_padding)),
            d,
            looks=64,
            zero_padding=zero_padding,
            band_fraction=band_fraction,
            n_echoes=64,
            seed=20261225,
        )

    def window(x: FloatArray) -> FloatArray:
        return x[:, first : first + _WINDOW]

    cases = (
        ("no speckle", 0, 1.0),
        ("speckle, spectrum ends at 0.8 Nyquist", 2, 0.8),
        ("speckle, spectrum ends at Nyquist", 2, 1.0),
        ("speckle, aliased", 1, 1.0),
    )
    lines: dict[str, list[str]] = {"usable": [], "edge": [], "mask": [], "step": [], "psd": []}
    for name, zero_padding, band_fraction in cases:
        for d in (0.1, 0.25, 0.5, 1.0):
            long, long_exact = pair(zero_padding, band_fraction, d)
            echo = np.where(recorded, window(long), 0.0)
            peak = np.max(echo, axis=-1, keepdims=True)
            moved, _ = delay(echo, d, block=_BLOCK, pad=_PAD, edge=_EDGE)
            miss = (moved - window(long_exact)) / peak
            for row in artefact_report(
                echo, [d], block=_BLOCK, usable_gates=_USABLE, pad=_PAD, edge=_EDGE
            ):
                gates = inside if row.region == "usable" else recorded & ~inside
                if row.region == "edge" and d < 0.5:
                    continue  # smaller delays only give smaller versions of the same thing
                exact = f"{_e(_rms(miss[:, gates]))} / {_e(_worst(miss[:, gates]))}"
                lines[row.region].append(_row([name, f"{d:g}", exact, *_artefact_cells(row)]))
            if d != 0.5:
                continue
            # Contamination alone: the same shift, given the samples beyond the block.
            informed = window(shift_periodic(long, d))
            for tol in (1e-3, 2e-3, 5e-3, 1e-2):
                _, valid = delay(echo, d, block=_BLOCK, pad=_PAD, edge=_EDGE, contamination_tol=tol)
                left = _worst((np.abs(moved - informed) / peak)[valid])
                hidden = [100 * np.mean(~valid[:, g]) for g in (recorded & ~inside, inside)]
                cells = [f"{hidden[0]:.0f}%", f"{hidden[1]:.0f}%", _e(left)]
                lines["mask"].append(_row([name, _e(tol), *cells]))
            across, _ = delay(echo, d, block=(0, _WINDOW), pad=_PAD, edge=_EDGE)
            near = np.zeros(_WINDOW, dtype=bool)
            near[stop - 8 : stop] = True
            cells = [
                _e(_worst(((w - informed) / peak)[:, g]))
                for w in (across, moved)
                for g in (inside, near)
            ]
            lines["step"].append(_row([name, *cells]))

    rng = np.random.default_rng(20261225)
    for r in (1.0, 1.25, 1.5, 2.0, 2.5):
        echoes = synthetic.gamma_speckle(400, stop - start, looks=64, oversampling=r, rng=rng)
        got = sampling_diagnostic(echoes, gates=(0, stop - start))
        numbers = (got.tail_ratio, got.lag1_correlation, float(np.sinc(1 / r) ** 2))
        # Adding 0.0 turns "-0.00" into "0.00".
        cells = [f"{round(v, 2) + 0.0:.2f}" for v in numbers]
        lines["psd"].append(_row([f"{r:g}", *cells, got.verdict]))

    head = ["echo", "delta", "against exact answer", *_ARTEFACT_HEAD]
    return "\n".join(
        [
            f"**Usable gates {_USABLE[0]} to {_USABLE[1] - 1}.** Fractions of the peak, rms / max.",
            "",
            *_table(head, lines["usable"]),
            "",
            "**Edge gates: the rest of the block.** Same units.",
            "",
            *_table(head, lines["edge"]),
            "",
            "**What the mask removes** at delta = 0.5, and what it leaves.",
            "",
            *_table(
                [
                    "echo",
                    "tolerance",
                    "edge gates masked",
                    "usable gates masked",
                    "largest contamination left",
                ],
                lines["mask"],
            ),
            "",
            "**Shifting across the step to zero** at delta = 0.5: largest error, fraction of peak.",
            "",
            *_table(
                [
                    "echo",
                    "all 512 gates, usable",
                    "all 512 gates, last 8 of block",
                    "block only, usable",
                    "block only, last 8 of block",
                ],
                lines["step"],
            ),
            "",
            "**Sampling diagnostic** on synthetic speckle.",
            "",
            *_table(
                [
                    "gates per independent complex sample",
                    "tail ratio",
                    "lag-1 correlation",
                    "expected lag-1",
                    "verdict",
                ],
                lines["psd"],
            ),
        ]
    )


def rehearsal_tables(path: str, *, run: int = 200) -> str:
    """The same measurements on one real L1B HR file, as Markdown.

    Uses every run of ``run`` consecutive echoes in which each one looks like open ocean:
    the expected recorded block, a peak at gates 90 to 129, and less than 5% of the peak in
    the first 30 block gates. That rule is only for this rehearsal. It is not the study's
    exclusion rule and uses no surface or quality flags.
    """
    import netCDF4

    with netCDF4.Dataset(path) as file:
        stored = file["data_20/ku/power_waveform"][:]
    w = np.ma.filled(np.ma.asarray(stored, dtype=float), np.nan)
    start, stop = _BLOCK
    peak = np.max(w, axis=-1)
    where = np.argmax(w, axis=-1)
    looks_ocean = np.all(recorded_block(w) == _BLOCK, axis=-1) & (where >= 90) & (where < 130)
    looks_ocean &= np.mean(w[:, start : start + 30], axis=-1) < 0.05 * peak
    runs = [i for i in range(0, len(w) - run + 1, run) if np.all(looks_ocean[i : i + run])]
    if not runs:
        raise SystemExit("no run of ocean-like echoes found")
    results = [sampling_diagnostic(w[i : i + run], gates=_BLOCK) for i in runs]
    f = results[0].frequency
    psd = np.mean([r.psd for r in results], axis=0)
    centres = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95)
    bands = [_row([f"{c:.2f}", _e(np.interp(c, f, psd))]) for c in centres]
    lag1 = np.median([r.lag1_correlation for r in results])
    verdicts = {v: sum(r.verdict == v for r in results) for v in {r.verdict for r in results}}
    echoes = np.concatenate([w[i : i + run] for i in runs])
    rows = artefact_report(
        echoes, (0.1, 0.25, 0.5, 1.0), block=_BLOCK, usable_gates=_USABLE, pad=_PAD, edge=_EDGE
    )
    level = np.mean(echoes[:, stop - 8 : stop], axis=-1) / np.max(echoes, axis=-1)
    return "\n".join(
        [
            f"{len(runs)} runs of {run} consecutive echoes ({len(echoes)} echoes).",
            f"Median level of the last 8 block gates: {np.median(level):.2f} of peak.",
            f"Verdicts: {verdicts}. Median lag-1 correlation: {lag1:.2f}.",
            "",
            *_table(
                ["fraction of Nyquist", "speckle spectrum, relative to 0.5"],
                bands,
            ),
            "",
            *_table(
                ["region", "delta", *_ARTEFACT_HEAD, "masked"],
                [
                    _row(
                        [
                            r.region,
                            f"{r.delta_gates:g}",
                            *_artefact_cells(r),
                            f"{100 * r.masked_fraction:.1f}%",
                        ]
                    )
                    for r in rows
                ],
            ),
        ]
    )


_ARTEFACT_HEAD = [
    "round trip",
    "composition",
    "two implementations",
    "edge rule (max)",
    "new negative power (max, echoes)",
    "overshoot (max)",
    "variance above 0.9 Nyquist",
]


def _artefact_cells(row: ArtefactRow) -> list[str]:
    return [
        f"{_e(row.roundtrip_rms)} / {_e(row.roundtrip_max)}",
        f"{_e(row.composition_rms)} / {_e(row.composition_max)}",
        f"{_e(row.implementations_rms)} / {_e(row.implementations_max)}",
        _e(row.edge_rule_max),
        f"{_e(row.negative_max)} ({100 * row.negative_echo_fraction:.1f}%)",
        _e(row.overshoot_max),
        _e(row.near_nyquist_fraction),
    ]


def _e(value: float) -> str:
    if math.isnan(value):
        return "n/a"
    if value == 0:
        return "0"
    return "<1e-12" if value < 1e-12 else f"{value:.0e}"


def _row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _table(head: Sequence[str], rows: Sequence[str]) -> list[str]:
    return [_row(head), "|" + "---|" * len(head), *rows]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Print the tables of docs/METHOD_DELAY.md")
    parser.add_argument("l1b_file", nargs="?", help="real L1B HR NetCDF file (optional)")
    arguments = parser.parse_args()
    print(rehearsal_tables(arguments.l1b_file) if arguments.l1b_file else method_tables())
