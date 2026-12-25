"""From one configuration file to one self-contained result folder.

    <out>/<name>/bundle.json     every published number, the settings, the inputs, the checks
                 per_pass.json   the same numbers for every single pass
                 per_pass.csv    one row per pass and sea-state band
                 worst.csv       the echoes on which A and B disagree most: among those used, among any
                 examples/*.json single echoes that `replay` can run again
                 plots/*.png     the two main charts
                 timing.json     processor time, kept apart because it differs between runs

The pass is the unit of inference: each pass gives one number, and the interval describes the
spread between passes. The website shows these files and computes nothing itself.
"""

from __future__ import annotations

import csv
import glob
import hashlib
import json
import os
import platform
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import __version__, experiment, simulated
from .config import difference, fingerprint
from .contracts import C_M_PER_S
from .download import file_digest
from .estimators import Estimator, build
from .metrics import PassLevel, holm, sign_flip_test, student_t_interval
from .passes import CM_PER_GATE, GEOMETRY, REF_GATE, ConventionError, load_pass
from .provenance import git_commit
from .recovery import plain, recovery_experiment, select_clean, summarise
from .stacking import averaged_echo_shift
from .units import sea_surface_height_m_from_altitude_and_range

RULES = Path("docs/PREREGISTRATION.md")
PREDICTORS = ("independent", "correlated", "measured")
SCHEMA = 1
DOI = {
    "JASON_CS_S6A_L1B_ALT_HR_NTC_G01": "10.5067/S6AP4-1BHNTR-G01",
    "JASON_CS_S6A_L2_ALT_HR_STD_OST_NTC_G01": "10.5067/S6AP4-2HSNTR-G01",
}


class NotRegistered(RuntimeError):
    """The held-out passes stay closed until the rules are committed."""


def require_registered(config: Mapping) -> None:
    """Rules committed, unchanged since, and quoting the fingerprint of exactly these settings."""

    def git(*args: str) -> bool:
        return subprocess.run(["git", *args], check=False, capture_output=True).returncode == 0

    if not (git("cat-file", "-e", f"HEAD:{RULES}") and git("diff", "--quiet", "HEAD", "--", RULES)):
        raise NotRegistered(f"{RULES} is not committed")
    if fingerprint(config) not in RULES.read_text(encoding="utf-8"):
        raise NotRegistered(f"{RULES} does not name these settings ({fingerprint(config)})")


# ------------------------------------------------------------------------------- one pass


def sides(config: Mapping) -> tuple[Estimator, Estimator]:
    return build(config["a"], config["retracker"]), build(config["b"], config["retracker"])


def _find(collection: str, granule: str) -> Path:
    pattern = str(Path("data/raw") / collection / "**" / f"{glob.escape(granule)}*.nc")
    found = glob.glob(pattern, recursive=True)
    if len(found) != 1:
        raise FileNotFoundError(f"{len(found)} files for {granule} in data/raw")
    return Path(found[0])


def _digest(path: Path) -> dict:
    return {"file": path.name, "sha256": file_digest(path), "bytes": path.stat().st_size}


