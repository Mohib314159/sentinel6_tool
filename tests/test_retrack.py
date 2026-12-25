"""Retracker rules on echoes whose answer can be worked out by hand.

Gate counts, windows and noise levels here are chosen for the tests. They are not
Sentinel-6 values.
"""

from dataclasses import replace

import numpy as np
import pytest
from scipy.special import erf

from s6retrack.contracts import Flag, RetrackConfig, RetrackResult
from s6retrack.filters import FIVE_GATE, KERNELS, THREE_GATE, rms_width, smooth
from s6retrack.retrack import (
    BATCH_ECHOES,
    edge_fit,
    edge_fit_many,
    noise_level,
    retrack,
    retrack_one,
    split_shift,
)

N = 100
GATES = np.arange(N, dtype=np.float64)
CFG = RetrackConfig(noise_gates=(2, 12), usable_gates=(2, 98))
FIELDS = list(RetrackResult.__dataclass_fields__)

every_kernel = pytest.mark.parametrize("kernel", KERNELS.values(), ids=KERNELS.keys())


def echo(*points, n=N):
    """Echo made of straight lines through (gate, height) points, flat outside them.

    It stands on a floor of 1, because exact zeros at the ends would mean padding. The
    floor cancels in the retracker, so expected values can be worked out from heights.
    """
    where, height = zip(*points, strict=True)
    return 1.0 + np.interp(np.arange(n), where, height)


def simple(height=10.0, foot=30, top=40, end=70):
    """Straight ramp from foot to top, then a straight fall that ends at `end`."""
    return echo((foot, 0), (top, height), (end, 0))


# ------------------------------------------------------------------ position, known answers


def test_linear_ramp_crossing_exactly_on_a_gate():
    # Ramp 1 -> 11 over gates 30..40. Half height is 6, reached at gate 35, a sample.
    r = retrack_one(simple(), CFG)
    assert r["gate"] == 35.0
    assert (r["noise"], r["noise_scatter"], r["peak_gate"], r["peak_power"]) == (1, 0, 40, 11)
    assert (r["threshold_power"], r["edge_width"], r["flags"]) == (6, 5, Flag.OK)


def test_linear_ramp_crossing_between_gates():
    # 0.35 of height 10 is 3.5. The ramp climbs 1 per gate from gate 30.
    assert retrack_one(simple(), replace(CFG, threshold=0.35))["gate"] == pytest.approx(33.5)


@pytest.mark.parametrize("shift", [0.0, 0.1, 0.25, 0.5, 0.77, 0.999])
def test_subgate_shift_of_a_clipped_ramp_is_recovered_exactly(shift):
    # Ramp of length 10 starting at 30 + shift, clipped at 1, so half height is at
    # 35 + shift. Both bracketing samples lie on the straight part: interpolation is exact.
    power = 1 + np.clip((GATES - 30 - shift) / 10, 0, 1) * (GATES < 60)
    assert retrack_one(power, CFG)["gate"] == pytest.approx(35 + shift, abs=1e-12)


@pytest.mark.parametrize("sigma", [2.0, 4.0])
@pytest.mark.parametrize("shift", [0.0, 0.13, 0.5, 0.81])
def test_error_function_edge(sigma, shift):
    """Edge Phi((g - c)/sigma) from 0 to 1, so the half height is at c.

    Straight-line interpolation over one gate errs in power by at most max|f''|/8.
    In the bracket |z| <= 1/sigma, where |f''| = |z| phi(z)/sigma**2 <= phi(0)/sigma**3
    and the slope is at least phi(1/sigma)/sigma. The ratio bounds the position error:
    exp(1/(2 sigma**2)) / (8 sigma**2) gates.
    """
    c = 45 + shift
    power = 1 + 0.5 * (1 + erf((GATES - c) / (sigma * np.sqrt(2)))) * (GATES < 90)
    bound = np.exp(0.5 / sigma**2) / (8 * sigma**2)
    r = retrack_one(power, CFG)
    assert r["flags"] == Flag.OK
    assert abs(r["gate"] - c) <= bound


def test_nearest_gate_rule_and_its_tie():
    # Same ramp, thresholds that cross at 33.3, 33.5 and 33.7. Halfway goes to the later gate.
    for threshold, expected in [(0.33, 33), (0.35, 34), (0.37, 34)]:
        cfg = replace(CFG, threshold=threshold, interpolate=False)
        power = simple(height=100.0)  # 10 per gate, thresholds 33, 35, 37
        assert retrack_one(power, cfg)["gate"] == expected


