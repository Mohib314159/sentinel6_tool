import inspect
import re
import warnings
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest
from scipy import signal, stats

from s6retrack import metrics
from s6retrack.match import segments
from s6retrack.metrics import (
    FewClustersWarning,
    PassLevel,
    autocorrelation,
    cluster_bootstrap_interval,
    common_valid,
    effective_sample_size,
    leave_one_pass_out,
    paired_pass_statistic,
    retention_curve,
    robust_spread_cm,
    short_scale_variability,
    sign_flip_test,
    simulate_bootstrap_coverage,
    summary,
)

NAN = float("nan")


def ar1(rng, n, rho, sd):
    white = rng.normal(0.0, 1.0, n)
    white[1:] *= np.sqrt(1.0 - rho**2)
    return sd * signal.lfilter([1.0], [1.0, -rho], white)


def whole(n):
    return np.array([[0, n]])


# --- summary -------------------------------------------------------------------------------


def test_summary_by_hand():
    s = summary([1.0, 2.0, 3.0, 4.0, 100.0, NAN], attempted_n=10)
    assert s.median_cm == 3.0
    assert s.robust_spread_cm == pytest.approx(1.4826)  # deviations 2 1 0 1 97, median 1
    assert s.p95_abs_cm == pytest.approx(80.8)  # 4 + 0.8 * 96
    assert (s.n_valid, s.n_attempted, s.valid_fraction) == (5, 10, 0.5)


def test_p95_uses_absolute_values_and_keeps_bias():
    assert summary([-10.0] * 20, 20).p95_abs_cm == 10.0
    assert summary([-10.0] * 20, 20).median_cm == -10.0


def test_mad_constant_on_gaussian():
    assert metrics.MAD_TO_SIGMA == pytest.approx(1.0 / stats.norm.ppf(0.75), abs=5e-5)
    x = np.random.default_rng(1).normal(5.0, 2.0, 200_000)
    assert robust_spread_cm(x) == pytest.approx(2.0, rel=0.01)


def test_all_failed_and_too_few():
    s = summary([NAN, NAN], 2)
    assert (
        s.valid_fraction == 0.0 and np.isnan([s.median_cm, s.robust_spread_cm, s.p95_abs_cm]).all()
    )
    assert np.isnan(summary([1.0], 1).robust_spread_cm)  # not 0


@pytest.mark.parametrize("diff, attempted", [([1.0, 2.0], 1), ([1.0, NAN], 1), ([], 0)])
def test_attempted_cannot_be_understated(diff, attempted):
    with pytest.raises(ValueError):
        summary(diff, attempted)


def test_infinite_is_not_a_failure_code():
    with pytest.raises(ValueError, match="infinite"):
        summary([1.0, np.inf], 2)


def test_failures_always_lower_the_valid_fraction():
    rng = np.random.default_rng(2)
    for _ in range(50):
        x = rng.normal(size=rng.integers(3, 60))
        fractions = [summary(x, x.size).valid_fraction]
        for i in rng.permutation(x.size):
            x[i] = NAN
            fractions.append(summary(x, x.size).valid_fraction)
        assert fractions[0] == 1.0 and fractions[-1] == 0.0
        assert np.all(np.diff(fractions) < 0)


def test_common_valid():
    mask = common_valid({"a": [1, NAN, 3, 4], "b": [1, 2, NAN, 4]})
    assert mask.tolist() == [True, False, False, True]
    with pytest.raises(ValueError, match="lengths"):
        common_valid({"a": [1.0], "b": [1.0, 2.0]})


# --- short-scale variability ---------------------------------------------------------------


def test_proxy_recovers_sigma_of_white_noise():
    x = np.random.default_rng(4).normal(0.0, 3.0, 100_000)
    v = short_scale_variability(x, whole(x.size))
    assert v.first_difference_cm == pytest.approx(3.0, rel=0.02)
    assert v.second_difference_cm == pytest.approx(3.0, rel=0.02)


