"""First-significant-peak threshold retracker, written twice.

`retrack_one` handles one echo and is meant to be read. `retrack` handles many echoes
with array operations and must give the same answers; tests/test_retrack.py checks it.
`edge_fit` is a second, separate estimator. The rules are in docs/METHOD_RETRACKER.md.

Word meanings used below:

* window: the usable gates.
* height: power minus the noise level.
* local maximum: a run of equal samples (usually just one) that is higher than the
  samples next to it. A run touching the end of the window has only one visible side.
* peak: a local maximum that does not touch the end of the window.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .contracts import Flag, FloatArray, RetrackConfig, RetrackResult
from .filters import IDENTITY, check_kernel, half_width, padding_to_nan, smooth

NAN = float("nan")
BATCH_ECHOES = 256
"""Echoes handled at a time by `retrack`, so its working arrays fit in processor cache.
Changes speed only."""


# ---------------------------------------------------------------- shared by both versions


def _as_float(power) -> FloatArray:
    """Float copy or view. Masked samples (how netCDF4 marks fill values) become NaN."""
    if np.ma.isMaskedArray(power):
        return np.ma.filled(power.astype(np.float64), np.nan)
    return np.ascontiguousarray(power, dtype=np.float64)


def _windows(cfg: RetrackConfig, n_gates: int) -> tuple[slice, slice]:
    """Check the configuration and return (noise gates, usable gates) as slices.

    Both windows must lie where the filter output exists. They are never trimmed to fit:
    trimming would give each filter its own window, and a comparison between filters
    would then also compare windows. A setting that is wrong for every echo raises
    ValueError; flags are for problems with one echo.
    """
    reach = half_width(check_kernel(cfg.kernel))
    for name, fewest in (("noise_gates", 2), ("usable_gates", 3)):
        first, stop = getattr(cfg, name)
        if stop - first < fewest:
            raise ValueError(f"{name}={first, stop} must span at least {fewest} gates")
        if first < reach or stop > n_gates - reach:
            raise ValueError(
                f"{name}={first, stop} must lie within {reach, n_gates - reach}: the waveform "
                f"has {n_gates} gates and the filter needs {reach} more on each side"
            )
    if not 0 < cfg.threshold < 1:
        raise ValueError("threshold must be strictly between 0 and 1")
    if not 0 < cfg.peak_min_fraction <= 1:
        raise ValueError("peak_min_fraction must be in (0, 1]")
    if cfg.peak_min_snr < 0:
        raise ValueError("peak_min_snr must not be negative")
    return slice(*cfg.noise_gates), slice(*cfg.usable_gates)


def noise_level(floor: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Mean and sample standard deviation (n - 1) of the noise gates, along the last axis.

    The mean, not the median. Echo noise is skewed, so its median sits below its mean by
    an amount that shrinks as samples are averaged. A median floor would therefore move
    when the filter changes, and that would look like an effect of smoothing on range.
    The mean of a smoothed floor equals the mean of the raw floor, apart from end gates.

    Working with departures from the first sample makes a constant floor come out exactly,
    with zero scatter and no rounding error to be mistaken for a tiny signal.
    """
    departure = floor - floor[..., :1]
    return floor[..., 0] + np.mean(departure, axis=-1), np.std(departure, axis=-1, ddof=1)


# ---------------------------------------------------------------------- one echo, readable


def _local_maxima(y: FloatArray, start: int, stop: int) -> list[tuple[int, int]]:
    """(first gate, last gate) of every local maximum in y[start:stop], in gate order."""
    maxima = []
    first = start
    while first < stop:
        last = first
        while last + 1 < stop and y[last + 1] == y[first]:
            last += 1
        higher_than_before = first == start or y[first - 1] < y[first]
        higher_than_after = last == stop - 1 or y[last + 1] < y[last]
        if higher_than_before and higher_than_after:
            maxima.append((first, last))
        first = last + 1
    return maxima


