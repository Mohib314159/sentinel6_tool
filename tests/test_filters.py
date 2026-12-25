"""Smoothing filters: what they leave alone, what they change, and how wide they are."""

import numpy as np
import pytest

from s6retrack.filters import (
    FIVE_GATE,
    IDENTITY,
    KERNELS,
    THREE_GATE,
    check_kernel,
    effective_width,
    half_width,
    padding_to_nan,
    rms_width,
    smooth,
    transfer_function,
)

every_kernel = pytest.mark.parametrize("kernel", KERNELS.values(), ids=KERNELS.keys())


def test_kernels_are_the_stated_binomials():
    assert IDENTITY == (1.0,)
    assert np.array_equal(np.array(THREE_GATE) * 4, [1, 2, 1])
    assert np.array_equal(np.array(FIVE_GATE) * 16, [1, 4, 6, 4, 1])
    # The five-gate kernel is the three-gate kernel applied twice.
    assert np.allclose(np.convolve(THREE_GATE, THREE_GATE), FIVE_GATE, rtol=0, atol=1e-16)


@every_kernel
def test_matches_the_textbook_convolution(kernel):
    x = np.random.default_rng(1).uniform(0, 1, 50)
    h = half_width(kernel)
    y = smooth(x, kernel)
    assert np.allclose(y[h : 50 - h], np.convolve(x, kernel, mode="valid"), rtol=0, atol=1e-15)


@every_kernel
def test_an_impulse_gives_back_the_kernel(kernel):
    x = np.zeros(21)
    x[10] = 1.0
    h = half_width(kernel)
    y = smooth(x, kernel)
    assert np.array_equal(y[10 - h : 11 + h], kernel)
    assert np.nansum(np.abs(y)) == pytest.approx(1.0)


@every_kernel
@pytest.mark.parametrize("value", [0.1, 1 / 3, 7e-17, 12345.678])
def test_constant_comes_out_bit_for_bit_the_same(kernel, value):
    h = half_width(kernel)
    y = smooth(np.full(30, value), kernel)
    assert (y[h : 30 - h] == value).all()


@every_kernel
def test_straight_ramp_is_unchanged_wherever_defined(kernel):
    ramp = 5.0 + 3.0 * np.arange(30)
    h = half_width(kernel)
    assert np.array_equal(smooth(ramp, kernel)[h : 30 - h], ramp[h : 30 - h])


@every_kernel
def test_edge_gates_are_nan_and_nothing_else_is(kernel):
    h = half_width(kernel)
    undefined = np.isnan(smooth(np.ones(12), kernel))
    assert np.flatnonzero(undefined).tolist() == [*range(h), *range(12 - h, 12)]


@pytest.mark.parametrize(("kernel", "error"), [(THREE_GATE, 1 / 3), (FIVE_GATE, 6 / 11)])
def test_why_we_do_not_renormalise_at_the_edge(kernel, error):
    """The rejected rule, evaluated on x[i] = i at gate 0: right-hand half of the kernel
    divided by its own sum. The true value is 0."""
    h = half_width(kernel)
    right_half = np.array(kernel[h:])
    assert np.sum(right_half * np.arange(h + 1)) / right_half.sum() == pytest.approx(error)


@every_kernel
def test_nan_reaches_exactly_the_outputs_that_needed_it(kernel):
    x = np.ones(20)
    x[9] = np.nan
    h = half_width(kernel)
    expected = {*range(h), *range(9 - h, 10 + h), *range(20 - h, 20)}
    assert set(np.flatnonzero(np.isnan(smooth(x, kernel))).tolist()) == expected


@every_kernel
def test_many_echoes_equal_one_at_a_time_and_input_is_not_modified(kernel):
    x = np.random.default_rng(2).uniform(0, 1, (7, 40))
    before = x.copy()
    y = smooth(x, kernel)
    assert np.array_equal(y, np.array([smooth(row, kernel) for row in x]), equal_nan=True)
    assert np.array_equal(x, before)
    assert not np.shares_memory(x, y)


