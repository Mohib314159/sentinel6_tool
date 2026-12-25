"""What averaging along the track buys, with and without correlation between neighbours.

Three numbers for the same quantity, the standard deviation of a mean of n neighbours:

* independent: g(0) / n for the variance, true only if neighbours are unrelated;
* correlated:  [n g(0) + 2 sum over k of (n - k) g(k)] / n^2 for the variance, from the
  measured autocovariance g(k). It is the variance of a sum written out, term by term;
* measured:    average blocks of n neighbours and take the spread of those averages.

All work on windows of equal length W with a straight line removed from each, so that orbit
and large-scale ocean do not count as scatter. Removing a line also removes a little scatter
of the block means. For independent samples of variance s^2 the average variance of a block
mean becomes s^2 (1/n - 2/W), and g(0) becomes s^2 (1 - 2/W). The independent prediction uses
both, so that all three numbers describe the same quantity.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .contracts import FloatArray

IntArray = NDArray[np.int64]


def window_rows(segments: IntArray, length: int) -> IntArray:
    """Record numbers of all complete windows, shape (windows, length). None crosses a gap."""
    starts = [np.arange(a, b - length + 1, length) for a, b in segments]
    starts = np.concatenate([*starts, np.empty(0, dtype=np.int64)])
    return starts[:, None].astype(np.int64) + np.arange(length)


def remove_line(v: FloatArray) -> FloatArray:
    """Subtract each window's least-squares line, fitted to its valid values. NaN stays NaN."""
    ok = ~np.isnan(v)
    n = ok.sum(axis=1, keepdims=True)
    t = np.where(ok, np.arange(v.shape[1], dtype=float), 0.0)
    x = np.where(ok, v, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        dt = np.where(ok, t - t.sum(axis=1, keepdims=True) / n, 0.0)
        dx = np.where(ok, x - x.sum(axis=1, keepdims=True) / n, 0.0)
        slope = (dt * dx).sum(axis=1, keepdims=True) / (dt**2).sum(axis=1, keepdims=True)
    return np.where(ok, dx - slope * dt, np.nan)


def autocovariance(v: FloatArray, max_lag: int) -> FloatArray:
    """g(k) = mean of x(i) x(i + k) over all valid pairs inside a window, k = 0..max_lag.

    The windows already have mean zero. Pairs never join two windows.
    """
    if not 0 <= max_lag < v.shape[1]:
        raise ValueError("max_lag must be shorter than a window")
    with np.errstate(invalid="ignore"):
        products = [v[:, : v.shape[1] - k] * v[:, k:] for k in range(max_lag + 1)]
    return np.array([np.nanmean(p) if (~np.isnan(p)).any() else np.nan for p in products])


def variance_of_mean(g: FloatArray, n: int) -> float:
    """Variance of the mean of n equally spaced neighbours of a stationary sequence.

    [ n g(0) + 2 sum_{k=1}^{n-1} (n - k) g(k) ] / n^2
    """
    if not 1 <= n <= len(g):
        raise ValueError(f"need the autocovariance up to lag {n - 1}")
    k = np.arange(1, n)
    return float((n * g[0] + 2 * np.sum((n - k) * g[1:n])) / n**2)


def block_means(v: FloatArray, n: int, *, least: float = 0.75) -> FloatArray:
    """Means of n neighbours. A block with fewer than `least` of its values is NaN."""
    if v.shape[1] % n:
        raise ValueError("the window length must be a multiple of n")
    blocks = v.reshape(v.shape[0], -1, n)
    count = (~np.isnan(blocks)).sum(axis=2)
    total = np.nansum(blocks, axis=2)
    enough = count >= least * n
    return np.where(enough, total / np.maximum(count, 1), np.nan)


def measured_scatter(v: FloatArray, n: int) -> float:
    """Root mean square of the block means. Their expected value is zero after line removal."""
    m = block_means(v, n)
    return float(np.sqrt(np.nanmean(m**2)))


def independent_scatter(g0: float, n: int, window: int) -> float:
    """sqrt(g(0) / n), adjusted for the line that was removed from each window."""
    return float(np.sqrt(g0 * (1 / n - 2 / window) / (1 - 2 / window)))


def averaging_curve(v: FloatArray, n_values: list[int]) -> dict[str, list[float]]:
    """The three numbers at every n, and the correlation at every lag used."""
    g = autocovariance(v, max(n_values))
    with np.errstate(invalid="ignore"):
        correlated = [float(np.sqrt(variance_of_mean(g, n))) for n in n_values]
    return {
        "independent": [independent_scatter(g[0], n, v.shape[1]) for n in n_values],
        "correlated": correlated,
        "measured": [measured_scatter(v, n) for n in n_values],
        "correlation": (g / g[0]).tolist(),
    }


# ------------------------------------------------------- sequences with a known answer


def ar1(n_windows: int, length: int, phi: float, sigma: float, seed: int) -> FloatArray:
    """Each value is phi times the one before plus fresh noise. Covariance: sigma^2 phi^k."""
    if not -1 < phi < 1:
        raise ValueError("phi must be between -1 and 1")
    rng = np.random.default_rng(seed)
    x = rng.normal(0.0, sigma, (n_windows, length))
    for i in range(1, length):
        x[:, i] = phi * x[:, i - 1] + np.sqrt(1 - phi**2) * x[:, i]
    return x


def ar1_scatter_of_mean(phi: float, sigma: float, n: int) -> float:
    """Exact answer for `ar1`, from the closed form of the geometric sum."""
    a = n * (1 - phi**2) - 2 * phi * (1 - phi**n)
    return float(sigma * np.sqrt(a) / (n * (1 - phi)))


def expected_after_line(covariance: FloatArray, n: int) -> float:
    """Exact scatter of block means after line removal, from the full covariance matrix.

    With H the projection onto constants and straight lines, the residual is (1 - H) x, so its
    covariance is (1 - H) C (1 - H). Averaging blocks of n and taking the mean variance gives
    the number that `measured_scatter` estimates.
    """
    size = covariance.shape[0]
    line = np.column_stack([np.ones(size), np.arange(size) - (size - 1) / 2])
    keep = np.eye(size) - line @ np.linalg.solve(line.T @ line, line.T)
    residual = keep @ covariance @ keep
    blocks = residual.reshape(size // n, n, size // n, n).mean(axis=(1, 3))
    return float(np.sqrt(np.trace(blocks) / (size // n)))


def ar1_covariance(phi: float, sigma: float, size: int) -> FloatArray:
    lag = np.abs(np.arange(size)[:, None] - np.arange(size))
    return sigma**2 * phi**lag