def process_pass(job: tuple[Mapping, Mapping]) -> dict:
    """Everything that needs the echoes of one pass. Runs in its own process."""
    config, row = job
    d = config["data"]
    l1b, l2 = _find(d["l1b_collection"], row["l1b_id"]), _find(d["l2_collection"], row["l2_id"])
    try:
        data = load_pass(l1b, l2, min_coast_m=d["min_coast_km"] * 1e3)
    except ConventionError as error:  # named in the bundle, never dropped in silence
        return {
            "refused": {
                "pass": f"{int(row['cycle']):03d}_{int(row['pass']):03d}",
                "why": str(error),
            }
        }
    a, b = sides(config)
    run = experiment.run_pair(data, a, b, config)
    bands = config["bands"]

    examples = {}
    for name in ("calm", "rough"):
        i = experiment.typical_echo(run, bands[name])
        if i is not None:
            examples[f"typical_{name}"] = experiment.describe_echo(data, run, i, config)
    if (i := experiment.failed_echo(run)) is not None:
        examples["no_answer"] = experiment.describe_echo(data, run, i, config)
    worst = {
        name: [
            experiment.describe_echo(data, run, int(i), config)
            for i in experiment.worst_echoes(run, 25, only_common=only_common)
        ]
        for name, only_common in (("used", True), ("any", False))
    }

    edges = bands["edges_m"]
    bins = [(edges[k], edges[k + 1]) for k in bands["primary"]]
    c, both = config["controlled"], {"a": a, "b": b}
    chosen = select_clean(
        data, both, bins, per_bin=c["echoes_per_band"], seed=config["inference"]["seed"]
    )
    i = chosen["index"]
    moved = recovery_experiment(
        data.power[i],
        data.swh_m[i],
        both,
        c["deltas_gates"],
        usable_gates=tuple(config["retracker"]["usable_gates"]),
        reach=max(a.reach, b.reach),
    )
    reduced = experiment.reduce_pass(data, run, config)
    for band in reduced["bands"]:
        band["averaged_echoes"] = averaged_echo_shift(data, run, a, b, config, band["band"])
    return plain(
        {
            "reduced": reduced,
            "inputs": {"pass": data.key, "l1b": _digest(l1b), "l2": _digest(l2)},
            "examples": examples,
            "worst": worst,
            "delay": summarise(moved, data.key, bins)["rows"],
        }
    )


# ------------------------------------------------------------------------- across passes


def interval(
    values: Mapping[str, float | None], level: float, least: int, expected: float = 0.0
) -> dict:
    """Mean over passes with a Student interval. Fewer than `least` passes: no interval.

    The p-values ask whether the mean differs from `expected`.
    """
    have = {p: v for p, v in values.items() if v is not None and np.isfinite(v)}
    out: dict = {"n_passes": len(have), "mean": None, "low": None, "high": None, "p": None}
    out["per_pass"] = have
    if have:
        out["mean"] = float(np.mean(list(have.values())))
    out["weak"] = len(have) < least
    if len(have) >= max(least, 2):
        x = PassLevel(np.array(list(have)), np.array(list(have.values())))
        t = student_t_interval(x, level)
        moved = PassLevel(x.pass_ids, x.values_cm - expected)
        out |= {"low": t.low, "high": t.high, "expected": expected}
        out["p"] = student_t_interval(moved, level).p_value
        out["p_sign_flip"] = sign_flip_test(moved).p_value
    return out


def _mean(rows: Sequence[Mapping], *path) -> float | list | None:
    values = []
    for row in rows:
        for key in path:
            row = row.get(key) if isinstance(row, Mapping) else row[key]
            if row is None:
                break
        if row is not None:
            values.append(row)
    return np.mean(np.array(values, dtype=float), axis=0).tolist() if values else None


