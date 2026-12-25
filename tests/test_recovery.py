from pathlib import Path

import numpy as np
import pytest

from s6retrack.config import load_config
from s6retrack.contracts import Flag
from s6retrack.estimators import METHODS, Answer, Estimator, build
from s6retrack.recovery import plain, recovery_experiment, sign_check, summarise
from s6retrack.simulated import mean_echo

CFG = load_config(Path(__file__).parents[1] / "config" / "main.toml")
SIDES = {s: build(CFG[s], CFG["retracker"]) for s in "ab"}
WINDOW = {"usable_gates": tuple(CFG["retracker"]["usable_gates"]), "reach": 2}
BINS = [(0, 1), (2, 3)]


def fixture_echoes(edge_gates=4.0):
    """Made-up noise-free echoes."""
    return np.array([mean_echo(CFG["simulated"], edge_gates, snr) for snr in (30, 100)])


def run(echoes, deltas, swh=None, estimators=SIDES):
    swh = np.full(len(echoes), 0.5) if swh is None else swh
    return recovery_experiment(echoes, swh, estimators, deltas, **WINDOW)


def test_zero_and_whole_gate_delays_come_back():
    deltas = [-1.0, 0.0, 1.0]
    result = run(fixture_echoes(2.5), deltas)
    for recovered in result["recovered_gates"].values():
        np.testing.assert_allclose(recovered, np.tile(deltas, (2, 1)).T, atol=1e-3)


def test_fractional_delays_have_the_right_sign_and_size():
    deltas = [-0.5, -0.25, 0.25, 0.5]
    result = run(fixture_echoes(), deltas)
    for recovered in result["recovered_gates"].values():
        expected = np.tile(deltas, (2, 1)).T
        assert (np.sign(recovered) == np.sign(expected)).all()
        np.testing.assert_allclose(recovered, expected, atol=0.05)


def test_a_reversed_label_is_caught():
    check = sign_check(fixture_echoes(), SIDES, delta=0.25, **WINDOW)
    assert check["sign_ok"] is True
    for entry in check["estimators"].values():
        assert entry["reversal_caught"]
        assert entry["honest"]["median_error_gates"] == pytest.approx(0, abs=0.05)
        assert entry["reversed"]["median_error_gates"] == pytest.approx(-0.5, abs=0.05)


def test_sign_check_fails_for_an_estimator_that_does_not_move(monkeypatch):
    def stuck(power, cfg):
        gate = np.full(len(power), 100.0)
        return Answer(gate, gate, gate, gate, np.zeros(len(power), dtype=np.uint32))

    monkeypatch.setitem(METHODS, "fixture_stuck", stuck)
    estimators = {"s": Estimator("fixture", "fixture_stuck", SIDES["a"].cfg)}
    assert sign_check(fixture_echoes(), estimators, **WINDOW)["sign_ok"] is False


def test_every_echo_is_counted_in_exactly_one_place(monkeypatch):
    def late_fails(power, cfg):
        """Fixture method: gives up on any echo later than the made-up epoch."""
        answer = METHODS["threshold"](power, cfg)
        late = answer.gate > limit
        gate = np.where(late, np.nan, answer.gate)
        flags = answer.flags | (late * np.uint32(int(Flag.NO_CROSSING)))
        return Answer(gate, answer.peak_gate, answer.threshold_power, answer.noise, flags)

    echoes = fixture_echoes()
    limit = SIDES["a"].run(echoes).gate.max() + 0.5
    monkeypatch.setitem(METHODS, "fixture_late_fails", late_fails)
    estimators = {"f": Estimator("fixture", "fixture_late_fails", SIDES["a"].cfg)}
    echoes = np.vstack([echoes, np.zeros(echoes.shape[1])])
    result = run(echoes, [0.0, 1.0], estimators=estimators)
    rows = summarise(result, 1, BINS[:1])["rows"]
    keys = ("n_attempted", "n_original_failed", "n_delayed_failed", "n_valid")
    assert [tuple(r[k] for k in keys) for r in rows] == [(3, 1, 0, 2), (3, 1, 2, 0)]


def test_echoes_outside_the_wave_height_bins_are_reported():
    echoes = np.repeat(fixture_echoes(), 2, axis=0)
    result = run(echoes, [0.0], swh=np.array([0.5, 1.5, np.nan, 2.5]))
    out = summarise(result, 7, BINS)
    assert out["echoes_outside_bins"] == {"7": 2}
    assert {r["swh_low_m"]: r["n_attempted"] for r in out["rows"]} == {0: 1, 2: 1}


def test_passes_are_never_mixed():
    good = fixture_echoes()
    echoes = np.vstack([good, good[:1], np.zeros(good.shape[1])])
    result = run(echoes, [0.0])
    rows = summarise(result, [1, 1, 2, 2], BINS[:1])["rows"]
    counts = {
        (r["pass"], r["estimator"]): (r["n_attempted"], r["n_original_failed"], r["n_valid"])
        for r in rows
    }
    assert len(rows) == 4
    assert counts == {(p, s): (2, p - 1, 3 - p) for p in (1, 2) for s in "ab"}


def test_plain_gives_json_types():
    out = plain({1: np.float32(2), "n": np.int64(3), "x": (np.nan, np.inf, np.array([np.nan, 1]))})
    assert out == {"1": 2.0, "n": 3, "x": [None, None, [None, 1.0]]}
    assert type(out["1"]) is float
    assert type(out["n"]) is int


def test_a_filter_reaching_further_than_reach_raises():
    with pytest.raises(ValueError, match="reach"):
        recovery_experiment(
            fixture_echoes(),
            np.zeros(2),
            SIDES,
            [0.0],
            usable_gates=WINDOW["usable_gates"],
            reach=0,
        )
