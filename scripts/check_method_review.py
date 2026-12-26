"""Development-pass evidence behind the method review of 2026-12-26 (see DECISIONS.md).

Prints, for one comparison: how full the averaging blocks are, how far wave height alone can
move the scaling ratio, what matched support changes, and whether the frozen offset carries over
to a pass it was not fitted on. Reads development passes only and writes nothing.

usage: python scripts/check_method_review.py [config/main.toml]     (about 20 seconds)
"""

import sys
from pathlib import Path

import numpy as np

from s6retrack import bundle, experiment
from s6retrack.averaging import LEAST, block_means, remove_line, window_rows
from s6retrack.config import load_config
from s6retrack.metrics import PassLevel, student_t_interval
from s6retrack.passes import load_pass


def wave_part(level, difference, waves, n: int) -> float:
    """Removed variance (cm^2) that a straight-line response to wave height accounts for.

    var(A) - var(B) = -2 cov(A, D) - var(D) with D = B - A. Put the fitted lines A = p h and
    D = q h in, and what is left is -(2 p q + q^2) var(h).
    """
    a, d, h = (block_means(remove_line(x), n) for x in (level, difference, waves))
    ok = ~np.isnan(a + d + h)
    var = np.mean(h[ok] ** 2)
    p, q = (np.mean(x[ok] * h[ok]) / var for x in (a, d))
    return float(-(2 * p * q + q**2) * var)


def job(task: tuple[dict, dict]) -> dict:
    config, row = task
    d, e = config["data"], config["averaging"]
    data = load_pass(
        bundle._find(d["l1b_collection"], row["l1b_id"]),
        bundle._find(d["l2_collection"], row["l2_id"]),
        min_coast_m=d["min_coast_km"] * 1e3,
    )
    run = experiment.run_pair(data, *bundle.sides(config), config)
    reduced = experiment.reduce_pass(data, run, config)
    rows = window_rows(data.segments, e["window"])
    middle = np.full(len(rows), -1.0)
    swh = np.where(data.population, data.swh_m, np.nan)[rows]
    some = ~np.isnan(swh).all(axis=1)
    middle[some] = np.nanmedian(swh[some], axis=1)
    band = experiment.band_of(middle, config["bands"]["edges_m"])
    share = {"published": [], "model": []}
    blocks = np.zeros(4)  # left out, all, echoes in the blocks left out, all common echoes
    moved = 0.0
    for k in config["bands"]["primary"]:
        chosen = rows[(run["common"][rows].mean(axis=1) >= e["min_valid"]) & (band == k)]
        used, values = run["common"][chosen], run["shift_cm"][chosen]
        count = used.reshape(len(used), -1, e["reference"]).sum(axis=2)
        out = count < LEAST * e["reference"]
        averaged = used & ~np.repeat(out, e["reference"], axis=1)
        blocks += [out.sum(), out.size, count[out].sum(), used.sum()]
        moved = max(moved, abs(values[averaged].mean() - values[used].mean()))
        # Both in height, not range: a longer range is a lower sea level.
        a, b = (np.where(run["common"], run[s]["level_cm"], np.nan)[chosen] for s in ("a", "b"))
        for name, h in (("published", data.swh_m), ("model", data.swh_model_m)):
            share[name].append(wave_part(a, b - a, h[chosen], e["reference"]))
    return {
        "reduced": reduced,
        "blocks": blocks,
        "moved": moved,
        "waves": {k: float(np.mean(v)) for k, v in share.items()},
    }


def show(name: str, values) -> None:
    t = student_t_interval(PassLevel(np.arange(len(values)), np.array(values, dtype=float)))
    print(f"  {name:58s} {t.estimate:+.4f}  ({t.low:+.4f} to {t.high:+.4f})")


def main() -> int:
    config = load_config(Path(sys.argv[1] if len(sys.argv) > 1 else "config/main.toml"))
    with bundle.pool_of(None) as pool:
        rows = bundle.rows_of(config, "development")
        done = list(pool.map(job, [(config, r) for r in rows]))
    primary, n_values = config["bands"]["primary"], config["averaging"]["records"]
    n, window = config["averaging"]["reference"], config["averaging"]["window"]
    at = n_values.index(n)
    bands = [[d["reduced"]["bands"][k] for k in primary] for d in done]

    def each(get) -> np.ndarray:
        return np.array([[get(b) for b in row] for row in bands], dtype=float)

    print(f"{config['name']}: {len(done)} development passes, averages of {n} records")
    print("Eligibility")
    print(
        f"  fewest common echoes in a primary band                {each(lambda b: b['common']).min():.0f}"
    )
    print(
        f"  fewest windows in a primary band                      {each(lambda b: b['windows']).min():.0f}"
    )

    print("Block occupancy")
    shrink = each(lambda b: b["curves"]["a"]["shrink"][at])
    fixed = (1 / n - 2 / window) / (1 - 2 / window)
    show(
        "share of values present in the blocks used",
        each(lambda b: b["curves"]["a"]["filled"][at]).mean(1),
    )
    show("unrelated-noise variance, actual counts over fixed n", (shrink / fixed).mean(1))

    left, every, inside, common = sum(d["blocks"] for d in done)
    print(f"  blocks too empty to count                                  {left:.0f} of {every:.0f}")
    print(
        f"  common echoes in them, in the shift but not the scatter    {inside:.0f} of {common:.0f}"
    )
    print(
        f"  largest change of a band's shift without them, cm          {max(d['moved'] for d in done):.4f}"
    )

    print("Scaling of the removed variance, cm^2")
    top = each(lambda b: bundle.variance_change(b["curves"], at)).mean(1)
    base = (each(lambda b: bundle.variance_change(b["curves"], 0)) * shrink).mean(1)
    print(
        f"  smallest single-echo variance removed, any pass and band {each(lambda b: bundle.variance_change(b['curves'], 0)).min():+.3f}"
    )
    show("measured", top)
    show("if neighbours were unrelated", base)
    print(
        f"  ratio of the means                                         {top.mean() / base.mean():.3f}"
    )
    for name in ("published", "model"):
        part = np.array([d["waves"][name] for d in done])
        show(f"part that follows the {name} wave height", part)
        print(
            f"  ratio without that part                                    {(top - part).mean() / base.mean():.3f}"
        )

    print("Support of the shift, and the offset, cm")
    own, matched = each(lambda b: b["shift_mean_cm"]), each(lambda b: b["window_shift_mean_cm"])
    print(
        f"  share of common echoes inside their window's band          {each(lambda b: b['window_share_in_band']).mean():.3f}"
    )
    print(
        f"  largest gap between the two shifts, any pass and band      {np.abs(own - matched).max():.3f}"
    )
    a, b_ = (each(lambda b, s=s: b["curves"][s]["measured"][at]) for s in ("a", "b"))
    left_one_out = np.array([[np.delete(matched, i, 0).mean()] for i in range(len(matched))])
    for name, shift, offset in (
        ("score, offset from all passes, shift over the windows", matched, matched.mean()),
        ("score, offset from the other passes, shift over the windows", matched, left_one_out),
        ("score, offset from all passes, shift over the band", own, matched.mean()),
    ):
        show(name, (np.hypot(b_, shift - offset) - a).mean(1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