def band_table(passes: Sequence[Mapping], config: Mapping) -> list[dict]:
    """One entry per sea-state band: support, shift, failures, averaging curves and gains."""
    b, inf = config["bands"], config["inference"]
    n_values = config["averaging"]["records"]
    out = []
    for k, (low, high) in enumerate(zip(b["edges_m"][:-1], b["edges_m"][1:], strict=True)):
        every = {p["pass"]: p["bands"][k] for p in passes}
        rows = {p: r for p, r in every.items() if r["common"] >= b["min_echoes"]}
        curved = {p: r for p, r in rows.items() if "curves" in r}

        def summarise_band(get, over, inf=inf, b=b) -> dict:
            return interval({p: get(r) for p, r in over.items()}, inf["level"], b["min_passes"])

        total = {n: sum(r[n] for r in every.values()) for n in ("attempted", "steady", "common")}
        failures = {}
        for side in ("a", "b"):
            merged: dict[str, dict[str, int]] = {"fatal": {}, "warnings": {}}
            for r in every.values():
                for kind, counts in merged.items():
                    for name, n in r[side][kind].items():
                        counts[name] = counts.get(name, 0) + n
            failures[side] = merged | {
                n: sum(r[side][n] for r in every.values()) for n in ("valid", "kept")
            }
        entry = {
            "band": k,
            "label": f"{low:g} to {high:g} m",
            "low_m": low,
            "high_m": high,
            "primary": k in b["primary"],
            "n_passes": len(rows),
            "weak": len(rows) < b["min_passes"],
            "swh_mean_m": _mean(list(rows.values()), "swh_mean_m"),
            "echoes": total,
            "configurations": failures,
            "shift_cm": summarise_band(lambda r: r["shift_mean_cm"], rows),
            "shift_median_cm": summarise_band(lambda r: r["shift_median_cm"], rows),
            "shift_spread_cm": _mean(list(rows.values()), "shift_spread_cm"),
            "shift_p95_abs_cm": _mean(list(rows.values()), "shift_p95_abs_cm"),
            "all_valid": {
                name: _mean(list(rows.values()), "all_valid", name)
                for name in ("shift_median_cm", "shift_p95_abs_cm", "share_jumped")
            },
            "averaged_echoes": {
                "groups": sum(r["averaged_echoes"]["groups"] for r in rows.values()),
                "single_cm": _mean(list(rows.values()), "averaged_echoes", "single_cm"),
                "averaged_cm": _mean(list(rows.values()), "averaged_echoes", "averaged_cm"),
            },
            "windows": sum(r["windows"] for r in curved.values()),
            "n_passes_averaging": len(curved),
        }
        if curved:
            entry["curves"] = {
                s: {q: _mean(list(curved.values()), "curves", s, q) for q in PREDICTORS}
                | {"correlation": _mean(list(curved.values()), "curves", s, "correlation")}
                for s in ("a", "b", "shift", "l2")
            }
            entry["gain_percent"] = {
                q: [
                    summarise_band(lambda r, q=q, i=i: gain(r["curves"], q, i), curved)
                    for i in range(len(n_values))
                ]
                for q in PREDICTORS
            }
            entry["gain_other_support"] = {
                name: [
                    summarise_band(
                        lambda r, name=name, i=i: (
                            100 * (1 - s["b"][i] / s["a"][i])
                            if (s := r["other_support"].get(name))
                            else None
                        ),
                        curved,
                    )
                    for i in range(len(n_values))
                ]
                for name in ("own_editing", "no_editing")
            }
        out.append(entry)
    return out


def gain(curves: Mapping, predictor: str, i: int) -> float:
    """By how many percent B has less scatter than A, for the i-th averaging length."""
    return 100 * (1 - curves["b"][predictor][i] / curves["a"][predictor][i])


def noise_removed(curves: Mapping, i: int, n: int, window: int) -> float:
    """Variance that B removes from averages of n, over what unrelated noise would predict.

    1 means that the noise B removes averages down like unrelated noise. The sea that A and B
    share cancels in the difference of variances, so it plays no part here.
    """
    a, b = (np.square(curves[s]["measured"]) for s in ("a", "b"))
    shrink = (1 / n - 2 / window) / (1 - 2 / window)
    return float((a[i] - b[i]) / ((a[0] - b[0]) * shrink))


def choose(value: Mapping) -> str:
    """B if its score is lower beyond doubt, A if higher beyond doubt, otherwise neither."""
    if value["low"] is None:
        return "not enough passes"
    if value["high"] < 0:
        return "B"
    return "A" if value["low"] > 0 else "no clear choice"


def compare_choices(independent: str, correlated: str) -> str:
    """Only A against B counts as a changed choice. One clear and one unclear is not a change."""
    both = {independent, correlated}
    if "not enough passes" in both:
        return "not enough passes"
    if both == {"A", "B"}:
        return "changes"
    return "same" if len(both) == 1 else "undecided"