def _last_upward_crossing(
    y: FloatArray, peak: int, start: int, threshold: float
) -> tuple[int, float] | None:
    """Walk back from the peak to the last gate that is not above the threshold.

    Returns (that gate, fraction of a gate beyond it) with a straight line between it and
    the next gate, or None if the power stays above the threshold back to `start`.
    """
    before = peak - 1
    while before >= start and y[before] > threshold:
        before -= 1
    if before < start:
        return None
    return before, float((threshold - y[before]) / (y[before + 1] - y[before]))


def retrack_one(power_1d, cfg: RetrackConfig) -> dict:
    """Retrack one echo. Keys match the fields of RetrackResult.

    The first fatal problem stops the work. Quantities found before that point are kept,
    so a failure can be examined; the gate itself is NaN.
    """
    raw = _as_float(power_1d)
    if raw.ndim != 1:
        raise ValueError(f"expected one waveform, got shape {raw.shape}")
    noise_gates, window = _windows(cfg, raw.size)
    start, stop = window.start, window.stop

    out = {
        "gate": NAN,
        "noise": NAN,
        "noise_scatter": NAN,
        "peak_gate": NAN,
        "peak_power": NAN,
        "threshold_power": NAN,
        "edge_width": NAN,
        "flags": Flag.OK,
    }

    # 1. Every sample must be a real power, checked before the filter can spread a bad one.
    if np.isnan(raw).any():
        out["flags"] |= Flag.MISSING_SAMPLES
    if (raw < 0).any() or np.isinf(raw).any() or (raw == 0).all():
        out["flags"] |= Flag.INVALID_POWER
    if out["flags"]:
        return out

    # 2. Smooth, with zero padding marked as missing so that it cannot leak into the signal.
    #    Everything after this line uses the smoothed echo only.
    y = smooth(padding_to_nan(raw), cfg.kernel)
    if np.isnan(y[noise_gates]).any():
        out["flags"] |= Flag.NOISE_UNDEFINED
    if np.isnan(y[window]).any():
        out["flags"] |= Flag.MISSING_SAMPLES
    if out["flags"]:
        return out

    # 3. Noise level and scatter.
    noise, scatter = (float(v) for v in noise_level(y[noise_gates]))
    out["noise"], out["noise_scatter"] = noise, scatter

    # 4. If even the highest sample is not credible, nothing in the window is.
    max_height = float(y[window].max()) - noise
    if max_height <= 0 or max_height < cfg.peak_min_snr * scatter:
        out["flags"] |= Flag.LOW_SNR
        return out

    # 5. First significant local maximum. The highest one always qualifies, so the list
    #    is never empty.
    needed = max(cfg.peak_min_fraction * max_height, cfg.peak_min_snr * scatter)
    maxima = _local_maxima(y, start, stop)
    significant = [run for run in maxima if y[run[0]] - noise >= needed]
    chosen = significant[0]
    peak = chosen[0]  # a flat top is dated by its first gate, the one next to the edge
    peak_height = float(y[peak]) - noise
    out["peak_gate"], out["peak_power"] = float(peak), float(y[peak])

    def touches_end(run: tuple[int, int]) -> bool:
        return run[0] == start or run[1] == stop - 1

    if touches_end(chosen):
        out["flags"] |= Flag.EDGE_OF_WINDOW
        if all(touches_end(run) for run in significant):
            out["flags"] |= Flag.NO_PEAK
        return out

    # 6. Warnings that need only the peak.
    if any(y[r[0]] - noise >= cfg.rival_fraction * peak_height for r in maxima if r != chosen):
        out["flags"] |= Flag.MULTI_PEAK
    if scatter > cfg.noisy_floor_ratio * peak_height:
        out["flags"] |= Flag.NOISY_FLOOR

    # 7. Threshold, and the last place before the peak where the echo rises through it.
    threshold = noise + cfg.threshold * peak_height
    out["threshold_power"] = threshold
    crossing = _last_upward_crossing(y, peak, start, threshold)
    if crossing is None:
        out["flags"] |= Flag.NO_CROSSING
        return out
    before, fraction = crossing
    if before == start and fraction == 0:
        out["flags"] |= Flag.EDGE_OF_WINDOW  # cannot see whether the power was rising
        return out

    # 8. The answer, interpolated or rounded to a gate.
    after = before + 1
    out["edge_width"] = peak - (before + fraction)
    if cfg.interpolate:
        out["gate"] = before + fraction
    else:
        out["gate"] = float(before if fraction < 0.5 else after)  # halfway goes later

    # 9. Warnings about the edge.
    if out["edge_width"] > cfg.max_edge_gates:
        out["flags"] |= Flag.WIDE_EDGE
    if any(y[g + 1] < y[g] for g in range(after, peak)):
        out["flags"] |= Flag.NON_MONOTONIC_EDGE
    return out


