import json

import netCDF4
import pytest

from s6retrack import cli


@pytest.fixture
def fixture_file(tmp_path):
    path = tmp_path / "fixture.nc"
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("fixture_n", 2)
        ds.createVariable("fixture_power", "f4", ("fixture_n",))[:] = [1, 2]
    return path


@pytest.mark.parametrize("command", ["study", "site-data"])
def test_unimplemented_exits_2(command, capsys):
    assert cli.main([command, "--anything"]) == 2
    assert "not implemented" in capsys.readouterr().err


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