def test_nearest_gate_changes_only_the_gate():
    power = simple(top=39)
    a = retrack_one(power, CFG)
    b = retrack_one(power, replace(CFG, interpolate=False))
    assert a["gate"] == pytest.approx(34.5)
    assert b["gate"] in (34, 35)
    assert all(a[f] == b[f] for f in FIELDS if f != "gate")


# ------------------------------------------------------------- peak rule and search direction


def test_flat_top_is_dated_by_its_first_gate():
    r = retrack_one(echo((30, 0), (40, 10), (45, 10), (70, 0)), CFG)
    assert (r["peak_gate"], r["gate"], r["flags"]) == (40, 35, Flag.OK)


def test_early_bump_below_the_significance_rule_is_ignored():
    # Bump of 40 against a main peak of 100: below peak_min_fraction = 0.5.
    power = echo((20, 0), (24, 40), (28, 0), (50, 0), (60, 100), (90, 0))
    r = retrack_one(power, CFG)
    assert (r["peak_gate"], r["gate"], r["flags"]) == (60, 55, Flag.OK)


def test_early_genuine_peak_is_taken_even_though_a_later_one_is_higher():
    # Bump of 60 passes. Its own half height, 30, is halfway up its ramp 20..24.
    power = echo((20, 0), (24, 60), (28, 0), (50, 0), (60, 100), (90, 0))
    r = retrack_one(power, CFG)
    assert (r["peak_gate"], r["gate"], r["flags"]) == (24, 22, Flag.MULTI_PEAK)


def test_early_peak_must_also_pass_snr():
    # Noise alternates 9, 11 (scatter just over 1). A bump 4 above the floor passes a 1
    # percent height rule but not SNR 5, so the main peak is taken.
    power = echo((50, 9), (60, 209), (90, 9))
    power[2:12:2], power[3:12:2] = 9, 11
    power[25] = 14
    cfg = replace(CFG, peak_min_fraction=0.01)
    assert retrack_one(power, cfg)["peak_gate"] == 60
    assert retrack_one(power, replace(cfg, peak_min_snr=1.0))["peak_gate"] == 25


def test_rival_fraction_sets_multi_peak():
    power = echo((30, 0), (40, 100), (45, 0), (50, 79), (60, 0))
    assert retrack_one(power, CFG)["flags"] == Flag.OK
    assert retrack_one(power, replace(CFG, rival_fraction=0.79))["flags"] == Flag.MULTI_PEAK


def test_last_upward_crossing_before_the_peak_wins():
    # Up through 50 near gate 25, down to 20 at gate 35, up again to 100 at gate 45.
    # The bump of 45 is below the significance rule; the last crossing is on the 35..45 ramp.
    power = echo((20, 0), (26, 45), (35, 20), (45, 100), (80, 0))
    r = retrack_one(power, CFG)
    assert r["gate"] == pytest.approx(35 + 30 / 8)  # (50 - 20) at 8 per gate


def test_search_runs_backwards_past_an_earlier_crossing():
    # Bump of 60 is significant only if the rule allows it; here it does not (0.7), and it
    # does cross the threshold 50. A forward search would stop on it. Ours must not.
    power = echo((20, 0), (26, 60), (35, 20), (45, 100), (80, 0))
    r = retrack_one(power, replace(CFG, peak_min_fraction=0.7))
    assert r["gate"] == pytest.approx(38.75)
    assert r["flags"] == Flag.OK


def test_dip_above_the_threshold_is_flagged_and_does_not_stop_the_search():
    power = echo((30, 0), (38, 80), (40, 70), (43, 100), (80, 0))
    r = retrack_one(power, replace(CFG, peak_min_fraction=0.9))
    assert (r["gate"], r["flags"]) == (35, Flag.MULTI_PEAK | Flag.NON_MONOTONIC_EDGE)


def test_samples_equal_to_the_threshold_count_as_not_above():
    # Edge pauses at exactly half height on gates 33, 34, 35. The last of them is the answer.
    power = echo((30, 0), (33, 50), (35, 50), (40, 100), (80, 0))
    r = retrack_one(power, CFG)
    assert (r["gate"], r["flags"]) == (35, Flag.OK)


# -------------------------------------------------------------------------------- failures


def failed(power, expected, cfg=CFG):
    r = retrack_one(power, cfg)
    assert np.isnan(r["gate"])
    assert r["flags"] == expected
    return r