# ------------------------------------------------------------------------ many echoes, fast


def _maxima_masks(w: FloatArray) -> tuple[np.ndarray, np.ndarray]:
    """Two masks shaped like w (echoes, window gates), for the FIRST gate of a run.

    is_max: a local maximum starts here.  touches_end: that run touches a window end.
    """
    n_echoes, n_gates = w.shape
    # Does the run containing a gate end in a fall? With no ties, look one gate ahead.
    # The window end counts as a fall.
    falls = np.ones((n_echoes, n_gates), dtype=bool)
    np.less(w[:, 1:], w[:, :-1], out=falls[:, :-1])
    touches_end = np.zeros((n_echoes, n_gates), dtype=bool)
    touches_end[:, [0, -1]] = True

    tied = w[:, 1:] == w[:, :-1]
    rows = np.flatnonzero(tied.any(axis=1))
    if rows.size:
        # last[g] = last gate of the run containing g: the nearest gate at or after g
        # that is not tied to its successor. A running minimum from the right finds it.
        last = np.broadcast_to(np.arange(n_gates), (rows.size, n_gates)).copy()
        last[:, :-1][tied[rows]] = n_gates - 1
        last = np.minimum.accumulate(last[:, ::-1], axis=1)[:, ::-1]
        falls[rows] = np.take_along_axis(falls[rows], last, axis=1)
        touches_end[rows] |= last == n_gates - 1

    is_max = falls
    is_max[:, 1:] &= w[:, 1:] > w[:, :-1]
    return is_max, touches_end


def _keep(mask: np.ndarray, *arrays: np.ndarray) -> tuple[np.ndarray, ...]:
    """Drop the echoes where mask is False from every array."""
    return arrays if mask.all() else tuple(a[mask] for a in arrays)


