import numpy as np
import pytest
from fixtures import CONFIG, fixture_pass

from s6retrack.bundle import sides
from s6retrack.experiment import run_pair
from s6retrack.stacking import averaged_echo_shift, groups_of


def test_groups_stay_inside_segment_and_mask():
    mask = np.ones(20, dtype=bool)
    mask[9] = False
    assert groups_of(mask, np.array([[0, 12], [12, 20]]), 4).tolist() == [0, 4, 12, 16]


def test_averaging_removes_the_part_caused_by_speckle():
    """Broad made-up echoes: smoothing moves noisy ones a lot and their average hardly."""
    data = fixture_pass(7, 2400, looks=60)
    a, b = sides(CONFIG)
    out = averaged_echo_shift(data, run_pair(data, a, b, CONFIG), a, b, CONFIG, 3)
    assert out["groups"] >= 5
    assert out["single_cm"] < 3 * out["averaged_cm"] < 0


def test_without_speckle_nothing_changes():
    data = fixture_pass(8, 1200, looks=None)
    a, b = sides(CONFIG)
    run = run_pair(data, a, b, CONFIG)
    out = averaged_echo_shift(data, run, a, b, CONFIG, 2)
    if out["groups"]:
        assert out["averaged_cm"] == pytest.approx(out["single_cm"], abs=0.05)


def test_no_data_is_not_zero():
    data = fixture_pass(9, 1200)
    a, b = sides(CONFIG)
    out = averaged_echo_shift(data, run_pair(data, a, b, CONFIG), a, b, CONFIG, 5)
    assert out == {"groups": 0, "single_cm": None, "averaged_cm": None}
