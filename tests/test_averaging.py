import numpy as np
import pytest

from s6retrack.averaging import (
    ar1,
    ar1_covariance,
    ar1_scatter_of_mean,
    autocovariance,
    averaging_curve,
    block_means,
    expected_after_line,
    expected_shrink,
    pair_weights,
    remove_line,
    unrelated_shrink,
    variance_of_mean,
    window_rows,
)


def test_formula_by_hand():
    # n = 3, g = (4, 2, 1): (3*4 + 2*(2*2 + 1*1)) / 9 = 22 / 9
    assert variance_of_mean(np.array([4.0, 2.0, 1.0]), 3) == pytest.approx(22 / 9)


def test_formula_is_the_full_covariance_matrix_summed():
    g = np.array([5.0, 1.0, -0.5, 0.25, 0.1])
    lag = np.abs(np.arange(5)[:, None] - np.arange(5))
    assert variance_of_mean(g, 5) == pytest.approx(g[lag].sum() / 25)


def test_formula_equals_closed_form_for_ar1():
    for phi in (-0.4, 0.0, 0.1, 0.8):
        for n in (1, 2, 16):
            exact = ar1_scatter_of_mean(phi, 3.0, n)
            assert np.sqrt(variance_of_mean(9 * phi ** np.arange(n), n)) == pytest.approx(exact)


def test_independent_noise_scales_with_root_n():
    v = ar1(4000, 64, 0.0, 2.0, 1)  # no line removed here, so the plain rule applies
    c = averaging_curve(v, [1, 4, 16])
    np.testing.assert_allclose(c["measured"], [2.0, 1.0, 0.5], rtol=0.02)


def test_correlated_noise_does_not():
    phi, n = 0.6, [1, 4, 16]
    c = averaging_curve(ar1(4000, 64, phi, 2.0, 2), n)
    exact = [ar1_scatter_of_mean(phi, 2.0, k) for k in n]
    np.testing.assert_allclose(c["measured"], exact, rtol=0.03)
    np.testing.assert_allclose(c["correlated"], exact, rtol=0.03)
    assert c["measured"][2] > 1.7 * c["independent"][2]  # the independent rule is far off


def test_windows_never_cross_a_gap():
    rows = window_rows(np.array([[0, 9], [9, 12], [12, 20]]), 4)
    assert rows[:, 0].tolist() == [0, 4, 12, 16]
    assert window_rows(np.array([[0, 3]]), 4).shape == (0, 4)


def test_line_is_removed_and_gaps_survive():
    v = np.tile(3 + 0.5 * np.arange(10.0), (2, 1))
    v[1, 4] = np.nan
    out = remove_line(v)
    assert np.nanmax(np.abs(out)) < 1e-12
    assert np.isnan(out[1, 4]) and np.isnan(out).sum() == 1


@pytest.mark.parametrize("phi", [0.0, 0.6])
def test_line_removal_is_accounted_for(phi):
    """Measured scatter against the exact answer from the covariance matrix."""
    n = [1, 4, 16, 32]
    c = averaging_curve(remove_line(ar1(3000, 256, phi, 1.0, 3)), n)
    exact = [expected_after_line(ar1_covariance(phi, 1.0, 256), k) for k in n]
    np.testing.assert_allclose(c["measured"], exact, rtol=0.02)
    np.testing.assert_allclose(c["correlated"], exact, rtol=0.03)
    if phi == 0:
        np.testing.assert_allclose(c["independent"], exact, rtol=0.01)
    else:
        assert c["independent"][2] < 0.6 * exact[2]


def test_missing_values():
    v = np.array([[1.0, np.nan, 3.0, 5.0, np.nan, np.nan, np.nan, 2.0]])
    means = block_means(v, 4)
    assert means[0, 0] == 3.0  # three of four present
    assert np.isnan(means[0, 1])  # one of four is not enough
    assert autocovariance(v, 1)[1] == 15.0  # the only complete neighbouring pair is 3 * 5


def gappy(windows: int, length: int, seed: int) -> np.ndarray:
    """Which values are there: about 5% missing, singly and in runs."""
    rng = np.random.default_rng(seed)
    ok = rng.random((windows, length)) > 0.03
    for w, start in enumerate(rng.integers(0, length - 5, windows)):
        ok[w, start : start + 5] = False
    return ok


def test_complete_windows_give_the_textbook_factors():
    ok = np.ones((2, 256), dtype=bool)
    np.testing.assert_allclose(pair_weights(ok, 4), [1 / 4, 6 / 16, 4 / 16, 2 / 16])
    for n in (1, 4, 16, 32):
        remainder = (n**2 - 1) / (256 * (256**2 - 1))
        by_hand = (1 / n - 2 / 256 + remainder) / (1 - 2 / 256)
        assert unrelated_shrink(ok, n) == pytest.approx(by_hand, rel=1e-12)
        top, base = expected_shrink(np.eye(256), n)
        assert top == pytest.approx(base, rel=1e-12)  # exact, not only close


def test_missing_values_enter_both_predictions_exactly():
    """Against the covariance matrices written out for each window, with its own gaps."""
    ok, n = gappy(6, 64, 5), 16
    g = 0.7 ** np.arange(n)
    white, single, related = [], [], []
    for mask in ok:
        t = np.flatnonzero(mask).astype(float)
        line = np.column_stack([np.ones(t.size), t])
        residual = np.eye(t.size) - line @ np.linalg.solve(line.T @ line, line.T)
        single.extend(np.diag(residual))
        for start in range(0, 64, n):
            block = (t >= start) & (t < start + n)
            if block.sum() < 12:
                continue
            white.append(residual[np.ix_(block, block)].mean())
            lag = np.abs(t[block][:, None] - t[block]).astype(int)
            related.append(g[lag].mean())
    assert unrelated_shrink(ok, n) == pytest.approx(np.mean(white) / np.mean(single), rel=1e-12)
    assert pair_weights(ok, n) @ g == pytest.approx(np.mean(related), rel=1e-12)


def test_blocks_with_gaps_scatter_more_than_the_fixed_n_formula_says():
    x = np.random.default_rng(6).normal(0, 5, (6000, 256))
    ok, n = gappy(6000, 256, 7), 16
    c = averaging_curve(remove_line(np.where(ok, x, np.nan)), [1, n])
    fixed_n = c["independent"][0] * np.sqrt((1 / n - 2 / 256) / (1 - 2 / 256))
    assert c["independent"][1] == pytest.approx(c["measured"][1], rel=0.01)
    assert fixed_n < 0.99 * c["measured"][1]
    assert 0.93 < c["filled"][1] < 0.97