def _retrack_batch(raw: FloatArray, cfg: RetrackConfig, out: RetrackResult) -> None:
    """Fill `out` (views of the full result) for one batch. Steps numbered as above."""
    noise_gates, window = _windows(cfg, raw.shape[1])
    start = window.start

    def flag(rows: np.ndarray, which: Flag) -> None:
        out.flags[rows] |= np.uint32(int(which))

    # 1. Sample checks.
    flag(np.isnan(raw).any(axis=1), Flag.MISSING_SAMPLES)
    bad = (raw < 0).any(axis=1) | np.isinf(raw).any(axis=1) | (raw == 0).all(axis=1)
    flag(bad, Flag.INVALID_POWER)
    row = np.flatnonzero(out.flags == 0)  # row[i] = where the i-th surviving echo came from

    # 2. Smooth, with zero padding marked as missing.
    y = smooth(padding_to_nan(raw[row]), cfg.kernel)
    no_noise = np.isnan(y[:, noise_gates]).any(axis=1)
    no_window = np.isnan(y[:, window]).any(axis=1)
    flag(row[no_noise], Flag.NOISE_UNDEFINED)
    flag(row[no_window], Flag.MISSING_SAMPLES)
    row, y = _keep(~(no_noise | no_window), row, y)

    # 3. Noise level and scatter.
    noise, scatter = noise_level(y[:, noise_gates])
    out.noise[row], out.noise_scatter[row] = noise, scatter

    # 4. Is anything credible? From here on w holds window gates only, counted from `start`.
    w = y[:, window]
    max_height = w.max(axis=1) - noise
    low = (max_height <= 0) | (max_height < cfg.peak_min_snr * scatter)
    flag(row[low], Flag.LOW_SNR)
    row, w, noise, scatter, max_height = _keep(~low, row, w, noise, scatter, max_height)

    # 5. First significant local maximum.
    needed = np.maximum(cfg.peak_min_fraction * max_height, cfg.peak_min_snr * scatter)
    is_max, touches_end = _maxima_masks(w)
    height = w - noise[:, None]
    significant = is_max & (height >= needed[:, None])
    peak = significant.argmax(axis=1)  # argmax of a mask is its first True
    each = np.arange(row.size)
    out.peak_gate[row], out.peak_power[row] = start + peak, w[each, peak]

    at_end = touches_end[each, peak]
    flag(row[at_end], Flag.EDGE_OF_WINDOW)
    flag(row[at_end & ~(significant & ~touches_end).any(axis=1)], Flag.NO_PEAK)

    # 6. Warnings that need only the peak.
    peak_height = height[each, peak]
    is_max[each, peak] = False
    rival = (is_max & (height >= (cfg.rival_fraction * peak_height)[:, None])).any(axis=1)
    flag(row[rival & ~at_end], Flag.MULTI_PEAK)
    noisy = scatter > cfg.noisy_floor_ratio * peak_height
    flag(row[noisy & ~at_end], Flag.NOISY_FLOOR)
    row, w, noise, peak, peak_height = _keep(~at_end, row, w, noise, peak, peak_height)

    # 7. Threshold, and the last gate before the peak that is not above it.
    threshold = noise + cfg.threshold * peak_height
    out.threshold_power[row] = threshold
    gates = np.arange(w.shape[1])
    not_above = (w <= threshold[:, None]) & (gates < peak[:, None])
    found = not_above.any(axis=1)
    flag(row[~found], Flag.NO_CROSSING)
    before = gates[-1] - not_above[:, ::-1].argmax(axis=1)
    on_first_gate = found & (before == 0) & (w[:, 0] == threshold)
    flag(row[on_first_gate], Flag.EDGE_OF_WINDOW)
    row, w, threshold, peak, before = _keep(found & ~on_first_gate, row, w, threshold, peak, before)

    # 8. Straight line between the two bracketing gates.
    each = np.arange(row.size)
    y0, y1 = w[each, before], w[each, before + 1]
    fraction = (threshold - y0) / (y1 - y0)
    crossing = (start + before) + fraction
    width = (start + peak) - crossing
    out.edge_width[row] = width
    nearest = (start + before) + (fraction >= 0.5)
    out.gate[row] = crossing if cfg.interpolate else nearest

    # 9. Warnings about the edge.
    flag(row[width > cfg.max_edge_gates], Flag.WIDE_EDGE)
    on_edge = (gates[:-1] > before[:, None]) & (gates[:-1] < peak[:, None])
    dips = ((w[:, 1:] < w[:, :-1]) & on_edge).any(axis=1)
    flag(row[dips], Flag.NON_MONOTONIC_EDGE)