def decide(passes: Sequence[Mapping], config: Mapping) -> dict:
    """The three primary numbers, and the choice at every averaging length.

    score A = scatter of A
    score B = sqrt(scatter of B squared + leftover shift squared)

    The leftover shift is what stays after one constant offset is taken out. It is the cost of
    switching from A to B without fitting a new sea-state correction. It is not B's error: A has
    its own sea-state shift, and nothing here says which is closer to the truth. Everything is
    averaged over the primary bands with equal weight, within each pass.
    """
    bands, inf, e = config["bands"], config["inference"], config["averaging"]
    n_values, ref, window = e["records"], e["reference"], e["window"]
    primary, at = bands["primary"], n_values.index(ref)
    full = {
        p["pass"]: p["bands"] for p in passes if all("curves" in p["bands"][k] for k in primary)
    }

    def over_passes(get, expected=0.0) -> dict:
        values = {p: get(r) for p, r in full.items()}
        return interval(values, inf["level"], bands["min_passes"], expected)

    def over_bands(r, get) -> float:
        return float(np.mean([get(r[k]) for k in primary]))

    constant = float(np.mean([[r[k]["shift_mean_cm"] for k in primary] for r in full.values()]))

    def score(band, q, i, *, charge_shift: bool) -> float:
        left = band["shift_mean_cm"] - constant if charge_shift else 0.0
        return float(np.hypot(band["curves"]["b"][q][i], left) - band["curves"]["a"][q][i])

    tests = {
        "gain_percent": over_passes(
            lambda r: over_bands(r, lambda b: gain(b["curves"], "measured", at))
        ),
        "noise_removed_ratio": over_passes(
            lambda r: over_bands(r, lambda b: noise_removed(b["curves"], at, ref, window)), 1.0
        ),
        "shift_growth_cm": over_passes(
            lambda r: r[bands["rough"]]["shift_mean_cm"] - r[bands["calm"]]["shift_mean_cm"]
        ),
    }
    if all(t.get("p") is not None for t in tests.values()):
        for name, p in holm({k: t["p"] for k, t in tests.items()}).items():
            tests[name]["p_holm"] = p
    table = []
    for i, n in enumerate(n_values):
        entry: dict = {"records": n, "decides": n == ref}
        for q in PREDICTORS:
            total = over_passes(
                lambda r, q=q, i=i: over_bands(r, lambda b: score(b, q, i, charge_shift=True))
            )
            entry[q] = {
                "gain_percent": over_passes(
                    lambda r, q=q, i=i: over_bands(r, lambda b: gain(b["curves"], q, i))
                ),
                "score_b_minus_a_cm": total,
                "scatter_b_minus_a_cm": over_passes(
                    lambda r, q=q, i=i: over_bands(r, lambda b: score(b, q, i, charge_shift=False))
                ),
                "choice": choose(total),
            }
        entry["variance_removed_cm2"] = over_passes(
            lambda r, i=i: over_bands(
                r,
                lambda b: (
                    b["curves"]["a"]["measured"][i] ** 2 - b["curves"]["b"]["measured"][i] ** 2
                ),
            )
        )
        entry["correlation"] = compare_choices(
            entry["independent"]["choice"], entry["correlated"]["choice"]
        )
        table.append(entry)
    return {
        "reference_records": ref,
        "passes_used": list(full),
        "passes_left_out": [p["pass"] for p in passes if p["pass"] not in full],
        "constant_shift_removed_cm": constant,
        "primary": tests,
        "by_length": table,
    }


def formula_check(bands: Sequence[Mapping]) -> dict:
    """Largest gap between the covariance formula and directly averaged blocks."""
    worst = {"relative": 0.0}
    for b in bands:
        if not b["primary"] or "curves" not in b:
            continue
        for side in ("a", "b"):
            c = b["curves"][side]
            for i, (x, y) in enumerate(zip(c["correlated"], c["measured"], strict=True)):
                if abs(x / y - 1) > worst["relative"]:
                    worst = {"relative": abs(x / y - 1), "band": b["label"], "side": side, "i": i}
    return worst


def delay_table(rows: Sequence[Mapping], config: Mapping) -> list[dict]:
    """Injected delays: one line per band, configuration and delay, averaged over passes."""
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["swh_low_m"], r["estimator"], r["delta_gates"]), []).append(r)
    out = []
    for (low, side, delta), rs in sorted(groups.items()):
        used = [r for r in rs if r["n_valid"]]
        out.append(
            {
                "swh_low_m": low,
                "swh_high_m": rs[0]["swh_high_m"],
                "side": side,
                "delta_gates": delta,
                "delta_cm": delta * CM_PER_GATE,
                "n_passes": len(used),
                "n_attempted": sum(r["n_attempted"] for r in rs),
                "n_failed": sum(r["n_attempted"] - r["n_valid"] for r in rs),
                "n_failed_negative_power": sum(r["n_failed_negative_power"] for r in rs),
                "median_error_cm": _mean(used, "median_error_cm"),
                "spread_cm": _mean(used, "robust_spread_cm"),
                "p95_abs_error_cm": _mean(used, "p95_abs_error_cm"),
                "share_jumped": _mean(used, "share_jumped"),
            }
        )
    return out


