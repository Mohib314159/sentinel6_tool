"""Controlled delay: move a copy of a real echo by a known amount and ask where it went.

One trial, for one echo, one estimator and one delay:

    recovered = gate(delayed copy) - gate(untouched echo)
    error     = recovered - injected            (gates; positive means later, contracts.py)

What this can show: how evenly an estimator responds when the same echo falls between the
gates in a different way. What it cannot show is just as important:

* The speckle moves with the echo, so this is not range noise. simulated.py measures
  that, on made-up echoes with a known epoch
* +0.5 and -0.5 gate differ by one whole gate, so they are one experiment, not two.
* 0 and +/-1 gate are recovered exactly by any estimator that treats all gates alike.
  They check the machinery and say nothing about which estimator is better.
* An estimator that is always wrong by the same amount scores perfectly, because the offset
  cancels in the subtraction. So the offset caused by smoothing is invisible here.

`recovery_experiment` returns one entry per echo. `summarise` reduces them to one row per
pass, because neighbouring echoes are not independent and the pass is the unit of inference.
Use `plain` before writing any result to JSON.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray

from . import metrics
from .contracts import FloatArray
from .delay import Edge, delay, recorded_block
from .estimators import Estimator
from .passes import CM_PER_GATE

DELTAS = (-1.0, -0.5, -0.25, -0.1, 0.0, 0.1, 0.25, 0.5, 1.0)

PAD = 122
"""Invented gates at each end of the block: half of the 244 gates that most echoes record,
which is the setting docs/METHOD_DELAY.md recommends for edge="hold"."""

JUMP_GATES = 1.0
"""An answer further than this from the injected delay has moved to another feature."""

Estimators = Mapping[str, Estimator]
Bins = Sequence[tuple[float, float]]  # wave height in metres, low <= SWH < high


def plain(value):
    """Copy made of Python types only, ready for JSON. NaN and infinity become None."""
    if isinstance(value, Mapping):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


# ------------------------------------------------------------------ the experiment, per echo


def _check_windows(estimators: Estimators, usable_gates: tuple[int, int], reach: int) -> None:
    """The gates we watch for contamination must include every gate an estimator reads."""
    if not estimators:
        raise ValueError("no estimators given")
    first, stop = usable_gates
    for name, estimator in estimators.items():
        if estimator.reach > reach:
            raise ValueError(f"{name}: its filter reaches further than reach={reach}")
        for low, high in (estimator.cfg.noise_gates, estimator.cfg.usable_gates):
            if low < first or high > stop:
                raise ValueError(f"{name}: gates {low, high} lie outside {first, stop}")


def recovery_experiment(
    power: ArrayLike,
    swh_m: ArrayLike,
    estimators: Estimators,
    deltas: Sequence[float] = DELTAS,
    *,
    usable_gates: tuple[int, int],
    pad: int = PAD,
    edge: Edge = "hold",
    reach: int,
) -> dict:
    """Delay every echo by every delta and retrack it with every estimator.

    `power` has shape (echoes, gates). `reach` is how many gates the widest filter looks
    beyond `usable_gates` on each side. Every echo is kept, whatever happens to it.

    Returns arrays with one entry per echo in the last axis, and one row per delta where the
    result depends on the delay:

    * recovered_gates[name]     NaN where the original or the copy failed
    * original_ok[name]         the untouched echo could be retracked
    * delayed_ok[name]          the delayed copy could be retracked
    * new_negative_power        the shift made a negative sample that was not there before
    * masked_in_window          `delay` does not trust some gate that the estimators read.
                                A warning: the echo is still used

    The zero delay also goes through the delay engine. It comes back as zero up to rounding,
    which is a check on the engine. Skipping the engine would make that check empty.
    """
    x = np.asarray(power, dtype=np.float64)
    swh = np.asarray(swh_m, dtype=np.float64)
    if x.ndim != 2 or swh.shape != x.shape[:1]:
        raise ValueError(f"power {x.shape} and swh_m {swh.shape} do not describe the same echoes")
    _check_windows(estimators, usable_gates, reach)

    shape = (len(deltas), x.shape[0])
    original = {name: e.run(x) for name, e in estimators.items()}
    out = {
        "deltas_gates": [float(d) for d in deltas],
        "swh_m": swh,
        "new_negative_power": np.zeros(shape, dtype=bool),
        "masked_in_window": np.zeros(shape, dtype=bool),
        "original_ok": {name: result.valid for name, result in original.items()},
        "delayed_ok": {name: np.zeros(shape, dtype=bool) for name in estimators},
        "recovered_gates": {name: np.full(shape, np.nan) for name in estimators},
    }

    block = recorded_block(x)
    had_negative = (x < 0).any(axis=1)
    watched = slice(max(0, usable_gates[0] - reach), usable_gates[1] + reach)
    for i, delta in enumerate(deltas):
        moved, trusted = delay(x, delta, block=block, pad=pad, edge=edge)
        out["new_negative_power"][i] = (moved < 0).any(axis=1) & ~had_negative
        out["masked_in_window"][i] = ~trusted[:, watched].all(axis=1)
        for name, estimator in estimators.items():
            after = estimator.run(moved)
            out["delayed_ok"][name][i] = after.valid
            # A failed gate is NaN on either side, so the difference is NaN too.
            out["recovered_gates"][name][i] = after.gate - original[name].gate
    return out


# ------------------------------------------------------------------------ one row per pass


def _error_statistics(recovered: FloatArray, injected: float) -> dict:
    """Statistics of one group of echoes. `recovered` is NaN for the failures.

    The two shares are taken over ALL echoes in the group. A failed echo did not move the
    right way, and it is not counted as a jump, so read the shares next to n_valid.
    """
    error = recovered - injected
    # metrics.py owns the definitions of spread and p95 and works in centimetres.
    cm = metrics.summary(error * CM_PER_GATE, max(1, error.size))
    direction = np.sign(recovered) * np.sign(injected)  # NaN compares as False below
    share = 1 / error.size if error.size else np.nan
    no_direction = injected == 0
    return {
        "n_valid": cm.n_valid,
        "median_error_gates": cm.median_cm / CM_PER_GATE,
        "median_error_cm": cm.median_cm,
        "robust_spread_gates": cm.robust_spread_cm / CM_PER_GATE,
        "robust_spread_cm": cm.robust_spread_cm,
        "p95_abs_error_gates": cm.p95_abs_cm / CM_PER_GATE,
        "p95_abs_error_cm": cm.p95_abs_cm,
        "share_right_way": np.nan if no_direction else np.sum(direction > 0) * share,
        "share_wrong_way": np.nan if no_direction else np.sum(direction < 0) * share,
        "share_jumped": np.sum(np.abs(error) > JUMP_GATES) * share,
    }


def summarise(result: dict, pass_id: ArrayLike, swh_bins: Bins) -> dict:
    """Reduce per-echo results to one row per pass, estimator, wave-height bin and delta.

    `pass_id` is one label for all echoes, or one label per echo. Passes are never pooled:
    average the rows across passes, giving each pass the same weight.

    Every attempted echo ends in exactly one of three places:

        n_attempted = n_original_failed + n_delayed_failed + n_valid

    n_failed_negative_power is the part of n_delayed_failed that the delay itself caused by
    creating negative power. Those failures belong to the test, not to the estimator.
    Echoes whose wave height is unknown or outside every bin are counted per pass.
    """
    swh = result["swh_m"]
    passes = np.broadcast_to(np.asarray(pass_id), swh.shape)
    binned = np.zeros(swh.shape, dtype=bool)
    for low, high in swh_bins:
        binned |= (swh >= low) & (swh < high)

    rows, outside = [], {}
    for one_pass in np.unique(passes):
        in_pass = passes == one_pass
        outside[one_pass] = np.sum(in_pass & ~binned)
        for low, high in swh_bins:
            group = in_pass & (swh >= low) & (swh < high)
            for name in result["recovered_gates"]:
                for i, delta in enumerate(result["deltas_gates"]):
                    label = {
                        "pass": one_pass,
                        "estimator": name,
                        "swh_low_m": low,
                        "swh_high_m": high,
                        "delta_gates": delta,
                    }
                    rows.append(label | _group_row(result, name, i, delta, group))
    return plain({"rows": rows, "echoes_outside_bins": outside})


def _group_row(result: dict, name: str, i: int, delta: float, group: NDArray[np.bool_]) -> dict:
    """Counts, then error statistics, for one estimator and delta in one group of echoes."""
    original_ok = result["original_ok"][name]
    copy_failed = group & original_ok & ~result["delayed_ok"][name][i]
    counts = {
        "n_attempted": np.sum(group),
        "n_original_failed": np.sum(group & ~original_ok),
        "n_delayed_failed": np.sum(copy_failed),
        "n_failed_negative_power": np.sum(copy_failed & result["new_negative_power"][i]),
        "n_masked_in_window": np.sum(group & result["masked_in_window"][i]),
    }
    return counts | _error_statistics(result["recovered_gates"][name][i][group], delta)


# -------------------------------------------------------------- would we notice a wrong sign?


def moves_right_way(statistics: dict) -> bool:
    """Do more echoes move the injected way than the opposite way?

    Counting both ways, instead of asking for more than half, also works for the nearest-gate
    estimator, where most echoes do not move at all after a small delay.
    """
    return statistics["share_right_way"] > statistics["share_wrong_way"]


def sign_check(
    power: ArrayLike,
    estimators: Estimators,
    *,
    delta: float = 0.25,
    usable_gates: tuple[int, int],
    pad: int = PAD,
    edge: Edge = "hold",
    reach: int,
) -> dict:
    """Delay echoes by -delta, claim it was +delta, and see whether the summary objects.

    `sign_ok` is True only if every estimator passes with the honest label and is caught with
    the false one. The numbers behind the verdict are returned as well: with a false label the
    median error should be about -2 * delta.
    """
    if not delta > 0:
        raise ValueError("delta must be positive")
    unknown_swh = np.zeros(len(power))  # wave height plays no part here
    result = recovery_experiment(
        power,
        unknown_swh,
        estimators,
        (delta, -delta),
        usable_gates=usable_gates,
        pad=pad,
        edge=edge,
        reach=reach,
    )
    by_estimator = {}
    for name, (later, earlier) in result["recovered_gates"].items():
        honest = _error_statistics(later, delta)
        reversed_label = _error_statistics(earlier, delta)
        by_estimator[name] = {
            "honest": honest,
            "reversed": reversed_label,
            "reversal_caught": moves_right_way(honest) and not moves_right_way(reversed_label),
        }
    caught = all(entry["reversal_caught"] for entry in by_estimator.values())
    return plain({"sign_ok": caught, "claimed_delta_gates": delta, "estimators": by_estimator})


# ------------------------------------------------------------------------- choosing echoes


def select_clean(data, estimators: Estimators, swh_bins: Bins, *, per_bin: int, seed: int) -> dict:
    """A random sample of up to `per_bin` clean echoes from each wave-height bin of one pass.

    Clean means: in the study population, L2 calls it usable, no rain, and every estimator
    gives an answer. CHOOSING CLEAN ECHOES MAKES THIS A TEST OF THE ESTIMATORS UNDER GOOD
    CONDITIONS. It says nothing about how often they fail at sea, and "the original fails" is
    zero by construction afterwards.

    `data` is a PassData, or anything with its fields power, swh_m, population, l2_usable
    and rain. An echo can break several conditions, so the turned-down counts may add up to
    more than n_population - n_clean. `index` points into the arrays of `data`, sorted.
    """
    swh = np.asarray(data.swh_m)
    population = np.asarray(data.population)
    turned_down = {
        "not_l2_usable": ~np.asarray(data.l2_usable),
        "rain": np.asarray(data.rain),
        "estimator_failed": np.zeros(swh.shape, dtype=bool),
    }
    candidates = np.flatnonzero(population)
    for estimator in estimators.values():
        failed = ~estimator.run(data.power[candidates]).valid
        turned_down["estimator_failed"][candidates[failed]] = True
    clean = population & ~np.logical_or.reduce(list(turned_down.values()))

    rng = np.random.default_rng(seed)
    chosen, report = [], []
    for low, high in swh_bins:
        in_bin = population & (swh >= low) & (swh < high)
        available = np.flatnonzero(in_bin & clean)
        chosen.append(rng.choice(available, min(per_bin, available.size), replace=False))
        report.append(
            {"swh_low_m": low, "swh_high_m": high, "n_population": np.sum(in_bin)}
            | {f"n_{why}": np.sum(in_bin & bad) for why, bad in turned_down.items()}
            | {"n_clean": available.size, "n_selected": chosen[-1].size}
        )
    return {"index": np.sort(np.concatenate(chosen)), "seed": seed, "bins": plain(report)}
