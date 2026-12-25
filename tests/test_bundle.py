import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from fixtures import CONFIG, fixture_pass

from s6retrack import bundle as b
from s6retrack.experiment import describe_echo, reduce_pass, run_pair, typical_echo, worst_echoes
from s6retrack.recovery import plain
from s6retrack.stacking import averaged_echo_shift

SMALL = copy.deepcopy(CONFIG)
SMALL["bands"] |= {"min_echoes": 100, "min_passes": 3}
SMALL["averaging"] |= {"records": [1, 2, 4], "reference": 4, "window": 64}
SMALL["averaging"]["steady_max_spread_cm"] = 60.0  # the made-up sea is lively


def one(seed: int, ocean_cm: float) -> dict:
    """What `process_pass` returns, without files."""
    data = fixture_pass(seed, 2400, number=seed, ocean_cm=ocean_cm)
    run = run_pair(data, *b.sides(SMALL), SMALL)
    echo = describe_echo(data, run, typical_echo(run, 1), SMALL)
    worst = [
        describe_echo(data, run, int(i), SMALL) for i in worst_echoes(run, 3, only_common=True)
    ]
    reduced = reduce_pass(data, run, SMALL)
    for band in reduced["bands"]:
        band["averaged_echoes"] = averaged_echo_shift(
            data, run, *b.sides(SMALL), SMALL, band["band"]
        )
    return plain(
        {
            "reduced": reduced,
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
    ratio = result["bundle"]["observed"]["decision"]["primary"]["noise_removed_ratio"]
    assert ratio["low"] < 1 < ratio["high"] and ratio["expected"] == 1  # the speckle is unrelated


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
    assert all(r["measured"]["scatter_b_minus_a_cm"]["mean"] == 0 for r in decision["by_length"])


def test_noise_removed_ignores_what_both_configurations_share():
    """Unrelated noise of 5 and 4 cm on a common surface: the ratio is 1 whatever the surface."""
    n, window = 4, 64
    shrink = (1 / n - 2 / window) / (1 - 2 / window)

    def curve(noise: float, sea: float) -> dict:
        return {"measured": np.sqrt([noise**2 + 9, noise**2 * shrink + sea]).tolist()}

    for sea in (0.0, 4.0):
        curves = {"a": curve(5, sea), "b": curve(4, sea)}
        assert b.noise_removed(curves, 1, n, window) == pytest.approx(1)


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        ("B", "B", "same"),
        ("B", "A", "changes"),
        ("B", "no clear choice", "undecided"),
        ("B", "not enough passes", "not enough passes"),
    ],
)
def test_one_unclear_answer_is_not_a_changed_choice(before, after, expected):
    assert b.compare_choices(before, after) == expected


def test_the_finding_keeps_the_signs(result):
    decision = copy.deepcopy(result["bundle"]["observed"]["decision"])
    bands = result["bundle"]["observed"]["bands"]
    g = decision["primary"]["gain_percent"]
    for low, mean, high, words in (
        (1.0, 2.0, 3.0, "lowers the scatter of 1 km averages by 2.0% (1.0 to 3.0)"),
        (-3.0, -2.0, -1.0, "raises the scatter of 1 km averages by 2.0% (1.0 to 3.0)"),
        (-1.2, 1.0, 3.2, "no clear effect on the scatter of 1 km averages (-1.2% to +3.2%)"),
    ):
        g |= {"low": low, "mean": mean, "high": high}
        assert words in b.finding(decision, bands, SMALL, "test")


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


def test_a_refused_file_is_named(passes):
    refused = {"refused": {"pass": "001_099", "why": "gate axis does not match"}}
    made = b.assemble(SMALL, "development", [*copy.deepcopy(passes), refused], {}, {})["bundle"]
    assert made["refused_passes"] == [refused["refused"]]
    assert len(made["coverage"]) == len(passes)


def test_no_development_result_is_ever_published():
    """Looks at what git tracks, so practice bundles may sit in site/data while building."""
    listed = subprocess.run(
        ["git", "ls-files", "site/data", "bundles"], capture_output=True, text=True, check=False
    ).stdout.split()
    for path in (Path(x) for x in listed if x.endswith("bundle.json")):
        assert json.loads(path.read_text(encoding="utf-8"))["role"] == "test", path


def test_held_out_passes_need_registered_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "RULES", tmp_path / "missing.md")
    with pytest.raises(b.NotRegistered):
        b.build_bundle(CONFIG, "test")