def finding(decision: Mapping, bands: Sequence[Mapping], config: Mapping, role: str) -> str:
    """The sentence at the top of the page, built from the numbers and nothing else."""
    c, g = config["bands"], decision["primary"]["gain_percent"]
    if g["low"] is None:
        return "Too few passes for a finding."
    single = decision["by_length"][0]["measured"]["gain_percent"]["mean"]
    which = {"test": "held-out", "development": "development"}[role]
    if g["low"] > 0:
        scatter = f"lowers the scatter of {decision['km_at_reference']:.0f} km averages by"
        numbers = f"{g['mean']:.1f}% ({g['low']:.1f} to {g['high']:.1f})"
    elif g["high"] < 0:
        scatter = f"raises the scatter of {decision['km_at_reference']:.0f} km averages by"
        numbers = f"{-g['mean']:.1f}% ({-g['high']:.1f} to {-g['low']:.1f})"
    else:
        scatter = f"has no clear effect on the scatter of {decision['km_at_reference']:.0f} km"
        numbers = f"averages ({g['low']:+.1f}% to {g['high']:+.1f}%)"

    def moved(name: str) -> str:
        band = bands[c[name]]
        x = band["shift_cm"]["mean"]
        return f"{abs(x):.1f} cm {'shorter' if x < 0 else 'longer'} in {band['label']} waves"

    return (
        f"On {g['n_passes']} {which} passes, B {scatter} {numbers}, against {single:.1f}% for "
        f"single echoes, and its range reads {moved('calm')} and {moved('rough')}."
    )


def correlation_answer(decision: Mapping) -> str:
    """Does allowing for correlation change the choice? Only the reference length decides."""
    r = next(r for r in decision["by_length"] if r["decides"])
    before, after = r["independent"]["choice"], r["correlated"]["choice"]
    return {
        "same": f"Allowing for correlation leaves the choice the same: {after}.",
        "changes": f"Allowing for correlation changes the choice from {before} to {after}.",
        "undecided": f"The choice is {before} without correlation and {after} with it.",
        "not enough passes": "Too few passes to say whether correlation changes the choice.",
    }[r["correlation"]]


# ----------------------------------------------------------------------------- the bundle


def build_bundle(config: Mapping, role: str, workers: int | None = None) -> dict[str, object]:
    """All results in memory: {"bundle", "per_pass", "examples", "worst", "timing"}."""
    if role == "test":
        require_registered(config)
    with open(config["data"]["selection"], newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["role"] == role]
    rows.sort(key=lambda r: (int(r["cycle"]), int(r["pass"])))
    a, b = sides(config)
    seed, e = config["inference"]["seed"], config["averaging"]
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    with ProcessPoolExecutor(workers or min(4, os.cpu_count() or 1)) as pool:
        echoes = pool.submit(simulated.echo_test, a, b, config["simulated"], seed)
        tracks = pool.submit(simulated.track_test, e["records"], e["window"], seed)
        done = list(pool.map(process_pass, [(config, r) for r in rows]))
        return assemble(config, role, done, plain(echoes.result()), plain(tracks.result()))


