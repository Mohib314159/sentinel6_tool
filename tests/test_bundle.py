import copy
import json

import numpy as np
import pytest
from fixtures import CONFIG, fixture_pass

from s6retrack import bundle as b
from s6retrack.experiment import describe_echo, reduce_pass, run_pair, typical_echo, worst_echoes
from s6retrack.recovery import plain

SMALL = copy.deepcopy(CONFIG)
SMALL["bands"] |= {"min_echoes": 100, "min_passes": 3}
SMALL["averaging"] |= {"records": [1, 2, 4], "reference": 4, "window": 64}


def one(seed: int, ocean_cm: float) -> dict:
    """What `process_pass` returns, without files."""
    data = fixture_pass(seed, 2400, number=seed, ocean_cm=ocean_cm)
    run = run_pair(data, *b.sides(SMALL), SMALL)
    echo = describe_echo(data, run, typical_echo(run, 1), SMALL)
    worst = [
        describe_echo(data, run, int(i), SMALL) for i in worst_echoes(run, 3, only_common=True)
    ]
    return plain(
        {
            "reduced": reduce_pass(data, run, SMALL),
            "inputs": {"pass": data.key, "l1b": {}, "l2": {}},
            "examples": {"typical_calm": echo},
            "worst": {"used": worst, "any": worst},
            "delay": [],
        }
    )


@pytest.fixture(scope="module")
def passes():
    return [one(seed, 15.0) for seed in range(1, 5)]


@pytest.fixture(scope="module")
def result(passes):
    return b.assemble(SMALL, "development", copy.deepcopy(passes), {}, {})


def test_each_pass_counts_once(result):
    primary = result["bundle"]["observed"]["decision"]["primary"]
    for value in primary.values():
        assert value["n_passes"] == 4 == len(value["per_pass"])
        assert value["mean"] == pytest.approx(np.mean(list(value["per_pass"].values())), rel=1e-5)
        assert value["low"] < value["mean"] < value["high"]
        assert value["p_holm"] >= value["p"]


def test_a_shared_ocean_shrinks_the_real_gain(result):
    """The two configurations see the same slow surface, so averaging leaves it in both."""
    last = result["bundle"]["observed"]["decision"]["by_length"][-1]
    promised, real = (last[q]["gain_percent"]["mean"] for q in ("independent", "correlated"))
    assert real < promised


def test_a_missing_band_leaves_the_pass_out_and_says_so(passes):
    broken = copy.deepcopy(passes)
    del broken[0]["reduced"]["bands"][1]["curves"]
    bundle = b.assemble(SMALL, "development", broken, {}, {})["bundle"]
    decision = bundle["observed"]["decision"]
    assert decision["passes_left_out"] == ["001_001"]
    assert decision["primary"]["gain_percent"]["n_passes"] == 3


def test_too_few_passes_give_no_interval_and_no_choice(passes):
    out = b.assemble(SMALL, "development", copy.deepcopy(passes[:2]), {}, {})["bundle"]
    decision = out["observed"]["decision"]
    assert decision["primary"]["gain_percent"]["low"] is None
    assert decision["by_length"][0]["measured"]["choice"] == "not enough passes"
    assert out["finding"] == "Too few passes for a finding."


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [(-2, -1, "B"), (1, 2, "A"), (-1, 1, "no clear choice"), (None, None, "not enough passes")],
)
def test_choice(low, high, expected):
    assert b.choose({"low": low, "high": high}) == expected


def test_a_shift_that_changes_with_the_sea_counts_against_b():
    """Equal scatter, but B moves by 1 cm more in rough seas: B must lose."""

    def band(k: int) -> dict:
        curve = {q: [2.0, 1.4, 1.0] for q in b.PREDICTORS}
        return {"shift_mean_cm": -2.0 - k, "curves": {"a": curve, "b": curve}}

    bands = [band(k) for k in range(6)]
    passes = [{"pass": f"00{i}_001", "bands": bands} for i in range(3)]
    decision = b.decide(passes, SMALL)
    assert decision["constant_shift_removed_cm"] == pytest.approx(-4.5)
    assert all(r["measured"]["choice"] == "A" for r in decision["by_length"])


def test_two_runs_write_the_same_folder(passes, tmp_path):
    for name in ("one", "two"):
        r = b.assemble(SMALL, "development", copy.deepcopy(passes), {}, {})
        b.write_bundle(r, tmp_path / name)
    files = sorted(p.relative_to(tmp_path / "one") for p in (tmp_path / "one").rglob("*.*"))
    assert len(files) >= 8
    for f in files:
        if f.name != "timing.json":
            assert (tmp_path / "one" / f).read_bytes() == (tmp_path / "two" / f).read_bytes(), f
    stored = json.loads((tmp_path / "one/main/bundle.json").read_text())
    stored["made_with_commit"] = None
    text = json.dumps(stored)
    assert "NaN" not in text and "Infinity" not in text


def test_replay_of_a_written_example(passes, tmp_path):
    r = b.assemble(SMALL, "development", copy.deepcopy(passes), {}, {})
    folder = b.write_bundle(r, tmp_path)
    path = folder / "examples/typical_calm.json"
    assert all("same as stored" in line for line in b.replay(path))
    changed = json.loads(path.read_text())
    changed["b"]["gate"] += 0.01
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="DIFFERENT"):
        b.replay(path)


def test_held_out_passes_need_registered_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "RULES", tmp_path / "missing.md")
    with pytest.raises(b.NotRegistered):
        b.build_bundle(CONFIG, "test")