def retrack(waveforms_2d, cfg: RetrackConfig) -> RetrackResult:
    """Retrack many echoes, shape (echoes, gates). Same answers as `retrack_one`."""
    raw = _as_float(waveforms_2d)
    if raw.ndim != 2:
        raise ValueError(f"expected (echoes, gates), got shape {raw.shape}")
    _windows(cfg, raw.shape[1])  # report a bad configuration even when there are no echoes

    n = raw.shape[0]
    names = [name for name in RetrackResult.__dataclass_fields__ if name != "flags"]
    result = RetrackResult(
        **{name: np.full(n, np.nan) for name in names}, flags=np.zeros(n, dtype=np.uint32)
    )
    for i in range(0, n, BATCH_ECHOES):
        part = slice(i, i + BATCH_ECHOES)
        views = {name: getattr(result, name)[part] for name in [*names, "flags"]}
        _retrack_batch(raw[part], cfg, RetrackResult(**views))
    return result


# ------------------------------------------------------- why smoothing moved the answer


def split_shift(power_1d, cfg: RetrackConfig) -> dict:
    """Split the move caused by cfg.kernel into two parts that add up to it exactly.

    Smoothing can move the crossing of a given peak, or make the first-peak rule settle
    on a different peak. To tell them apart, hold the peak: find the highest raw sample
    under the kernel centred on the smoothed peak, and retrack the raw echo from there.

        total    = smoothed gate - raw gate
        switched = raw gate from the held peak - raw gate      (0 if the peak is the same)
        filtered = smoothed gate - raw gate from the held peak

    All three are NaN if either version of the echo fails, or the held peak has no crossing.
    """
    raw = retrack_one(power_1d, replace(cfg, kernel=IDENTITY, interpolate=True))
    smoothed = retrack_one(power_1d, replace(cfg, interpolate=True))
    out = {"total": NAN, "switched": NAN, "filtered": NAN}
    if np.isnan(raw["gate"]) or np.isnan(smoothed["gate"]):
        return out

    x = _as_float(power_1d)
    start, stop = cfg.usable_gates
    reach, peak = half_width(cfg.kernel), int(smoothed["peak_gate"])
    first = max(start, peak - reach)
    held = first + int(np.argmax(x[first : min(stop, peak + reach + 1)]))
    threshold = raw["noise"] + cfg.threshold * (x[held] - raw["noise"])
    crossing = _last_upward_crossing(x, held, start, threshold)
    if crossing is not None:
        held_gate = sum(crossing)
        out["total"] = smoothed["gate"] - raw["gate"]
        out["switched"] = held_gate - raw["gate"]
        out["filtered"] = smoothed["gate"] - held_gate
    return out


# --------------------------------------------------------------- second family: a fitted edge


def edge_fit(power_1d, cfg: RetrackConfig, low: float = 0.2, high: float = 0.8) -> dict:
    """Fit a straight line to the middle of the leading edge and read off the threshold.

    Uses the noise, peak and crossing of `retrack_one`, then every gate joined to the
    crossing whose height is between `low` and `high` of the peak height. The threshold
    rule trusts two samples; this trusts all of them, at the price of assuming the edge
    is straight there. Judge that with `rms_residual`.

    Returns gate, slope (peak heights per gate), n_fit (gates used), rms_residual (in
    peak heights, n_fit - 2 degrees of freedom) and flags. With fewer than 3 gates, or a
    fitted line that meets the threshold outside the fitted gates, the gate is NaN and
    NO_CROSSING is set.
    """
    if not 0 <= low < cfg.threshold < high <= 1:
        raise ValueError("need 0 <= low < threshold < high <= 1")
    base = retrack_one(power_1d, replace(cfg, interpolate=True))
    out = {"gate": NAN, "slope": NAN, "n_fit": 0, "rms_residual": NAN, "flags": base["flags"]}
    if np.isnan(base["gate"]):
        return out

    y = smooth(padding_to_nan(_as_float(power_1d)), cfg.kernel)
    level = (y - base["noise"]) / (base["peak_power"] - base["noise"])
    start = cfg.usable_gates[0]
    crossing, peak = base["gate"], int(base["peak_gate"])

    first = int(crossing) + 1  # grow outwards from the crossing while inside the band
    while first - 1 >= start and low <= level[first - 1] <= high:
        first -= 1
    last = int(crossing)
    while last + 1 <= peak and low <= level[last + 1] <= high:
        last += 1
    out["n_fit"] = last - first + 1

    if out["n_fit"] >= 3:
        # Least squares for level = a + slope * d, with d measured from the mean gate.
        gates = np.arange(first, last + 1)
        d = gates - gates.mean()
        a = level[gates].mean()
        slope = np.sum(d * level[gates]) / np.sum(d**2)
        residual = level[gates] - (a + slope * d)
        out["slope"] = float(slope)
        out["rms_residual"] = float(np.sqrt(np.sum(residual**2) / (gates.size - 2)))
        if slope > 0:
            gate = float(gates.mean() + (cfg.threshold - a) / slope)
            if first <= gate <= last:
                out["gate"] = gate
    if np.isnan(out["gate"]):
        out["flags"] |= Flag.NO_CROSSING
    return out