def assemble(config, role, done, echoes, tracks) -> dict[str, object]:
    """Combine the passes. Separate from `build_bundle` so that a test can feed it made-up ones."""
    refused = [d["refused"] for d in done if "refused" in d]
    done = [d for d in done if "refused" not in d]
    passes = [d["reduced"] for d in done]
    bands = band_table(passes, config)
    decision = decide(passes, config)
    step_km = float(np.mean([p["ground_step_m"] for p in passes])) / 1e3
    for r in decision["by_length"]:
        r["km"] = r["records"] * step_km
    decision["km_at_reference"] = decision["reference_records"] * step_km
    decision["window_km"] = config["averaging"]["window"] * step_km
    decision["correlation_answer"] = correlation_answer(decision)

    examples = {}
    for name in ("typical_calm", "typical_rough", "no_answer"):
        found = next((d["examples"][name] for d in done if name in d["examples"]), None)
        if found:
            examples[name] = found
    worst = {}
    for name in ("used", "any"):
        every = (w for d in done for w in d["worst"][name])
        worst[name] = sorted(every, key=lambda w: -abs(w["shift_cm"]))[:100]
        for i, w in enumerate(worst[name][:3]):
            examples[f"worst_{name}_{i + 1}"] = w

    altitude, range_m = 1_347_000.0, 1_346_970.0
    height = [
        sea_surface_height_m_from_altitude_and_range(altitude, range_m + x) for x in (0.0, 0.01)
    ]
    timing = {
        "note": "Processor time of this Python code on one computer. Differs between runs.",
        "machine": platform.platform(),
        "cpu_us_per_echo": {
            s: {p["pass"]: p["cpu_us_per_echo"][s] for p in passes} for s in ("a", "b")
        },
    }
    for p in passes:
        del p["cpu_us_per_echo"]
    bundle = {
        "schema": SCHEMA,
        "name": config["name"],
        "title": config["title"],
        "role": role,
        "labels": {"a": config["a"]["label"], "b": config["b"]["label"]},
        "finding": finding(decision, bands, config, role),
        "config": config,
        "config_sha256": fingerprint(config),
        "config_difference": difference(config["a"], config["b"]),
        "software": {"s6retrack": __version__, "numpy": np.__version__},
        "conventions": {
            "metres_per_gate_one_way": CM_PER_GATE / 100,
            "gate_spacing_s": GEOMETRY.spacing_s,
            "reference_gate": REF_GATE,
            "speed_of_light_m_per_s": C_M_PER_S,
            "gates_per_resolution_cell": config["simulated"]["oversampling"],
            "source": GEOMETRY.source,
            "range_to_height": {
                "range_change_m": 0.01,
                "height_change_m": height[1] - height[0],
                "note": "Altitude and every correction held fixed.",
            },
        },
        "coverage": [
            {
                "pass": p["pass"],
                "funnel": p["funnel"],
                "checks": p["checks"],
                "echoes_per_band": [r["attempted"] for r in p["bands"]],
                "windows_per_band": [r["windows"] for r in p["bands"]],
            }
            for p in passes
        ],
        "refused_passes": refused,
        "observed": {"bands": bands, "decision": decision, "formula_check": formula_check(bands)},
        "injected_delay": delay_table([r for d in done for r in d["delay"]], config),
        "simulated": {"echoes": echoes, "tracks": tracks},
        "examples": [
            {"name": k} | {n: e[n] for n in ("pass", "utc", "swh_m", "shift_cm")}
            for k, e in examples.items()
        ],
        "inputs": [
            d["inputs"]
            | {"doi": {k: DOI[config["data"][f"{k}_collection"]] for k in ("l1b", "l2")}}
            for d in done
        ],
        "attribution": attribution(done),
    }
    bundle["content_sha256"] = content_hash(bundle)
    bundle["made_with_commit"] = git_commit()
    return {
        "bundle": rounded(plain(bundle)),
        "per_pass": rounded(plain(passes)),
        "examples": {k: rounded(v, 9) for k, v in examples.items()},
        "worst": worst,
        "timing": rounded(timing),
    }


def attribution(done: Sequence[Mapping]) -> str:
    years = sorted({d["reduced"]["utc_year"] for d in done if "utc_year" in d["reduced"]})
    span = ", ".join(str(y) for y in years)
    return (
        f"Contains modified Copernicus Sentinel data [{span}]. "
        f"Contains modified EUMETSAT data [{span}]."
    )


def rounded(value, digits: int = 7):
    """Shorter files, and no difference in the last bits between machines."""
    if isinstance(value, Mapping):
        return {k: rounded(v, digits) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v, digits) for v in value]
    if isinstance(value, float):
        return float(f"{value:.{digits}g}")
    return value


