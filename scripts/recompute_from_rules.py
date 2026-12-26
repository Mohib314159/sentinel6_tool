"""Independent recomputation of the primary numbers, for the held-out passes.

Written from the rules (docs/PREREGISTRATION.md, docs/METHOD_STATS.md, docs/METHOD_RETRACKER.md
and the variable names in docs/research/) without opening or importing the s6retrack package. It
reads the raw mission files and the settings only. It is a check, not a second result.

    python scripts/recompute_from_rules.py config/main.toml [--json numbers.json]

Where the written rules leave a choice, the reading used here is marked READING below.
"""

import argparse
import csv
import json
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import netCDF4
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
C = 299792458.0  # m/s
GATE_CM = 100 * C / (2 * 790e6)  # one-way range of one gate, L1B_CONVENTIONS.md
REF_GATE = 256
SWH_RECORDS = 21  # wave height is the median of this many records (PREREGISTRATION.md)

# READING: neighbours are the attempted echoes with a usable published range within +-64 records.
NEIGHBOURS_USABLE_ONLY = True
# READING: windows are laid end to end from the first record of the file.
WINDOW_START = 0
# READING: the median wave height of a window is taken over its common echoes.
WINDOW_SWH_COMMON_ONLY = True


def load_config(path):
    """Settings of one comparison, laid over the shared settings."""
    own = tomllib.loads(Path(path).read_text())
    base = tomllib.loads((Path(path).parent / own["extends"]).read_text())
    for key, value in own.items():
        base[key] = {**base.get(key, {}), **value} if isinstance(value, dict) else value
    return base


def filled(var, rows=slice(None)):
    """A NetCDF variable as float64 with NaN where it is masked."""
    return np.ma.filled(np.ma.asarray(var[rows]).astype(float), np.nan)


def rolling(x, width):
    """Median and robust spread of the finite values among `width` records centred on each."""
    half = width // 2
    view = np.lib.stride_tricks.sliding_window_view(np.pad(x, half, constant_values=np.nan), width)
    mid, spread = np.full(len(x), np.nan), np.full(len(x), np.nan)
    for i in range(0, len(x), 8192):
        part = view[i : i + 8192]
        mid[i : i + 8192] = middle(part)
        spread[i : i + 8192] = 1.4826 * middle(np.abs(part - mid[i : i + 8192, None]))
    return mid, spread


