"""What averaging along the track buys, with and without correlation between neighbours.

Three numbers for the same quantity, the standard deviation of a mean of n neighbours:

* independent: from g(0) alone, true only if neighbours are unrelated;
* correlated:  sum of the measured autocovariance g(k) over all pairs in the block, over the
  number of pairs. It is the variance of a mean written out, term by term;
* measured:    average blocks of n neighbours and take the spread of those averages.

All work on windows of equal length W with a straight line removed from each, so that orbit
and large-scale ocean do not count as scatter. Two details matter if the three are to describe
the same quantity:

* Removing a line also removes a little scatter of the block means. For unrelated values with
  variance s^2 the residuals have covariance s^2 (I - H), where H projects on straight lines.
* A block may hold fewer than n values. Its mean then has variance s^2 / c, with c the count.

`unrelated_shrink` and `pair_weights` take both into account, from the actual pattern of missing
values. For complete windows they give (1/n - 2/W + r) / (1 - 2/W), with the small remainder
r = (n^2 - 1) / (W (W^2 - 1)), and the usual [n g(0) + 2 sum over k of (n - k) g(k)] / n^2.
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


LEAST = 0.75
"""A block counts if at least this share of its values is there."""


def block_means(v: FloatArray, n: int, *, least: float = LEAST) -> FloatArray:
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


def unrelated_shrink(ok: NDArray[np.bool_], n: int, *, least: float = LEAST) -> float:
    """Variance of block means over variance of single values, if neighbours are unrelated.

    `ok` marks the values that are there. With N values in a window, centred positions t and
    S = sum of t^2, the residuals of a fitted line have covariance s^2 (I - H) with
    H(i, j) = 1/N + t(i) t(j) / S. For a block with c values and mean position b that gives

        variance of the block mean = s^2 (1/c - 1/N - b^2 / S)
        mean variance of a value   = s^2 (N - 2) / N

    Both are averaged over the same blocks and values as in the measurement.
    """
    size = ok.sum(axis=1, keepdims=True)
    t = np.where(ok, np.arange(ok.shape[1], dtype=float), 0.0)
    t = np.where(ok, t - t.sum(axis=1, keepdims=True) / size, 0.0)
    count = ok.reshape(len(ok), -1, n).sum(axis=2)
    use = count >= least * n
    c = np.maximum(count, 1)
    middle = t.reshape(len(ok), -1, n).sum(axis=2) / c
    block = 1 / c - 1 / size - middle**2 / (t**2).sum(axis=1, keepdims=True)
    return float(block[use].mean() / ((size - 2).sum() / size.sum()))


def pair_weights(ok: NDArray[np.bool_], n: int, *, least: float = LEAST) -> FloatArray:
    """w(k), so that the mean variance of the block means is the sum of w(k) g(k), k < n.

    In a block with c values, lag k occurs in p(k) pairs and w(k) = 2 p(k) / c^2, w(0) = 1 / c.
    A complete block gives 2 (n - k) / n^2 and 1 / n.
    """
    blocks = ok.reshape(-1, n)
    count = blocks.sum(axis=1)
    blocks, count = blocks[count >= least * n], count[count >= least * n]
    weights = [np.mean(1 / count)]
    for k in range(1, n):
        pairs = (blocks[:, : n - k] & blocks[:, k:]).sum(axis=1)
        weights.append(np.mean(2 * pairs / count**2))
    return np.array(weights)


def averaging_curve(v: FloatArray, n_values: list[int]) -> dict[str, list[float]]:
    """The three numbers at every n, and the correlation at every lag used.

    `shrink` is `unrelated_shrink` at every n. `filled` is the mean share of values present in
    the blocks that were used.
    """
    g = autocovariance(v, max(n_values))
    ok = ~np.isnan(v)
    shrink = [unrelated_shrink(ok, n) for n in n_values]
    correlated, filled = [], []
    with np.errstate(invalid="ignore"):
        for n in n_values:
            correlated.append(float(np.sqrt(pair_weights(ok, n) @ g[:n])))
            count = ok.reshape(-1, n).sum(axis=1)
            filled.append(float(count[count >= LEAST * n].mean() / n))
    return {
        "independent": [float(np.sqrt(g[0] * s)) for s in shrink],
        "correlated": correlated,
        "measured": [measured_scatter(v, n) for n in n_values],
        "correlation": (g / g[0]).tolist(),
        "shrink": shrink,
        "filled": filled,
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
    return float(np.sqrt(expected_shrink(covariance, n)[0]))


def ar1_covariance(phi: float, sigma: float, size: int) -> FloatArray:
    lag = np.abs(np.arange(size)[:, None] - np.arange(size))
    return sigma**2 * phi**lag


def expected_shrink(covariance: FloatArray, n: int) -> tuple[float, float]:
    """Exact (variance of block means, what unrelated values would give) after line removal.

    `covariance` may be a difference of two covariance matrices, so either number can be
    negative or zero. That is why no ratio is taken here.
    """
    size = covariance.shape[0]
    line = np.column_stack([np.ones(size), np.arange(size) - (size - 1) / 2])
    keep = np.eye(size) - line @ np.linalg.solve(line.T @ line, line.T)
    residual = keep @ covariance @ keep
    blocks = residual.reshape(size // n, n, size // n, n).mean(axis=(1, 3))
    single = np.trace(residual) / size
    everything = np.ones((1, size), dtype=bool)
    return float(np.trace(blocks) / (size // n)), float(single * unrelated_shrink(everything, n))
