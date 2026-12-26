import copy
import dataclasses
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
SMALL["calibration"] = {"offset_cm": -2.0}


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
    return b.assemble(SMALL, "development", copy.deepcopy(passes), {})


def test_each_pass_counts_once(result):
    primary = result["bundle"]["observed"]["decision"]["primary"]
    for value in primary.values():
        assert value["n_passes"] == 4 == len(value["per_pass"])
        assert value["mean"] == pytest.approx(np.mean(list(value["per_pass"].values())), rel=1e-5)
        assert value["low"] < value["mean"] < value["high"]
        assert value["p_holm"] >= value["p"]
        assert value["p_sign_flip_holm"] >= value["p_sign_flip"]


def test_a_shared_ocean_shrinks_the_real_gain(result):
    """The two configurations see the same slow surface, so averaging leaves it in both."""
    decision = result["bundle"]["observed"]["decision"]
    last = decision["by_length"][-1]
    promised, real = (last[q]["gain_percent"]["mean"] for q in ("independent", "correlated"))
    assert real < promised
    # In the fixture the speckle is unrelated and B does not follow the surface differently.
    excess = decision["primary"]["scaling_excess_cm2"]
    assert excess["low"] < 0 < excess["high"] and excess["confirmed"] == 0


# --------------------------------------------------- made-up passes with chosen numbers


def reduced(
    name: str,
    *,
    shift=(-2.0, -2.0, -2.0, -2.0),
    a=(2.0, 1.4, 1.0),
    b_=(1.8, 1.26, 0.9),
    common=5000,
    windows=10,
) -> dict:
    """One pass whose four primary bands have the given shifts and scatters (cm)."""
    shrink = [(1 / n - 2 / 64) / (1 - 2 / 64) for n in (1, 2, 4)]

    def band(x: float) -> dict:
        both = {"a": a, "b": b_, "shift": (0.5, 0.35, 0.25)}
        return {
            "common": common,
            "windows": windows,
            "shift_mean_cm": x,
            "window_shift_mean_cm": x,
            "window_share_in_band": 1.0,
            "curves": {
                s: {q: list(v) for q in b.PREDICTORS} | {"shrink": shrink, "filled": [1.0] * 3}
                for s, v in both.items()
            },
        }

    return {"pass": name, "bands": [band(x) for x in (shift[0], *shift, shift[-1])]}


def several(n: int = 6, **values) -> list[dict]:
    return [reduced(f"{i:03d}_001", **values) for i in range(n)]


@pytest.mark.parametrize(
    ("common", "windows", "words"),
    [
        (99, 3, ["99 common echoes at 1 to 2 m, 100 needed"]),  # enough windows, too few echoes
        (100, 2, ["2 windows at 1 to 2 m, 3 needed"]),  # enough echoes, too few windows
        (99, 2, ["99 common echoes at 1 to 2 m, 100 needed", "2 windows at 1 to 2 m, 3 needed"]),
        (100, 3, []),
    ],
)
def test_a_pass_needs_enough_echoes_and_enough_windows(common, windows, words):
    passes = several()
    passes[0]["bands"][1] |= {"common": common, "windows": windows}  # its curves exist
    decision = b.decide(passes, SMALL)
    assert decision["passes_left_out"] == ([{"pass": "000_001", "why": words}] if words else [])
    assert len(decision["passes_used"]) == 6 - bool(words)
    for value in decision["primary"].values():
        assert value["n_passes"] == 6 - bool(words)


def test_a_band_outside_the_primary_ones_excludes_nobody():
    passes = several()
    passes[0]["bands"][0] |= {"common": 0, "windows": 0}
    assert b.decide(passes, SMALL)["passes_left_out"] == []


def test_windows_can_be_in_a_band_that_holds_none_of_their_echoes():
    """Why both requirements are checked: a window goes by its median wave height."""
    data = fixture_pass(3, 1200)
    swh = np.tile([1.5, 3.5], 600)  # median 2.5 m, and not one echo between 2 and 3 m
    data = dataclasses.replace(data, swh_m=swh, swh_20hz_m=swh)
    bands = reduce_pass(data, run_pair(data, *b.sides(SMALL), SMALL), SMALL)["bands"]
    assert bands[2]["windows"] >= SMALL["averaging"]["min_windows"] and "curves" in bands[2]
    assert bands[2]["common"] == 0
    assert any("0 common echoes at 2 to 3 m" in x for x in b.shortfalls(bands, SMALL))


