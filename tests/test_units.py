import numpy as np
import pytest

from s6retrack.contracts import C_M_PER_S, GateGeometry
from s6retrack.units import (
    UnresolvedConventionError,
    gate_displacement_from_one_way_m,
    one_way_m_from_gate_displacement,
    one_way_range_m_from_two_way_delay_s,
    range_from_gate,
    sea_surface_height_m_from_altitude_and_range,
    two_way_delay_s_from_one_way_range_m,
)

# Round numbers for hand arithmetic, NOT product values.
GEOM = GateGeometry(n_gates=256, spacing_s=2.5e-9, ref_gate=128.0, source="made up for tests")
TRACKER_M = 1_340_000.0


def test_two_way_delay_is_halved():
    # 1 us out and back: light covers 299.792458 m, the surface is half of that away
    assert one_way_range_m_from_two_way_delay_s(1e-6) == pytest.approx(149.896229, abs=1e-9)
    assert two_way_delay_s_from_one_way_range_m(149.896229) == pytest.approx(1e-6, rel=1e-12)


def test_gate_displacement_by_hand():
    # 12.5 gates * 2.5 ns = 31.25 ns; 31.25e-9 * 299792458 / 2 = 4.68425715625 m
    assert one_way_m_from_gate_displacement(12.5, GEOM) == pytest.approx(4.68425715625, abs=1e-12)
    assert gate_displacement_from_one_way_m(4.68425715625, GEOM) == pytest.approx(12.5, abs=1e-9)


def test_later_echo_is_longer_range():
    early, late = (range_from_gate(TRACKER_M, g, GEOM, {})[0] for g in (127.0, 129.0))
    assert early < TRACKER_M < late
    assert late - early == pytest.approx(C_M_PER_S * 2.5e-9, abs=1e-8)  # 2 gates, halved once


def test_reference_gate_returns_tracker_range():
    assert range_from_gate(TRACKER_M, 128.0, GEOM, {})[0] == TRACKER_M


def test_breakdown_adds_up_and_shows_signs():
    total, terms = range_from_gate(
        TRACKER_M, 140.5, GEOM, {"dry_troposphere": -2.3, "bias": 0.5}, signs={"bias": -1}
    )
    assert [t.name for t in terms] == ["tracker_range", "gate_offset", "dry_troposphere", "bias"]
    assert [t.sign for t in terms] == [1, 1, 1, -1]
    assert {t.unit for t in terms} == {"m"}
    assert total == pytest.approx(1_340_000 + 4.68425715625 - 2.3 - 0.5, abs=1e-9)
    assert total == sum(t.sign * t.value for t in terms)
    assert "made up for tests" in terms[1].how


def test_arrays_keep_failures_as_nan():
    gate = np.array([128.0, np.nan, 129.0])
    total, terms = range_from_gate(np.full(3, TRACKER_M), gate, GEOM, {"x": np.array([1, 1, 2.0])})
    assert np.isnan(total).tolist() == [False, True, False]
    assert total[0] == TRACKER_M + 1.0
    assert terms[2].value.tolist() == [1.0, 1.0, 2.0]


@pytest.mark.parametrize("source", ["UNSET", "unset", "", "  "])
def test_refuses_uncited_geometry(source):
    geom = GateGeometry(256, 2.5e-9, 128.0, source)
    with pytest.raises(UnresolvedConventionError):
        range_from_gate(TRACKER_M, 128.0, geom, {})
    with pytest.raises(UnresolvedConventionError):
        one_way_m_from_gate_displacement(1.0, geom)
    with pytest.raises(UnresolvedConventionError):
        gate_displacement_from_one_way_m(1.0, geom)


def test_default_geometry_is_refused():
    with pytest.raises(UnresolvedConventionError):
        range_from_gate(TRACKER_M, 128.0, GateGeometry(256, 2.5e-9, 128.0), {})


@pytest.mark.parametrize("spacing", [2.5, 0.37, 0.0, -2.5e-9, np.nan])
def test_refuses_spacing_in_other_units(spacing):
    with pytest.raises(ValueError, match="spacing_s"):
        range_from_gate(TRACKER_M, 128.0, GateGeometry(256, spacing, 128.0, "test"), {})


@pytest.mark.parametrize("wrong", [30.0, 1340.0, 1.34e9, -1.34e6, 2147483647.0, np.inf])
def test_refuses_what_is_not_a_range(wrong):
    # a sea-surface height, km, mm, a sign error, an integer fill value, infinity
    with pytest.raises(ValueError, match="tracker_range_m"):
        range_from_gate(wrong, 128.0, GEOM, {})


def test_refuses_float32_range():
    # 1 cm is lost entirely in float32 at this size
    assert np.float32(TRACKER_M) + np.float32(0.01) == np.float32(TRACKER_M)
    with pytest.raises(TypeError, match="float32"):
        range_from_gate(np.float32(TRACKER_M), 128.0, GEOM, {})


@pytest.mark.parametrize("name", ["altitude", "sea_surface_height", "geoid", "mss_cnes", "SSH"])
def test_refuses_heights_as_corrections(name):
    with pytest.raises(ValueError, match="height"):
        range_from_gate(TRACKER_M, 128.0, GEOM, {name: 1.0})


def test_refuses_bad_corrections():
    with pytest.raises(ValueError, match="exceeds"):
        range_from_gate(TRACKER_M, 128.0, GEOM, {"dry": -2300.0})  # mm
    with pytest.raises(ValueError, match="not present"):
        range_from_gate(TRACKER_M, 128.0, GEOM, {"dry": -2.3}, signs={"wet": -1})
    with pytest.raises(ValueError, match=r"\+1 or -1"):
        range_from_gate(TRACKER_M, 128.0, GEOM, {"dry": -2.3}, signs={"dry": 0})


@pytest.mark.parametrize("gate", [-0.1, 255.1, 400.0, np.inf])
def test_refuses_gate_outside_window(gate):
    with pytest.raises(ValueError, match="window"):
        range_from_gate(TRACKER_M, gate, GEOM, {})


def test_no_silent_broadcast():
    with pytest.raises(ValueError, match="shapes differ"):
        range_from_gate(np.full(3, TRACKER_M), np.full((3, 1), 128.0), GEOM, {})
    with pytest.raises(ValueError, match="shape"):
        range_from_gate(np.full(3, TRACKER_M), np.full(3, 128.0), GEOM, {"x": np.ones(2)})


def test_sea_surface_height():
    ssh = sea_surface_height_m_from_altitude_and_range
    assert ssh(1_340_030.0, 1_340_000.0) == 30.0
    with pytest.raises(ValueError, match="identical"):
        ssh(np.full(2, TRACKER_M), np.full(2, TRACKER_M))
    with pytest.raises(ValueError, match="not a possible"):
        ssh(1_350_000.0, 1_340_000.0)