def test_missing_and_invalid_samples():
    good = simple()
    for value, expected in [
        (np.nan, Flag.MISSING_SAMPLES),
        (-1e-9, Flag.INVALID_POWER),
        (np.inf, Flag.INVALID_POWER),
        (-np.inf, Flag.INVALID_POWER),
    ]:
        for gate in (0, 35, 99):  # 0 and 99 are outside the usable gates and still count
            bad = good.copy()
            bad[gate] = value
            failed(bad, expected)
    both = good.copy()
    both[5], both[6] = np.nan, -1
    failed(both, Flag.MISSING_SAMPLES | Flag.INVALID_POWER)
    failed(np.zeros(N), Flag.INVALID_POWER)
    failed(np.full(N, np.nan), Flag.MISSING_SAMPLES)


def test_masked_fill_values_are_missing_not_power():
    counts = np.ma.masked_array(simple(end=80).astype(np.int32), mask=GATES == 50)
    failed(counts, Flag.MISSING_SAMPLES)
    assert retrack(counts[None, :], CFG).flags[0] == Flag.MISSING_SAMPLES


@every_kernel
@pytest.mark.parametrize("value", [0.1, 1 / 3, 7e-17, 1e6])
def test_constant_echo_has_no_signal(kernel, value):
    failed(np.full(N, value), Flag.LOW_SNR, replace(CFG, kernel=kernel))


def test_peak_below_the_noise_level():
    failed(echo((12, 5), (13, 1)), Flag.LOW_SNR)


def test_pure_noise_of_many_looks_is_rejected():
    # Mean of 100 looks: a sample beats the mean by 5 sigma with probability of order 1e-6,
    # so among 200 echoes of 300 gates almost none should pass.
    power = np.random.default_rng(4).gamma(100, 1 / 100, (200, 400))
    r = retrack(power, RetrackConfig(noise_gates=(2, 100), usable_gates=(100, 398)))
    assert (r.flags == Flag.LOW_SNR).mean() >= 0.98
    assert np.isnan(r.gate[~r.valid]).all()


def test_snr_five_does_not_reject_single_look_noise():
    """A limit of the rule, kept visible. Single-look noise is exponential: a sample beats
    mean + 5 sigma with probability exp(-6), so the best of 300 does so with probability
    1 - (1 - exp(-6))**300 = 0.52."""
    power = np.random.default_rng(5).exponential(1.0, (2000, 700))
    r = retrack(power, RetrackConfig(noise_gates=(0, 400), usable_gates=(400, 700)))
    passed = (r.flags & np.uint32(Flag.LOW_SNR)) == 0
    assert passed.mean() == pytest.approx(1 - (1 - np.exp(-6)) ** 300, abs=0.05)


def test_echo_still_rising_at_the_window_end():
    r = failed(echo((30, 0), (99, 100)), Flag.EDGE_OF_WINDOW | Flag.NO_PEAK)
    assert r["peak_gate"] == 97  # kept as a diagnostic: last usable gate


def test_flat_top_running_into_the_window_end():
    r = failed(echo((30, 0), (40, 100)), Flag.EDGE_OF_WINDOW | Flag.NO_PEAK)
    assert r["peak_gate"] == 40


def test_window_opening_on_a_falling_echo():
    power = echo((12, 0), (15, 100), (40, 0))
    cfg = replace(CFG, usable_gates=(20, 98))
    failed(power, Flag.EDGE_OF_WINDOW | Flag.NO_PEAK, cfg)
    # A later bump is a peak, but not the first significant maximum. Taking it would
    # report a trailing-edge wiggle as the surface.
    power += echo((50, 0), (55, 90), (60, 0))
    failed(power, Flag.EDGE_OF_WINDOW, cfg)


def test_window_opening_part_way_up_the_edge():
    # Half height is at gate 35.
    failed(simple(), Flag.NO_CROSSING, replace(CFG, usable_gates=(36, 98)))
    failed(simple(), Flag.EDGE_OF_WINDOW, replace(CFG, usable_gates=(35, 98)))
    assert retrack_one(simple(), replace(CFG, usable_gates=(34, 98)))["gate"] == 35


def test_noise_level_by_hand():
    mean, scatter = noise_level(np.array([1.0, 2.0, 3.0, 6.0]))
    assert mean == 3.0
    assert scatter == pytest.approx(np.sqrt((4 + 1 + 0 + 9) / 3))


def test_noise_level_of_a_constant_floor_is_exact():
    # A plain np.mean of 3 or more copies of 0.1 can round to a neighbouring number, which
    # would look like a tiny signal above (or below) the floor.
    for n in range(2, 60):
        assert noise_level(np.full(n, 0.1)) == (0.1, 0.0)