@pytest.mark.parametrize("rho", [0.3, 0.6, 0.9])
def test_proxy_underestimates_correlated_noise(rho):
    x = ar1(np.random.default_rng(5), 200_000, rho, 3.0)
    assert np.std(x) == pytest.approx(3.0, rel=0.03)
    v = short_scale_variability(x, whole(x.size))
    assert v.first_difference_cm == pytest.approx(3.0 * np.sqrt(1 - rho), rel=0.02)
    second = np.sqrt((6 - 8 * rho + 2 * rho**2) / 6)
    assert v.second_difference_cm == pytest.approx(3.0 * second, rel=0.02)
    assert v.second_difference_cm < v.first_difference_cm < 0.9 * 3.0


def test_second_difference_exposes_slow_changes():
    n = 20_000
    noise = np.random.default_rng(6).normal(0.0, 1.0, n)
    line = short_scale_variability(noise + 0.5 * np.arange(n), whole(n))
    assert line.first_difference_cm == pytest.approx(1.0, rel=0.03)
    wave = short_scale_variability(noise + 60.0 * np.sin(np.arange(n) / 20), whole(n))
    assert wave.first_difference_cm > 1.5 and wave.second_difference_cm < 1.05


def test_differences_never_cross_a_gap_or_a_failure():
    t = np.r_[0:5, 100:105] * 0.05
    seg = segments(t, 0.05, 0.001)
    x = np.r_[np.zeros(5), np.full(5, 1000.0)]
    v = short_scale_variability(x, seg)
    assert (v.n_first, v.n_second) == (8, 6) and v.first_difference_cm == 0.0
    x[2] = NAN  # echoes 1 and 3 must not become neighbours
    v = short_scale_variability(x, seg)
    assert (v.n_first, v.n_second, v.n_valid, v.n_attempted) == (6, 3, 9, 10)


def test_ignoring_a_failure_would_give_a_different_answer():
    x = np.array([0.0, 1.0, NAN, 7.0, 8.0])
    assert short_scale_variability(x, whole(5)).n_first == 2
    assert np.diff(x[~np.isnan(x)]).tolist() == [1.0, 6.0, 1.0]  # what must not happen


@pytest.mark.parametrize("bad", [[[0, 11]], [[0, 5], [4, 8]], [[3, 3]], [[-1, 4]], [0, 10]])
def test_bad_segments_are_refused(bad):
    with pytest.raises(ValueError, match="segments"):
        short_scale_variability(np.zeros(10), np.array(bad))


def test_autocorrelation_by_hand_and_in_theory():
    r, n = autocorrelation([1.0, -1.0, 1.0, -1.0], whole(4), 2)
    assert r.tolist() == [1.0, -1.0, 1.0] and n.tolist() == [4, 3, 2]
    r, _ = autocorrelation(ar1(np.random.default_rng(7), 200_000, 0.7, 2.0), whole(200_000), 3)
    assert r == pytest.approx([1.0, 0.7, 0.49, 0.343], abs=0.02)


def test_autocorrelation_stays_inside_segments():
    _, n = autocorrelation(np.random.default_rng(8).normal(size=10), [[0, 4], [4, 10]], 5)
    assert n.tolist() == [10, 8, 6, 4, 2, 1]


def test_effective_sample_size():
    rng = np.random.default_rng(9)
    n = 100_000
    e = effective_sample_size(ar1(rng, n, 0.8, 1.0), whole(n), 200)
    assert e.converged and e.n_effective == pytest.approx(n * 0.2 / 1.8, rel=0.15)
    white = effective_sample_size(rng.normal(size=n), whole(n), 200)
    assert 0.9 * n < white.n_effective <= n
    short = effective_sample_size(ar1(rng, n, 0.99, 1.0), whole(n), 5)
    assert not short.converged
    alternating = effective_sample_size(np.tile([1.0, -1.0], 50), whole(100), 5)
    assert alternating.n_effective == 100  # never credited with more than n


