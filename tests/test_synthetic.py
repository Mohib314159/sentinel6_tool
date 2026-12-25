"""The synthetic signals themselves: closed forms, edge width, speckle statistics."""

import math

import numpy as np
import pytest
from scipy import stats
from scipy.integrate import quad

from s6retrack import synthetic
from s6retrack.contracts import C_M_PER_S

NS = 1e-9
# Arbitrary round numbers, not Sentinel-6 values.
ARBITRARY = {
    "n_echoes": 4,
    "n_gates": 256,
    "epoch_gate": 100.3,
    "swh_m": 2.0,
    "spacing_s": 1 * NS,
    "looks": 50.0,
    "ptr_sigma_s": 1 * NS,
    "decay_s": 40 * NS,
    "tail_fraction": 0.1,
    "noise_floor": 0.01,
    "seed": 5,
}


@pytest.mark.parametrize("t", [80.0, 97.0, 100.3, 104.0, 130.0, 200.0])
def test_edge_with_decay_is_the_stated_convolution(t):
    epoch, sigma, decay, tail = 100.3, 3.0, 20.0, 0.15

    def integrand(u):
        response = (1 - tail) * math.exp(-u / decay) + tail
        return response * math.exp(-0.5 * ((t - epoch - u) / sigma) ** 2)

    centre = max(0.0, t - epoch)
    pieces = [
        quad(integrand, max(0.0, centre - 40), centre)[0],
        quad(integrand, centre, centre + 40)[0],
    ]
    expected = sum(pieces) / (sigma * math.sqrt(2 * math.pi))
    got = synthetic.erf_edge_decay(t, epoch=epoch, sigma=sigma, decay=decay, tail_fraction=tail)
    assert got == pytest.approx(expected, abs=1e-10)


def test_edge_formula_is_finite_far_from_the_epoch_and_settles_on_the_tail():
    gates = np.array([-1e4, 0.0, 1e4])
    for sigma in (0.05, 3.0, 30.0):
        y = synthetic.erf_edge_decay(gates, epoch=0.0, sigma=sigma, decay=2.0, tail_fraction=0.2)
        assert np.all(np.isfinite(y))
        assert y[0] == 0.0 and y[2] == pytest.approx(0.2)


def test_analytic_shift_is_later_for_positive_values():
    gates = np.arange(200.0)
    pulse = {"centre": 80.0, "sigma": 5.0}
    edge = {"epoch": 80.0, "sigma": 3.0, "decay": 30.0}
    wave = {"frequencies": [0.1], "amplitudes": [1.0], "phases": [0.0]}
    for f, args in (
        (synthetic.gaussian_pulse, pulse),
        (synthetic.erf_edge_decay, edge),
        (synthetic.sinusoid_sum, wave),
    ):
        np.testing.assert_allclose(f(gates + 0.3, 0.3, **args), f(gates, **args), atol=1e-12)
    assert np.argmax(synthetic.gaussian_pulse(gates, 7.0, **pulse)) == 87


def test_sinusoids_at_nyquist_are_refused():
    with pytest.raises(ValueError):
        synthetic.sinusoid_sum(np.arange(5), frequencies=[0.5], amplitudes=[1.0], phases=[0.0])


def test_edge_sigma_relation_by_hand():
    # SWH 4 m: sigma_h = 1 m, two-way delay spread 2 m / c = 6.6713 ns.
    assert synthetic.edge_sigma_s(4.0, 0.0) == pytest.approx(6.6713e-9, rel=1e-4)
    assert synthetic.edge_sigma_s(0.0, 1.5 * NS) == 1.5 * NS
    assert synthetic.edge_sigma_s(4.0, 3 * NS) == pytest.approx(math.hypot(6.67128 * NS, 3 * NS))