@every_kernel
def test_curvature_of_a_parabola_adds_the_kernel_variance(kernel):
    """For x = i**2 every k-step second difference is 2*k**2, so smoothing adds
    2 * sum over k >= 1 of w[k]*k**2, which is rms_width**2."""
    x = np.arange(30.0) ** 2
    h = half_width(kernel)
    added = (smooth(x, kernel) - x)[h : 30 - h]
    assert np.allclose(added, rms_width(kernel) ** 2, rtol=0, atol=1e-12)


def test_transfer_function_matches_the_closed_forms():
    f = np.linspace(0, 0.5, 101)
    assert np.allclose(transfer_function(IDENTITY, f), 1.0)
    assert np.allclose(transfer_function(THREE_GATE, f), np.cos(np.pi * f) ** 2, atol=1e-15)
    assert np.allclose(transfer_function(FIVE_GATE, f), np.cos(np.pi * f) ** 4, atol=1e-15)


@every_kernel
def test_transfer_function_is_what_happens_to_a_cosine(kernel):
    f, h = 0.13, half_width(kernel)
    x = np.cos(2 * np.pi * f * np.arange(60) + 0.4)
    y = smooth(x, kernel)[h : 60 - h]
    assert np.allclose(y, transfer_function(kernel, f) * x[h : 60 - h], atol=1e-14)


def test_widths():
    assert [rms_width(k) for k in KERNELS.values()] == pytest.approx([0, np.sqrt(0.5), 1])
    assert [effective_width(k) for k in KERNELS.values()] == pytest.approx([1, 8 / 3, 128 / 35])


@every_kernel
def test_effective_width_is_the_white_noise_variance_reduction(kernel):
    x = np.random.default_rng(3).normal(size=(200, 1004))
    h = half_width(kernel)
    y = smooth(x, kernel)[:, h : 1004 - h]
    # 200 000 samples: the variance is known to better than 1 percent, 3 percent is safe.
    assert y.var() * effective_width(kernel) == pytest.approx(1.0, rel=0.03)


@pytest.mark.parametrize(
    ("kernel", "complaint"),
    [
        ((0.5, 0.5), "odd length"),
        ((0.2, 0.5, 0.3), "symmetric"),
        ((1.0, 1.0, 1.0), "sum to 1"),
        ((-0.1, 1.2, -0.1), "non-negative"),
        ((0.0, np.nan, 0.0), "finite"),
        ((), "odd length"),
    ],
)
def test_bad_kernels_are_refused(kernel, complaint):
    with pytest.raises(ValueError, match=complaint):
        check_kernel(kernel)


def test_waveform_shorter_than_the_kernel_is_refused():
    with pytest.raises(ValueError, match="shorter"):
        smooth(np.ones(4), FIVE_GATE)


# Block shape seen in a real product file: 512 gates, signal in 20..263, exact zeros outside.
BLOCK = (np.arange(512) >= 20) & (np.arange(512) < 264)


def test_padding_is_the_zeros_at_the_ends_and_only_those():
    x = np.where(BLOCK, 5.0, 0.0)
    x[100:103] = 0.0  # low samples inside the signal stay
    y = padding_to_nan(np.array([x, np.full(512, 5.0), np.zeros(512)]))
    assert np.array_equal(np.isnan(y[0]), ~BLOCK)
    assert np.array_equal(y[0][BLOCK], x[BLOCK])
    assert (y[1] == 5).all()
    assert (y[2] == 0).all()  # no signal block to find; the retracker rejects this echo
    assert x[0] == 0  # input not modified
    assert np.array_equal(padding_to_nan(x), y[0], equal_nan=True)  # one echo works too


@every_kernel
def test_padding_never_mixes_with_signal(kernel):
    whole = np.random.default_rng(12).uniform(1, 2, 512)
    h = half_width(kernel)
    y = smooth(padding_to_nan(np.where(BLOCK, whole, 0.0)), kernel)
    assert np.flatnonzero(~np.isnan(y)).tolist() == [*range(20 + h, 264 - h)]
    inside = slice(20 + h, 264 - h)
    assert np.array_equal(y[inside], smooth(whole, kernel)[inside])


def test_what_smoothing_the_zeros_would_have_done():
    y = smooth(np.where(BLOCK, 16.0, 0.0), FIVE_GATE)
    assert y[[20, 21, 262, 263]].tolist() == [11, 15, 15, 11]  # a flat 16 bent at both ends