def edge_fit_many(waveforms_2d, cfg: RetrackConfig, low: float = 0.2, high: float = 0.8) -> dict:
    """`edge_fit` for many echoes at once. Same answers, as arrays under the same names."""
    if not 0 <= low < cfg.threshold < high <= 1:
        raise ValueError("need 0 <= low < threshold < high <= 1")
    base = retrack(waveforms_2d, replace(cfg, interpolate=True))
    n = base.gate.size
    out = {name: np.full(n, np.nan) for name in ("gate", "slope", "rms_residual")}
    out |= {"n_fit": np.zeros(n, dtype=np.int64), "flags": base.flags.copy()}
    for i in range(0, n, BATCH_ECHOES):
        row = i + np.flatnonzero(~np.isnan(base.gate[i : i + BATCH_ECHOES]))
        if row.size:
            _edge_fit_batch(_as_float(waveforms_2d[row]), cfg, low, high, base, row, out)
    return out


def _edge_fit_batch(raw, cfg, low, high, base: RetrackResult, row, out) -> None:
    y = smooth(padding_to_nan(raw), cfg.kernel)
    noise, peak = base.noise[row][:, None], base.peak_gate[row][:, None]
    level = (y - noise) / (base.peak_power[row][:, None] - noise)
    gates = np.arange(y.shape[1])
    inside = (level >= low) & (level <= high) & (gates >= cfg.usable_gates[0]) & (gates <= peak)
    # Gates joined to the crossing: no gate outside the band lies between them and it.
    before = np.floor(base.gate[row])[:, None]
    left, right = gates <= before, gates > before
    broken_left = np.cumsum((~inside & left)[:, ::-1], axis=1)[:, ::-1]
    broken_right = np.cumsum(~inside & right, axis=1)
    used = (left & (broken_left == 0)) | (right & (broken_right == 0))
    n_fit = used.sum(axis=1)
    out["n_fit"][row] = n_fit

    with np.errstate(invalid="ignore", divide="ignore"):
        value = np.where(used, level, 0.0)
        middle = (used * gates).sum(axis=1) / n_fit
        d = np.where(used, gates - middle[:, None], 0.0)
        a = value.sum(axis=1) / n_fit
        slope = (d * value).sum(axis=1) / (d**2).sum(axis=1)
        residual = np.where(used, value - (a[:, None] + slope[:, None] * d), 0.0)
        rms = np.sqrt((residual**2).sum(axis=1) / (n_fit - 2))
        gate = middle + (cfg.threshold - a) / slope
    fitted = n_fit >= 3
    out["slope"][row] = np.where(fitted, slope, np.nan)
    out["rms_residual"][row] = np.where(fitted, rms, np.nan)
    first = used.argmax(axis=1)
    ok = fitted & (slope > 0) & (gate >= first) & (gate <= first + n_fit - 1)
    out["gate"][row] = np.where(ok, gate, np.nan)
    out["flags"][row[~ok]] |= np.uint32(int(Flag.NO_CROSSING))