@pytest.mark.parametrize("swh", [0.0, 2.0, 8.0])
def test_generated_edge_width_follows_wave_height(swh):
    """With no decay the gate-to-gate rise is the surface height density: measure its spread."""
    _, mean = synthetic.sar_like_echoes(
        **{**ARBITRARY, "swh_m": swh, "decay_s": math.inf, "looks": math.inf}
    )
    rise = np.diff(mean)
    position = np.arange(rise.size) + 0.5
    centre = np.sum(position * rise) / np.sum(rise)
    variance = np.sum((position - centre) ** 2 * rise) / np.sum(rise)
    expected = (1.0**2) + (2 * (swh / 4) / C_M_PER_S / NS) ** 2
    assert centre == pytest.approx(100.3, abs=1e-6)
    # Differences over one gate add the variance of a one-gate box, 1/12.
    assert variance - 1 / 12 == pytest.approx(expected, rel=1e-6)


def test_sampling_looks_and_target_width_must_be_given():
    for name in ("spacing_s", "looks", "ptr_sigma_s"):
        with pytest.raises(TypeError, match=name):
            synthetic.sar_like_echoes(**{k: v for k, v in ARBITRARY.items() if k != name})


def test_generator_is_seeded():
    first, mean = synthetic.sar_like_echoes(**ARBITRARY)
    again, _ = synthetic.sar_like_echoes(**ARBITRARY)
    other, _ = synthetic.sar_like_echoes(**{**ARBITRARY, "seed": 6})
    np.testing.assert_array_equal(first, again)
    assert first.shape == (4, 256) and mean.shape == (256,) and np.all(first > 0)
    assert not np.array_equal(first, other)


@pytest.mark.parametrize("oversampling", [None, 1.0, 2.0, 2.5])
def test_speckle_mean_variance_and_distribution(oversampling):
    looks = 25
    s = synthetic.gamma_speckle(
        4000, 100, looks=looks, oversampling=oversampling, rng=np.random.default_rng(8)
    )
    # At least 4000 * 100 / 2.5 independent values: standard errors 0.0005 and 0.00015.
    assert s.mean() == pytest.approx(1.0, abs=0.0025)
    assert s.var() == pytest.approx(1 / looks, abs=0.00075)
    # One gate per echo is an independent sample. It must be gamma, not just have its moments.
    fit = stats.kstest(s[:, 50], stats.gamma(looks, scale=1 / looks).cdf)
    assert fit.pvalue > 0.01


@pytest.mark.parametrize("oversampling", [1.0, 1.5, 2.0, 2.5])
def test_oversampling_correlates_neighbouring_gates(oversampling):
    s = synthetic.gamma_speckle(
        3000, 100, looks=20, oversampling=oversampling, rng=np.random.default_rng(9)
    )
    s = s - 1.0
    lag1 = np.mean(s[:, 1:] * s[:, :-1]) / np.mean(s**2)
    assert lag1 == pytest.approx(np.sinc(1 / oversampling) ** 2, abs=0.01)


def test_correlated_speckle_needs_whole_looks():
    rng = np.random.default_rng(0)
    assert synthetic.gamma_speckle(2, 5, looks=3.7, rng=rng).shape == (2, 5)
    with pytest.raises(ValueError):
        synthetic.gamma_speckle(2, 5, looks=3.7, oversampling=2.0, rng=rng)
    with pytest.raises(ValueError):
        synthetic.gamma_speckle(2, 5, looks=3, oversampling=0.5, rng=rng)


@pytest.mark.parametrize(("zero_padding", "band_fraction"), [(1, 1.0), (2, 1.0), (2, 0.8)])
def test_delay_before_detection_has_the_right_sign_size_and_mean(zero_padding, band_fraction):
    gate = np.arange(256)
    cells = gate[: 256 // zero_padding] * zero_padding
    profile = synthetic.gaussian_pulse(cells, centre=128.0, sigma=8.0)
    options = {
        "looks": 200,
        "zero_padding": zero_padding,
        "band_fraction": band_fraction,
        "n_echoes": 100,
        "seed": 2,
    }
    before, after = synthetic.detected_pair(profile, 3.0, **options)
    np.testing.assert_allclose(after, np.roll(before, 3, axis=-1), atol=1e-12)
    # Sidelobes of the range response put about a hundredth of the power elsewhere.
    assert before[:, 100:157].sum(axis=-1).mean() == pytest.approx(
        profile.sum() * zero_padding, rel=0.03
    )
    same, still = synthetic.detected_pair(profile, 0.0, **options)
    np.testing.assert_array_equal(same, still)
    np.testing.assert_array_equal(same, before)