def test_wide_edge_and_noisy_floor_are_warnings():
    r = retrack_one(simple(), replace(CFG, max_edge_gates=4.9))
    assert (r["gate"], r["flags"]) == (35, Flag.WIDE_EDGE)
    power = 1 + simple()
    power[2:12:2], power[3:12:2] = 0.5, 3.5  # mean 2, scatter 1.5*sqrt(10/9) = 1.58
    r = retrack_one(power, CFG)  # peak height 10: SNR 6.3 passes, 0.158 exceeds 0.1
    assert (r["gate"], r["flags"]) == (35, Flag.NOISY_FLOOR)


@pytest.mark.parametrize(
    "change",
    [
        {"noise_gates": (5, 6)},
        {"noise_gates": (-1, 5)},
        {"usable_gates": (2, N + 1)},
        {"usable_gates": (10, 12)},
        {"usable_gates": (1, 90), "kernel": FIVE_GATE},
        {"usable_gates": (2, N), "kernel": THREE_GATE},
        {"threshold": 1.0},
        {"peak_min_fraction": 0.0},
        {"peak_min_snr": -1.0},
        {"kernel": (0.2, 0.5, 0.3)},
    ],
)
def test_impossible_configuration_raises(change):
    cfg = replace(CFG, **change)
    with pytest.raises(ValueError):
        retrack_one(simple(), cfg)
    with pytest.raises(ValueError):
        retrack(simple()[None, :], cfg)


# ------------------------------------------------------------------------------ invariances


def noisy_echoes(rng, count, n=N, looks=50):
    """Gaussian leading edge, exponential tail, floor, multiplied by unit-mean noise."""
    g = np.arange(n)
    centre = rng.uniform(0.35 * n, 0.6 * n, (count, 1))
    rise, decay = rng.uniform(1.5, 10, (count, 1)), rng.uniform(8, 60, (count, 1))
    before = np.exp(-((g - centre) ** 2) / (2 * rise**2))
    after = np.exp(-(g - centre) / decay)
    return (0.03 + np.where(g < centre, before, after)) * rng.gamma(looks, 1 / looks, (count, n))


@every_kernel
@pytest.mark.parametrize("factor", [2.0**-60, 2.0**40, 1e-16, 3.7, 1e9])
def test_scaling_the_echo_changes_only_the_power_outputs(kernel, factor):
    power = noisy_echoes(np.random.default_rng(6), 300)
    cfg = replace(CFG, kernel=kernel)
    a, b = retrack(power, cfg), retrack(power * factor, cfg)
    # Multiplying by a power of two is exact in binary; other factors round.
    tolerance = 0.0 if np.log2(factor).is_integer() else 1e-10
    assert np.array_equal(a.flags, b.flags)
    for f in ("gate", "peak_gate", "edge_width"):
        np.testing.assert_allclose(getattr(b, f), getattr(a, f), rtol=0, atol=tolerance)
    for f in ("noise", "noise_scatter", "peak_power", "threshold_power"):
        np.testing.assert_allclose(getattr(b, f), getattr(a, f) * factor, rtol=1e-11)


@every_kernel
def test_adding_a_floor_shifts_the_power_levels_and_nothing_else(kernel):
    power = noisy_echoes(np.random.default_rng(7), 300)
    cfg = replace(CFG, kernel=kernel)
    a, b = retrack(power, cfg), retrack(power + 5.0, cfg)
    assert np.array_equal(a.flags, b.flags)
    for f in ("gate", "peak_gate", "edge_width", "noise_scatter"):
        np.testing.assert_allclose(getattr(b, f), getattr(a, f), rtol=0, atol=1e-10)
    for f in ("noise", "peak_power", "threshold_power"):
        np.testing.assert_allclose(getattr(b, f), getattr(a, f) + 5.0, rtol=1e-12)


def test_the_exception_to_floor_invariance_is_an_exact_zero():
    # Zero means "not measured" for a whole record and for its ends. Adding a floor
    # turns that into a measurement.
    failed(np.zeros(N), Flag.INVALID_POWER)
    failed(np.zeros(N) + 5.0, Flag.LOW_SNR)
    no_floor = simple() - 1
    failed(no_floor, Flag.NOISE_UNDEFINED | Flag.MISSING_SAMPLES)
    assert retrack_one(no_floor + 5.0, CFG)["gate"] == 35


# ---------------------------------------------------------------------------------- parity


