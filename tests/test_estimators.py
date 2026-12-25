from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from s6retrack.config import load_config
from s6retrack.estimators import METHODS, Answer, build, register
from s6retrack.simulated import mean_echo

CFG = load_config(Path(__file__).parents[1] / "config" / "main.toml")


def side(method="threshold", filter_name="none", **extra):
    return {"label": "fixture", "estimator": method, "filter": filter_name} | extra


def fixture_echoes():
    """Made-up noise-free echoes that differ in edge width."""
    return np.array([mean_echo(CFG["simulated"], width, 30) for width in (2.5, 4.0, 6.0)])


@pytest.mark.parametrize("method", ["threshold", "edge_fit"])
def test_one_answer_per_echo_in_order(method):
    estimator = build(side(method), CFG["retracker"])
    epoch = CFG["simulated"]["epoch_gate"]
    echoes = np.array(
        [mean_echo(CFG["simulated"] | {"epoch_gate": epoch + k}, 2.5, 30) for k in (7, 0, 3)]
    )
    answer = estimator.run(echoes)
    assert answer.gate.shape == answer.valid.shape == (3,)
    assert answer.valid.all()
    np.testing.assert_allclose(answer.gate - answer.gate[1], [7, 0, 3], atol=1e-6)


@pytest.mark.parametrize("method", ["threshold", "edge_fit"])
@pytest.mark.parametrize("filter_name", ["none", "three_gate"])
def test_a_failed_echo_is_nan_and_leaves_its_neighbours_alone(method, filter_name):
    estimator = build(side(method, filter_name), CFG["retracker"])
    good = fixture_echoes()
    nan = good[0].copy()
    nan[120] = np.nan
    bad = [np.zeros(good.shape[1]), nan, np.full(good.shape[1], 5.0)]
    mixed = np.array([good[0], bad[0], good[1], bad[1], good[2], bad[2]])
    answer = estimator.run(mixed)
    assert np.isnan(answer.gate[1::2]).all()
    assert not answer.valid[1::2].any()
    assert answer.valid[0::2].all()
    np.testing.assert_array_equal(answer.gate[0::2], estimator.run(good).gate)


def test_a_new_method_plugs_in_through_the_registry_alone():
    name = "fixture_brightest_gate"
    try:

        @register(name)
        def brightest(power, cfg):
            n = len(power)
            gate = np.argmax(power, axis=1).astype(float)
            return Answer(gate, gate, gate, gate, np.zeros(n, dtype=np.uint32))

        echoes = np.zeros((2, 256))
        echoes[0, 50] = echoes[1, 90] = 1
        answer = build(side(name), CFG["retracker"]).run(echoes)
        assert answer.gate.tolist() == [50, 90]
        assert answer.valid.all()
    finally:
        METHODS.pop(name, None)


def test_a_name_cannot_be_registered_twice():
    original = METHODS["threshold"]
    with pytest.raises(ValueError, match="threshold"):
        register("threshold")(lambda power, cfg: None)
    assert METHODS["threshold"] is original


def test_unknown_estimator_names_the_known_ones():
    with pytest.raises(KeyError) as error:
        build(side("fixture_missing"), CFG["retracker"])
    for name in ("fixture_missing", "threshold", "edge_fit"):
        assert name in str(error.value)


def test_a_side_can_override_the_shared_retracker():
    shared = build(side(), CFG["retracker"])
    own = build(side(retracker={"threshold": 0.3}), CFG["retracker"])
    assert own.cfg.threshold == 0.3
    assert own.cfg == replace(shared.cfg, threshold=0.3)
    assert shared.cfg.threshold == CFG["retracker"]["threshold"]
    echoes = fixture_echoes()
    assert (own.run(echoes).gate < shared.run(echoes).gate).all()


def test_three_gate_smoothing_reads_earlier_on_a_noise_free_echo():
    a, b = (build(CFG[s], CFG["retracker"]) for s in "ab")
    assert b.reach == 1
    echoes = fixture_echoes()
    assert (b.run(echoes).gate < a.run(echoes).gate).all()