# --- the pass is the unit ------------------------------------------------------------------


def quiet(function, *args, **kw):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FewClustersWarning)
        return function(*args, **kw)


def passes(values):
    return PassLevel(np.arange(len(values)), np.asarray(values, dtype=float))


def test_paired_statistic_uses_common_echoes_only():
    a = [1.0, 2.0, 9.0, 5.0, 5.0, NAN]
    b = [0.0, 1.0, NAN, 1.0, 3.0, 2.0]
    p = paired_pass_statistic(a, b, [7, 7, 7, 3, 3, 3], statistic=metrics.median_cm)
    assert p.pass_ids.tolist() == [3, 7]
    assert p.a_cm.tolist() == [5.0, 1.5] and p.b_cm.tolist() == [2.0, 0.5]
    assert p.difference().values_cm.tolist() == [3.0, 1.0]
    assert p.n_common.tolist() == [2, 2] and p.n_attempted.tolist() == [3, 3]


def test_pass_without_common_echoes_is_not_dropped_silently():
    p = paired_pass_statistic([1.0, 2.0, 1.0], [1.0, 1.0, NAN], [1, 1, 2], metrics.median_cm)
    with pytest.raises(ValueError, match=r"\[2\]"):
        p.difference()


@pytest.mark.parametrize(
    "function",
    [lambda x: cluster_bootstrap_interval(x, seed=1), sign_flip_test, leave_one_pass_out],
)
def test_echoes_are_refused_and_few_passes_warn(function):
    with pytest.raises(TypeError, match="PassLevel"):
        function(np.random.default_rng(0).normal(size=5000))
    with pytest.warns(FewClustersWarning, match="only 9 passes"):
        assert function(passes(np.arange(9.0))).few_clusters
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert not function(passes(np.arange(10.0))).few_clusters
    with pytest.raises(ValueError, match="two passes"):
        function(passes([1.0]))


def test_repeated_pass_is_refused():
    with pytest.raises(ValueError, match="twice"):
        PassLevel(np.array([1, 1, 2]), np.array([0.1, 0.2, 0.3]))


def test_no_interval_or_p_value_can_be_built_from_echoes():
    """Every result type with an interval or p-value comes from a function that needs PassLevel."""
    guarded = set()
    for name, f in inspect.getmembers(metrics, inspect.isfunction):
        returned = {str(inspect.signature(f).return_annotation).split(".")[-1]}
        if returned & {"BootstrapInterval", "SignFlipTest", "StudentInterval", "RatioInterval"}:
            guarded.add(name)
            assert next(iter(inspect.signature(f).parameters.values())).annotation == "PassLevel"
    assert guarded == {
        "cluster_bootstrap_interval",
        "ratio_of_means",
        "sign_flip_test",
        "student_t_interval",
    }
    for name, c in inspect.getmembers(metrics, inspect.isclass):
        names = {f.name for f in fields(c)} if hasattr(c, "__dataclass_fields__") else set()
        if names & {"p_value", "low_cm", "high_cm"}:
            assert name in {"BootstrapInterval", "SignFlipTest", "StudentInterval"}


