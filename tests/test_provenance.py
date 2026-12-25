import hashlib
import inspect
import json

import netCDF4
import pytest

from s6retrack import provenance

FIELDS = {
    "collection": "FIXTURE",
    "concept_id": "fixture-concept",
    "doi": "fixture-doi",
    "version": "fixture-version",
    "citation": "fixture citation",
    "attribution": "fixture attribution",
}


@pytest.fixture
def fixture_file(tmp_path):
    path = tmp_path / "fixture.nc"
    with netCDF4.Dataset(path, "w") as ds:
        ds.fixture_baseline = "X00"
    return path


def test_manifest_hash_and_fields(fixture_file, tmp_path):
    manifest = provenance.build_manifest(
        [fixture_file], source_url="https://example.invalid/fixture.nc?sig=secret", **FIELDS
    )
    granule = manifest["granules"][0]
    assert granule["sha256"] == hashlib.sha256(fixture_file.read_bytes()).hexdigest()
    assert granule["size"] == fixture_file.stat().st_size
    assert granule["source_url"] == "https://example.invalid/fixture.nc"
    assert granule["processing_baseline"]["value"] == "X00"
    assert manifest["attribution"] == "fixture attribution"
    provenance.write_manifest(manifest, tmp_path / "out/manifest.json")
    assert json.loads((tmp_path / "out/manifest.json").read_text()) == manifest


def test_attribution_has_no_default_and_bad_input_refused(fixture_file):
    parameter = inspect.signature(provenance.build_manifest).parameters["attribution"]
    assert parameter.default is inspect.Parameter.empty
    with pytest.raises(provenance.ProvenanceError, match="attribution"):
        provenance.build_manifest([fixture_file], **{**FIELDS, "attribution": " "})
    with pytest.raises(provenance.ProvenanceError, match="source URL"):
        provenance.build_manifest([fixture_file], **FIELDS)


def test_changed_since_download_refused(fixture_file):
    record = fixture_file.with_name("fixture.nc.download.json")
    record.write_text(json.dumps({"sha256": "0" * 64, "source_url": "https://example.invalid/f"}))
    with pytest.raises(provenance.ProvenanceError, match="changed"):
        provenance.build_manifest([fixture_file], **FIELDS)