def awkward_echoes(rng):
    """2760 echoes, a third of them built to hit ties, boundaries and bad samples."""
    clean = noisy_echoes(rng, 900, looks=2000)
    noisy = noisy_echoes(rng, 900, looks=8)
    steps = np.round(noisy_echoes(rng, 300) * 8)  # integers: many ties, exact crossings
    ones = rng.integers(0, 3, (100, N)).astype(float)  # almost all ties
    walk = np.abs(np.cumsum(rng.integers(-1, 2, (100, N)), axis=1)) + rng.integers(0, 2, (100, 1))
    ramps = np.array([simple(h, f, f + w, 90) for h, f, w in rng.integers(1, 40, (100, 3))])
    steps[:200] += 1  # the rest keep zeros at the ends, which count as padding
    rising = np.sort(rng.uniform(0, 1, (60, N)), axis=1)
    flat = np.repeat(rng.uniform(0, 1, (40, 1)), N, axis=1)
    bad = noisy_echoes(rng, 200)
    values = [np.nan, -1.0, np.inf, 0.0]
    bad[np.arange(200), rng.integers(0, N, 200)] = np.resize(values, 200)
    bad[:5], bad[5:10] = 0.0, np.nan
    return np.vstack([clean, noisy, steps, ones, walk, ramps, rising, rising[:, ::-1], flat, bad])


PARITY_CONFIGS = [
    CFG,
    replace(CFG, kernel=THREE_GATE),
    replace(CFG, kernel=FIVE_GATE, interpolate=False),
    RetrackConfig((0, 20), (0, N), peak_min_fraction=0.9, peak_min_snr=2.0),
    RetrackConfig((2, 20), (35, 60), THREE_GATE, 0.3, peak_min_fraction=0.2, max_edge_gates=5),
    RetrackConfig((60, 90), (40, 70), interpolate=False, rival_fraction=0.3, peak_min_snr=0.0),
]


def test_fast_and_plain_versions_agree():
    power = awkward_echoes(np.random.default_rng(8))
    assert len(power) >= 2000 and len(power) > 2 * BATCH_ECHOES
    seen = Flag.OK
    for cfg in PARITY_CONFIGS:
        fast = retrack(power, cfg)
        plain = [retrack_one(p, cfg) for p in power]
        for name in FIELDS:
            a, b = getattr(fast, name), np.array([r[name] for r in plain])
            if name == "flags":
                assert np.array_equal(a, b.astype(np.uint32))
            else:
                np.testing.assert_allclose(a, b, rtol=0, atol=1e-9, err_msg=name)
        assert np.array_equal(np.isnan(fast.gate), ~fast.valid)
        seen |= Flag(int(np.bitwise_or.reduce(fast.flags)))
    # The comparison would mean little for a rule that these echoes never trigger.
    assert set(seen) == set(Flag)


def test_array_version_edge_cases():
    empty = retrack(np.empty((0, N)), CFG)
    assert empty.gate.shape == empty.flags.shape == (0,)
    power = np.vstack([simple(), np.zeros(N), simple(foot=40, top=50)])
    before = power.copy()
    r = retrack(power, CFG)
    np.testing.assert_array_equal(r.gate, [35, np.nan, 45])  # order kept, failure kept
    assert np.array_equal(power, before)
    np.testing.assert_array_equal(retrack(np.asfortranarray(power), CFG).gate, r.gate)
    with pytest.raises(ValueError, match="gates"):
        retrack(simple(), CFG)
    with pytest.raises(ValueError, match="one waveform"):
        retrack_one(power, CFG)


# ------------------------------------------------- what smoothing does to the crossing
#
# Derived in docs/METHOD_RETRACKER.md. With v = rms_width**2 (1/2 and 1), smoothing adds
# (v/2) * curvature, and to first order moves the 50 percent crossing by
#     (v/2) * (0.5 * curvature at peak - curvature at crossing) / slope at crossing.

smoothers = pytest.mark.parametrize("kernel", [THREE_GATE, FIVE_GATE], ids=["three", "five"])


def shift(power, kernel, cfg=CFG):
    raw, smoothed = retrack_one(power, cfg), retrack_one(power, replace(cfg, kernel=kernel))
    assert raw["flags"] == smoothed["flags"] == Flag.OK
    return smoothed["gate"] - raw["gate"]


@smoothers
def test_no_shift_on_a_straight_edge_with_a_flat_top(kernel):
    power = echo((30, 0), (43, 13), (55, 13), (70, 0))  # half height at 36.5
    assert shift(power, kernel) == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(("kernel", "expected"), [(THREE_GATE, -1 / 4), (FIVE_GATE, -3 / 8)])
def test_a_sharp_peak_is_lowered_and_the_crossing_comes_earlier(kernel, expected):
    """Triangle of height 1 falling 1/L per gate each side. The second difference at the
    top is -2k/L, so the peak drops by 2*(1/4)/L = 1/(2L) or 2*(4/16 + 2/16)/L = 3/(4L).
    The threshold drops by half of that on an edge of slope 1/L: -1/4 or -3/8 gate."""
    power = echo((25, 0), (45, 1), (65, 0))
    assert shift(power, kernel) == pytest.approx(expected, abs=1e-12)


