import json

import netCDF4
import numpy as np
import pytest

from s6retrack import schema


@pytest.fixture
def fixture_file(tmp_path):
    path = tmp_path / "fixture.nc"
    with netCDF4.Dataset(path, "w") as ds:
        ds.fixture_title = "artificial"
        outer = ds.createGroup("fixture_outer")
        inner = outer.createGroup("fixture_inner")
        inner.createDimension("fixture_n", None)
        scaled = inner.createVariable("fixture_scaled", "i2", ("fixture_n",), fill_value=-999)
        scaled.set_auto_maskandscale(False)
        scaled.scale_factor = 0.5
        scaled.add_offset = 10.0
        scaled.units = "fixture_unit"
        scaled[:] = np.array([2, -999, 8, -999], dtype="i2")
        flag = inner.createVariable("fixture_flag", "u1", ("fixture_n",))
        flag.flag_values = np.array([0, 1], dtype="u1")
        flag.flag_meanings = "fixture_good fixture_bad"
        flag[:] = [0, 1, 1, 0]
        floats = inner.createVariable("fixture_float", "f8", ("fixture_n",), fill_value=np.nan)
        floats[:] = np.ma.masked_invalid([1.0, np.nan, 3.0, 2.0])
        ds.createDimension("fixture_a", 3)
        ds.createDimension("fixture_b", 5)
        power = ds.createVariable(
            "fixture_power", "f4", ("fixture_a", "fixture_b"), chunksizes=(1, 5), zlib=True
        )
        power.flag_masks = np.array([1, 2], dtype="i4")
    return path


def test_groups_scaling_fills_flags(fixture_file, monkeypatch):
    monkeypatch.setattr(schema, "STATS_BLOCK", 3)
    result = schema.dump_schema(fixture_file)
    root = result["root"]
    assert root["attributes"]["fixture_title"] == "artificial"
    assert root["variables"]["fixture_power"]["chunking"] == [1, 5]
    assert root["variables"]["fixture_power"]["shape"] == [3, 5]
    assert "statistics" not in root["variables"]["fixture_power"]
    inner = root["groups"]["fixture_outer"]["groups"]["fixture_inner"]
    assert inner["dimensions"]["fixture_n"] == {"size": 4, "unlimited": True}
    scaled = inner["variables"]["fixture_scaled"]
    assert scaled["attributes"]["scale_factor"] == 0.5
    assert scaled["attributes"]["_FillValue"] == -999
    stats = scaled["statistics"]
    assert (stats["fill_count"], stats["min_raw"], stats["max_raw"]) == (2, 2, 8)
    assert (stats["min_scaled"], stats["max_scaled"]) == (11.0, 14.0)
    flag = inner["variables"]["fixture_flag"]["attributes"]
    assert flag["flag_values"] == [0, 1]
    assert flag["flag_meanings"] == "fixture_good fixture_bad"
    floats = inner["variables"]["fixture_float"]
    assert floats["statistics"]["fill_count"] + floats["statistics"]["nan_count"] == 1
    assert floats["statistics"]["max_raw"] == 3.0

    assert json.loads(schema.to_json(result)) == result
    text = schema.to_markdown(result)
    for expected in (
        "/fixture_outer/fixture_inner/fixture_scaled",
        "scale_factor",
        "flag_meanings",
        "fixture_bad",
        "_FillValue",
    ):
        assert expected in text
