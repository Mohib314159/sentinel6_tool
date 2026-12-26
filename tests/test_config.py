import json
from pathlib import Path

import pytest

from s6retrack.config import (
    NotCalibrated,
    difference,
    fingerprint,
    load_config,
    require_calibrated,
    store_calibration,
)
from s6retrack.estimators import build

CONFIG = Path(__file__).parents[1] / "config"


@pytest.fixture
def fixture_pair(tmp_path):
    (tmp_path / "parent.toml").write_text(
        "[fixture_nested.inner]\nkept = 1\nchanged = 2\n[fixture_parent_only]\nx = 3\n"
    )
    child = tmp_path / "child.toml"
    child.write_text('extends = "parent.toml"\n[fixture_nested.inner]\nchanged = 20\n')
    return child


def test_extends_merges_nested_tables_and_the_child_wins(fixture_pair):
    assert load_config(fixture_pair) == {
        "fixture_nested": {"inner": {"kept": 1, "changed": 20}},
        "fixture_parent_only": {"x": 3},
    }


def test_fingerprint_ignores_order_and_comments_but_not_values(tmp_path):
    texts = {
        "one": "[t]\nx = 1\ny = [1, 2]\n",
        "same": "# fixture comment\n[t]\ny = [1, 2]  # another\nx = 1\n",
        "scalar": "[t]\nx = 2\ny = [1, 2]\n",
        "list": "[t]\nx = 1\ny = [2, 1]\n",
    }
    prints = {}
    for name, text in texts.items():
        (tmp_path / f"{name}.toml").write_text(text)
        prints[name] = fingerprint(load_config(tmp_path / f"{name}.toml"))
    assert prints["same"] == prints["one"]
    assert len({prints["one"], prints["scalar"], prints["list"]}) == 3


def test_an_exported_json_loads_back_unchanged(tmp_path):
    config = load_config(CONFIG / "main.toml")
    path = tmp_path / "exported.json"
    path.write_text(json.dumps(config))
    assert load_config(path) == config
    assert fingerprint(load_config(path)) == fingerprint(config)


def test_difference_lists_exactly_the_settings_that_differ():
    one = {"t": {"same": 1, "changed": 2, "only_a": 3}}
    two = {"t": {"same": 1, "changed": 4}, "only_b": 5}
    assert difference(one, two) == [
        {"setting": "only_b", "a": None, "b": 5},
        {"setting": "t.changed", "a": 2, "b": 4},
        {"setting": "t.only_a", "a": 3, "b": None},
    ]


def test_main_compares_only_the_filter():
    config = load_config(CONFIG / "main.toml")
    assert [d["setting"] for d in difference(config["a"], config["b"])] == ["filter", "label"]


@pytest.mark.parametrize("name", ["edge_fit", "first_peak", "five_gate", "main"])
def test_every_comparison_file_builds(name):
    config = load_config(CONFIG / f"{name}.toml")
    assert config["name"] == name
    for side in "ab":
        assert build(config[side], config["retracker"]).label == config[side]["label"]


def test_calibration_belongs_to_exactly_these_settings(fixture_pair):
    with pytest.raises(NotCalibrated, match="no "):
        require_calibrated(load_config(fixture_pair))
    store_calibration(fixture_pair, -1.23456)
    config = load_config(fixture_pair)
    require_calibrated(config)
    assert config["calibration"]["offset_cm"] == -1.2346
    before = fingerprint(config)

    store_calibration(fixture_pair, -2.0)  # replaces, never adds a second one
    again = load_config(fixture_pair)
    require_calibrated(again)
    assert fixture_pair.read_text().count("[calibration]") == 1
    assert fingerprint(again) != before  # the registered fingerprint covers the offset

    fixture_pair.write_text(fixture_pair.read_text().replace("changed = 20", "changed = 21"))
    with pytest.raises(NotCalibrated, match="settings changed"):
        require_calibrated(load_config(fixture_pair))


@pytest.mark.parametrize("name", ["main", "first_peak", "five_gate", "edge_fit"])
def test_every_registered_comparison_is_calibrated(name):
    config = load_config(CONFIG / f"{name}.toml")
    require_calibrated(config)
    assert config["inference"]["confirmatory"] == (name == "main")
