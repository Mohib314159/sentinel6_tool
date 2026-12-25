import time

import numpy as np
import pytest

from s6retrack.match import (
    RecordStatus,
    TimeOrderError,
    great_circle_distance_m,
    match_records,
    segments,
)

DT_S = 0.05
T0_S = 8.0e8  # seconds since 2000 in 2025, where float64 steps by 0.12 us
TOL = {"time_tol_us": 1000.0, "distance_tol_m": 50.0}


def track(n, t0=T0_S, lat0=10.0, lon0=20.0):
    """A straight ground track at about 5.8 km/s, so about 290 m per record."""
    i = np.arange(n)
    return t0 + i * DT_S, lat0 + i * 0.0025, lon0 + i * 0.0006


def take(stream, keep):
    return tuple(x[keep] for x in stream)


def run(a, b, **kw):
    return match_records(*a, *b, **(TOL | kw))


def count(status, which):
    return int(np.count_nonzero(status == which))


def check_partition(m):
    """Every record has one status, and matched records are exactly the reported pairs."""
    for status, index in ((m.status_a, m.index_a), (m.status_b, m.index_b)):
        assert np.array_equal(np.flatnonzero(status == RecordStatus.MATCHED), index)
        assert sum(count(status, s) for s in RecordStatus) == status.size


def test_distance_by_hand():
    # one degree of a great circle: pi / 180 * 6371008.8 m = 111195.08 m
    assert great_circle_distance_m(0, 0, 1, 0) == pytest.approx(111195.08, abs=0.01)
    assert great_circle_distance_m(60, 0, 60, 0.001) == pytest.approx(111.19508 / 2, abs=1e-4)


@pytest.mark.parametrize(
    "lon1, lon2", [(179.9999, -179.9999), (359.9999, 0.0001), (-0.0001, 0.0001)]
)
def test_distance_across_wraps(lon1, lon2):
    assert great_circle_distance_m(0, lon1, 0, lon2) == pytest.approx(22.239, abs=1e-3)
    assert great_circle_distance_m(0, 200.0, 0, -160.0) == pytest.approx(0.0, abs=1e-6)


def test_identical_streams():
    a = track(500)
    m = run(a, a)
    assert np.array_equal(m.index_a, np.arange(500)) and np.array_equal(m.index_b, np.arange(500))
    s = m.summary()
    assert s["matched_n"] == 500 and s["time_residual_max_abs_us"] == 0 and s["distance_max_m"] == 0
    check_partition(m)


def test_residuals_are_b_minus_a():
    t, lat, lon = track(200)
    m = run((t, lat, lon), (t + 100e-6, lat + 1e-4, lon))
    s = m.summary()
    assert s["matched_n"] == 200
    assert s["time_residual_median_us"] == pytest.approx(100.0, abs=0.2)  # +, since b is later
    assert s["distance_median_m"] == pytest.approx(11.12, abs=0.01)


def test_dropped_records_on_both_sides():
    full = track(100)
    keep_a, keep_b = np.ones(100, bool), np.ones(100, bool)
    keep_a[[0, 10, 11, 50]] = False
    keep_b[[11, 12, 70, 99]] = False
    m = run(take(full, keep_a), take(full, keep_b))
    original_a, original_b = np.flatnonzero(keep_a), np.flatnonzero(keep_b)
    assert np.array_equal(original_a[m.index_a], original_b[m.index_b])
    assert np.array_equal(original_a[m.index_a], np.flatnonzero(keep_a & keep_b))
    assert original_a[m.unmatched_a].tolist() == [12, 70, 99]
    assert original_b[m.unmatched_b].tolist() == [0, 10, 50]
    assert count(m.status_a, RecordStatus.NO_CANDIDATE) == 3
    check_partition(m)


def test_streams_that_start_one_record_apart_are_aligned_by_time():
    full = track(100)
    m = run(take(full, slice(0, 99)), take(full, slice(1, 100)))
    assert np.array_equal(m.index_a, m.index_b + 1) and m.index_a.size == 98


@pytest.mark.parametrize("shift", [-1, 1])
def test_one_sample_clock_slip_is_caught_by_position(shift):
    """Times agree perfectly but belong to the neighbouring echo. Nothing may match."""
    t, lat, lon = track(100)
    m = run((t, lat, lon), (t + shift * DT_S, lat, lon))
    assert m.index_a.size == 0
    assert count(m.status_a, RecordStatus.POSITION_REJECTED) == 99
    assert count(m.status_a, RecordStatus.NO_CANDIDATE) == 1
    assert m.summary()["rejected_distance_median_m"] == pytest.approx(286, abs=5)
    assert np.isnan(m.summary()["distance_max_m"])
    check_partition(m)