def test_the_switching_score_uses_the_frozen_offset():
    """B is 1 cm off the offset fixed beforehand. Refitting on these passes would hide that."""
    decision = b.decide(several(shift=(-3.0,) * 4), SMALL)
    cost = np.hypot(0.9, 1.0) - 1.0
    by_name = {s["name"]: s for s in decision["sensitivity"]}
    frozen, refitted = by_name["frozen_offset"], by_name["refitted_offset"]
    assert [s["name"] for s in decision["sensitivity"] if s["decides"]] == ["frozen_offset"]
    assert frozen["measured"]["score_b_minus_a_cm"]["mean"] == pytest.approx(cost)
    assert frozen["measured"]["choice"] == "A"
    assert refitted["measured"]["score_b_minus_a_cm"]["mean"] == pytest.approx(-0.1)
    assert refitted["measured"]["choice"] == "B"
    assert decision["by_length"][-1]["measured"]["choice"] == "A"  # the frozen one decides
    assert decision["offset"]["refitted_minus_frozen_cm"]["mean"] == pytest.approx(-1.0)


def test_scatter_and_shift_in_the_score_come_from_the_same_echoes():
    passes = several()
    for p in passes:
        for band in p["bands"]:
            band["shift_mean_cm"] = -7.0  # over the echo's own band: a sensitivity check only
    by_name = {s["name"]: s for s in b.decide(passes, SMALL)["sensitivity"]}
    assert by_name["frozen_offset"]["measured"]["choice"] == "B"
    assert by_name["echo_bands"]["measured"]["choice"] == "A"


def test_equal_scatter_leaves_the_ratio_undefined_and_drops_nobody():
    decision = b.decide(several(b_=(2.0, 1.4, 1.0)), SMALL)
    assert decision["primary"]["scaling_excess_cm2"]["n_passes"] == 6
    assert decision["primary"]["scaling_excess_cm2"]["mean"] == pytest.approx(0)
    removed = decision["scaling"]["removed"]
    assert not removed["defined"] and removed["ratio"] is None
    assert removed["if_unrelated_cm2"]["n_passes"] == 6


def test_a_noisier_b_also_leaves_the_ratio_undefined():
    decision = b.decide(several(b_=(2.2, 1.54, 1.1)), SMALL)
    assert not decision["scaling"]["removed"]["defined"]
    assert decision["primary"]["scaling_excess_cm2"]["n_passes"] == 6
    assert decision["scaling"]["difference"]["defined"]


def test_only_holm_confirms_a_claim():
    """p = 0.03 alone looks fine, but it is one of three tests."""
    p = {"gain_percent": 0.03, "scaling_excess_cm2": 0.6, "shift_growth_cm": 0.04}
    adjusted = b.holm(p)
    assert adjusted["gain_percent"] == pytest.approx(0.09)
    test = {"mean": 5.0, "p": 0.03, "p_holm": adjusted["gain_percent"]}
    assert b.confirmed(test, 0.95) == 0
    assert b.confirmed(test | {"p_holm": 0.049}, 0.95) == 1
    assert b.confirmed(test | {"p_holm": 0.049, "mean": -5.0}, 0.95) == -1
    assert b.confirmed({"mean": 5.0}, 0.95) == 0  # too few passes: no test, no claim


def test_too_few_passes_give_no_interval_and_no_choice(passes):
    out = b.assemble(SMALL, "development", copy.deepcopy(passes[:2]), {})["bundle"]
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
    config = SMALL | {"calibration": {"offset_cm": -4.5}}
    passes = several(3, shift=(-3.0, -4.0, -5.0, -6.0), b_=(2.0, 1.4, 1.0))
    decision = b.decide(passes, config)
    assert decision["offset"]["refitted_cm"] == pytest.approx(-4.5)
    assert all(r["measured"]["choice"] == "A" for r in decision["by_length"])
    free = next(s for s in decision["sensitivity"] if s["name"] == "no_shift_cost")
    assert free["measured"]["score_b_minus_a_cm"]["mean"] == 0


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


def test_the_finding_states_only_what_is_confirmed_and_keeps_the_signs(result):
    decision = copy.deepcopy(result["bundle"]["observed"]["decision"])
    tests = decision["primary"]
    length = "the scatter of 1 km averages"
    lost = "which does not survive the correction for three tests"
    for sign, p, low, mean, high, words in (
        (1, 0.001, 1.0, 2.0, 3.0, f"B lowers {length} by 2.0% (95% interval 1.0 to 3.0)"),
        (-1, 0.001, -3.0, -2.0, -1.0, f"B raises {length} by 2.0% (95% interval 1.0 to 3.0)"),
        (0, 0.4, -1.2, 1.0, 3.2, f"no confirmed effect on {length} (+1.0%, 95% interval -1.2 to"),
        # The interval leaves out zero, but Holm's test does not confirm it.
        (0, 0.04, 0.1, 2.0, 3.9, f"(+2.0%, 95% interval +0.1 to +3.9, {lost})"),
    ):
        tests["gain_percent"] |= {"low": low, "mean": mean, "high": high, "confirmed": sign, "p": p}
        text = b.finding(decision, SMALL, "test")
        assert words in text
        assert (lost in text) == (sign == 0 and p < 0.05)
    tests["shift_growth_cm"] |= {"confirmed": -1, "p_sign_flip_holm": 0.01}
    assert b.finding(decision, SMALL, "test").endswith("so the shift depends on sea state.")
    tests["shift_growth_cm"]["p_sign_flip_holm"] = 0.2
    assert b.finding(decision, SMALL, "test").endswith("does not confirm the change of the shift.")
    tests["shift_growth_cm"]["confirmed"] = 0
    assert b.finding(decision, SMALL, "test").endswith("sea state is not confirmed.")


