import json
from pathlib import Path

import netCDF4
import numpy as np
import pytest

from s6retrack import bundle, cli
from s6retrack.config import fingerprint, load_config
from s6retrack.simulated import mean_echo

MAIN = Path(__file__).parents[1] / "config" / "main.toml"


@pytest.fixture
def fixture_file(tmp_path):
    path = tmp_path / "fixture.nc"
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("fixture_n", 2)
        ds.createVariable("fixture_power", "f4", ("fixture_n",))[:] = [1, 2]
    return path


def test_schema_and_manifest(fixture_file, tmp_path, capsys):
    out = tmp_path / "schema.json"
    assert cli.main(["schema", str(fixture_file), "--json", str(out)]) == 0
    assert "fixture_power" in json.loads(out.read_text())["root"]["variables"]
    args = [
        "manifest",
        str(fixture_file),
        "--out",
        str(tmp_path / "m.json"),
        "--source-url",
        "https://example.invalid/fixture.nc",
    ]
    for name in ("collection", "concept-id", "doi", "version", "citation"):
        args += [f"--{name}", "fixture"]
    with pytest.raises(SystemExit) as usage:
        cli.main(args)  # attribution is required
    assert usage.value.code == 2
    assert cli.main([*args, "--attribution", "fixture"]) == 0


def test_expected_failures_exit_1_without_traceback(tmp_path, capsys):
    assert cli.main(["schema", str(tmp_path / "missing.nc")]) == 1
    assert cli.main(["download", "file:///fixture.nc", "--collection", "FIXTURE"]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_fingerprint_prints_the_hash_of_the_merged_settings(capsys):
    assert cli.main(["fingerprint", str(MAIN)]) == 0
    assert capsys.readouterr().out.split() == [fingerprint(load_config(MAIN)), str(MAIN)]


def test_compare_test_role_refuses_unregistered_settings(tmp_path, monkeypatch, capsys):
    def refuse(config):
        raise bundle.NotRegistered("fixture: not registered")

    monkeypatch.setattr(bundle, "require_registered", refuse)
    monkeypatch.chdir(tmp_path)  # no mission files or selection within reach
    assert cli.main(["compare", str(MAIN), "--role", "test"]) == 1
    error = capsys.readouterr().err
    assert "fixture: not registered" in error
    assert "Traceback" not in error
    assert not list(tmp_path.iterdir())


def test_replay_reproduces_a_stored_echo_and_notices_a_change(tmp_path, capsys):
    config = load_config(MAIN)
    echo = mean_echo(config["simulated"], 2.5, 30)
    power = np.round(10000 * echo).astype(np.uint16)  # made-up counts
    example = {"power": power.tolist(), "config": config}
    for side, estimator in zip("ab", bundle.sides(config), strict=True):
        example[side] = {"gate": float(estimator.run(power[None, :]).gate[0])}
    path = tmp_path / "fixture_example.json"
    path.write_text(json.dumps(example))
    assert cli.main(["replay", str(path)]) == 0
    assert capsys.readouterr().out.count("same as stored") == 2
    example["b"]["gate"] += 0.01
    path.write_text(json.dumps(example))
    assert cli.main(["replay", str(path)]) == 1
    assert "DIFFERENT" in capsys.readouterr().err


def test_site_data_keeps_a_folder_it_did_not_make(tmp_path, capsys):
    source = tmp_path / "bundles" / "fixture"
    source.mkdir(parents=True)
    (source / "bundle.json").write_text("{}")
    site = tmp_path / "site"
    site.mkdir()
    (site / "fixture_keep.txt").write_text("fixture")
    assert cli.main(["site-data", str(source.parent), "--out", str(site)]) == 1
    assert [p.name for p in site.iterdir()] == ["fixture_keep.txt"]
    assert "not replaced" in capsys.readouterr().err