def test_half_sample_clock_offset_does_not_match():
    t, lat, lon = track(100)
    m = run((t, lat, lon), (t + DT_S / 2, lat, lon))
    assert m.index_a.size == 0 and count(m.status_a, RecordStatus.NO_CANDIDATE) == 100


@pytest.mark.parametrize("bad", [{"time_tol_us": 25_001.0}, {"distance_tol_m": 200.0}])
def test_tolerance_that_allows_a_slip_is_refused(bad):
    a = track(100)
    with pytest.raises(ValueError, match="one-sample slip"):
        run(a, a, **bad)


def test_ambiguous_pair_is_not_chosen():
    """b has two records near a[5], one of them clearly nearer. Still no choice is made."""
    t, lat, lon = track(20)
    b = tuple(np.insert(x, 6, x[5]) for x in (t, lat, lon))
    b[0][6] += 500e-6
    m = run((t, lat, lon), b)
    assert m.indices("a", RecordStatus.AMBIGUOUS).tolist() == [5]
    assert m.indices("b", RecordStatus.AMBIGUOUS).tolist() == [5, 6]
    assert m.index_a.size == 19 and 5 not in m.index_a
    check_partition(m)


def test_position_does_not_break_a_tie():
    t, lat, lon = track(20)
    b = tuple(np.insert(x, 6, x[5]) for x in (t, lat, lon))
    b[0][6] += 500e-6
    b[1][6] += 1.0  # the second candidate is 111 km away
    assert run((t, lat, lon), b).indices("a", RecordStatus.AMBIGUOUS).tolist() == [5]


def test_ambiguity_spreads_along_a_chain():
    """a0 - b0 - a1 - b1, each within tolerance of the next: none of the four is certain."""
    t, lat, lon = track(20)
    a = tuple(np.insert(x, 6, x[5]) for x in (t, lat, lon))
    b = tuple(np.insert(x, 6, x[5]) for x in (t, lat, lon))
    a[0][6], b[0][5], b[0][6] = t[5] + 1200e-6, t[5] + 600e-6, t[5] + 1800e-6
    m = run(a, b)
    assert m.indices("a", RecordStatus.AMBIGUOUS).tolist() == [5, 6]
    assert m.indices("b", RecordStatus.AMBIGUOUS).tolist() == [5, 6]


def test_duplicate_timestamps():
    full = track(20)
    b = tuple(np.insert(x, 6, x[5]) for x in full)
    m = run(full, b)
    assert m.indices("b", RecordStatus.DUPLICATE_TIME).tolist() == [5, 6]
    assert m.indices("a", RecordStatus.AMBIGUOUS).tolist() == [5]
    assert m.segments_b.tolist() == [[0, 6], [6, 21]]  # time strictly increases inside a run
    check_partition(m)
    swapped = run(b, full)
    assert swapped.indices("a", RecordStatus.DUPLICATE_TIME).tolist() == [5, 6]
    check_partition(swapped)


def test_backwards_time_raises():
    t, lat, lon = track(20)
    t[10] -= 0.2
    with pytest.raises(TimeOrderError, match="record 10"):
        run((t, lat, lon), track(20))
    with pytest.raises(TimeOrderError):
        segments(t, DT_S, 0.001)


def test_missing_time_or_position_is_reported():
    a, b = track(20), track(20)
    a[0][3] = np.nan
    b[1][7] = np.nan
    m = run(a, b)
    assert m.indices("a", RecordStatus.INVALID).tolist() == [3]
    assert m.indices("b", RecordStatus.NO_CANDIDATE).tolist() == [3]
    assert m.indices("b", RecordStatus.INVALID).tolist() == [7]
    assert m.indices("a", RecordStatus.POSITION_REJECTED).tolist() == [7]
    assert m.index_a.size == 18
    check_partition(m)


def test_track_across_dateline_with_different_conventions():
    n = 200
    t, lat, lon = track(n, lon0=179.95)
    west = np.where(lon > 180.0, lon - 360.0, lon)
    assert west.min() < 0 < west.max()
    m = run((t, lat, west), (t, lat, lon))
    assert m.index_a.size == n and m.summary()["distance_max_m"] < 1e-3


