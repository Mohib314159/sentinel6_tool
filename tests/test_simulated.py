import numpy as np
import pytest

from s6retrack.config import load_config
from s6retrack.estimators import build
from s6retrack.passes import CM_PER_GATE
from s6retrack.simulated import echo_test, mean_echo, scaling_test, timing_errors, track_test

CFG = load_config("config/main.toml")
SMALL = CFG["simulated"] | {"echoes": 400, "looks": [50], "snr": [30], "edge_gates": [2.5, 9.0]}
SMALL |= {"decay_gates": [60.0, 12.0]}


@pytest.fixture(scope="module")
def result():
    a, b = (build(CFG[s], CFG["retracker"]) for s in "ab")
    return echo_test(a, b, SMALL, seed=1)


def test_power_and_noise_follow_the_stated_model(result):
    check = result["speckle_checks"]["50"]
    assert check["mean"] == pytest.approx(1, abs=0.002)
    assert check["variance_times_looks"] == pytest.approx(1, abs=0.03)
    # Power correlation of band-limited noise sampled r times too finely: sinc(1/r)^2
    expected = np.sinc(1 / SMALL["oversampling"]) ** 2
    assert check["neighbour_correlation"] == pytest.approx(expected, abs=0.02)


def test_mean_echo_has_the_stated_floor_and_epoch():
    y = mean_echo(SMALL, edge_gates=2.5, snr=30)
    assert y[:50] == pytest.approx(1 / 30, abs=1e-9)
    late = mean_echo(SMALL | {"epoch_gate": SMALL["epoch_gate"] + 7}, 2.5, 30)
    np.testing.assert_allclose(late[60:200], y[53:193], rtol=1e-9)


def test_smoothing_helps_precision_and_moves_the_answer(result):
    for row in result["rows"]:
        assert row["a"]["n"] == row["b"]["n"] == 400
        assert row["b"]["precision_cm"] < row["a"]["precision_cm"]
        assert row["b"]["noise_free_bias_cm"] < row["a"]["noise_free_bias_cm"]


def test_a_sharp_peak_moves_more_even_without_noise(result):
    """Part of the shift is the shape of the echo, not speckle."""
    move = {
        (r["decay_gates"], r["edge_gates"]): r["b"]["noise_free_bias_cm"]
        - r["a"]["noise_free_bias_cm"]
        for r in result["rows"]
    }
    assert move[12.0, 2.5] < 2 * move[60.0, 2.5] < 0


def test_same_seed_same_numbers(result):
    a, b = (build(CFG[s], CFG["retracker"]) for s in "ab")
    assert echo_test(a, b, SMALL, seed=1) == result


def test_errors_by_hand():
    e = timing_errors(np.array([11.0, 9.0, np.nan, 10.0]), 12.0, 10.0)
    assert (e["n"], e["failed"], e["wild"]) == (4, 1, 0)
    assert e["bias_cm"] == e["noise_free_bias_cm"] == pytest.approx(-2 * CM_PER_GATE)
    assert e["noise_bias_cm"] == pytest.approx(0)
    assert e["precision_cm"] == pytest.approx(CM_PER_GATE)
    assert e["rmse_cm"] == pytest.approx(CM_PER_GATE * np.sqrt(2 / 3))


def test_known_errors_along_a_track():
    out = track_test([1, 4, 16, 32], 256, seed=5, n_windows=2000)
    for track in out.values():
        assert track["largest_relative_error"] < 0.03
        np.testing.assert_allclose(track["correlated"], track["exact"], rtol=0.04)
    white, red = out["independent"], out["correlated"]
    np.testing.assert_allclose(white["independent"], white["exact"], rtol=0.02)
    assert red["exact"][2] > 1.8 * red["independent"][2]


@pytest.fixture(scope="module")
def cases():
    return scaling_test(16, 256, 1)["cases"]


def test_a_ratio_below_one_does_not_mean_related_noise(cases):
    """The counterexample: every error is unrelated noise, yet the ratio is far below 1."""
    c = cases["coupled"]
    assert c["noise_phi"] == 0 and c["exact"] < 0.75


def test_related_noise_pushes_the_ratio_up_not_down(cases):
    assert cases["related_noise"]["exact"] > 1.7


def test_a_ratio_of_one_does_not_mean_unrelated_noise(cases):
    c = cases["hidden"]
    assert c["noise_phi"] > 0 and c["exact"] == pytest.approx(1)


def test_b_minus_a_is_nearly_blind_to_the_sea(cases):
    """Coupling enters it only squared, so it tells the two causes apart in these cases."""
    assert cases["coupled"]["difference_exact"] == pytest.approx(1, abs=0.01)
    assert cases["related_noise"]["difference_exact"] > 1.7
    assert cases["hidden"]["difference_exact"] > 1.7


def test_random_tracks_agree_with_the_exact_ratios(cases):
    for c in cases.values():
        assert c["measured"] == pytest.approx(c["exact"], abs=0.12)
        assert c["difference_measured"] == pytest.approx(c["difference_exact"], rel=0.03)