def middle(a):
    """Median of the finite values in each row."""
    a = np.sort(a, axis=1)  # NaN goes last
    n = np.isfinite(a).sum(1)
    row = np.arange(len(a))
    value = 0.5 * (a[row, np.maximum(n - 1, 0) // 2] + a[row, n // 2])
    return np.where(n > 0, value, np.nan)


def crossing(x, smooth, cfg):
    """Half-power gate of each echo (rows of x, 512 gates), NaN where the rules say it fails."""
    lo, hi = cfg["usable_gates"]
    n_lo, n_hi = (g - lo for g in cfg["noise_gates"])
    rows = np.arange(len(x))

    # Exact zeros at either end were never measured.
    signal = x != 0
    first = np.where(signal.any(1), signal.argmax(1), x.shape[1])
    last = x.shape[1] - 1 - signal[:, ::-1].argmax(1)
    reach = 1 if smooth else 0
    ok = np.isfinite(x).all(1) & (first <= lo - reach) & (last >= hi - 1 + reach)

    y = x[:, lo:hi]
    if smooth:
        y = (x[:, lo - 1 : hi - 1] + 2 * y + x[:, lo + 1 : hi + 1]) / 4
    noise = y[:, n_lo:n_hi].mean(1)
    scatter = y[:, n_lo:n_hi].std(1, ddof=1)
    height = y - noise[:, None]
    top = height.max(1)
    ok &= (top > 0) & (top >= cfg["peak_min_snr"] * scatter)

    # Local maxima: runs of equal samples with lower power on both sides, dated by their first
    # gate. Outside the usable gates nothing is seen, so a run at an end counts as a candidate
    # and is remembered as touching the end.
    n_gates = y.shape[1]
    step = np.diff(y, axis=1)
    falls_next = np.ones_like(y, dtype=bool)  # after its run the power falls (or is unseen)
    touches = np.zeros_like(y, dtype=bool)
    touches[:, -1] = True
    for g in range(n_gates - 2, -1, -1):
        same = step[:, g] == 0
        falls_next[:, g] = np.where(same, falls_next[:, g + 1], step[:, g] < 0)
        touches[:, g] = same & touches[:, g + 1]
    touches[:, 0] = True
    rises_before = np.ones_like(falls_next)
    rises_before[:, 1:] = step > 0
    limit = np.maximum(cfg["peak_min_fraction"] * top, cfg["peak_min_snr"] * scatter)
    found = rises_before & falls_next & (height >= limit[:, None])
    peak = found.argmax(1)
    ok &= found.any(1) & ~touches[rows, peak]

    level = noise + cfg["threshold"] * (y[rows, peak] - noise)
    below = (y <= level[:, None]) & (np.arange(n_gates) < peak[:, None])
    b = n_gates - 1 - below[:, ::-1].argmax(1)
    ok &= below.any(1)
    b = np.where(ok, b, 0)
    ok &= ~((b == 0) & (y[rows, 0] == level))
    with np.errstate(divide="ignore", invalid="ignore"):
        gate = lo + b + (level - y[rows, b]) / (y[rows, b + 1] - y[rows, b])
    return np.where(ok, gate, np.nan)


def one_file(folder):
    """The single NetCDF file of a granule folder."""
    (path,) = folder.glob("*.nc")
    return netCDF4.Dataset(path)


def load_pass(row, cfg):
    """Sea level of the published range, A and B in cm on a regular grid of records."""
    raw = ROOT / "data/raw"
    with (
        one_file(raw / cfg["data"]["l1b_collection"] / row["l1b_id"]) as l1b,
        one_file(raw / cfg["data"]["l2_collection"] / row["l2_id"]) as l2,
    ):
        g1, g2, slow = l1b["data_20/ku"], l2["data_20/ku"], l2["data_01"]
        assert int(l1b["global/ku/range_oversampling_factor"][...]) == 2
        _, i1, i2 = np.intersect1d(
            g1["l1b_record_counter"][:], g2["l1b_record_counter"][:], return_indices=True
        )
        assert len(i2) == len(g2["time_tai"]), "an L2 record has no echo"
        time = filled(g2["time_tai"])[i2]
        assert np.array_equal(time, filled(g1["time_tai"])[i1])

        near = g2["index_1hz_measurement"][:][i2]
        ice = (slow["rad_sea_ice_flag"][:].filled(1) != 0) | (
            slow["amr_sea_ice_flag"][:].filled(1) != 0
        )
        swh, _ = rolling(filled(g2["swh_ocean"])[i2], SWH_RECORDS)
        attempted = (
            (g2["surface_classification_flag"][:].filled(-1)[i2] == 0)
            & (filled(g2["distance_to_coast"])[i2] > 1000 * cfg["data"]["min_coast_km"])
            & ~ice[near]
            & np.isfinite(swh)
        )
        level = 100 * (filled(g2["altitude"]) - filled(g2["mean_sea_surface_sol1"]))[i2]
        published = level - 100 * filled(g2["range_ocean"])[i2]
        usable = g2["range_ocean_qual"][:].filled(0)[i2] == 1
        tracker = 100 * filled(g2["tracker_range_calibrated"])[i2]

        echoes = g1["power_waveform"][:][i1]
        gates = {}
        for name in "ab":
            assert cfg[name]["estimator"] == "threshold"
            smooth = {"none": False, "three_gate": True}[cfg[name]["filter"]]
            gate = np.full(len(time), np.nan)
            for part in np.array_split(np.flatnonzero(attempted), 12):
                x = np.ma.filled(echoes[part].astype(float), np.nan)
                gate[part] = crossing(x, smooth, cfg["retracker"])
            gates[name] = gate

    # READING: "in a row" means along the track, so records missing from the file leave gaps.
    step = np.diff(time)
    slot = np.concatenate([[0], np.cumsum(np.rint(step / np.median(step)).astype(int))])
    size = slot[-1] + 1

    def grid(values, empty=np.nan):
        out = np.full(size, empty, dtype=np.asarray(values).dtype)
        out[slot] = values
        return out

    return {
        "attempted": grid(attempted, False),
        "usable": grid(usable, False),
        "swh": grid(swh),
        "published": grid(published),
        "a": grid(level - tracker - (gates["a"] - REF_GATE) * GATE_CM),
        "b": grid(level - tracker - (gates["b"] - REF_GATE) * GATE_CM),
    }


def select(d, cfg):
    """Common echoes: steady, answered by A and B, and no outlier in either sea level."""
    avg = cfg["averaging"]
    limit, width = avg["edit_limit"], avg["edit_records"]
    good = d["attempted"] & d["usable"] & np.isfinite(d["published"])
    pool = good if NEIGHBOURS_USABLE_ONLY else d["attempted"]
    mid, spread = rolling(np.where(pool, d["published"], np.nan), width)
    with np.errstate(invalid="ignore"):
        steady = good & (np.abs(d["published"] - mid) <= limit * spread)
        steady &= spread < avg["steady_max_spread_cm"]
        common = steady.copy()
        for name in "ab":
            own = np.where(steady, d[name], np.nan)
            mid, spread = rolling(own, width)
            common &= np.abs(own - mid) <= limit * spread
    return steady, common


def flatten(values, valid, t):
    """Residuals of each window from its own straight line, zero where not valid."""
    n = valid.sum(1, keepdims=True)
    mean_t = (valid * t).sum(1, keepdims=True) / n
    u = np.where(valid, t - mean_t, 0)
    v = np.where(valid, values, 0)
    slope = (u * v).sum(1, keepdims=True) / (u * u).sum(1, keepdims=True)
    return np.where(valid, v - v.sum(1, keepdims=True) / n - slope * u, 0), u


def band_numbers(d, common, cfg):
    """Everything needed from one pass, for each band."""
    avg, edges = cfg["averaging"], cfg["bands"]["edges_m"]
    width, n = avg["window"], avg["reference"]
    # A block of 16 counts with 12 or more echoes.
    least = 0.75 * n
    shift = d["a"] - d["b"]  # range of B minus range of A: sea level has the opposite sign
    count = (len(common) - WINDOW_START) // width
    cut = slice(WINDOW_START, WINDOW_START + count * width)
    valid = common[cut].reshape(count, width)
    full = valid.sum(1) >= avg["min_valid"] * width
    valid = valid[full]
    wave = d["swh"][cut].reshape(count, width)[full]
    window_swh = middle(np.where(valid | (not WINDOW_SWH_COMMON_ONLY), wave, np.nan))
    t = np.arange(width, dtype=float)
    a, u = flatten(d["a"][cut].reshape(count, width)[full], valid, t)
    b, _ = flatten(d["b"][cut].reshape(count, width)[full], valid, t)
    moved = np.where(valid, shift[cut].reshape(count, width)[full], 0)

    blocks = (len(valid), width // n, n)
    c = valid.reshape(blocks).sum(2)
    used = c >= least
    with np.errstate(divide="ignore", invalid="ignore"):
        mean_a = a.reshape(blocks).sum(2) / c
        mean_b = b.reshape(blocks).sum(2) / c
        place = u.reshape(blocks).sum(2) / c
        total = valid.sum(1)
        line = (u * u).sum(1)
        # What a mean of c unrelated values keeps after the line, over what one value keeps.
        k = (1 / c - 1 / total[:, None] - place**2 / line[:, None]) / (1 - 2 / total)[:, None]

    out = []
    for i in cfg["bands"]["primary"]:
        single = common & (d["swh"] >= edges[i]) & (d["swh"] < edges[i + 1])
        w = (window_swh >= edges[i]) & (window_swh < edges[i + 1])
        use = used & w[:, None]
        some = bool(w.any())
        echoes_in = int(valid[w].sum())
        nan = float("nan")
        var = {"a": nan, "b": nan, "A16": nan, "B16": nan, "K": nan, "shift": nan}
        if some:
            var = {
                "a": (a[w] ** 2).sum() / echoes_in,
                "b": (b[w] ** 2).sum() / echoes_in,
                "A16": (mean_a[use] ** 2).mean(),
                "B16": (mean_b[use] ** 2).mean(),
                "K": k[use].mean(),
                "shift": moved[w].sum() / echoes_in,
            }
        out.append(
            {
                "band": f"{edges[i]}-{edges[i + 1]}",
                "attempted": int(
                    (d["attempted"] & (d["swh"] >= edges[i]) & (d["swh"] < edges[i + 1])).sum()
                ),
                "echoes": int(single.sum()),
                "windows": int(w.sum()),
                "blocks": int(use.sum()),
                "blocks_left_out": int((~used & w[:, None]).sum()),
                "shift_single": float(shift[single].mean()) if single.any() else nan,
                "shift_windows": float(var["shift"]),
                "scatter16_a": float(np.sqrt(var["A16"])),
                "scatter16_b": float(np.sqrt(var["B16"])),
                "scatter1_a": float(np.sqrt(var["a"])),
                "scatter1_b": float(np.sqrt(var["b"])),
                "k": float(var["K"]),
            }
        )
    return out


def pass_numbers(job):
    """One pass: bands, eligibility and one value for each number."""
    row, cfg = job
    d = load_pass(row, cfg)
    steady, common = select(d, cfg)
    bands = band_numbers(d, common, cfg)
    why = []
    for b in bands:
        if b["echoes"] < cfg["bands"]["min_echoes"]:
            why.append(f"{b['band']} m: {b['echoes']} common echoes")
        if b["windows"] < cfg["averaging"]["min_windows"]:
            why.append(f"{b['band']} m: {b['windows']} windows")
    column = {key: np.array([b[key] for b in bands]) for key in bands[0] if key != "band"}
    var16 = column["scatter16_a"] ** 2 - column["scatter16_b"] ** 2
    var1 = column["scatter1_a"] ** 2 - column["scatter1_b"] ** 2
    left = column["shift_windows"] - cfg["calibration"]["offset_cm"]
    score = np.hypot(column["scatter16_b"], left) - column["scatter16_a"]
    order = cfg["bands"]["primary"]
    rough, calm = order.index(cfg["bands"]["rough"]), order.index(cfg["bands"]["calm"])
    return {
        "pass": f"{row['cycle']}/{row['pass']}",
        "attempted": int(d["attempted"].sum()),
        "steady": int(steady.sum()),
        "common": int(common.sum()),
        "bands": bands,
        "why_left_out": why,
        "gain": float(np.mean(100 * (1 - column["scatter16_b"] / column["scatter16_a"]))),
        "excess": float(np.mean(var16 - column["k"] * var1)),
        "growth": float(column["shift_single"][rough] - column["shift_single"][calm]),
        "score": float(np.mean(score)),
    }


def interval(x, level):
    """Mean, Student interval and two-sided p-value of the mean against zero."""
    x = np.asarray(x)
    mean, error = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    half = stats.t.ppf(0.5 + level / 2, len(x) - 1) * error
    return {
        "mean": float(mean),
        "low": float(mean - half),
        "high": float(mean + half),
        "p": float(2 * stats.t.sf(abs(mean / error), len(x) - 1)),
    }


def holm(p):
    """Holm's step-down correction."""
    p = np.asarray(p)
    order = np.argsort(p)
    steps = np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1))
    out = np.empty(len(p))
    out[order] = np.minimum(steps, 1)
    return [float(v) for v in out]


def report(cfg, passes):
    """Print everything and return the numbers over passes."""
    print(f"{cfg['name']}: {cfg['title']}, offset {cfg['calibration']['offset_cm']} cm\n")
    print("1. Per pass and band. Shift is B minus A in range, all lengths in cm.")
    print(
        "pass      band  echoes windows blocks  shift(band) shift(windows)"
        "  s16 A    s16 B     s1 A     s1 B       K"
    )
    for p in passes:
        for b in p["bands"]:
            print(
                f"{p['pass']:8} {b['band']:>5} {b['echoes']:7d} {b['windows']:7d} "
                f"{b['blocks']:6d} {b['shift_single']:12.4f} {b['shift_windows']:14.4f} "
                f"{b['scatter16_a']:8.4f} {b['scatter16_b']:8.4f} {b['scatter1_a']:8.4f} "
                f"{b['scatter1_b']:8.4f} {b['k']:8.5f}"
            )
    print("\n2. Passes that fail the rule (300 common echoes and 3 windows in every band)")
    for p in passes:
        if p["why_left_out"]:
            print(f"{p['pass']:8} " + "; ".join(p["why_left_out"]))
    kept = [p for p in passes if not p["why_left_out"]]
    print(f"{len(kept)} of {len(passes)} passes count\n")

    print("3. Primary numbers and 4. score, one value per pass")
    print("pass       attempted  steady  common     gain %  excess cm2  growth cm  score B-A cm")
    for p in passes:
        note = "  left out" if p["why_left_out"] else ""
        print(
            f"{p['pass']:8} {p['attempted']:11d} {p['steady']:7d} {p['common']:7d} "
            f"{p['gain']:10.4f} {p['excess']:11.5f} {p['growth']:10.4f} {p['score']:13.5f}{note}"
        )
    if len(kept) < cfg["bands"]["min_passes"]:
        print("Too few passes: no interval, no test, no choice")
        return {}
    level = cfg["inference"]["level"]
    keys = ("gain", "excess", "growth", "score")
    over = {key: interval([p[key] for p in kept], level) for key in keys}
    for key, value in zip(keys, holm([over[key]["p"] for key in keys[:3]]), strict=False):
        over[key]["p_holm"] = value
    print()
    for key in keys[:3]:
        r = over[key]
        print(
            f"{key:7} mean {r['mean']:9.5f}  95% {r['low']:9.5f} to {r['high']:9.5f}"
            f"  p {r['p']:.3g}  Holm {r['p_holm']:.3g}"
        )
    r = over["score"]
    choice = "B" if r["high"] < 0 else "A" if r["low"] > 0 else "no clear choice"
    over["choice"] = choice
    print(f"score   mean {r['mean']:9.5f}  95% {r['low']:9.5f} to {r['high']:9.5f}")
    print(f"choice at {cfg['averaging']['reference']} records: {choice}")
    return over


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("config", type=Path)
    parser.add_argument("--json", type=Path, help="also write the numbers to this file")
    args = parser.parse_args()
    cfg = load_config(args.config)
    with open(ROOT / cfg["data"]["selection"]) as f:
        rows = [r for r in csv.DictReader(f) if r["role"] == "test"]
    with ProcessPoolExecutor(2) as pool:
        passes = list(pool.map(pass_numbers, [(r, cfg) for r in rows]))
    over = report(cfg, passes)
    if args.json:
        args.json.write_text(json.dumps({"passes": passes, "over_passes": over}, indent=1))


if __name__ == "__main__":
    main()
