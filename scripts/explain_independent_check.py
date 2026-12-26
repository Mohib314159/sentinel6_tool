"""Why recompute_from_rules.py and the published results differ a little.

Added after the held-out results were known. The written rules leave some details open. This
script repeats the independent calculation (a) as its author read the rules, (b) with one of the
tool's own unwritten choices at a time, (c) with all of them. Each is compared with the published
bundle. If (c) agrees, those choices are the whole difference.

It does not import the s6retrack package. The calculation is the one in recompute_from_rules.py,
unchanged: only the step that a choice names is replaced. The choices were found by reading
src/s6retrack/passes.py and experiment.py after the independent numbers had been saved.

    python scripts/explain_independent_check.py config/main.toml [--json variants.json]
"""

import argparse
import contextlib
import csv
import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

import numpy as np
import recompute_from_rules as rules

CHOICES = {
    "windows_restart": "Windows start again after every gap in the file",
    "stop_at_gaps": "Neighbours are never taken from the other side of a gap",
    "own_medians": "Local spread: distance of each neighbour from its own local median",
    "unsteady_neighbours": "Neighbours of A and B may be echoes that are not steady",
    "outside_neighbours": "Neighbours of the published range may lie outside the study area",
    "min_neighbours": "At least 32 of the 129 neighbours must be there",
    "window_wave_height": "Median wave height of a window over attempted, not common, echoes",
    "ice_guard": "Sea ice from the AMR flag only, and one 1 Hz point further on each side",
    "wave_height_quality": "Wave height only from values marked usable, at least 11 of 21",
    "waveform_flag": "Published range is usable only if the echo has no waveform warning",
}
AS_READ = "The rules as the independent author read them"
NO_EDITING = "No steady or outlier rule at all. Not registered, added afterwards"
ALL = "All of the tool's unwritten choices together"

NUMBERS = {"gain": "%", "excess": "cm2", "growth": "cm", "score": "cm"}
IN_BUNDLE = {
    "gain": "gain_percent",
    "excess": "scaling_excess_cm2",
    "growth": "shift_growth_cm",
}
GAP_S = 0.005  # a time step this far from the usual one is a gap
MIN_NEIGHBOURS, MIN_WAVE_HEIGHTS = 32, 11


def load(row, cfg):
    """What rules.load_pass gives, plus the product flags that the choices need."""
    d = rules.load_pass(row, cfg)
    folder = rules.ROOT / "data/raw" / cfg["data"]["l2_collection"] / row["l2_id"]
    with rules.one_file(folder) as l2:
        fast, slow = l2["data_20/ku"], l2["data_01"]
        assert (np.diff(fast["l1b_record_counter"][:]) > 0).all()  # file order is time order
        time = rules.filled(fast["time_tai"])
        near = fast["index_1hz_measurement"][:]
        ice = slow["amr_sea_ice_flag"][:].filled(1) != 0
        rad_only = (slow["rad_sea_ice_flag"][:].filled(1) != 0) & ~ice
        ice = ice | np.r_[ice[1:], False] | np.r_[False, ice[:-1]]
        ocean = fast["surface_classification_flag"][:].filled(-1) == 0
        good = (fast["swh_ocean_qual"][:].filled(0) == 1) & ocean
        # rules.load_pass also drops ice seen by the other flag alone. If there were any here,
        # taking the guard points away from its echoes would not be the tool's rule.
        far = rules.filled(fast["distance_to_coast"]) > 1000 * cfg["data"]["min_coast_km"]
        assert not (rad_only[near] & ocean & far).any()
        extra = {
            "ice_guard": ice[near],
            "waveform_good": np.ma.filled(fast["waveform_qual"][:], 1) == 0,
            "good_swh": np.where(good, rules.filled(fast["swh_ocean"]), np.nan),
        }
    # The same regular grid of records as in rules.load_pass.
    step = np.diff(time)
    slot = np.concatenate([[0], np.cumsum(np.rint(step / np.median(step)).astype(int))])
    size = len(d["swh"])
    assert slot[-1] + 1 == size
    for name, values in extra.items():
        d[name] = np.full(size, np.nan if values.dtype == float else False, dtype=values.dtype)
        d[name][slot] = values
    after = np.flatnonzero(np.abs(step - np.median(step)) > GAP_S) + 1
    d["pieces"] = list(
        zip(slot[np.r_[0, after]], np.r_[slot[after - 1], slot[-1]] + 1, strict=True)
    )
    return d