def content_hash(bundle: Mapping) -> str:
    """Fingerprint of all results. Two clean runs must give the same one."""
    text = json.dumps(rounded(plain(bundle), 6), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def write_bundle(result: Mapping, out: Path) -> Path:
    folder = Path(out) / result["bundle"]["name"]
    (folder / "examples").mkdir(parents=True, exist_ok=True)
    for old in (folder / "examples").glob("*.json"):
        old.unlink()

    def dump(name: str, value) -> None:
        text = json.dumps(value, separators=(",", ":"), allow_nan=False)
        (folder / name).write_text(text + "\n", encoding="utf-8")

    for name in ("bundle", "per_pass", "timing"):
        dump(f"{name}.json", result[name])
    for name, example in result["examples"].items():
        dump(f"examples/{name}.json", example | {"config": result["bundle"]["config"]})
    with open(folder / "per_pass.csv", "w", newline="") as handle:
        _write_rows(handle, _per_pass_rows(result["per_pass"], result["bundle"]["config"]))
    with open(folder / "worst.csv", "w", newline="") as handle:
        rows = [{"list": k} | _worst_row(w) for k, ws in result["worst"].items() for w in ws]
        _write_rows(handle, rows)
    from .plots import draw

    draw(result["bundle"], folder / "plots")
    return folder


def copy_to_site(source: Path, site: Path) -> list[str]:
    """Give the website the bundles of one role, with a list of what is there."""
    bundles = sorted(Path(source).glob("*/bundle.json"))
    if not bundles:
        raise FileNotFoundError(f"no bundle in {source}")
    names = [b.parent.name for b in bundles]
    names.sort(key=lambda n: (n != "main", n))
    if site.exists():
        if any(site.iterdir()) and not (site / "index.json").exists():
            raise ValueError(f"{site} was not made by this command, so it is not replaced")
        shutil.rmtree(site)
    listing = []
    for name in names:
        shutil.copytree(Path(source) / name, site / name)
        bundle = json.loads((site / name / "bundle.json").read_text(encoding="utf-8"))
        listing.append({k: bundle[k] for k in ("name", "title", "role", "finding", "labels")})
    (site / "index.json").write_text(json.dumps(listing, indent=1) + "\n", encoding="utf-8")
    return names


def _write_rows(handle, rows: Sequence[Mapping]) -> None:
    if rows:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _per_pass_rows(passes, config) -> list[dict]:
    rows = []
    for p in passes:
        for r in p["bands"]:
            k = r["band"]
            row = {
                "pass": p["pass"],
                "swh_low_m": config["bands"]["edges_m"][k],
                "swh_high_m": config["bands"]["edges_m"][k + 1],
            }
            row |= {n: r[n] for n in ("attempted", "steady", "common", "windows")}
            row |= {f"{s}_{n}": r[s][n] for s in ("a", "b") for n in ("valid", "kept")}
            row |= {n: r[n] for n in r if n.startswith("shift_")}
            for side in ("a", "b"):
                for i, n in enumerate(config["averaging"]["records"]):
                    for q in PREDICTORS:
                        value = r["curves"][side][q][i] if "curves" in r else None
                        row[f"{side}_{q}_{n}_cm"] = value
            rows.append(row)
    return rows


def _worst_row(w: Mapping) -> dict:
    row = {n: w[n] for n in ("pass", "record", "l1b_record_counter", "utc")}
    row |= {n: w[n] for n in ("latitude", "longitude", "swh_m", "shift_cm")}
    row |= w["place"]
    for s in ("a", "b"):
        row |= {f"{s}_{n}": w[s][n] for n in ("gate", "range_m", "kept")}
        row[f"{s}_flags"] = " ".join(w[s]["flags"])
    return row


def replay(path: Path) -> list[str]:
    """Run the stored echo again with the stored settings and compare both answers."""
    example = json.loads(Path(path).read_text(encoding="utf-8"))
    power = np.array([example["power"]], dtype=np.uint16)
    lines, ok = [], True
    for side, estimator in zip(("a", "b"), sides(example["config"]), strict=True):
        gate, stored = estimator.run(power).gate[0], example[side]["gate"]
        same = np.isnan(gate) if stored is None else abs(gate - stored) < 1e-6
        ok &= bool(same)
        text = "no answer" if np.isnan(gate) else f"gate {gate:.6f}"
        lines.append(f"{estimator.label}: {text}, {'same as stored' if same else 'DIFFERENT'}")
    if not ok:
        raise ValueError("\n".join(lines))
    return lines
