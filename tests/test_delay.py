"""The delay engine against signals whose shifted form is known without interpolating."""

from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from scipy.interpolate import CubicSpline

from s6retrack import delay as engine
from s6retrack import synthetic
from s6retrack.delay import (
    DEFAULT_CONTAMINATION_TOL,
    artefact_report,
    delay,
    delay_crosscheck,
    edge_contamination,
    extend,
    recorded_block,
    sampling_diagnostic,
    shift_periodic,
)

SWEEP = [-1.0, -0.5, -0.25, -0.1, 0.0, 0.1, 0.25, 0.5, 1.0]
FRACTIONS = [-0.5, -0.25, -0.1, 0.1, 0.25, 0.5]

# The recorded block seen in ocean echoes of an S6A L1B HR file (baseline F06): 512 gates,
# non-zero from 20 to 263 inclusive. Everything else about the echoes below is made up.
N_GATES, BLOCK, USABLE = 512, (20, 264), slice(40, 224)
OPTIONS = {"block": BLOCK, "pad": 122, "edge": "hold"}
ECHO = {"epoch": 100.3, "sigma": 3.0, "decay": 40.0, "tail_fraction": 0.07}


def smooth_echo(shift: float = 0.0) -> np.ndarray:
    return 0.01 + synthetic.erf_edge_decay(np.arange(N_GATES), shift, **ECHO)


def in_block(x: np.ndarray) -> np.ndarray:
    out = np.zeros_like(x)
    out[..., slice(*BLOCK)] = x[..., slice(*BLOCK)]
    return out


