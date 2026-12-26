"""Summary numbers, short-scale variability, and inference with the pass as the unit.

Everything is in centimetres at the interface. A failed estimate is NaN and stays in every
denominator. Neighbouring echoes share waves, orbit and geophysics, so no function here gives
an interval or a p-value from echoes: those functions accept a PassLevel, which holds one
number per pass. Definitions and limits are in docs/METHOD_STATS.md.

`python -m s6retrack.metrics` reprints the bootstrap coverage table of that document.
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import signal, stats

from .contracts import FloatArray

MAD_TO_SIGMA = 1.4826
"""1 / Phi^-1(3/4): turns the median absolute deviation of Gaussian data into its sigma."""

FEW_PASSES = 10
MAX_ENUMERATED_PASSES = 16

BoolArray = NDArray[np.bool_]
IntArray = NDArray[np.int64]


class FewClustersWarning(UserWarning):
    """Too few passes for the usual reading of an interval or a p-value."""


# --- one set of differences ------------------------------------------------------------------


@dataclass(frozen=True)
class Summary:
    median_cm: float
    robust_spread_cm: float
    p95_abs_cm: float
    valid_fraction: float
    n_valid: int
    n_attempted: int


def median_cm(diff_cm: ArrayLike) -> float:
    x = _valid(diff_cm)
    return float(np.median(x)) if x.size else float("nan")


def robust_spread_cm(diff_cm: ArrayLike) -> float:
    """1.4826 * median(|x - median(x)|). NaN below two values, which have no spread."""
    x = _valid(diff_cm)
    if x.size < 2:
        return float("nan")
    return float(MAD_TO_SIGMA * np.median(np.abs(x - np.median(x))))


def p95_abs_cm(diff_cm: ArrayLike) -> float:
    """95th percentile of |x|. The median is not removed, so a bias counts as error."""
    x = _valid(diff_cm)
    return float(np.percentile(np.abs(x), 95)) if x.size else float("nan")


def summary(diff_cm: ArrayLike, attempted_n: int) -> Summary:
    """Summarise differences. `attempted_n` counts every echo tried, failures included.

    The three spread numbers describe valid echoes only, so they can improve just by failing
    more often. Never quote them without `valid_fraction`.
    """
    diff = _one_dim(diff_cm, "diff_cm")
    n_valid = _valid(diff).size
    if attempted_n < 1:
        raise ValueError("attempted_n must be at least 1")
    if attempted_n < diff.size:
        raise ValueError(f"attempted_n={attempted_n} is less than the {diff.size} echoes given")
    return Summary(
        median_cm=median_cm(diff),
        robust_spread_cm=robust_spread_cm(diff),
        p95_abs_cm=p95_abs_cm(diff),
        valid_fraction=n_valid / attempted_n,
        n_valid=int(n_valid),
        n_attempted=int(attempted_n),
    )


def common_valid(estimates_cm: Mapping[str, ArrayLike]) -> BoolArray:
    """True where every estimator succeeded, so that all are compared on the same echoes."""
    if not estimates_cm:
        raise ValueError("no estimators given")
    arrays = {name: _one_dim(x, name) for name, x in estimates_cm.items()}
    if len({a.size for a in arrays.values()}) != 1:
        raise ValueError(f"lengths differ: { {k: a.size for k, a in arrays.items()} }")
    return np.logical_and.reduce([~np.isnan(a) for a in arrays.values()])


# --- along-track, within uninterrupted segments ----------------------------------------------


@dataclass(frozen=True)
class ShortScaleVariability:
    first_difference_cm: float  # robust spread of x[i+1] - x[i], over sqrt(2)
    second_difference_cm: float  # robust spread of x[i+2] - 2 x[i+1] + x[i], over sqrt(6)
    n_first: int
    n_second: int
    n_valid: int
    n_attempted: int


def short_scale_variability(residual_cm: ArrayLike, segments: ArrayLike) -> ShortScaleVariability:
    """Echo-to-echo scatter of range residuals, from differences of neighbours.

    `segments` comes from match.segments. A difference is used only if all its echoes are in
    one uninterrupted segment and all are valid; nothing is bridged or interpolated.

    THIS IS NOT INSTRUMENT NOISE. The divisors sqrt(2) and sqrt(6) return sigma only for
    errors that are independent from one echo to the next, and range residuals are not:

    * sea state and swell move the true surface and distort the echo at these scales, so real
      ocean variability is counted;
    * neighbouring echoes are correlated, and correlated error cancels in a difference: for
      lag-1 correlation r the first-difference value is sigma * sqrt(1 - r), too low;
    * smoothing or averaging inside a processor adds such correlation, so it lowers this
      number without making a single range better;
    * noise shared with the reference (the same echo retracked twice) cancels in the residual
      and never appears here.

    Both forms ignore a straight trend; the second also suppresses a slowly bending one. They
    agree for white errors. A smaller second-difference value points to slow changes or
    positive correlation, a larger one to errors that alternate in sign.
    """
    x = _one_dim(residual_cm, "residual_cm")
    seg = _segment_id(segments, x.size)
    first = _within(x[1:] - x[:-1], seg, 1)
    second = _within(x[2:] - 2.0 * x[1:-1] + x[:-2], seg, 2)
    return ShortScaleVariability(
        first_difference_cm=robust_spread_cm(first) / np.sqrt(2.0),
        second_difference_cm=robust_spread_cm(second) / np.sqrt(6.0),
        n_first=int(first.size),
        n_second=int(second.size),
        n_valid=int(np.count_nonzero(~np.isnan(x))),
        n_attempted=int(x.size),
    )


def autocorrelation(
    residual_cm: ArrayLike, segments: ArrayLike, max_lag: int
) -> tuple[FloatArray, IntArray]:
    """Correlation of residuals k echoes apart, for k = 0..max_lag, and the pairs behind each.

    Use it on one pass at a time: one mean is removed, so differences between passes would
    appear as correlation. Pairs stay inside a segment. Not robust: a few large errors pull
    the values towards zero. Lags without any pair are NaN.
    """
    x = _one_dim(residual_cm, "residual_cm")
    seg = _segment_id(segments, x.size)
    if max_lag < 1:
        raise ValueError("max_lag must be at least 1")
    used = np.where(seg >= 0, x, np.nan)
    if np.count_nonzero(~np.isnan(used)) < 2:
        raise ValueError("need at least two valid echoes inside segments")
    dev = used - np.nanmean(used)
    variance = np.nanmean(dev**2)
    if variance == 0:
        raise ValueError("residuals are constant: correlation is undefined")
    r, n_pairs = np.full(max_lag + 1, np.nan), np.zeros(max_lag + 1, dtype=np.int64)
    r[0], n_pairs[0] = 1.0, np.count_nonzero(~np.isnan(dev))
    for k in range(1, min(max_lag, x.size - 1) + 1):
        product = _within(dev[k:] * dev[:-k], seg, k)
        if product.size:
            r[k], n_pairs[k] = product.mean() / variance, product.size
    return r, n_pairs


@dataclass(frozen=True)
class EffectiveSampleSize:
    n_effective: float
    n_valid: int
    last_lag_used: int
    converged: bool  # False: still correlated at max_lag, so n_effective is too large


def effective_sample_size(
    residual_cm: ArrayLike, segments: ArrayLike, max_lag: int
) -> EffectiveSampleSize:
    """How many independent echoes would fix the mean of one pass as well as these do.

    n / (1 + 2 * sum((1 - k/n) * r_k)), summed up to the first lag where r_k is not positive.
    Never reported above n. It explains why echoes are not the unit of inference; it is not a
    licence to compute an interval with n_effective in place of n.
    """
    r, n_pairs = autocorrelation(residual_cm, segments, max_lag)
    n = int(n_pairs[0])
    stop = np.flatnonzero(~(r[1:] > 0))
    last = int(stop[0]) if stop.size else max_lag
    k = np.arange(1, last + 1)
    inflation = 1.0 + 2.0 * float(np.sum((1.0 - k / n) * r[1 : last + 1]))
    ended_by_data = bool(stop.size) and not np.isnan(r[last + 1])
    return EffectiveSampleSize(n / max(inflation, 1.0), n, last, ended_by_data)


# --- the pass is the unit --------------------------------------------------------------------


@dataclass(frozen=True)
class PassLevel:
    """One number per pass. The only input that the inference functions accept."""

    pass_ids: NDArray
    values_cm: FloatArray

    def __post_init__(self) -> None:
        ids, values = np.asarray(self.pass_ids), _one_dim(self.values_cm, "values_cm")
        if ids.shape != values.shape:
            raise ValueError("need exactly one value per pass")
        if np.unique(ids).size != ids.size:
            raise ValueError("a pass appears twice: reduce its echoes to one number first")
        if np.any(np.isnan(values)):
            raise ValueError(
                f"no value for pass(es) {ids[np.isnan(values)].tolist()}: exclude them "
                "explicitly and report the exclusion"
            )
        object.__setattr__(self, "pass_ids", ids)
        object.__setattr__(self, "values_cm", values)

    @property
    def n_passes(self) -> int:
        return int(self.values_cm.size)


@dataclass(frozen=True)
class PairedPassStatistic:
    """The same statistic for estimators a and b, pass by pass, on echoes valid in both."""

    pass_ids: NDArray
    a_cm: FloatArray
    b_cm: FloatArray
    n_common: IntArray
    n_attempted: IntArray

    def difference(self) -> PassLevel:
        """a minus b. For a spread, negative means that a is the more repeatable one."""
        return PassLevel(self.pass_ids, self.a_cm - self.b_cm)


def paired_pass_statistic(
    a_cm: ArrayLike,
    b_cm: ArrayLike,
    pass_id: ArrayLike,
    statistic: Callable[[FloatArray], float] = robust_spread_cm,
) -> PairedPassStatistic:
    """Reduce echoes to one value per estimator and pass.

    `statistic` maps the commonly valid echoes of one pass, in order, to one number in cm.
    A pass without enough common echoes gets NaN, which `difference()` then refuses.
    """
    a, b, ids = _one_dim(a_cm, "a_cm"), _one_dim(b_cm, "b_cm"), np.asarray(pass_id)
    both = common_valid({"a_cm": a, "b_cm": b})
    if ids.shape != a.shape:
        raise ValueError("pass_id must have one entry per echo")
    passes = np.unique(ids)
    out_a, out_b = np.full(passes.size, np.nan), np.full(passes.size, np.nan)
    n_common = np.zeros(passes.size, dtype=np.int64)
    n_attempted = np.zeros(passes.size, dtype=np.int64)
    for i, one in enumerate(passes):
        here = ids == one
        use = here & both
        n_attempted[i], n_common[i] = np.count_nonzero(here), np.count_nonzero(use)
        if n_common[i]:
            out_a[i], out_b[i] = statistic(a[use]), statistic(b[use])
    return PairedPassStatistic(passes, out_a, out_b, n_common, n_attempted)


@dataclass(frozen=True)
class BootstrapInterval:
    estimate_cm: float
    low_cm: float
    high_cm: float
    level: float
    reducer: str
    n_passes: int
    n_boot: int
    few_clusters: bool


def cluster_bootstrap_interval(
    passes: PassLevel,
    *,
    seed: int,
    reducer: str = "mean",
    level: float = 0.95,
    n_boot: int = 10_000,
) -> BootstrapInterval:
    """Percentile interval from resampling whole passes with replacement.

    Every pass has equal weight, whatever its number of echoes. With few passes the interval
    is too narrow (coverage table in docs/METHOD_STATS.md); below ten it warns and sets
    `few_clusters`.
    """
    few = _check_passes(passes)
    if not 0.0 < level < 1.0:
        raise ValueError("level must be between 0 and 1")
    reduce = _reducer(reducer)
    x = passes.values_cm
    pick = np.random.default_rng(seed).integers(0, x.size, size=(n_boot, x.size))
    boot = reduce(x[pick], axis=1)
    low, high = np.quantile(boot, [(1.0 - level) / 2.0, (1.0 + level) / 2.0])
    return BootstrapInterval(
        float(reduce(x)), float(low), float(high), level, reducer, x.size, n_boot, few
    )


@dataclass(frozen=True)
class StudentInterval:
    estimate: float  # mean over passes, in the unit of the values
    low: float
    high: float
    p_value: float  # two-sided, against zero
    sd_between_passes: float
    n_passes: int


def student_t_interval(passes: PassLevel, level: float = 0.95) -> StudentInterval:
    """Mean over passes, plus and minus t * sd / sqrt(n). The study's main interval.

    It treats passes as independent draws. With skewed pass values it is somewhat too narrow
    (docs/METHOD_STATS.md), so the sign-flip test and every single pass are shown beside it.
    """
    if not isinstance(passes, PassLevel):
        raise TypeError("need a PassLevel with one number per pass")
    if passes.n_passes < 2:
        raise ValueError("need at least two passes")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be between 0 and 1")
    x, n = passes.values_cm, passes.n_passes
    mean, sd = float(x.mean()), float(x.std(ddof=1))
    half = float(stats.t.ppf((1.0 + level) / 2.0, n - 1)) * sd / np.sqrt(n)
    if sd == 0.0:
        p = 1.0 if mean == 0.0 else 0.0
    else:
        p = float(2.0 * stats.t.sf(abs(mean) / (sd / np.sqrt(n)), n - 1))
    return StudentInterval(mean, mean - half, mean + half, p, sd, n)


@dataclass(frozen=True)
class RatioInterval:
    """A ratio of two means over passes. NaN throughout if the data cannot bound it."""

    value: float
    low: float
    high: float
    defined: bool
    n_passes: int


def ratio_of_means(top: PassLevel, bottom: PassLevel, level: float = 0.95) -> RatioInterval:
    """mean(top) / mean(bottom) over the same passes, with Fieller's interval.

    Fieller's interval holds every r for which mean(top - r * bottom) is not clearly different
    from zero. If the bottom itself is not clearly above zero, that set has no upper or lower
    end. The ratio then has no meaning, and it is reported as undefined. No pass is ever left
    out to rescue it.
    """
    if not (isinstance(top, PassLevel) and isinstance(bottom, PassLevel)):
        raise TypeError("need two PassLevel objects with one number per pass")
    if not np.array_equal(top.pass_ids, bottom.pass_ids):
        raise ValueError("both must cover the same passes in the same order")
    n = top.n_passes
    if n < 2:
        raise ValueError("need at least two passes")
    x, y = top.values_cm, bottom.values_cm
    (sxx, sxy), (_, syy) = (
        np.cov(x, y, ddof=1) * float(stats.t.ppf((1 + level) / 2, n - 1)) ** 2 / n
    )
    a, b, c = y.mean() ** 2 - syy, x.mean() * y.mean() - sxy, x.mean() ** 2 - sxx
    if y.mean() <= 0 or a <= 0:
        return RatioInterval(np.nan, np.nan, np.nan, False, n)
    root = np.sqrt(max(b**2 - a * c, 0.0))
    value = float(x.mean() / y.mean())
    return RatioInterval(value, float((b - root) / a), float((b + root) / a), True, n)


def holm(p_values: Mapping[str, float]) -> dict[str, float]:
    """Holm's step-down adjustment: compare each adjusted p with the usual 0.05.

    Sort the p-values, multiply the smallest by m, the next by m - 1 and so on, and never let
    an adjusted value be smaller than the one before it.
    """
    order = sorted(p_values, key=lambda name: p_values[name])
    out, largest = {}, 0.0
    for i, name in enumerate(order):
        largest = max(largest, min(1.0, (len(order) - i) * p_values[name]))
        out[name] = largest
    return out


@dataclass(frozen=True)
class SignFlipTest:
    mean_cm: float
    p_value: float  # two-sided
    smallest_possible_p: float  # below this no data could go; with 5 passes it is 0.0625
    n_passes: int
    n_sign_patterns: int
    exact: bool
    few_clusters: bool


def sign_flip_test(passes: PassLevel, *, seed: int = 0, n_random: int = 100_000) -> SignFlipTest:
    """Two-sided permutation test that pass differences are symmetric about zero.

    The p-value is the share of sign patterns whose |mean| is at least the observed one. All
    2^n patterns are enumerated up to 16 passes; beyond that random patterns are drawn and
    the observed one is counted among them. `seed` only matters then.
    """
    few = _check_passes(passes)
    x, n = passes.values_cm, passes.n_passes
    observed = abs(float(x.sum()))
    slack = 1e-12 * float(np.abs(x).sum())  # equal sums must count as equal after rounding
    if n <= MAX_ENUMERATED_PASSES:
        bits = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
        extreme = np.count_nonzero(np.abs((1.0 - 2.0 * bits) @ x) >= observed - slack)
        total, exact = 2**n, True
    else:
        rng = np.random.default_rng(seed)
        extreme, total, exact = 1, n_random + 1, False
        for size in _chunks(n_random, 10_000):
            flips = 1.0 - 2.0 * rng.integers(0, 2, size=(size, n))
            extreme += np.count_nonzero(np.abs(flips @ x) >= observed - slack)
    smallest = 2.0 / total if exact else 1.0 / total
    return SignFlipTest(float(x.mean()), float(extreme / total), smallest, n, total, exact, few)


@dataclass(frozen=True)
class LeaveOneOut:
    estimate_cm: float
    min_cm: float
    max_cm: float
    pass_id_giving_min: object
    pass_id_giving_max: object
    sign_changes: bool
    few_clusters: bool


def leave_one_pass_out(passes: PassLevel, reducer: str = "mean") -> LeaveOneOut:
    """Range of the estimate when each pass in turn is removed. Not a confidence interval."""
    few = _check_passes(passes)
    reduce = _reducer(reducer)
    x = passes.values_cm
    left = np.array([reduce(np.delete(x, i)) for i in range(x.size)])
    low, high = int(np.argmin(left)), int(np.argmax(left))
    estimate = float(reduce(x))
    return LeaveOneOut(
        estimate,
        float(left[low]),
        float(left[high]),
        passes.pass_ids[low].item(),
        passes.pass_ids[high].item(),
        bool(np.any(np.sign(left) != np.sign(estimate))),
        few,
    )


# --- discarding by quality -------------------------------------------------------------------


@dataclass(frozen=True)
class RetentionCurve:
    """Arrays with one entry per requested fraction; per-bin arrays add a wave-height axis."""

    requested_fraction: FloatArray
    retained_fraction: FloatArray  # of attempted echoes
    score_threshold: FloatArray  # echoes with score >= threshold were kept
    median_cm: FloatArray
    robust_spread_cm: FloatArray
    p95_abs_cm: FloatArray
    swh_bin_edges_m: FloatArray
    swh_bin_attempted_n: IntArray
    swh_bin_retained_fraction: FloatArray  # [fraction, bin], of attempted echoes in the bin
    n_attempted: int
    n_failed: int
    n_unscored: int  # valid estimate but no score: never kept
    n_outside_swh_bins: int  # no wave height, or outside the edges


def retention_curve(
    diff_cm: ArrayLike,
    quality_score: ArrayLike,
    swh_m: ArrayLike,
    swh_bin_edges_m: ArrayLike,
    requested_fraction: ArrayLike,
) -> RetentionCurve:
    """Error of the echoes kept when the lowest quality scores are discarded.

    A higher score means better. All fractions are of ATTEMPTED echoes. Failed and unscored
    echoes cannot be kept, so the curve stops short of 1 when there are any, and
    `retained_fraction` says where.

    Echoes with equal scores are kept or dropped together, because a threshold cannot tell
    them apart. The result therefore does not depend on the order of the echoes, and
    `retained_fraction` can exceed the request.

    Read `swh_bin_retained_fraction` next to the error: if it falls much faster in the rough
    bins, the rule is throwing away rough seas rather than finding bad echoes. Bins are
    [low, high). The score must not be computed from the difference it is judged on.
    """
    diff = _one_dim(diff_cm, "diff_cm")
    score, swh = _one_dim(quality_score, "quality_score"), _one_dim(swh_m, "swh_m")
    edges, wanted = _one_dim(swh_bin_edges_m, "swh_bin_edges_m"), _one_dim(requested_fraction, "f")
    n = diff.size
    if n == 0 or score.size != n or swh.size != n:
        raise ValueError("diff_cm, quality_score and swh_m must have the same non-zero length")
    if edges.size < 2 or not np.all(np.diff(edges) > 0):
        raise ValueError("swh_bin_edges_m must increase and have at least two values")
    if not np.all((wanted > 0) & (wanted <= 1)):
        raise ValueError("requested fractions must be in (0, 1]")

    failed, unscored = np.isnan(diff), ~np.isnan(diff) & np.isnan(score)
    usable = ~failed & ~unscored
    ranked = np.sort(score[usable])[::-1]
    n_bins = edges.size - 1
    bin_of = np.searchsorted(edges, swh, side="right") - 1  # NaN sorts last, so it lands outside
    in_bin = (bin_of >= 0) & (bin_of < n_bins)
    attempted = np.bincount(bin_of[in_bin], minlength=n_bins)

    rows, per_bin = [], []
    for f in wanted:
        k = min(max(int(np.ceil(f * n - 1e-9)), 1), ranked.size)
        threshold = ranked[k - 1] if k else np.nan
        keep = usable & (score >= threshold)
        s = summary(diff[keep], n)
        rows.append((s.valid_fraction, threshold, s.median_cm, s.robust_spread_cm, s.p95_abs_cm))
        kept = np.bincount(bin_of[keep & in_bin], minlength=n_bins)
        per_bin.append(np.where(attempted > 0, kept / np.maximum(attempted, 1), np.nan))
    retained, threshold, med, spread, p95 = np.array(rows).reshape(-1, 5).T
    return RetentionCurve(
        requested_fraction=wanted,
        retained_fraction=retained,
        score_threshold=threshold,
        median_cm=med,
        robust_spread_cm=spread,
        p95_abs_cm=p95,
        swh_bin_edges_m=edges,
        swh_bin_attempted_n=attempted,
        swh_bin_retained_fraction=np.array(per_bin).reshape(-1, n_bins),
        n_attempted=n,
        n_failed=int(np.count_nonzero(failed)),
        n_unscored=int(np.count_nonzero(unscored)),
        n_outside_swh_bins=int(np.count_nonzero(~in_bin)),
    )


# --- how far to trust the bootstrap ----------------------------------------------------------


@dataclass(frozen=True)
class CoverageResult:
    n_passes: int
    pass_effect: str
    bootstrap_coverage: float
    student_t_coverage: float
    n_repeats: int


def simulate_bootstrap_coverage(
    n_passes: int,
    *,
    pass_effect: str = "gaussian",
    n_repeats: int = 4000,
    n_boot: int = 2000,
    n_echoes: int = 200,
    pass_sd_cm: float = 1.0,
    echo_sd_cm: float = 2.0,
    echo_lag1: float = 0.5,
    seed: int = 20261225,
) -> CoverageResult:
    """How often the 95 % interval holds the truth, on invented data with a known truth of 0.

    Each pass has its own offset plus echo noise that is correlated along track, is reduced to
    its median, and goes through cluster_bootstrap_interval itself. "skewed" draws offsets
    from a centred exponential, a stand-in for one pass in a storm among calm ones. The noise
    is set small enough that pass offsets dominate, as they do when a pass has thousands of
    echoes. Student's t on the same pass values is the yardstick: it is close to exact here
    for Gaussian offsets.
    """
    rng = np.random.default_rng([seed, n_passes])
    if pass_effect == "gaussian":
        offset = rng.normal(0.0, pass_sd_cm, (n_repeats, n_passes))
    elif pass_effect == "skewed":
        offset = pass_sd_cm * (rng.exponential(1.0, (n_repeats, n_passes)) - 1.0)
    else:
        raise ValueError("pass_effect must be 'gaussian' or 'skewed'")
    t_factor = stats.t.ppf(0.975, n_passes - 1) / np.sqrt(n_passes)
    hit_boot = hit_t = 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FewClustersWarning)
        for i in range(n_repeats):
            white = rng.normal(0.0, 1.0, (n_passes, n_echoes))
            white[:, 1:] *= np.sqrt(1.0 - echo_lag1**2)  # keeps the variance at 1 throughout
            echoes = echo_sd_cm * signal.lfilter([1.0], [1.0, -echo_lag1], white, axis=1)
            value = np.median(offset[i][:, None] + echoes, axis=1)
            ci = cluster_bootstrap_interval(
                PassLevel(np.arange(n_passes), value), seed=int(rng.integers(2**63)), n_boot=n_boot
            )
            hit_boot += ci.low_cm <= 0.0 <= ci.high_cm
            hit_t += abs(value.mean()) <= t_factor * value.std(ddof=1)
    return CoverageResult(n_passes, pass_effect, hit_boot / n_repeats, hit_t / n_repeats, n_repeats)


def coverage_table() -> str:
    """The Markdown table in docs/METHOD_STATS.md."""
    lines = [
        "| Passes | Pass offsets | Bootstrap coverage | Student t coverage | Repeats |",
        "|---|---|---|---|---|",
    ]
    for effect in ("gaussian", "skewed"):
        for n in (4, 8, 12):
            c = simulate_bootstrap_coverage(n, pass_effect=effect)
            lines.append(
                f"| {n} | {effect} | {c.bootstrap_coverage:.1%} | {c.student_t_coverage:.1%} "
                f"| {c.n_repeats} |"
            )
    return "\n".join(lines)


# --- helpers ---------------------------------------------------------------------------------


def _one_dim(x: ArrayLike, name: str) -> FloatArray:
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if np.any(np.isinf(arr)):
        raise ValueError(f"{name} has infinite values: a failed estimate must be NaN")
    return arr


def _valid(x: ArrayLike) -> FloatArray:
    arr = _one_dim(x, "values")
    return arr[~np.isnan(arr)]


def _segment_id(segments: ArrayLike, n: int) -> IntArray:
    """Segment number of each echo, -1 outside. Segments must be ordered and not overlap."""
    seg = np.asarray(segments)
    if seg.ndim != 2 or seg.shape[1] != 2 or seg.dtype.kind not in "iu":
        raise ValueError("segments must be integer [start, stop) pairs, shape (n, 2)")
    if seg.size:
        flat = seg.ravel()
        if (
            flat[0] < 0
            or flat[-1] > n
            or np.any(seg[:, 1] <= seg[:, 0])
            or np.any(seg[1:, 0] < seg[:-1, 1])
        ):
            raise ValueError("segments overlap, are empty, or do not fit the residuals")
    out = np.full(n, -1, dtype=np.int64)
    for i, (start, stop) in enumerate(seg):
        out[start:stop] = i
    return out


def _within(values: FloatArray, seg: IntArray, lag: int) -> FloatArray:
    """Keep values built from echoes i and i + lag of one segment, without the NaN ones."""
    same = (seg[lag:] == seg[:-lag]) & (seg[lag:] >= 0)
    return values[same & ~np.isnan(values)]


def _check_passes(passes: PassLevel) -> bool:
    if not isinstance(passes, PassLevel):
        raise TypeError(
            "need a PassLevel with one number per pass; an array of echoes would be treated "
            "as independent, which it is not"
        )
    if passes.n_passes < 2:
        raise ValueError("need at least two passes")
    few = passes.n_passes < FEW_PASSES
    if few:
        warnings.warn(
            f"only {passes.n_passes} passes (< {FEW_PASSES}): intervals are too narrow and "
            "p-values coarse, see docs/METHOD_STATS.md",
            FewClustersWarning,
            stacklevel=3,
        )
    return few


def _reducer(name: str) -> Callable:
    try:
        return {"mean": np.mean, "median": np.median}[name]
    except KeyError:
        raise ValueError("reducer must be 'mean' or 'median'") from None


def _chunks(total: int, size: int) -> list[int]:
    return [size] * (total // size) + ([total % size] if total % size else [])


if __name__ == "__main__":
    print(coverage_table())
