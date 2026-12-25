"""One-to-one matching of two time-ordered 20 Hz record sets, and uninterrupted runs.

Time and position are two separate checks and both must pass. Position never breaks a tie in
time: if two records are possible, neither is chosen and all of them are reported.

Why two checks. If one stream's clock slips by exactly one sample, every record still finds a
partner at the same time, with zero residual, and every pair is wrong. The position then
disagrees by one along-track step. That only works while both tolerances are smaller than
half a step, so larger tolerances are refused.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .contracts import FloatArray

MEAN_EARTH_RADIUS_M = 6_371_008.8
"""Mean radius of the reference ellipsoid (2a + b) / 3 for WGS 84. A sphere is within about
0.5 % of ellipsoidal distance, which is far below any tolerance used here."""

IntArray = NDArray[np.int64]


class TimeOrderError(ValueError):
    """Time runs backwards, so the records are not one time-ordered stream."""


class RecordStatus(IntEnum):
    """Exactly one per input record, so the counts add up to the number of records."""

    MATCHED = 0
    NO_CANDIDATE = 1  # nothing on the other side within the time tolerance
    POSITION_REJECTED = 2  # time agrees, position is too far or missing on the other side
    AMBIGUOUS = 3  # more than one possible partner, or the partner has more than one
    DUPLICATE_TIME = 4  # shares its timestamp with another record of the same stream
    INVALID = 5  # its own time or position is missing


@dataclass(frozen=True)
class MatchResult:
    """Pairs are (index_a[i], index_b[i]) into the ORIGINAL inputs, in time order."""

    index_a: IntArray
    index_b: IntArray
    time_residual_us: FloatArray  # t_b - t_a
    distance_m: FloatArray
    status_a: NDArray[np.int8]
    status_b: NDArray[np.int8]
    rejected_index_a: IntArray  # pairs that agreed in time but not in position
    rejected_index_b: IntArray
    rejected_distance_m: FloatArray
    segments_a: IntArray  # half-open [start, stop) runs in which time strictly increases, no gaps
    segments_b: IntArray
    time_resolution_us: float  # spacing of the numbers used to store time

    def indices(self, side: str, *status: RecordStatus) -> IntArray:
        values = {"a": self.status_a, "b": self.status_b}[side]
        return np.flatnonzero(np.isin(values, [int(s) for s in status]))

    @property
    def unmatched_a(self) -> IntArray:
        return np.flatnonzero(self.status_a != RecordStatus.MATCHED)

    @property
    def unmatched_b(self) -> IntArray:
        return np.flatnonzero(self.status_b != RecordStatus.MATCHED)

    def summary(self) -> dict[str, float | int]:
        """Plain numbers for a run file. Medians are signed; NaN when nothing matched."""
        out: dict[str, float | int] = {"matched_n": int(self.index_a.size)}
        for side, status in (("a", self.status_a), ("b", self.status_b)):
            out[f"records_{side}_n"] = int(status.size)
            for s in RecordStatus:
                if s is not RecordStatus.MATCHED:
                    out[f"{s.name.lower()}_{side}_n"] = int(np.count_nonzero(status == s))
        some = self.index_a.size > 0
        dt, dist = self.time_residual_us, self.distance_m
        out["time_residual_median_us"] = float(np.median(dt)) if some else float("nan")
        out["time_residual_max_abs_us"] = float(np.max(np.abs(dt))) if some else float("nan")
        out["distance_median_m"] = float(np.median(dist)) if some else float("nan")
        out["distance_max_m"] = float(np.max(dist)) if some else float("nan")
        out["rejected_distance_median_m"] = (
            float(np.nanmedian(self.rejected_distance_m))
            if np.any(np.isfinite(self.rejected_distance_m))
            else float("nan")
        )
        out["time_resolution_us"] = self.time_resolution_us
        return out


def great_circle_distance_m(
    lat1_deg: ArrayLike, lon1_deg: ArrayLike, lat2_deg: ArrayLike, lon2_deg: ArrayLike
) -> FloatArray:
    """Haversine distance on a sphere, accurate also for points only metres apart.

    Longitudes may use -180..180 or 0..360, even mixed: sin(dlon / 2)**2 repeats every 360 deg.
    """
    lat1, lat2 = (np.radians(np.asarray(x, dtype=np.float64)) for x in (lat1_deg, lat2_deg))
    dlon = np.radians(np.asarray(lon2_deg, dtype=np.float64) - np.asarray(lon1_deg, np.float64))
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2.0 * MEAN_EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


def match_records(
    t_a: ArrayLike,
    lat_a_deg: ArrayLike,
    lon_a_deg: ArrayLike,
    t_b: ArrayLike,
    lat_b_deg: ArrayLike,
    lon_b_deg: ArrayLike,
    *,
    time_tol_us: float,
    distance_tol_m: float,
    max_step_s: float | None = None,
) -> MatchResult:
    """Match records of stream b to stream a, one to one, or say why not.

    Times are float64 seconds since a shared epoch, or datetime64; both streams the same kind.
    Neither tolerance has a default because neither has a universal value: choose them from
    the residuals that this function reports. `max_step_s` is the longest step that is not a
    gap (default 1.5 times the median step) and only affects the reported segments.

    Raises TimeOrderError if time runs backwards, and ValueError if a tolerance is so wide
    that a slip of one sample could pass, or finer than the stored time can resolve.
    """
    raw_a, raw_b = _time_array(t_a, "t_a"), _time_array(t_b, "t_b")
    if (raw_a.dtype.kind == "M") != (raw_b.dtype.kind == "M"):
        raise TypeError("one time is datetime64 and the other is float: convert explicitly first")
    pos_a = _position(lat_a_deg, lon_a_deg, raw_a.size, "a")
    pos_b = _position(lat_b_deg, lon_b_deg, raw_b.size, "b")
    if not (time_tol_us > 0 and distance_tol_m > 0):
        raise ValueError("both tolerances must be positive")

    origin = _origin(raw_a, raw_b)
    rel_a, rel_b = _seconds_from(raw_a, origin), _seconds_from(raw_b, origin)
    time_tol_s = time_tol_us * 1e-6
    resolution_s = max(_time_resolution_s(raw_a), _time_resolution_s(raw_b))
    if time_tol_s < 2.0 * resolution_s:
        raise ValueError(
            f"time_tol_us={time_tol_us:g} is finer than stored time can resolve "
            f"({resolution_s * 1e6:.3g} us per step of the number format)"
        )

    segments_a = _runs(rel_a, max_step_s, "t_a")
    segments_b = _runs(rel_b, max_step_s, "t_b")
    for rel, pos, side in ((rel_a, pos_a, "a"), (rel_b, pos_b, "b")):
        _refuse_wide_tolerances(rel, pos, time_tol_s, distance_tol_m, side)

    # Records with a usable time take part in the search even if they are duplicates or lack a
    # position: leaving them out would hide an ambiguity.
    pool_a, pool_b = np.flatnonzero(~np.isnan(rel_a)), np.flatnonzero(~np.isnan(rel_b))
    ta, tb = rel_a[pool_a], rel_b[pool_b]
    first = np.searchsorted(tb, ta - time_tol_s, side="left")
    count = np.searchsorted(tb, ta + time_tol_s, side="right") - first
    pa = np.repeat(np.arange(ta.size), count)
    pb = np.arange(pa.size) - np.repeat(np.cumsum(count) - count, count) + np.repeat(first, count)

    only_a = count[pa] == 1
    only_b = np.bincount(pb, minlength=tb.size)[pb] == 1
    mutual = (_nearest(ta, tb)[pa] == pb) & (_nearest(tb, ta)[pb] == pa) if pa.size else only_a
    clear = only_a & only_b & mutual

    ia, ib = pool_a[pa], pool_b[pb]
    status_a = np.full(rel_a.size, RecordStatus.NO_CANDIDATE, dtype=np.int8)
    status_b = np.full(rel_b.size, RecordStatus.NO_CANDIDATE, dtype=np.int8)
    status_a[ia[~clear]] = RecordStatus.AMBIGUOUS
    status_b[ib[~clear]] = RecordStatus.AMBIGUOUS

    ia, ib = ia[clear], ib[clear]
    residual_us = (rel_b[ib] - rel_a[ia]) * 1e6
    distance = great_circle_distance_m(pos_a[0][ia], pos_a[1][ia], pos_b[0][ib], pos_b[1][ib])
    near = distance <= distance_tol_m  # a missing position is NaN, which is never near
    status_a[ia] = np.where(near, RecordStatus.MATCHED, RecordStatus.POSITION_REJECTED)
    status_b[ib] = np.where(near, RecordStatus.MATCHED, RecordStatus.POSITION_REJECTED)

    # A record's own defect is the more useful reason. Neither can be MATCHED: a duplicate
    # always leaves two candidates for its partner, and a missing position is never near.
    # The exception is a duplicate with no partner at all, which is relabelled here.
    for status, rel, pos in ((status_a, rel_a, pos_a), (status_b, rel_b, pos_b)):
        status[_duplicated(rel)] = RecordStatus.DUPLICATE_TIME
        status[np.isnan(rel) | np.isnan(pos[0]) | np.isnan(pos[1])] = RecordStatus.INVALID

    return MatchResult(
        index_a=ia[near],
        index_b=ib[near],
        time_residual_us=residual_us[near],
        distance_m=distance[near],
        status_a=status_a,
        status_b=status_b,
        rejected_index_a=ia[~near],
        rejected_index_b=ib[~near],
        rejected_distance_m=distance[~near],
        segments_a=segments_a,
        segments_b=segments_b,
        time_resolution_us=resolution_s * 1e6,
    )


def segments(t: ArrayLike, dt_nominal_s: float, tol_s: float) -> IntArray:
    """Uninterrupted, uniformly spaced runs as half-open index pairs, shape (n_runs, 2).

    Two neighbours belong together when their step is within `tol_s` of `dt_nominal_s`. A gap,
    a duplicate timestamp or a missing time ends the run. Every record is in exactly one run,
    so a lone record is a run of length one. Raises TimeOrderError if time runs backwards.
    """
    if not (dt_nominal_s > 0 and 0 < tol_s < 0.5 * dt_nominal_s):
        raise ValueError("need dt_nominal_s > 0 and 0 < tol_s < dt_nominal_s / 2")
    raw = _time_array(t, "t")
    if _time_resolution_s(raw) > tol_s:
        raise ValueError("tol_s is finer than the stored time can resolve")
    rel = _seconds_from(raw, _origin(raw))
    _require_forward(rel, "t")
    return _split(np.abs(np.diff(rel) - dt_nominal_s) <= tol_s, rel.size)


def _time_array(t: ArrayLike, name: str) -> NDArray:
    arr = np.asarray(t)
    if arr.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    if arr.dtype.kind == "M":
        return arr.astype("datetime64[ns]")
    if arr.dtype != np.float64:
        # float32 seconds since 2000 step by 64 s; integers do not say which unit they are in
        raise TypeError(f"{name} is {arr.dtype}: need float64 seconds or datetime64")
    if np.any(np.isinf(arr)):
        raise ValueError(f"{name} has infinite values")
    return arr


def _origin(*raw: NDArray):
    """A time taken from the data, so that differences are small before they become floats.

    Nanoseconds since 1970 are above 2**53, so converting them straight to float64 would round
    to 256 ns. Subtracting first is exact for datetime64, and for float64 seconds too.
    """
    for arr in raw:
        ok = arr[~np.isnat(arr)] if arr.dtype.kind == "M" else arr[~np.isnan(arr)]
        if ok.size:
            return ok[0]
    return np.datetime64(0, "ns") if raw[0].dtype.kind == "M" else np.float64(0.0)


def _seconds_from(raw: NDArray, origin) -> FloatArray:
    if raw.dtype.kind != "M":
        return raw - origin
    missing = np.isnat(raw)
    ns = (raw - origin).astype(np.int64)
    out = ns / 1e9
    out[missing] = np.nan
    return out


def _time_resolution_s(raw: NDArray) -> float:
    if raw.dtype.kind == "M":
        return 1e-9
    ok = np.abs(raw[~np.isnan(raw)])
    return float(np.spacing(ok.max())) if ok.size else 0.0


def _position(lat: ArrayLike, lon: ArrayLike, n: int, side: str) -> tuple[FloatArray, FloatArray]:
    lat_arr, lon_arr = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
    if lat_arr.shape != (n,) or lon_arr.shape != (n,):
        raise ValueError(f"time, latitude and longitude of stream {side} differ in length")
    if np.any(np.abs(lat_arr) > 90.0) or np.any((lon_arr < -180.0) | (lon_arr > 360.0)):
        raise ValueError(f"stream {side} has impossible coordinates (unmasked fill value?)")
    return lat_arr, lon_arr


def _require_forward(rel_s: FloatArray, name: str) -> None:
    """Equal neighbours are duplicates and are handled later; a step backwards is an error."""
    where = np.flatnonzero(~np.isnan(rel_s))
    back = np.flatnonzero(np.diff(rel_s[where]) < 0)
    if back.size:
        raise TimeOrderError(
            f"{name} runs backwards {back.size} time(s), first at record {where[back[0] + 1]}"
        )


def _runs(rel_s: FloatArray, max_step_s: float | None, name: str) -> IntArray:
    """Split at gaps and at repeated timestamps, so time strictly increases within a run."""
    _require_forward(rel_s, name)
    step = np.diff(rel_s)
    if max_step_s is None:
        moving = step[step > 0]
        max_step_s = 1.5 * float(np.median(moving)) if moving.size else np.inf
    return _split((step > 0) & (step <= max_step_s), rel_s.size)


def _split(joined: NDArray[np.bool_], n: int) -> IntArray:
    if n == 0:
        return np.empty((0, 2), dtype=np.int64)
    breaks = np.flatnonzero(~joined) + 1
    return np.column_stack([np.r_[0, breaks], np.r_[breaks, n]]).astype(np.int64)


def _duplicated(rel_s: FloatArray) -> NDArray[np.bool_]:
    """True for every member of a group of equal timestamps, not only the later ones."""
    out = np.zeros(rel_s.size, dtype=bool)
    where = np.flatnonzero(~np.isnan(rel_s))
    same = np.flatnonzero(np.diff(rel_s[where]) == 0)
    out[where[same]] = out[where[same + 1]] = True
    return out


def _nearest(t_from: FloatArray, t_to: FloatArray) -> IntArray:
    """Index in t_to of the time nearest to each t_from. t_to is sorted and not empty."""
    right = np.clip(np.searchsorted(t_to, t_from), 0, t_to.size - 1)
    left = np.maximum(right - 1, 0)
    return np.where(np.abs(t_from - t_to[left]) <= np.abs(t_to[right] - t_from), left, right)


def _refuse_wide_tolerances(
    rel_s: FloatArray,
    pos: tuple[FloatArray, FloatArray],
    time_tol_s: float,
    distance_tol_m: float,
    side: str,
) -> None:
    step_s = np.diff(rel_s)
    step_s = step_s[step_s > 0]
    if step_s.size and time_tol_s >= 0.5 * np.median(step_s):
        raise ValueError(
            f"time_tol_us={time_tol_s * 1e6:g} is not below half the median step of stream "
            f"{side} ({np.median(step_s) * 1e6:g} us): a one-sample slip could pass"
        )
    lat, lon = pos
    step_m = great_circle_distance_m(lat[:-1], lon[:-1], lat[1:], lon[1:])
    step_m = step_m[~np.isnan(step_m)]
    if step_m.size and distance_tol_m >= 0.5 * np.median(step_m):
        raise ValueError(
            f"distance_tol_m={distance_tol_m:g} is not below half the median along-track step "
            f"of stream {side} ({np.median(step_m):g} m): a one-sample slip could pass"
        )