def test_bootstrap_interval():
    x = passes([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    ci = cluster_bootstrap_interval(x, seed=1)
    assert ci.estimate_cm == 5.5
    # normal approximation: 5.5 -+ 1.96 * sqrt(8.25 / 10) = 3.72 .. 7.28
    assert (ci.low_cm, ci.high_cm) == (pytest.approx(3.72, abs=0.1), pytest.approx(7.28, abs=0.1))
    assert ci == cluster_bootstrap_interval(x, seed=1)
    constant = cluster_bootstrap_interval(passes([2.0] * 12), seed=1)
    assert constant.low_cm == constant.high_cm == 2.0


def test_bootstrap_ignores_how_many_echoes_a_pass_has():
    """Copying every echo 10 times adds no information and must not shrink the interval."""
    rng = np.random.default_rng(10)
    a, b, ids = rng.normal(size=600), rng.normal(size=600), np.repeat(np.arange(12), 50)
    widths = []
    for k in (1, 10):
        p = paired_pass_statistic(
            np.repeat(a, k), np.repeat(b, k), np.repeat(ids, k), metrics.median_cm
        )
        ci = cluster_bootstrap_interval(p.difference(), seed=2)
        widths.append(ci.high_cm - ci.low_cm)
    assert widths[0] == widths[1]


def test_sign_flip_by_hand():
    # sums over all signs of 1, 2, 4: |7| twice, |5| twice, |3| twice, |1| twice
    assert quiet(sign_flip_test, passes([1.0, 2.0, 4.0])).p_value == 2 / 8
    assert quiet(sign_flip_test, passes([-1.0, 2.0, 4.0])).p_value == 4 / 8
    assert quiet(sign_flip_test, passes([1.0, 2.0, -4.0])).p_value == 8 / 8
    assert quiet(sign_flip_test, passes([0.1, 0.1, 0.1])).p_value == 2 / 8  # ties with rounding
    assert quiet(sign_flip_test, passes([0.0, 0.0])).p_value == 1.0


def test_sign_flip_counts_ties_despite_rounding():
    """Sums that are equal on paper differ in the last bit. Integers give the true count."""
    rng = np.random.default_rng(15)
    signs = 1 - 2 * ((np.arange(2**8)[:, None] >> np.arange(8)) & 1)
    for k in rng.integers(-9, 10, size=(200, 8)):
        true_count = np.count_nonzero(np.abs(signs @ k) >= abs(k.sum()))
        assert quiet(sign_flip_test, passes(k * 0.1)).p_value == true_count / 2**8


def test_sign_flip_floor():
    """With five passes or fewer, p < 0.05 cannot happen however clear the effect is."""
    for n, floor in ((4, 0.125), (5, 0.0625), (6, 0.03125)):
        t = quiet(sign_flip_test, passes(np.arange(1.0, n + 1)))
        assert t.p_value == t.smallest_possible_p == floor and t.exact


def test_sign_flip_is_two_sided_and_switches_to_sampling():
    x = np.random.default_rng(11).normal(0.4, 1.0, 16)
    exact = sign_flip_test(passes(x))
    assert exact.exact and exact.n_sign_patterns == 65536
    assert exact.p_value == sign_flip_test(passes(-x)).p_value
    padded = sign_flip_test(passes(np.r_[x, 0.0]), seed=1)  # a zero changes no sum
    assert not padded.exact and padded.p_value == pytest.approx(exact.p_value, abs=0.01)
    assert sign_flip_test(passes(np.full(40, 5.0))).p_value > 0  # sampled p is never zero


def test_sign_flip_false_alarm_rate():
    rng = np.random.default_rng(12)
    p = np.array([quiet(sign_flip_test, passes(x)).p_value for x in rng.normal(size=(2000, 8))])
    # exact test: P(p <= k/256) is k/256 for even k; 12/256 = 4.7 %, four sigma is 1.9 points
    assert np.mean(p <= 12 / 256) == pytest.approx(12 / 256, abs=0.019)


def test_leave_one_out():
    r = quiet(leave_one_pass_out, PassLevel(np.array([10, 20, 30]), np.array([1.0, -1.0, 6.0])))
    assert (r.estimate_cm, r.min_cm, r.max_cm) == (2.0, 0.0, 3.5)
    assert (r.pass_id_giving_min, r.pass_id_giving_max, r.sign_changes) == (30, 20, True)
    assert not quiet(leave_one_pass_out, passes([1.0, 2.0, 3.0])).sign_changes


# --- coverage ------------------------------------------------------------------------------


def documented_coverage():
    """{(passes, offsets): (bootstrap %, Student t %, repeats)}, as printed in the document."""
    text = (Path(__file__).parents[1] / "docs" / "METHOD_STATS.md").read_text()
    row = r"^\| (\d+) \| (gaussian|skewed) \| ([\d.]+)% \| ([\d.]+)% \| (\d+) \|$"
    rows = re.findall(row, text, flags=re.MULTILINE)
    return {(int(n), kind): (boot, t, int(repeats)) for n, kind, boot, t, repeats in rows}


@pytest.mark.parametrize("n", [4, 8, 12])
@pytest.mark.parametrize("kind", ["gaussian", "skewed"])
def test_documented_coverage_is_what_the_code_prints(n, kind):
    c = simulate_bootstrap_coverage(n, pass_effect=kind)
    printed = (f"{100 * c.bootstrap_coverage:.1f}", f"{100 * c.student_t_coverage:.1f}")
    assert (*printed, c.n_repeats) == documented_coverage()[n, kind]


@pytest.mark.parametrize("n", [4, 8, 12])
@pytest.mark.parametrize("kind", ["gaussian", "skewed"])
def test_documented_coverage_agrees_with_a_fresh_run(n, kind):
    boot, t, repeats = documented_coverage()[n, kind]
    c = simulate_bootstrap_coverage(n, pass_effect=kind, n_repeats=400, n_boot=1000, seed=99)
    for percent, fresh in ((boot, c.bootstrap_coverage), (t, c.student_t_coverage)):
        documented = float(percent) / 100
        error = np.sqrt(documented * (1 - documented) * (1 / 400 + 1 / repeats))
        assert abs(documented - fresh) < 4 * error


def test_coverage_is_below_nominal_and_improves_with_passes():
    table = documented_coverage()
    for kind in ("gaussian", "skewed"):
        c = [float(table[n, kind][0]) for n in (4, 8, 12)]
        assert c[0] < c[1] < c[2] < 95


# --- retention -----------------------------------------------------------------------------


def test_retention_by_hand():
    diff = [1.0, -2.0, 3.0, 40.0, NAN, 5.0]
    score = [0.9, 0.8, 0.7, 0.1, 1.0, NAN]
    swh = [1.0, 1.5, 3.0, 3.5, 3.0, 1.0]
    r = retention_curve(diff, score, swh, [0.0, 2.0, 4.0], [0.5, 1.0])
    assert r.retained_fraction == pytest.approx([3 / 6, 4 / 6])  # 1.0 cannot be reached
    assert r.score_threshold.tolist() == [0.7, 0.1]
    assert r.median_cm.tolist() == [1.0, 2.0]
    assert r.p95_abs_cm[0] == pytest.approx(2.9)
    assert r.swh_bin_attempted_n.tolist() == [3, 3]
    assert r.swh_bin_retained_fraction == pytest.approx(np.array([[2, 1], [2, 2]]) / 3)
    assert (r.n_attempted, r.n_failed, r.n_unscored, r.n_outside_swh_bins) == (6, 1, 1, 0)


def test_ties_are_kept_together_whatever_the_order():
    rng = np.random.default_rng(13)
    diff, score, swh = rng.normal(size=300), rng.integers(0, 5, 300) / 4, rng.uniform(0, 8, 300)
    args = ([0.0, 2.0, 4.0, 8.0], [0.1, 0.3, 0.5, 0.9])
    first = retention_curve(diff, score, swh, *args)
    order = rng.permutation(300)
    second = retention_curve(diff[order], score[order], swh[order], *args)
    for f in fields(first):
        assert np.array_equal(getattr(first, f.name), getattr(second, f.name))
    assert np.all(first.retained_fraction >= first.requested_fraction)
    same = retention_curve(diff, np.ones(300), swh, *args)
    assert same.retained_fraction.tolist() == [1.0] * 4  # a constant score ranks nothing


def test_discarding_rough_seas_is_visible():
    """A 'quality' score that is only wave height improves the error by emptying one bin."""
    rng = np.random.default_rng(14)
    n = 20_000
    swh = rng.uniform(0.0, 8.0, n)
    diff = rng.normal(0.0, 1.0 + swh)
    edges, f = [0.0, 4.0, 8.0], [0.5, 1.0]
    fake = retention_curve(diff, -swh, swh, edges, f)
    useful = retention_curve(diff, -np.abs(diff / (1 + swh)), swh, edges, f)
    assert fake.robust_spread_cm[0] < 0.7 * fake.robust_spread_cm[1]
    assert fake.swh_bin_retained_fraction[0] == pytest.approx([1.0, 0.0], abs=0.03)
    assert useful.swh_bin_retained_fraction[0] == pytest.approx([0.5, 0.5], abs=0.03)


def test_echoes_without_a_wave_height_bin_are_counted():
    r = retention_curve([1.0, 2.0, 3.0], [1, 1, 1], [1.0, NAN, 9.0], [0.0, 2.0, 4.0], [1.0])
    assert r.n_outside_swh_bins == 2 and r.swh_bin_attempted_n.tolist() == [1, 0]
    assert r.retained_fraction.tolist() == [1.0]
    assert np.isnan(r.swh_bin_retained_fraction[0, 1])  # an empty bin is not 0 % retained


def test_retention_with_nothing_valid():
    r = retention_curve([NAN, NAN], [1.0, 1.0], [1.0, 1.0], [0.0, 2.0], [0.5])
    assert r.retained_fraction.tolist() == [0.0] and np.isnan(r.robust_spread_cm[0])


def test_student_interval_matches_scipy_and_a_hand_case():
    # values 1, 2, 3: mean 2, sd 1, t(0.975, 2) = 4.302653, half width 4.302653 / sqrt(3)
    s = metrics.student_t_interval(PassLevel(np.arange(3), np.array([1.0, 2.0, 3.0])))
    assert s.estimate == 2.0
    assert s.high - 2.0 == pytest.approx(4.302652729911275 / np.sqrt(3))
    x = np.random.default_rng(1).normal(0.4, 1, 12)
    s = metrics.student_t_interval(PassLevel(np.arange(12), x))
    reference = stats.ttest_1samp(x, 0.0)
    assert s.p_value == pytest.approx(reference.pvalue)
    assert (s.low, s.high) == pytest.approx(tuple(reference.confidence_interval(0.95)))


def test_student_interval_refuses_echoes():
    with pytest.raises(TypeError):
        metrics.student_t_interval(np.arange(10.0))


def test_holm_hand_case():
    # sorted 0.01, 0.02, 0.03, 0.04 times 4, 3, 2, 1 -> 0.04, 0.06, 0.06, 0.04, then never down
    p = metrics.holm({"d": 0.04, "a": 0.01, "c": 0.03, "b": 0.02})
    assert p == pytest.approx({"a": 0.04, "b": 0.06, "c": 0.06, "d": 0.06})


def test_ratio_interval_holds_exactly_the_ratios_that_a_t_test_accepts():
    rng = np.random.default_rng(3)
    bottom = rng.normal(2.0, 0.3, 9)
    top = 0.9 * bottom + rng.normal(0, 0.2, 9)
    r = metrics.ratio_of_means(passes(top), passes(bottom))
    assert r.defined and r.low < r.value < r.high
    for x, inside in ((r.low - 1e-3, False), (r.low + 1e-3, True), (r.high + 1e-3, False)):
        p = metrics.student_t_interval(passes(top - x * bottom)).p_value
        assert (p > 0.05) == inside


@pytest.mark.parametrize("bottom", [[-1.0, 1.0, -0.5, 0.6, 0.1], [-2.0, -2.1, -1.9, -2.0, -2.2]])
def test_ratio_without_a_clearly_positive_bottom_is_undefined(bottom):
    r = metrics.ratio_of_means(passes([1.0, 1.1, 0.9, 1.0, 1.2]), passes(bottom))
    assert not r.defined and np.isnan([r.value, r.low, r.high]).all()
    assert r.n_passes == 5  # nobody was left out to rescue it