@smoothers
def test_curvature_at_the_crossing_moves_it_either_way(kernel):
    """Flat top, so only curvature at the crossing acts. u = gate - 30, height 400.

    Hollow edge u**2: samples 196, 225 at u = 14, 15 around the threshold 200. Smoothing
    adds v to both, so the crossing moves by -v/29.
    Domed edge 400 - (20 - u)**2: samples 175, 204 at u = 5, 6. Smoothing subtracts v from
    both, so the crossing moves by +v/29.
    """
    u = np.clip(GATES - 30, 0, 20)
    fall = np.interp(GATES, [60, 80], [1, 0])  # keeps the top off the window end
    v = rms_width(kernel) ** 2
    assert shift(1 + u**2 * fall, kernel) == pytest.approx(-v / 29, abs=1e-12)
    assert shift(1 + (400 - (20 - u) ** 2) * fall, kernel) == pytest.approx(+v / 29, abs=1e-12)


@smoothers
def test_gaussian_pulse_shift_and_its_dependence_on_width(kernel):
    """Variances add, so a pulse of width s becomes sqrt(s**2 + v) and the half-height
    point moves by -sqrt(2 ln 2) * (sqrt(s**2 + v) - s): earlier, and less for wide pulses.
    Our kernels are not Gaussian, which matters at relative order v/s**2 (under 2 percent
    here), so 5 percent is the tolerance."""
    v = rms_width(kernel) ** 2
    moved = {}
    for s in (8.0, 14.0):
        power = 1 + np.exp(-((GATES - 60) ** 2) / (2 * s**2))
        moved[s] = shift(power, kernel)
        assert moved[s] == pytest.approx(
            -np.sqrt(2 * np.log(2)) * (np.hypot(s, v**0.5) - s), rel=0.05
        )
    assert moved[8.0] < moved[14.0] < 0


# ------------------------------------------- the other effect: smoothing picks another peak


@pytest.mark.parametrize(("kernel", "expected"), [(THREE_GATE, -1 / 4), (FIVE_GATE, -3 / 8)])
def test_split_shift_when_only_the_filter_acts(kernel, expected):
    parts = split_shift(echo((25, 0), (45, 1), (65, 0)), replace(CFG, kernel=kernel))
    assert parts["switched"] == 0
    assert parts["filtered"] == parts["total"] == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("top", [(0.7, 1.0, 0.98, 0.96, 0.3), (0.5, 0.96, 0.98, 1.0, 0.7)])
def test_the_same_peak_sampled_one_gate_away_is_not_a_switch(top):
    # A lopsided top: after [1,2,1]/4 its highest sample is one gate later (first case) or
    # one gate earlier (second case). It is still the same peak.
    power = echo((30, 0), *zip(range(40, 45), top, strict=True), (60, 0))
    cfg = replace(CFG, kernel=THREE_GATE)
    moved = retrack_one(power, cfg)["peak_gate"] - retrack_one(power, CFG)["peak_gate"]
    assert abs(moved) == 1
    parts = split_shift(power, cfg)
    assert parts["switched"] == 0 and parts["filtered"] == parts["total"] != 0


def test_split_shift_when_only_the_peak_changes():
    """Ramp of 0.08 per gate from gate 30 to a bump of 0.80 at gate 40, a dip to 0.70, then
    0.90 and a flat top of 1.00 from gate 43.

    Raw: the bump is the first significant peak, half of 0.80 is reached at gate 35.
    Smoothed [1,2,1]/4: gates 40..43 become 0.755, 0.775, 0.875, 0.975, so the bump is gone.
    The flat top keeps height 1.00 and its half, 0.50, is at gate 36.25. That part of the
    ramp is straight, so the filter itself moves nothing: all +1.25 is the change of peak.
    """
    power = echo((30, 0), (40, 0.8), (41, 0.7), (42, 0.9), (43, 1), (55, 1), (75, 0))
    cfg = replace(CFG, kernel=THREE_GATE)
    assert retrack_one(power, CFG)["peak_gate"] == 40
    assert retrack_one(power, cfg)["peak_gate"] == 44  # first gate whose neighbours are both 1
    parts = split_shift(power, cfg)
    assert parts["switched"] == parts["total"] == pytest.approx(1.25, abs=1e-12)
    assert parts["filtered"] == pytest.approx(0, abs=1e-12)


def test_split_shift_of_a_failed_echo_is_nan():
    assert np.isnan(
        list(split_shift(np.full(N, 3.0), replace(CFG, kernel=THREE_GATE)).values())
    ).all()