def test_a_supporting_comparison_claims_no_test():
    config = SMALL | {"inference": SMALL["inference"] | {"confirmatory": False}}
    decision = b.decide(several(), config) | {"km_at_reference": 5.0}
    for t in decision["primary"].values():
        assert t["confirmed"] is None and "p_holm" not in t
    text = b.finding(decision, config, "test")
    assert "is lower in B by 10.0%" in text and "not tested" in text
    assert "confirmed" not in text and "depends on sea state" not in text


def test_the_page_says_when_the_choice_hangs_on_the_offset():
    steady = b.decide(several(), SMALL)
    assert b.sensitivity_answer(steady) == "Charging the shift in other ways does not change it."
    moved = b.sensitivity_answer(b.decide(several(shift=(-3.0,) * 4), SMALL))
    assert "with the offset refitted on these passes it is B" in moved
    assert "without any charge for the shift it is B" in moved
    assert b.sensitivity_answer(b.decide(several(2), SMALL)) == ""


def test_two_runs_write_the_same_folder(passes, tmp_path):
    for name in ("one", "two"):
        r = b.assemble(SMALL, "development", copy.deepcopy(passes), {})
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
    r = b.assemble(SMALL, "development", copy.deepcopy(passes), {})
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
    made = b.assemble(SMALL, "development", [*copy.deepcopy(passes), refused], {})["bundle"]
    assert made["refused_passes"] == [refused["refused"]]
    assert len(made["coverage"]) == len(passes)


def test_no_development_result_is_ever_published():
    """Looks at what git tracks, so practice bundles may sit in site/data while building."""
    listed = subprocess.run(
        ["git", "ls-files", "site/data", "bundles"], capture_output=True, text=True, check=False
    ).stdout.split()
    for path in (Path(x) for x in listed if x.endswith("bundle.json")):
        assert json.loads(path.read_text(encoding="utf-8"))["role"] == "test", path


def test_calibration_reads_development_passes_only(monkeypatch):
    seen = []

    class Here:
        """Runs the jobs in this process and notes which passes were asked for."""

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def map(self, _, jobs):
            for config, row in jobs:
                assert config is CONFIG
                seen.append(row["role"])
                name = f"{int(row['cycle']):03d}_{int(row['pass']):03d}"
                yield {"reduced": reduced(name, shift=(-1.0, -2.0, -3.0, -4.0))}

    monkeypatch.setattr(b, "pool_of", lambda _: Here())
    assert b.calibrate(CONFIG) == pytest.approx(-2.5)
    assert seen == ["development"] * 8


def test_held_out_passes_need_registered_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "RULES", tmp_path / "missing.md")
    with pytest.raises(b.NotRegistered):
        b.build_bundle(CONFIG, "test")


def test_the_lock_opens_only_for_committed_rules_code_and_settings(tmp_path, monkeypatch):
    def git(*args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *who, *args], cwd=tmp_path, check=True, capture_output=True)

    for folder in ("docs", "src", "config", "data/selection"):
        (tmp_path / folder).mkdir(parents=True)
    code, rules = tmp_path / "src/code.py", tmp_path / b.RULES
    code.write_text("x = 1\n")
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "code")
    monkeypatch.chdir(tmp_path)

    rules.write_text(f"main {b.fingerprint(CONFIG)}\n")
    with pytest.raises(b.NotRegistered, match="is not committed"):  # written, not committed
        b.require_registered(CONFIG)
    git("add", ".")
    git("commit", "-q", "-m", "rules")
    b.require_registered(CONFIG)  # everything in place

    other = CONFIG | {"calibration": CONFIG["calibration"] | {"offset_cm": -2.0}}
    with pytest.raises(b.NotRegistered, match="does not name these settings"):  # another offset
        b.require_registered(other)
    code.write_text("x = 2\n")
    with pytest.raises(b.NotRegistered, match="uncommitted changes"):
        b.require_registered(CONFIG)
    git("commit", "-q", "-am", "code changed")
    rules.write_text(rules.read_text() + "and one more rule\n")
    with pytest.raises(b.NotRegistered, match="is not committed"):  # edited afterwards
        b.require_registered(CONFIG)
