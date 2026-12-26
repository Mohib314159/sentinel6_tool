"""The written results say what the result folders say."""

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WRITER = runpy.run_path(str(ROOT / "scripts/write_results.py"))


@pytest.mark.parametrize("name", ["docs/RESULTS.md", "docs/WALKTHROUGH.md", "README.md"])
def test_no_number_in_the_documents_was_typed_or_is_out_of_date(name):
    path = ROOT / name
    assert path.read_text(encoding="utf-8") == WRITER["documents"]()[path]


def test_the_site_shows_the_published_results():
    for name in WRITER["NAMES"]:
        shown = (ROOT / f"site/data/{name}/bundle.json").read_bytes()
        assert shown == (ROOT / f"bundles/test/{name}/bundle.json").read_bytes()


def test_the_published_results_come_from_the_locked_rules():
    for bundle in WRITER["load"]().values():
        assert bundle["made_with_commit"] == WRITER["RULES_COMMIT"]