def test_on_a_wide_noisy_edge_the_two_effects_have_opposite_signs():
    """The prediction "earlier" is for the filter effect. On a wide noisy edge the raw echo
    has bumps, and a permissive rule (0.5) takes the first bump past half height as the
    peak, which dates the echo early. Smoothing removes bumps, a later peak is chosen, and
    the total move is LATER. Demanding the highest sample (1.0) turns the total round."""
    rng = np.random.default_rng(9)
    g = np.arange(256)
    clean = 0.02 + np.where(g < 100, np.exp(-((g - 100) ** 2) / 288), np.exp(-(g - 100) / 60))
    power = clean * rng.gamma(100, 1 / 100, (400, 256))
    mean = {}
    for fraction in (0.5, 1.0):
        cfg = RetrackConfig((2, 40), (2, 254), FIVE_GATE, peak_min_fraction=fraction)
        parts = [split_shift(p, cfg) for p in power]
        total, switched, filtered = (
            np.array([p[key] for p in parts]) for key in ("total", "switched", "filtered")
        )
        assert np.allclose(total, switched + filtered, rtol=0, atol=1e-10)
        smoothed = retrack(power, cfg).gate - retrack(power, replace(cfg, kernel=(1.0,))).gate
        assert np.allclose(total, smoothed, rtol=0, atol=1e-10)
        mean[fraction] = total.mean(), switched.mean(), filtered.mean()
    assert mean[0.5][0] > 1.0 and mean[0.5][1] > 1.0 and mean[0.5][2] < 0
    assert mean[1.0][0] < 0 and mean[1.0][2] < 0


# -------------------------------------------------------- zero padding and a sloping floor


def block_echo():
    """512 gates with signal in 20..263 only and exact zeros elsewhere. The shape was seen in
    a real product file; the powers are made up. Also returns the same echo without padding.
    """
    g = np.arange(512)
    whole = np.interp(g, [0, 90, 110, 200, 511], [1.0, 1.45, 101.0, 11.0, 3.0])
    padded = np.where((g >= 20) & (g < 264), whole, 0.0)
    return padded, whole


@every_kernel
def test_padding_changes_nothing_when_the_windows_avoid_it(kernel):
    padded, whole = block_echo()
    cfg = RetrackConfig((22, 60), (22, 262), kernel)
    a, b = retrack_one(padded, cfg), retrack_one(whole, cfg)
    assert a == b and a["flags"] == Flag.OK
    fast = retrack(padded[None, :], cfg)
    assert (fast.gate[0], fast.flags[0]) == (a["gate"], a["flags"])


@every_kernel
def test_windows_touching_padding_are_flagged_gate_by_gate(kernel):
    padded, _ = block_echo()
    reach = kernel.index(max(kernel))  # 0, 1, 2
    ok = RetrackConfig((20 + reach, 60), (60, 264 - reach), kernel)
    cases = [
        (ok, Flag.OK),
        (replace(ok, noise_gates=(19 + reach, 60)), Flag.NOISE_UNDEFINED),
        (replace(ok, usable_gates=(60, 265 - reach)), Flag.MISSING_SAMPLES),
        (replace(ok, usable_gates=(19 + reach, 260)), Flag.MISSING_SAMPLES),
        (
            replace(ok, noise_gates=(5, 15), usable_gates=(5, 500)),
            Flag.NOISE_UNDEFINED | Flag.MISSING_SAMPLES,
        ),
    ]
    for cfg, expected in cases:
        r = retrack_one(padded, cfg)
        assert r["flags"] == expected
        assert np.isnan(r["gate"]) == (expected != Flag.OK)
        assert retrack(padded[None, :], cfg).flags[0] == expected


def test_zeros_inside_the_signal_are_measurements():
    # Integer products round small powers to 0. That is a low sample, not padding.
    padded, _ = block_echo()
    padded[30] = 0
    cfg = RetrackConfig((22, 60), (22, 262), FIVE_GATE)
    assert retrack_one(padded, cfg)["flags"] == Flag.OK


def test_crossing_moves_with_the_noise_level_as_predicted():
    """threshold T = noise + 0.5*(peak - noise), so dT/dnoise = 0.5, and the crossing moves
    by 0.5 * (change of noise) / (slope of the edge).

    The floor here climbs 0.005 per gate. Moving a noise window of fixed length 30 gates
    later raises its mean by 0.15. The edge climbs 99.55/20 = 4.9775 per gate."""
    padded, _ = block_echo()
    early, late = (
        retrack_one(padded, RetrackConfig(gates, (22, 262))) for gates in ((22, 42), (52, 72))
    )
    assert late["noise"] - early["noise"] == pytest.approx(0.15)
    assert late["gate"] - early["gate"] == pytest.approx(0.5 * 0.15 / 4.9775)


