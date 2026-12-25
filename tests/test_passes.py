import numpy as np
import pytest

from s6retrack.passes import CM_PER_GATE, ocog_gate, running_median


def test_one_gate_is_19_centimetres():
    # c / (2 * 790 MHz) by hand: 299792458 / 1.58e9 = 0.18974206 m
    assert pytest.approx(18.974206, abs=1e-6) == CM_PER_GATE


def test_running_median_equals_numpy_and_stays_inside_segments():
    rng = np.random.default_rng(0)
    x = rng.normal(size=300)
    x[rng.random(300) < 0.3] = np.nan
    seg = np.array([[0, 120], [120, 121], [121, 300]])
    got = running_median(x, seg, 21, 11)
    for start, stop in seg:
        for i in range(start, stop):
            near = x[max(start, i - 10) : min(stop, i + 11)]
            near = near[~np.isnan(near)]
            if near.size >= 11:
                assert got[i] == pytest.approx(np.median(near))
            else:
                assert np.isnan(got[i])


def test_ocog_gate_by_hand():
    # one step from 0 to 10: amplitude 10, level 8, crossing 0.8 of the way from gate 3 to 4
    y = np.zeros((2, 12))
    y[0, 4:9] = 10
    gate = ocog_gate(y)
    assert gate[0] == pytest.approx(3.8)
    assert np.isnan(gate[1])  # an all-zero echo has no gate