@lru_cache(maxsize=32)
def noisy_pair(
    delta: float, *, zero_padding: int = 2, band_fraction: float = 0.8, n_echoes: int = 40
) -> tuple[np.ndarray, np.ndarray]:
    """Long periodic noisy echoes and their exact delayed versions. The window starts at 768."""
    cells = np.arange(2048 // zero_padding) * float(zero_padding) - 768
    pair = synthetic.detected_pair(
        0.01 + synthetic.erf_edge_decay(cells, **ECHO),
        delta,
        looks=50,
        zero_padding=zero_padding,
        band_fraction=band_fraction,
        n_echoes=n_echoes,
        seed=11,
    )
    for x in pair:
        x.flags.writeable = False  # shared between tests
    return pair


def window(long: np.ndarray) -> np.ndarray:
    return long[:, 768 : 768 + N_GATES]


def crossing(x: np.ndarray, level: float) -> float:
    """First upward crossing of a fixed level, from a cubic spline (not from the engine)."""
    spline = CubicSpline(np.arange(x.size), x)
    roots = spline.solve(level, extrapolate=False)
    return float(roots[spline(roots, 1) > 0][0])


# --- closed forms ----------------------------------------------------------------------


@pytest.mark.parametrize("delta", SWEEP)
@pytest.mark.parametrize("n", [255, 256])
def test_periodic_sinusoids_shift_exactly(delta, n):
    signal = {
        "frequencies": np.array([0, 3, 40, 101, 126]) / n,
        "amplitudes": [2.0, 1.0, 0.7, 0.5, 0.3],
        "phases": [0.0, 0.3, 1.1, 2.0, -0.4],
    }
    gates = np.arange(n)
    moved = shift_periodic(synthetic.sinusoid_sum(gates, **signal), delta)
    assert np.max(np.abs(moved - synthetic.sinusoid_sum(gates, delta, **signal))) < 1e-12


@pytest.mark.parametrize("delta", SWEEP)
def test_unbounded_sinusoids_stay_within_the_contamination_estimate(delta):
    """These do not stop at the ends of the window, so what lies beyond matters most.

    The estimate treats their wiggle as speckle and is far above the real error: for the
    larger delays it masks every gate. It must never be below the real error.
    """
    signal = {
        "frequencies": [0.0, 0.0137, 0.11, 0.27, 0.36],
        "amplitudes": [1.0, 0.5, 0.05, 0.05, 0.05],
        "phases": [0.0, 0.3, 1.1, 2.0, -0.4],
    }
    gates = np.arange(N_GATES)
    x = synthetic.sinusoid_sum(gates, **signal)
    moved, valid = delay(x, delta, block=(0, N_GATES), pad=256, edge="hold")
    error = np.abs(moved - synthetic.sinusoid_sum(gates, delta, **signal))
    peak = np.max(np.abs(x))
    assert np.all(error <= edge_contamination(x, delta) + 1e-12)
    assert np.all(error[valid] <= DEFAULT_CONTAMINATION_TOL * peak)
    assert np.max(error[128:-128]) < 1e-4 * peak


@pytest.mark.parametrize("delta", SWEEP)
def test_gaussian_pulse_matches_closed_form(delta):
    gates = np.arange(256)
    pulse = {"centre": 100.2, "sigma": 4.0}
    moved, valid = delay(
        synthetic.gaussian_pulse(gates, **pulse), delta, block=(0, 256), pad=64, edge="hold"
    )
    assert np.max(np.abs(moved - synthetic.gaussian_pulse(gates, delta, **pulse))) < 1e-12
    assert valid[1:-1].all()


@pytest.mark.parametrize("edge", ["hold", "reflect"])
@pytest.mark.parametrize("delta", SWEEP)
def test_error_function_echo_matches_closed_form(delta, edge):
    echo = in_block(smooth_echo())
    moved, _ = delay(echo, delta, block=BLOCK, pad=122, edge=edge)
    # 1e-5 of the peak is about 1e-4 gate on this leading edge.
    assert np.max(np.abs(moved - smooth_echo(delta))[USABLE]) < 1e-5 * echo.max()


def test_zero_delay_returns_the_input():
    echo = in_block(window(noisy_pair(0.0)[0]))
    moved, valid = delay(echo, 0.0, **OPTIONS)
    assert np.max(np.abs(moved - echo)) < 1e-14 * echo.max()
    assert valid[:, slice(*BLOCK)].all()


# --- sign ------------------------------------------------------------------------------


@pytest.mark.parametrize("delta", [0.1, 0.25, 0.5, 1.0])
def test_positive_delta_is_later_and_reversal_negates(delta):
    echo = in_block(smooth_echo())
    level = 0.45
    start = crossing(echo, level)
    later = crossing(delay(echo, delta, **OPTIONS)[0], level) - start
    earlier = crossing(delay(echo, -delta, **OPTIONS)[0], level) - start
    assert later > 0 > earlier
    assert later == pytest.approx(delta, abs=1e-3)
    assert earlier == pytest.approx(-later, abs=1e-3)


def test_centroid_moves_by_delta_in_both_implementations():
    gates = np.arange(256)
    pulse = synthetic.gaussian_pulse(gates, centre=128.0, sigma=5.0)

    def moved_by(x):
        return np.sum(gates * x) / np.sum(x) - 128.0

    main, _ = delay(pulse, 0.25, block=(0, 256), pad=64, edge="hold")
    assert moved_by(main) == pytest.approx(0.25, abs=1e-12)
    # The finite kernel of the cross-check is off by 3e-5 gate at its default size. That is
    # its own limit and not a disagreement: a longer, more tapered kernel converges.
    default = np.nan_to_num(delay_crosscheck(pulse, 0.25))
    longer = np.nan_to_num(delay_crosscheck(pulse, 0.25, half_width=64, beta=20.0))
    assert moved_by(default) == pytest.approx(0.25, abs=1e-4)
    assert moved_by(longer) == pytest.approx(0.25, abs=1e-8)


@pytest.mark.parametrize("delta", [0.1, 0.5])
def test_noisy_crossing_moves_as_it_would_have_if_delayed_before_detection(delta):
    before, exact = noisy_pair(delta)
    echo = in_block(window(before))
    moved, _ = delay(echo, delta, **OPTIONS)
    gap = [
        crossing(a, 0.45) - crossing(b, 0.45)
        for a, b in zip(moved[:, USABLE], window(exact)[:, USABLE], strict=True)
    ]
    assert np.max(np.abs(gap)) < 5e-3


# --- integer shifts, round trip, composition -------------------------------------------


@pytest.mark.parametrize("delta", [-3, -1, 1, 3])
def test_integer_shift_is_a_roll_away_from_the_edges(delta):
    echo = in_block(window(noisy_pair(0.0, zero_padding=1, band_fraction=1.0)[0]))
    moved, valid = delay(echo, float(delta), **OPTIONS)
    gates = np.arange(N_GATES)
    has_source = (gates - delta >= BLOCK[0]) & (gates - delta < BLOCK[1])
    has_source &= (gates >= BLOCK[0]) & (gates < BLOCK[1])
    difference = np.abs(moved - np.roll(echo, delta, axis=-1))
    assert np.max(difference[:, has_source]) < 1e-12 * echo.max()
    np.testing.assert_array_equal(valid, np.broadcast_to(has_source, valid.shape))


@pytest.mark.parametrize("delta", FRACTIONS + [1.0])
def test_round_trip_and_composition(delta):
    echo = in_block(window(noisy_pair(0.0)[0]))
    peak = echo.max(axis=-1, keepdims=True)
    once, _ = delay(echo, delta, **OPTIONS)
    back, _ = delay(once, -delta, **OPTIONS)
    steps, _ = delay(delay(echo, 0.3 * delta, **OPTIONS)[0], 0.7 * delta, **OPTIONS)
    assert np.max((np.abs(back - echo) / peak)[:, USABLE]) < 1e-3
    assert np.max((np.abs(steps - once) / peak)[:, USABLE]) < 1e-3


def test_smoothing_and_delay_commute():
    """So a delay test cannot by itself favour a filtered estimator: see METHOD_DELAY.md."""
    echo = window(noisy_pair(0.0)[0])[:, slice(*BLOCK)]
    whole = {"block": (0, 244), "pad": 122, "edge": "hold"}

    def smooth(x):
        return 0.25 * np.roll(x, 1, -1) + 0.5 * x + 0.25 * np.roll(x, -1, -1)

    one, two = smooth(delay(echo, 0.5, **whole)[0]), delay(smooth(echo), 0.5, **whole)[0]
    assert np.max(np.abs(one - two)[:, 40:200]) < 1e-3 * echo.max()


# --- the second implementation ---------------------------------------------------------


@pytest.mark.parametrize("delta", SWEEP)
def test_two_implementations_agree_when_nothing_is_near_nyquist(delta):
    echo = window(noisy_pair(0.0)[0])[:, slice(*BLOCK)]
    moved, _ = delay(echo, delta, block=(0, 244), pad=122, edge="hold")
    direct = delay_crosscheck(echo, delta)
    compared = np.isfinite(direct)
    assert compared[:, 34:210].all() and not compared[:, :30].any()
    assert np.max((np.abs(direct - moved) / echo.max(-1, keepdims=True))[compared]) < 1e-3


def test_cross_check_can_disagree():
    """Aliased speckle has energy next to Nyquist, where interpolation is not unique."""
    echo = window(noisy_pair(0.0, zero_padding=1, band_fraction=1.0)[0])[:, slice(*BLOCK)]
    moved, _ = delay(echo, 0.5, block=(0, 244), pad=122, edge="hold")
    assert np.nanmax(np.abs(delay_crosscheck(echo, 0.5) - moved)) > 5e-3 * echo.max()


# --- edges and mask --------------------------------------------------------------------


@pytest.mark.parametrize("edge", ["hold", "reflect"])
@pytest.mark.parametrize("sampling", [(2, 0.8), (2, 1.0), (1, 1.0)])
def test_mask_covers_the_contaminated_gates(sampling, edge):
    """Compare with the same shift done knowing the echo on both sides of the block."""
    long, _ = noisy_pair(0.0, zero_padding=sampling[0], band_fraction=sampling[1], n_echoes=200)
    echo = in_block(window(long))
    peak = echo.max(axis=-1, keepdims=True)
    block = slice(*BLOCK)
    for delta in FRACTIONS:
        moved, valid = delay(echo, delta, block=BLOCK, pad=122, edge=edge)
        wrong = np.abs(moved - window(shift_periodic(long, delta))) / peak
        assert np.max(wrong[valid]) <= DEFAULT_CONTAMINATION_TOL
        # The mask is not empty, not everything, and leaves the leading edge alone.
        assert valid[:, block].mean() > 0.5
        assert valid[:, 85:115].mean() > 0.99
        # What it hides really is the worst part, several times worse than what it keeps.
        hidden = np.max(wrong[:, block][~valid[:, block]])
        assert hidden > 2 * np.max(wrong[valid])
        if sampling == (1, 1.0) and abs(delta) == 0.5:
            assert hidden > DEFAULT_CONTAMINATION_TOL


def test_contamination_formula_matches_a_direct_sum():
    """A flat record has no scatter, so only the signed sum over missing samples is left."""
    n, delta = 40, 0.3
    estimate = edge_contamination(np.ones(n), delta)
    j = np.arange(400_000)
    assert np.isinf(estimate[0])  # a later echo needs gate -0.3 here: outside the record
    for gate in (1, 7, 39):
        left = np.sinc(gate - delta + 1 + j)
        right = np.sinc(n - gate + delta + j)
        expected = sum(abs(0.5 * (w[:-1].sum() + w.sum())) for w in (left, right))
        assert estimate[gate] == pytest.approx(expected, rel=1e-4)


def test_step_like_waveform_does_not_wrap_around():
    step = 0.01 + synthetic.erf_edge_decay(
        np.arange(256), epoch=90.3, sigma=3.0, decay=np.inf, tail_fraction=0.0
    )
    naive = shift_periodic(step, 0.5)
    moved, valid = delay(step, 0.5, block=(0, 256), pad=128, edge="hold")
    assert np.max(np.abs(naive - step)[:20]) > 0.1  # the end of the echo lands at the start
    assert np.max(np.abs(moved - step)[:20]) < 1e-4
    assert valid[1:200].all()


def test_extension_closes_without_a_step():
    record = np.linspace(0.1, 0.9, 50)
    for edge in ("hold", "reflect"):
        whole = extend(record, pad=40, edge=edge)
        np.testing.assert_array_equal(whole[40:90], record)
        assert np.max(np.abs(np.diff(np.append(whole, whole[0])))) < 0.05


@pytest.mark.parametrize("n", [100, 101])
def test_nyquist_term_gives_real_output(n):
    alternating = (-1.0) ** np.arange(n)
    moved = shift_periodic(alternating, 0.25)
    assert moved.dtype == np.float64 and np.all(np.isfinite(moved))
    if n % 2 == 0:
        np.testing.assert_allclose(moved, np.cos(np.pi / 4) * alternating, atol=1e-13)
        np.testing.assert_allclose(shift_periodic(alternating, 0.5), 0.0, atol=1e-13)


# --- the recorded block ----------------------------------------------------------------


@pytest.mark.parametrize("delta", FRACTIONS + [-1.0, 1.0])
def test_real_block_shape(delta):
    """512 gates, recorded 20 to 263, ending near 12% of the peak with a step to zero."""
    long, exact = noisy_pair(delta)
    echo = in_block(window(long))
    peak = echo.max(axis=-1, keepdims=True)
    mean = echo.mean(axis=0)
    assert 104 <= np.argmax(mean) <= 110
    assert mean[250:264].mean() / mean.max() == pytest.approx(0.12, abs=0.02)
    np.testing.assert_array_equal(recorded_block(echo), np.tile(BLOCK, (len(echo), 1)))

    moved, valid = delay(echo, delta, **OPTIONS)
    outside = np.ones(N_GATES, dtype=bool)
    outside[slice(*BLOCK)] = False
    assert not moved[:, outside].any() and not valid[:, outside].any()
    assert np.max((np.abs(moved - window(exact)) / peak)[:, USABLE]) < 1e-3
    # The gate that looks back past the end of the block is masked, on the right side.
    assert not valid[:, BLOCK[0] if delta > 0 else BLOCK[1] - 1].any()
    assert valid[:, 85:115].all()

    # Shifting all 512 gates instead rings from the step at gate 264.
    if abs(delta) == 0.5:
        across, _ = delay(echo, delta, block=(0, N_GATES), pad=122, edge="hold")
        near = slice(240, 256)
        ringing = np.sqrt(np.mean(((across - window(exact)) / peak)[:, near] ** 2))
        ours = np.sqrt(np.mean(((moved - window(exact)) / peak)[:, near] ** 2))
        assert ringing > 5 * ours


def test_one_block_per_echo():
    long, _ = noisy_pair(0.0, n_echoes=6)
    blocks = np.array([(20, 264), (0, 512), (20, 257), (20, 264), (20, 30), (0, 0)])
    echo = np.zeros((6, N_GATES))
    for i, (start, stop) in enumerate(blocks):
        echo[i, start:stop] = window(long)[i, start:stop]
    np.testing.assert_array_equal(recorded_block(echo), blocks)
    options = {"pad": 100, "edge": "hold"}
    moved, valid = delay(echo, 0.25, block=blocks, **options)
    for i in range(4):
        alone = delay(echo[i], 0.25, block=blocks[i], **options)
        np.testing.assert_array_equal(moved[i], alone[0])
        np.testing.assert_array_equal(valid[i], alone[1])
    # Too short, or empty: reported as failed, neither dropped nor raised.
    assert np.isnan(moved[4:]).all() and not valid[4:].any()


def test_sweep_broadcasts_and_leaves_the_input_alone():
    echo = in_block(window(noisy_pair(0.0, n_echoes=5)[0]))
    original = echo.copy()
    deltas = np.array(SWEEP)[:, None]
    moved, valid = delay(echo[None], deltas, **OPTIONS)
    per_echo, _ = delay(echo[None], deltas, **{**OPTIONS, "block": recorded_block(echo)})
    assert moved.shape == valid.shape == (len(SWEEP), 5, N_GATES)
    np.testing.assert_array_equal(moved[2], delay(echo, SWEEP[2], **OPTIONS)[0])
    np.testing.assert_array_equal(moved, per_echo)
    np.testing.assert_array_equal(echo, original)


def test_missing_samples_fail_the_whole_echo_and_only_that_echo():
    echo = in_block(window(noisy_pair(0.0, n_echoes=3)[0]))
    echo[1, 120] = np.nan
    echo[2, 400] = np.nan  # outside the block: not used
    moved, valid = delay(echo, 0.25, **OPTIONS)
    assert np.isnan(moved[1]).all() and not valid[1].any()
    assert np.isfinite(moved[0]).all() and np.isfinite(moved[2, slice(*BLOCK)]).all()


@pytest.mark.parametrize("delta", [-1.0, 0.0, 1.0])
def test_recorded_zeros_do_not_turn_negative_by_rounding(delta):
    echo = in_block(window(noisy_pair(0.0)[0]))
    echo[:, 30:36] = 0.0
    assert delay(echo, delta, **OPTIONS)[0].min() == 0.0


def test_bad_arguments_are_refused():
    x = np.ones(100)
    good = {"block": (0, 100), "pad": 20, "edge": "hold"}
    for bad in (
        {"edge": "wrap"},
        {"pad": 0},
        {"block": (0, 101)},
        {"block": (10, 20)},
        {"block": (0.0, 100.0)},
        {"edge": "reflect", "pad": 100},
    ):
        with pytest.raises(ValueError):
            delay(x, 0.5, **{**good, **bad})
    for delta in (20.0, np.nan):
        with pytest.raises(ValueError):
            delay(x, delta, **good)
    with pytest.raises(TypeError):
        delay(x, 0.5)  # block, pad and edge must be stated


# --- is detected power sampled finely enough? ------------------------------------------


def test_delaying_power_equals_delaying_before_detection_only_if_adequately_sampled():
    before, exact = noisy_pair(0.5, zero_padding=2, band_fraction=1.0)
    moved = shift_periodic(before, 0.5)
    assert np.max(np.abs(moved - exact)) < 1e-12
    assert moved.min() > 0  # it is a squared magnitude at every point in between
    before, exact = noisy_pair(0.5, zero_padding=1, band_fraction=1.0)
    moved = shift_periodic(before, 0.5)
    assert np.max(np.abs(moved - exact)) > 0.1
    assert moved.min() < 0


@pytest.mark.parametrize(
    ("zero_padding", "band_fraction", "verdict"),
    [(2, 0.8, "adequate"), (2, 1.0, "adequate"), (1, 0.8, "aliased"), (1, 1.0, "aliased")],
)
def test_sampling_diagnostic_tells_the_two_cases_apart(zero_padding, band_fraction, verdict):
    echo = window(
        noisy_pair(0.0, zero_padding=zero_padding, band_fraction=band_fraction, n_echoes=200)[0]
    )
    assert sampling_diagnostic(echo, gates=BLOCK).verdict == verdict


def test_sampling_diagnostic_is_blind_to_smoothing_after_detection():
    """The documented blind spot: filtered aliased power looks adequately sampled."""
    aliased = window(noisy_pair(0.0, zero_padding=1, band_fraction=1.0, n_echoes=200)[0])
    filtered = 0.25 * aliased[:, :-2] + 0.5 * aliased[:, 1:-1] + 0.25 * aliased[:, 2:]
    assert sampling_diagnostic(filtered, gates=BLOCK).verdict == "adequate"


def test_sampling_diagnostic_refuses_gates_outside_the_block():
    echo = in_block(window(noisy_pair(0.0, n_echoes=5)[0]))
    with pytest.raises(ValueError, match="inside the block"):
        sampling_diagnostic(echo, gates=(0, 264))


# --- report and document ---------------------------------------------------------------


def test_artefact_report_separates_regions():
    echo = in_block(window(noisy_pair(0.0)[0]))
    rows = artefact_report(
        echo, [0.0, 0.5], block=BLOCK, usable_gates=(40, 224), pad=122, edge="hold"
    )
    assert [(r.delta_gates, r.region) for r in rows] == [
        (0.0, "usable"),
        (0.0, "edge"),
        (0.5, "usable"),
        (0.5, "edge"),
    ]
    still, _, usable, edge = rows
    assert max(still.roundtrip_max, still.implementations_max, still.edge_rule_max) < 1e-12
    assert usable.roundtrip_max < edge.roundtrip_max
    assert usable.edge_rule_max < edge.edge_rule_max
    assert usable.negative_max == 0.0
    assert usable.near_nyquist_fraction < 1e-9
    with pytest.raises(ValueError):
        artefact_report(echo, [0.5], block=BLOCK, usable_gates=(10, 224), pad=122, edge="hold")


def test_document_holds_the_generated_tables():
    text = (Path(__file__).parents[1] / "docs" / "METHOD_DELAY.md").read_text()
    held = text.split("<!-- tables:start -->")[1].split("<!-- tables:end -->")[0]
    assert held.strip() == engine.method_tables().strip()