def test_segments_split_at_gaps():
    t, lat, lon = track(100)
    keep = np.r_[0:40, 45:100]
    m = run((t, lat, lon), (t[keep], lat[keep], lon[keep]))
    assert m.segments_a.tolist() == [[0, 100]]
    assert m.segments_b.tolist() == [[0, 40], [40, 95]]


def test_uniform_segments():
    t = T0_S + np.array([0, 1, 2, 4, 5, 5, 6, 7.3, 8.3]) * DT_S
    # breaks: a missing record, a duplicate, a step 30 % too long
    assert segments(t, DT_S, 0.001).tolist() == [[0, 3], [3, 5], [5, 7], [7, 9]]
    assert segments(t[:0], DT_S, 0.001).shape == (0, 2)
    with pytest.raises(ValueError):
        segments(t, DT_S, 0.03)  # wide enough to be meaningless


def test_missing_time_breaks_a_segment():
    t = track(6)[0]
    t[2] = np.nan
    assert segments(t, DT_S, 0.001).tolist() == [[0, 2], [2, 3], [3, 6]]


def test_datetime64_keeps_nanoseconds():
    """Whole nanoseconds since 1970 do not fit float64. The residual must still be exact."""
    n = 50
    _, lat, lon = track(n)
    t = np.datetime64("2025-05-01T00:00:00", "ns") + np.arange(n) * np.timedelta64(50_000_000, "ns")
    assert np.float64(t[1].astype(np.int64) + 37) - np.float64(t[1].astype(np.int64)) != 37
    m = run((t, lat, lon), (t + np.timedelta64(37, "ns"), lat, lon))
    assert m.index_a.size == n
    assert m.time_residual_us == pytest.approx(np.full(n, 0.037), abs=1e-5)
    assert m.time_resolution_us == pytest.approx(0.001)


def test_nat_is_missing():
    _, lat, lon = track(5)
    t = np.datetime64("2025-05-01", "ns") + np.arange(5) * np.timedelta64(50, "ms")
    t[0] = np.datetime64("NaT", "ns")
    m = run((t, lat, lon), (t, lat, lon))
    assert m.indices("a", RecordStatus.INVALID).tolist() == [0] and m.index_a.size == 4


def test_float_time_precision_is_reported_and_enforced():
    a = track(50)
    assert run(a, a).time_resolution_us == pytest.approx(0.119, abs=0.001)  # 2**-23 s
    with pytest.raises(ValueError, match="finer than stored time"):
        run(a, a, time_tol_us=0.1)
    with pytest.raises(TypeError, match="float32"):
        run((a[0].astype(np.float32), *a[1:]), a)


def test_refuses_mixed_time_types_and_fill_values():
    a = track(5)
    dt = np.datetime64("2025-05-01", "ns") + np.arange(5) * np.timedelta64(50, "ms")
    with pytest.raises(TypeError, match="datetime64"):
        run(a, (dt, *a[1:]))
    with pytest.raises(ValueError, match="fill value"):
        run(a, (a[0], a[1], np.full(5, 2147.483647)))


@pytest.mark.parametrize("n_a, n_b", [(0, 5), (5, 0), (0, 0)])
def test_empty_streams(n_a, n_b):
    m = run(track(n_a), track(n_b))
    assert m.index_a.size == 0 and m.status_a.size == n_a and m.status_b.size == n_b
    assert m.summary()["matched_n"] == 0


def test_random_drops_jitter_and_size():
    """70 000 records, 5 % lost at random on each side, 20 us clock jitter."""
    rng = np.random.default_rng(3)
    n = 70_000
    i = np.arange(n)
    t = T0_S + i * DT_S
    lat, lon = 66.0 * np.sin(i * 4e-5), (i * 6e-4) % 360.0
    keep_a, keep_b = rng.random(n) > 0.05, rng.random(n) > 0.05
    noisy = t + rng.uniform(-20e-6, 20e-6, n)
    start = time.perf_counter()
    m = run(take((t, lat, lon), keep_a), take((noisy, lat, lon), keep_b))
    assert time.perf_counter() - start < 2.0
    truth = keep_a & keep_b
    assert np.array_equal(np.flatnonzero(keep_a)[m.index_a], np.flatnonzero(truth))
    assert np.array_equal(np.flatnonzero(keep_b)[m.index_b], np.flatnonzero(truth))
    assert m.summary()["time_residual_max_abs_us"] <= 20.3
    check_partition(m)