def medians(x, width):
    """Median of the finite values among `width` records centred on each record."""
    padded = np.pad(x, width // 2, constant_values=np.nan)
    view = np.lib.stride_tricks.sliding_window_view(padded, width)
    return np.concatenate([rules.middle(view[i : i + 8192]) for i in range(0, len(x), 8192)])


def count(x, width):
    """Number of finite values among the same records."""
    total = np.cumsum(np.r_[0, np.isfinite(x)])
    at, half = np.arange(len(x)), width // 2
    return total[np.minimum(at + half + 1, len(x))] - total[np.maximum(at - half, 0)]


def local(x, width, on):
    """Local median and robust spread along an unbroken part of the track."""
    least = MIN_NEIGHBOURS if "min_neighbours" in on else 1
    if "own_medians" in on:
        mid = np.where(count(x, width) >= least, medians(x, width), np.nan)
        away = np.abs(x - mid)
        spread = np.where(count(away, width) >= least, 1.4826 * medians(away, width), np.nan)
        return mid, spread
    mid, spread = rules.rolling(x, width)
    enough = count(x, width) >= least
    return np.where(enough, mid, np.nan), np.where(enough, spread, np.nan)


def study_area(d, on):
    """The pass with ice, wave height and usable range read as the choices say."""
    d = dict(d)
    if "ice_guard" in on:
        d["attempted"] = d["attempted"] & ~d["ice_guard"]
    if "wave_height_quality" in on:
        width = rules.SWH_RECORDS
        enough = count(d["good_swh"], width) >= MIN_WAVE_HEIGHTS
        d["swh"] = np.where(enough, medians(d["good_swh"], width), np.nan)
        d["attempted"] = d["attempted"] & enough
    if "waveform_flag" in on:
        d["usable"] = d["usable"] & d["waveform_good"]
    if "window_wave_height" in on:
        d["swh"] = np.where(d["attempted"], d["swh"], np.nan)
    return d


def select(d, cfg, on):
    """Common echoes, as in rules.select, with the choices about neighbours."""
    avg = cfg["averaging"]
    limit, width = avg["edit_limit"], avg["edit_records"]
    pieces = d["pieces"] if "stop_at_gaps" in on else [(0, len(d["swh"]))]

    def distance(x, neighbours):
        """Distance from the local median in local spreads, and the spread."""
        x_near = np.where(neighbours, x, np.nan)
        parts = [local(x_near[start:stop], width, on) for start, stop in pieces]
        # Missing records between two pieces belong to neither.
        mid, spread = np.full(len(x), np.nan), np.full(len(x), np.nan)
        for (start, stop), (part_mid, part_spread) in zip(pieces, parts, strict=True):
            mid[start:stop], spread[start:stop] = part_mid, part_spread
        return np.abs(x - mid) <= limit * spread, spread

    usable = d["usable"] & np.isfinite(d["published"])
    good = d["attempted"] & usable
    near, spread = distance(d["published"], usable if "outside_neighbours" in on else good)
    steady = good & near & (spread < avg["steady_max_spread_cm"])
    common = steady.copy()
    for name in "ab":
        near, _ = distance(d[name], d["attempted"] if "unsteady_neighbours" in on else steady)
        common &= near
    return steady, common


def answered(d, cfg):
    """Every attempted echo that A and B both answered. No rule about outliers."""
    both = d["attempted"] & np.isfinite(d["a"]) & np.isfinite(d["b"])
    return both, both


def windows_restart(d, common, cfg, original=rules.band_numbers):
    """As rules.band_numbers, with the first window of each piece at its first record."""
    width = cfg["averaging"]["window"]
    rows = np.concatenate([np.arange(a, a + (b - a) // width * width) for a, b in d["pieces"]])
    inside = {name: d[name][rows] for name in ("a", "b", "swh", "attempted")}
    out = original(inside, common[rows], cfg)
    for new, whole in zip(out, original(d, common, cfg), strict=True):
        # Counts and shifts of single echoes do not depend on windows.
        new.update({name: whole[name] for name in ("attempted", "echoes", "shift_single")})
    return out


def one_variant(d, row, cfg, key):
    """One value of each number for this pass, from rules.pass_numbers with a step replaced."""
    on = {"as_read": (), "no_editing": (), "all": tuple(CHOICES)}.get(key, (key,))
    d = study_area(d, on)
    swap = {"load_pass": lambda *_: d}
    if key == "no_editing":
        swap["select"] = answered
    elif on:
        swap["select"] = lambda d, cfg: select(d, cfg, on)
    if "windows_restart" in on:
        swap["band_numbers"] = windows_restart
    if "window_wave_height" in on:
        swap["WINDOW_SWH_COMMON_ONLY"] = False
    with mock.patch.multiple(rules, **swap):
        return rules.pass_numbers((row, cfg))


def one_pass(job):
    """All variants of one pass. The echoes are read and retracked once."""
    row, cfg, keys = job
    d = load(row, cfg)
    return [one_variant(d, row, cfg, key) for key in keys]


def published(name):
    """The value of each number for each pass in the published bundle."""
    path = rules.ROOT / "bundles/test" / name / "bundle.json"
    decision = json.loads(path.read_text())["observed"]["decision"]
    out = {key: decision["primary"][there]["per_pass"] for key, there in IN_BUNDLE.items()}
    deciding = decision["sensitivity"][0]
    assert deciding["decides"]
    out["score"] = deciding["measured"]["score_b_minus_a_cm"]["per_pass"]
    return out


def compare(key, label, passes, cfg, theirs):
    """Means over the passes that count, and the largest distance from the published value."""
    with contextlib.redirect_stdout(io.StringIO()):
        over = rules.report(cfg, passes)
    mine = {"{:03d}_{:03d}".format(*map(int, p["pass"].split("/"))): p for p in passes}
    mine = {name: p for name, p in mine.items() if not p["why_left_out"]}
    gap = None
    if key != "no_editing":
        assert all(mine.keys() == theirs[number].keys() for number in NUMBERS)
        gap = {
            number: float(f"{max(abs(mine[p][number] - theirs[number][p]) for p in mine):.3g}")
            for number in NUMBERS
        }
    return {
        "key": key,
        "label": label,
        **{number: round(over[number]["mean"], 6) for number in NUMBERS},
        "choice": over["choice"],
        "largest_gap": gap,
        "passes_used": len(mine),
    }


def show(name, variants):
    """The table, with one line per variant."""
    print(f"{name}: means over passes, and the largest gap to the published value of one pass")
    width = max(len(v["label"]) for v in variants)
    print(
        f"{'':{width}} passes" + "".join(f"{f'{n} {u}':>11}{'gap':>10}" for n, u in NUMBERS.items())
    )
    for v in variants:
        line = f"{v['label']:{width}} {v['passes_used']:6d}"
        for number in NUMBERS:
            gap = "-" if v["largest_gap"] is None else f"{v['largest_gap'][number]:.2g}"
            line += f"{v[number]:11.4f}{gap:>10}"
        print(f"{line}  {v['choice']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("config", type=Path)
    parser.add_argument("--json", type=Path, help="also write the table to this file")
    args = parser.parse_args()
    cfg = rules.load_config(args.config)
    labels = {"as_read": AS_READ, **CHOICES, "no_editing": NO_EDITING, "all": ALL}
    with open(rules.ROOT / cfg["data"]["selection"]) as f:
        jobs = [(row, cfg, list(labels)) for row in csv.DictReader(f) if row["role"] == "test"]
    with ProcessPoolExecutor(2) as pool:
        by_pass = list(pool.map(one_pass, jobs))
    theirs = published(cfg["name"])
    variants = [
        compare(key, label, list(passes), cfg, theirs)
        for (key, label), passes in zip(labels.items(), zip(*by_pass, strict=True), strict=True)
    ]
    show(cfg["name"], variants)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"name": cfg["name"], "variants": variants}, indent=1)
        args.json.write_text(text + "\n")


if __name__ == "__main__":
    main()