# --------------------------------------------------------------------------------- edge fit


def test_edge_fit_is_exact_on_a_straight_edge():
    power = echo((30, 0), (50, 20), (80, 0))  # 1/20 of the height per gate, half at 40
    r = edge_fit(power, CFG)
    assert r["gate"] == pytest.approx(40, abs=1e-12)
    assert r["slope"] == pytest.approx(1 / 20)
    assert r["rms_residual"] == pytest.approx(0, abs=1e-12)
    assert r["n_fit"] == 13  # heights 4/20 .. 16/20, both ends included


@pytest.mark.parametrize("centre", [45.0, 45.5])
def test_edge_fit_on_an_error_function_is_right_by_symmetry(centre):
    # Samples sit symmetrically about the centre, so the fitted line passes through it.
    power = 1 + 0.5 * (1 + erf((GATES - centre) / (4 * np.sqrt(2)))) * (GATES < 90)
    r = edge_fit(power, CFG)
    assert r["gate"] == pytest.approx(centre, abs=1e-9)
    assert 0 < r["rms_residual"] < 0.05


def test_edge_fit_residual_reports_noise():
    rng = np.random.default_rng(10)
    clean = echo((30, 0), (60, 1), (90, 0))
    noisy = clean + 0.02 * rng.uniform(0, 1, (400, N))
    fits = [edge_fit(p, replace(CFG, peak_min_fraction=0.9)) for p in noisy]
    # Uniform noise of width 0.02 has standard deviation 0.02/sqrt(12) = 0.00577, and the
    # peak height is 1 to within 2 percent.
    typical = np.sqrt(np.mean([f["rms_residual"] ** 2 for f in fits]))
    assert typical == pytest.approx(0.02 / np.sqrt(12), rel=0.05)


def test_edge_fit_failures():
    r = edge_fit(echo((30, 0), (31, 1), (60, 0)), CFG)  # one-gate edge: nothing to fit
    assert np.isnan(r["gate"]) and r["n_fit"] < 3 and r["flags"] == Flag.NO_CROSSING
    # Heights 0, 0.55, 0.65, 0.75, 1: the line through the three middle gates meets 0.5
    # half a gate before the first of them. That would be extrapolation.
    r = edge_fit(echo((30, 0), (31, 0.55), (33, 0.75), (34, 1), (60, 0)), CFG)
    assert np.isnan(r["gate"]) and r["n_fit"] == 3 and r["flags"] == Flag.NO_CROSSING
    r = edge_fit(np.zeros(N), CFG)
    assert np.isnan(r["gate"]) and r["flags"] == Flag.INVALID_POWER
    with pytest.raises(ValueError, match="threshold"):
        edge_fit(simple(), CFG, low=0.6)


def test_edge_fit_uses_the_smoothed_echo():
    power = noisy_echoes(np.random.default_rng(11), 1)[0]
    a = edge_fit(power, replace(CFG, kernel=THREE_GATE, usable_gates=(3, 97)))
    already_smooth = smooth(power, THREE_GATE)[1:-1]  # gate 0 here is gate 1 above
    b = edge_fit(already_smooth, RetrackConfig((1, 11), (2, 96)))
    assert a["gate"] == pytest.approx(b["gate"] + 1, abs=1e-9)


def test_edge_fit_many_equals_edge_fit():
    rng = np.random.default_rng(3)
    gates = np.arange(160)
    centre, width = rng.uniform(40, 120, 400), rng.uniform(0.3, 9, 400)
    edge = 1 / (1 + np.exp(-(gates - centre[:, None]) / width[:, None]))
    w = (0.05 + edge * np.exp(-np.clip(gates - centre[:, None], 0, None) / 40)) * 1000
    w *= rng.gamma(30, 1 / 30, w.shape)
    w[:5] = 0
    w[5:10, 70] = np.nan
    w[:, 150:] = 0
    for kernel in ((1.0,), (0.25, 0.5, 0.25)):
        cfg = RetrackConfig(noise_gates=(3, 15), usable_gates=(3, 145), kernel=kernel)
        many = edge_fit_many(w, cfg)
        one = [edge_fit(row, cfg) for row in w]
        assert {int(r["n_fit"]) for r in one} > {0, 1, 2, 3}  # short and long fits both occur
        for name in ("gate", "slope", "rms_residual"):
            np.testing.assert_allclose(many[name], [r[name] for r in one], rtol=1e-9, atol=1e-9)
        assert many["n_fit"].tolist() == [r["n_fit"] for r in one]
        assert many["flags"].tolist() == [int(r["flags"]) for r in one]
