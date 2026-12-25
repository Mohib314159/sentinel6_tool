"""Why does smoothing move the answer? Average the speckle away and look again.

Groups of neighbouring real echoes are moved to a common position with the published epoch,
scaled to equal power and averaged. The average of 64 echoes has about 8 times less speckle, but
the same shape. Whatever shift B minus A it still shows comes from the shape of the echo. The
rest of the shift of single echoes came from speckle.

Limit: the published epoch is itself noisy, so the averaged edge is slightly blurred, and some
speckle remains. The split is approximate.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from .delay import delay, recorded_block
from .estimators import Estimator
from .passes import CM_PER_GATE, REF_GATE, PassData
from .recovery import PAD


def groups_of(mask: NDArray[np.bool_], segments: NDArray[np.int64], size: int) -> NDArray[np.int64]:
    """Start records of non-overlapping runs of `size` records that all lie in the mask."""
    starts = [
        i
        for a, b in segments
        for i in range(int(a), int(b) - size + 1, size)
        if mask[i : i + size].all()
    ]
    return np.array(starts, dtype=np.int64)


def averaged_echo_shift(
    data: PassData, run: Mapping, a: Estimator, b: Estimator, cfg: Mapping, band: int
) -> dict:
    """Mean shift B minus A of single echoes, and of averages of the same echoes."""
    s = cfg["stacking"]
    size = s["echoes"]
    starts = groups_of(run["common"] & (run["band"] == band), data.segments, size)
    if starts.size > s["groups"]:
        starts = starts[np.linspace(0, starts.size - 1, s["groups"]).astype(int)]
    epoch = REF_GATE + (data.l2_range_m - data.tracker_range_m) * 100 / CM_PER_GATE
    single, averages = [], []
    for i in starts:
        rows = slice(i, i + size)
        move = np.median(epoch[rows]) - epoch[rows]
        if not np.abs(move).max() <= s["max_move_gates"]:
            continue
        x = data.power[rows].astype(np.float64)
        moved, _ = delay(x, move, block=recorded_block(x), pad=PAD, edge="hold")
        moved = np.maximum(moved, 0) / moved.mean(axis=1, keepdims=True)
        averages.append(moved.mean(axis=0))
        single.append(run["shift_cm"][rows].mean())
    if not averages:
        return {"groups": 0, "single_cm": None, "averaged_cm": None}
    y = np.stack(averages)
    left = (b.run(y).gate - a.run(y).gate) * CM_PER_GATE
    ok = ~np.isnan(left)
    return {
        "groups": int(ok.sum()),
        "single_cm": float(np.mean(np.array(single)[ok])) if ok.any() else None,
        "averaged_cm": float(left[ok].mean()) if ok.any() else None,
    }
