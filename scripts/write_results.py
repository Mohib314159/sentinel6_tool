"""Write docs/RESULTS.md, docs/WALKTHROUGH.md and the results part of README.md.

Every measured number is read from bundles/test, or from docs/independent for the independent
check. Nothing is typed by hand, and tests/test_documents.py fails if text and results disagree.

usage: python scripts/write_results.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("main", "first_peak", "five_gate", "edge_fit")
RULES_COMMIT = "72a83929ce9d515d5b8f49427d0055ccbb7f3123"
SITE = "https://s6-retracking.onrender.com"
REPOSITORY = "https://github.com/Mohib314159/sentinel6_tool"
PRIMARY = {
    "gain_percent": ("Gain in scatter", "%", 1),
    "scaling_excess_cm2": ("Scaling excess", "cm^2", 3),
    "shift_growth_cm": ("Growth of the shift, 4-6 m minus 1-2 m", "cm", 2),
}
VERDICT = {1: "confirmed, positive", 0: "not confirmed", -1: "confirmed, negative"}
START, END = "<!-- results: written by scripts/write_results.py -->", "<!-- end of results -->"
CHARGE = {
    "frozen_offset": "Offset fixed on development passes (**decides**)",
    "refitted_offset": "Offset refitted on these passes",
    "echo_bands": "Fixed offset, shift over single echoes of each band",
    "no_shift_cost": "No charge for the shift",
}


def load() -> dict[str, dict]:
    return {n: json.loads((ROOT / f"bundles/test/{n}/bundle.json").read_text()) for n in NAMES}


def ci(t: dict, digits: int, sign: str = "+") -> str:
    if t["mean"] is None:
        return "no data"
    if t["low"] is None:
        return f"{t['mean']:{sign}.{digits}f} (no interval)"
    return f"{t['mean']:{sign}.{digits}f} ({t['low']:{sign}.{digits}f} to {t['high']:{sign}.{digits}f})"


def percent(t: dict) -> str:
    return f"{t['mean']:.1f}% (95% interval {t['low']:.1f} to {t['high']:.1f})"


def no_answer(bundle: dict, side: str, bands: slice = slice(None)) -> int:
    return sum(
        b["echoes"]["attempted"] - b["configurations"][side]["valid"]
        for b in bundle["observed"]["bands"][bands]
    )


def p_value(p: float) -> str:
    return "below 0.0001" if p < 1e-4 else f"{p:.4f}"


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, ["---"] * len(head), *rows]
    return "\n".join("| " + " | ".join(str(c) for c in line) + " |" for line in lines)


def at_reference(bundle: dict) -> dict:
    return next(r for r in bundle["observed"]["decision"]["by_length"] if r["decides"])


def primary_bands(bundle: dict) -> list[dict]:
    return [b for b in bundle["observed"]["bands"] if b["primary"]]


def scatter_at_reference(bundle: dict, side: str) -> float:
    """Mean over the primary bands of the published band values, cm."""
    decision = bundle["observed"]["decision"]
    i = [r["records"] for r in decision["by_length"]].index(decision["reference_records"])
    values = [b["curves"][side]["measured"][i] for b in primary_bands(bundle)]
    return sum(values) / len(values)


def left_out(bundle: dict) -> str:
    rows = bundle["observed"]["decision"]["passes_left_out"]
    return "; ".join(f"{r['pass']} ({' and '.join(r['why'])})" for r in rows) or "none"


def results(all_: dict[str, dict]) -> str:
    main = all_["main"]
    obs, d = main["observed"], main["observed"]["decision"]
    ref = at_reference(main)
    last = d["by_length"][-1]
    tests = d["primary"]
    known = sum(c["funnel"]["wave_height_known"] for c in main["coverage"])
    records = sum(c["funnel"]["l1b_records"] for c in main["coverage"])
    attempted = sum(b["echoes"]["attempted"] for b in obs["bands"])
    steady = sum(b["echoes"]["steady"] for b in obs["bands"])
    common = sum(b["echoes"]["common"] for b in obs["bands"])
    first = all_["first_peak"]["observed"]["decision"]
    a_cm, b_cm = (scatter_at_reference(main, s) for s in "ab")

    out = [
        f"""# Results on the held-out passes

Written by `scripts/write_results.py` from `bundles/test/`. Rules: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed and pushed as `{RULES_COMMIT}` before the echoes were downloaded. The page with the same numbers: <{SITE}>

## In short

{main["finding"]}

- **Is smoothing more precise at {d["km_at_reference"]:.1f} km?** Yes, a little: {percent(tests["gain_percent"])} less scatter, confirmed. In centimetres that is about {a_cm:.2f} against {b_cm:.2f}, mean of the four bands.
- **Without a shift that depends on sea state?** No. The shift changes by {ci(tests["shift_growth_cm"], 2)} cm from calm to rough seas, confirmed.
- **Does correlation change the choice?** No. {d["correlation_answer"]} It does change the size of the benefit: {ref["independent"]["gain_percent"]["mean"]:.1f}% if neighbours were unrelated, {ref["measured"]["gain_percent"]["mean"]:.1f}% measured.
- **Does the choice depend on how the peak is picked?** Yes. With the first-peak rule the choice is {at_reference(all_["first_peak"])["measured"]["choice"]}.

## The three confirmatory tests (`main`)

One value per pass, {tests["gain_percent"]["n_passes"]} passes. Intervals are for each number on its own. "Confirmed" follows the corrected p-value.""",
        table(
            [
                "Number",
                "Mean (95% interval)",
                "p, corrected",
                "p, sign flips, corrected",
                "Result",
            ],
            [
                [
                    f"{name}, {unit}",
                    ci(tests[k], digits),
                    p_value(tests[k]["p_holm"]),
                    p_value(tests[k]["p_sign_flip_holm"]),
                    VERDICT[tests[k]["confirmed"]],
                ]
                for k, (name, unit, digits) in PRIMARY.items()
            ],
        ),
        table(
            ["Pass", *(f"{name}, {unit}" for name, unit, _ in PRIMARY.values())],
            [
                [p, *(f"{tests[k]['per_pass'][p]:+.{x[2]}f}" for k, x in PRIMARY.items())]
                for p in d["passes_used"]
            ],
        ),
        f"""The scaling test found no departure from unrelated averaging. That is not proof that the noise is unrelated: it could not have seen a departure much smaller than its interval, and two effects can cancel ([why](METHOD_STATS.md)).

## The choice, all four comparisons

A rule for picking, not a significance test. Averages of {d["reference_records"]} records. Negative scores favour B.""",
        table(
            [
                "Comparison",
                "Gain, %",
                "Shift in 1-2 m, cm",
                "Shift in 4-6 m, cm",
                "Score B minus A, cm",
                "Choice",
                "Without / with correlation",
            ],
            [
                [
                    f"`{n}`" + (" (headline)" if n == "main" else ""),
                    ci(at_reference(b)["measured"]["gain_percent"], 1),
                    ci(b["observed"]["decision"]["shift_at_cm"]["calm"], 2),
                    ci(b["observed"]["decision"]["shift_at_cm"]["rough"], 2),
                    ci(at_reference(b)["measured"]["score_b_minus_a_cm"], 3),
                    f"**{at_reference(b)['measured']['choice']}**",
                    f"{at_reference(b)['independent']['choice']} / {at_reference(b)['correlated']['choice']}",
                ]
                for n, b in all_.items()
            ],
        ),
        "Only `main` was tested. The other three are described. Their intervals are not corrected.",
        "### Other ways to charge the shift",
        table(
            ["Charge", *(f"`{n}`" for n in NAMES)],
            [
                [
                    CHARGE[s["name"]],
                    *(
                        f"{ci(b['observed']['decision']['sensitivity'][i]['measured']['score_b_minus_a_cm'], 3)} "
                        f"{b['observed']['decision']['sensitivity'][i]['measured']['choice']}"
                        for b in all_.values()
                    ),
                ]
                for i, s in enumerate(d["sensitivity"])
            ],
        ),
        table(
            [
                "Offset of B",
                "Fixed beforehand, cm",
                "Refitted here, cm",
                "Difference (95% interval), cm",
            ],
            [
                [
                    f"`{n}`",
                    f"{o['frozen_cm']:+.3f}",
                    f"{o['refitted_cm']:+.3f}",
                    ci(o["refitted_minus_frozen_cm"], 3),
                ]
                for n, o in ((n, b["observed"]["decision"]["offset"]) for n, b in all_.items())
            ],
        ),
        "### Other averaging lengths (exploratory)",
        table(
            ["Records", "km", *(f"`{n}`: gain %, choice" for n in NAMES)],
            [
                [
                    f"{r['records']}{' (decides)' if r['decides'] else ''}",
                    f"{r['km']:.1f}",
                    *(
                        f"{b['observed']['decision']['by_length'][i]['measured']['gain_percent']['mean']:.1f}, "
                        f"{b['observed']['decision']['by_length'][i]['measured']['choice']}"
                        for b in all_.values()
                    ),
                ]
                for i, r in enumerate(d["by_length"])
            ],
        ),
        "## Does the removed variance average down like unrelated noise?",
        table(
            [
                "Comparison",
                "Variance B removes, cm^2",
                "If unrelated, cm^2",
                "Ratio (95% interval)",
                "Same ratio for B minus A",
            ],
            [
                [
                    f"`{n}`",
                    ci(s["removed"]["measured_cm2"], 3),
                    ci(s["removed"]["if_unrelated_cm2"], 3),
                    *(
                        f"{r['ratio']:.2f} ({r['low']:.2f} to {r['high']:.2f})"
                        if r["defined"]
                        else "not defined"
                        for r in (s["removed"], s["difference"])
                    ),
                ]
                for n, s in ((n, b["observed"]["decision"]["scaling"]) for n, b in all_.items())
            ],
        ),
        "A ratio away from 1 would not say why, and a ratio near 1 proves nothing.",
        "## By sea state (`main`)",
        table(
            [
                "Waves",
                "Passes",
                "Echoes attempted",
                "Used by both",
                "Shift, cm",
                "95% of echoes within, cm",
                "Shift left after averaging 64 echoes, cm",
            ],
            [
                [
                    b["label"],
                    b["n_passes"],
                    f"{b['echoes']['attempted']:,}",
                    f"{b['echoes']['common']:,}",
                    ci(b["shift_cm"], 2),
                    f"{b['shift_p95_abs_cm']:.1f}",
                    f"{b['averaged_echoes']['averaged_cm']:+.2f}",
                ]
                for b in obs["bands"]
            ],
        ),
        """The passes differ from band to band, so a mean here can differ slightly from the tests above, which use only the passes that count.""",
        f"""### With other outlier rules

The rules ask for this. Gain of B in averages of {d["reference_records"]} records, by wave height.""",
        table(
            ["Comparison, waves", "As registered, %", "Each keeps its own echoes, %", "No rule, %"],
            [
                [
                    f"`{n}`, {x['label']}",
                    *(
                        ci(
                            t[[r["records"] for r in d["by_length"]].index(d["reference_records"])],
                            1,
                        )
                        for t in (
                            x["gain_percent"]["measured"],
                            x["gain_other_support"]["own_editing"],
                            x["gain_other_support"]["no_editing"],
                        )
                    ),
                ]
                for n, b in all_.items()
                for x in primary_bands(b)
            ],
        ),
        f"""## What was left out, and what failed

- **Passes:** {len(main["coverage"])} run, {len(main["refused_passes"])} files refused, {len(d["passes_used"])} used for the tests and the choice. Left out: {left_out(main)}. The rules named this pass as likely to drop out before its echoes were seen. It still counts in every band where it has data.
- **Records:** {records:,} in the files, {known:,} in the study area (open ocean, more than 20 km from land, no sea ice, wave height known). {known - attempted:,} of these lie above 8 m waves, outside every band.
- **Echoes in a band:** {attempted:,} attempted, {steady:,} in a steady scene, {common:,} used by both A and B ({100 * common / attempted:.1f}%).""",
        table(
            [
                "Comparison",
                "Attempted",
                "No answer, A",
                "No answer, B",
                "Used by both",
                "Share used, %",
                "Left out",
            ],
            [
                [
                    f"`{n}`",
                    f"{(t := sum(x['echoes']['attempted'] for x in b['observed']['bands'])):,}",
                    *(f"{no_answer(b, s):,}" for s in "ab"),
                    f"{(c := sum(x['echoes']['common'] for x in b['observed']['bands'])):,}",
                    f"{100 * c / t:.1f}",
                    left_out(b),
                ]
                for n, b in all_.items()
            ],
        ),
        f"""The largest single disagreement between A and B in `main` is {max(abs(e["shift_cm"]) for e in main["examples"] if e["shift_cm"] is not None) / 100:.1f} m, on an echo that the rules leave out. Among the echoes used it is {max(abs(e["shift_cm"]) for e in main["examples"] if e["name"].startswith("worst_used")) / 100:.1f} m. Both are on the page.

## Against B, or against us

- **The shift is not free.** It grows with the waves, which is the confirmed answer to half of the question.
- **The benefit is small.** The score improves by {abs(ref["measured"]["score_b_minus_a_cm"]["mean"]) * 10:.1f} mm at {d["km_at_reference"]:.1f} km.
- **The choice fades with distance.** At {last["records"]} records ({last["km"]:.0f} km) it is "{last["measured"]["choice"]}" in `main` and "{all_["five_gate"]["observed"]["decision"]["by_length"][-1]["measured"]["choice"]}" in `five_gate`.
- **It reverses under another peak rule.** In `first_peak` B has {percent(at_reference(all_["first_peak"])["measured"]["gain_percent"])} less scatter, but its shift runs from {first["shift_at_cm"]["calm"]["mean"]:+.1f} cm in calm to {first["shift_at_cm"]["rough"]["mean"]:+.1f} cm in rough seas, and A wins.
- **A fixed offset does not always carry over.** In `first_peak` the offset on these passes differs from the one fixed beforehand by {ci(first["offset"]["refitted_minus_frozen_cm"], 2)} cm, in `edge_fit` by {ci(all_["edge_fit"]["observed"]["decision"]["offset"]["refitted_minus_frozen_cm"], 3)} cm. Both intervals leave out zero.
- **The fitted edge fails more often.** In `edge_fit` B gives no answer on {no_answer(all_["edge_fit"], "b"):,} echoes, A on {no_answer(all_["edge_fit"], "a"):,}. {no_answer(all_["edge_fit"], "b", slice(0, 1)):,} of them are in waves below 1 m, which do not count in the choice. Its better score says nothing about those.
- **The reversal needs the outlier rules.** Without any of them the independent program finds "{unedited("first_peak")["choice"]}" in `first_peak`, and still {unedited("main")["choice"]} in `main`. That look was not registered.
- **Correlation did not change a single choice** at the length that decides.

## What this does not show

Which of A or B is closer to the true range. Instrument noise on its own. A total sea-level uncertainty. Anything about the whole mission or about Sentinel-6 Next Generation.

## Checked by separate code

{independent_check(all_)}

## Reproduce it

The first run was made at the locked commit. A second run from a fresh clone of that commit, with its own installation, gave the same fingerprints. The published folders are from the second run, because the first was marked as modified: its output folder sat inside the repository.""",
        table(
            ["Comparison", "Settings fingerprint", "Result fingerprint (`content_sha256`)"],
            [
                [f"`{n}`", f"`{b['config_sha256']}`", f"`{b['content_sha256']}`"]
                for n, b in all_.items()
            ],
        ),
        f"""```bash
git clone {REPOSITORY} && cd sentinel6_tool && git checkout {RULES_COMMIT}
```

```bash
uv sync --locked && uv run python scripts/fetch_passes.py test
```

```bash
uv run s6retrack compare config/main.toml --role test --out runs/scratch/again
```

Then compare `content_sha256` in `runs/scratch/again/test/main/bundle.json` with the table. The input files and their SHA-256 are listed in every `bundle.json`.
""",
    ]
    return "\n\n".join(out)


def walkthrough(all_: dict[str, dict]) -> str:
    main = all_["main"]
    obs, d = main["observed"], main["observed"]["decision"]
    ref, tests = at_reference(main), d["primary"]
    first = all_["first_peak"]["observed"]["decision"]
    calm, rough = d["shift_at_cm"]["calm"]["mean"], d["shift_at_cm"]["rough"]["mean"]
    gain, unrelated = (ref[q]["gain_percent"]["mean"] for q in ("measured", "independent"))
    g = tests["gain_percent"]
    attempted = sum(b["echoes"]["attempted"] for b in obs["bands"])
    rough_band = obs["bands"][main_band(main, "4 to 6 m")]
    calm_band = obs["bands"][main_band(main, "1 to 2 m")]
    cases = main["simulated"]["scaling"]["cases"]
    n_used, n_all = g["n_passes"], len(main["coverage"])
    return f"""# Showing and defending it

Written by `scripts/write_results.py`. The numbers come from `bundles/test/`.

## Sixty seconds

> Sentinel-6A measures the sea surface by timing a radar echo. Two people can time the same echo differently and get different heights. I compared two ways. A takes the half-power point of the raw echo. B smooths the echo lightly first.
>
> The rules were fixed on 8 passes and published before {n_all} new ones were downloaded. Averaged over 5 kilometres, smoothing cuts the scatter by {gain:.1f} percent. But it also makes the range {abs(calm):.1f} centimetres shorter in calm seas and {abs(rough):.1f} in rough ones, so it is not free.
>
> If you treat neighbouring echoes as unrelated, you would promise {unrelated:.1f} percent. Most of what is left after averaging is common to both, probably the sea itself, and smoothing cannot remove that. The choice stays B either way. But if you pick the peak by another rule, the choice flips to A.
>
> What I cannot say is which one is closer to the truth. For that you need an outside reference.

## Screen recording, about 70 seconds

Window 1440 by 900, page freshly loaded: <{SITE}>

| Time | Click exactly this | Say |
|---|---|---|
| 0:00 | Nothing. The headline is on screen | What the two options are, and the result in one sentence |
| 0:10 | **Calm sea**, then **Rough sea** (section "One real echo") | One echo. The two vertical lines are the two answers |
| 0:20 | **Worst among echoes used: 1** | Failures are on the page. This is the worst echo that still counts |
| 0:28 | Scroll to "Range shift and range error". Click the column **4 to 6 m** in the chart | The shift grows with the waves. Each faint dot is one pass |
| 0:38 | **Known delay added** | Here the truth is known: both recover a delay we put in, on average |
| 0:44 | Scroll to "Averaging along the track". Drag the slider to **1**, then back to **16** | The dotted line is what unrelated echoes would give. The real gain is smaller |
| 0:54 | Top of the page, menu **Comparison**: "Original against [1,2,1]/4, trusting the first peak" | One changed rule, and the choice reverses |
| 1:02 | **Methods**, scroll to "What this cannot show" | What the result does not say. Stop |

## Ten questions to expect

Try each one aloud before reading the answers below.

1. One gate is 1.2658 ns. How many metres of range is that, and why?
2. Why does smoothing make the range shorter?
3. Why is the gain {gain:.1f}% and not {unrelated:.1f}%?
4. Why did correlation not change the choice? Could it have?
5. You have {attempted:,} echoes. Why do you say n = {n_used}?
6. The interval for the gain leaves out zero. Why do you need Holm's correction as well?
7. Your scaling ratio is close to 1. So the noise is unrelated?
8. Why did you fix the offset on other passes instead of fitting it here?
9. Which of the two is right?
10. Tell me about something that went wrong.

### Answers

1. 0.1897 m. The pulse goes down and back, so range is c/2 times the delay: 299,792,458 / 2 x 1.2658e-9. A later gate is a longer range, and a longer range is a lower sea.
2. The half-power level is set by the highest sample. Smoothing lowers that sample, so the level drops and the rising edge crosses it earlier. Two causes: the shape of the echo, and speckle that makes the highest sample read too high. Averaging 64 aligned echoes removes most speckle. In 4-6 m waves the shift falls from {rough_band["averaged_echoes"]["single_cm"]:.2f} to {rough_band["averaged_echoes"]["averaged_cm"]:.2f} cm, in 1-2 m only from {calm_band["averaged_echoes"]["single_cm"]:.2f} to {calm_band["averaged_echoes"]["averaged_cm"]:.2f} cm. So speckle dominates in rough seas and shape in calm ones, approximately.
3. Write the variance of an average as S + noise/n. S is the slow part that A and B share, probably the sea itself. It barely shrinks over 5 km. Smoothing only reduces the noise part, so the larger n gets, the more S hides the benefit. {unrelated:.1f}% is what you get if everything shrank like 1/n.
4. In one band B wins if the squared leftover shift is smaller than the variance B removes. The variance of the shared sea is in neither side. Correlation can turn the choice only if the squared shift lies between the variance removed with and without it. It could have happened, but was unlikely, and the rules said so before the run.
5. Echoes within a pass share weather, sea state and orbit. They are not separate evidence. Each pass gives one number and the interval describes the spread between passes. {n_all} were run. Pass {d["passes_left_out"][0]["pass"] if d["passes_left_out"] else "none"} had too little calm sea and is named as left out.
6. Three numbers are tested. At 5% each, the chance of at least one false alarm is up to 15%. Holm keeps it at 5% for the three together. The intervals are printed one by one and are not corrected, so they do not confirm anything.
7. No. The ratio also contains the covariance between the sea and B minus A. In a made-up case with unrelated noise, where B follows the sea 2% more than A, the ratio is {cases["coupled"]["exact"]:.2f}. In another, with related noise, both effects cancel and it is {cases["hidden"]["exact"]:.2f}. So it can be 1 for the wrong reason. All we say is that no departure was found.
8. A fitted offset uses the scores twice and makes the leftover shift as small as one constant can. That answers how good B could look, not what switching would cost. In `main` it hardly matters ({d["offset"]["frozen_cm"]:.2f} against {d["offset"]["refitted_cm"]:.2f} cm). In `first_peak` the offset moved by {first["offset"]["refitted_minus_frozen_cm"]["mean"]:.2f} cm.
9. I cannot tell. Only their difference is measured on real echoes. A has a sea-state shift of its own. You would need tide gauges, a transponder or crossovers, and the correction refitted for each option.
10. The first run said calm seas scatter more than rough ones. The cause was rain and slicks that put the range metres off for tens of kilometres. Our outlier rule compared each echo with neighbours that were just as wrong. A longer neighbourhood and a limit on local scatter fixed it, with a test for each (`docs/FAILURE.md`). A later one: the rules demanded 300 echoes and 3 windows per band, and the code checked only the windows. My review of the rules caught that before the held-out run.

## Two CV bullets

Both rest only on published numbers. The code was written with AI coding tools, and the bullets say so.

- Built, with AI coding tools, a tested Python tool and interactive website comparing two ways of timing Sentinel-6A radar echoes. On {n_used} of {n_all} held-out passes (about {round(attempted, -5):,} ocean echoes), with rules published beforehand, light smoothing cut the scatter of 5 km averages by {g["mean"]:.1f}% (95% interval {g["low"]:.1f} to {g["high"]:.1f}) but added a range shift that grows by {abs(tests["shift_growth_cm"]["mean"]):.1f} cm from calm to rough seas.
- Reviewed the statistical rules before the held-out data were opened. Had three faults corrected: an exclusion rule the code did not enforce, an offset fitted on the scored data and an overstated claim about noise. Showed that ignoring correlation would have promised {unrelated:.1f}% instead of {gain:.1f}%, and reported the peak rule that reverses the recommendation.

**Before using them,** do these three things yourself, so that every word is something you have checked: run `uv run pytest`; run `uv run s6retrack replay bundles/test/main/examples/typical_rough.json` and work the range out by hand from the gate; derive answer 3 on paper.

## Measured, inferred, assumed

**Measured** (on real echoes, in `bundles/test/`)

- The scatter of A and B, and the gain at every length.
- The shift of B against A in every band.
- How many echoes and passes were lost, and why.

**Known by construction** (injected delays and simulations, shown apart)

- Both options recover a delay added to a real echo. The median error is at most {max(abs(r["median_error_cm"]) for r in main["injected_delay"]):.3f} cm. Single echoes miss by more: 95% are within {max(r["p95_abs_error_cm"] for r in main["injected_delay"]):.1f} cm in the worst case.
- On made-up tracks the measured scatter is within {100 * max(t["largest_relative_error"] for t in main["simulated"]["tracks"].values()):.1f}% of the exact answer.

**Inferred**

- Smoothing shortens the range because it lowers the peak. The split between shape and speckle is approximate.
- What limits the gain is mostly real sea level. We see a slow part common to A and B, not its origin.
- The first-peak rule reverses the choice because in rough seas it takes early bumps for the peak.

**Assumed**

- Passes are independent of each other.
- The published wave height is good enough to sort echoes into bands. It comes from the same echo as the range.
- A constant offset can be calibrated out, and nobody refits the sea-state correction.
- A straight line over 78 km removes orbit and large-scale ocean, and nothing that matters here.
"""


def independent_check(all_: dict[str, dict]) -> str:
    """What a second program, written from the rules alone, gave for the same passes."""
    digits = {"gain": 2, "excess": 3, "growth": 3, "score": 3}
    head = ["Gain, %", "Scaling excess, cm^2", "Growth, cm", "Score B minus A, cm", "Choice"]
    out = [
        """`scripts/recompute_from_rules.py` was written from the written rules by a separate AI agent that had not seen the tool's code or its results. It shares no code with the tool."""
    ]
    for n in ("main", "first_peak"):
        path = ROOT / f"docs/independent/variants_{n}.json"
        variants = json.loads(path.read_text())["variants"]
        d = all_[n]["observed"]["decision"]
        ours = {
            "gain": d["primary"]["gain_percent"]["mean"],
            "excess": d["primary"]["scaling_excess_cm2"]["mean"],
            "growth": d["primary"]["shift_growth_cm"]["mean"],
            "score": at_reference(all_[n])["measured"]["score_b_minus_a_cm"]["mean"],
        }
        rows = [
            ["**This tool**", *(f"{ours[k]:+.{x}f}" for k, x in digits.items()), d_choice(all_[n])]
        ]
        rows += [
            [v["label"], *(f"{v[k]:+.{x}f}" for k, x in digits.items()), v["choice"]]
            for v in variants
        ]
        out += [
            f"**`{n}`**, means over the passes that count:",
            table(["Calculation", *head], rows),
        ]
        gaps = {v["key"]: v["largest_gap"] for v in variants}
        out.append(
            "Largest difference for any single pass, read as written: "
            + ", ".join(f"{gaps['as_read'][k]:.2g} ({name})" for k, name in GAP_NAMES.items())
            + ". With every unwritten choice adopted: "
            + ", ".join(f"{gaps['all'][k]:.1g} ({name})" for k, name in GAP_NAMES.items())
            + "."
        )
    out.append(
        "Only the row read from the rules is independent evidence. The other rows come from "
        "`scripts/explain_independent_check.py`, which was written afterwards, with the tool's code "
        "open, to explain the differences. A single choice can move a pass further from ours, because "
        "the choices partly cancel. Only the last row tests agreement."
    )
    out.append(
        "The conclusions agree. The numbers agree closely only after the second program adopts choices "
        "that the tool makes and the written rules do not state. That is a gap in our rules. The code "
        "was committed together with them, so these choices were fixed beforehand, but nobody could "
        "have known them from the text. The size of the scaling excess in a single pass is fragile: "
        "it can change sign with the place where the windows start."
    )
    return "\n\n".join(out)


def unedited(name: str) -> dict:
    path = ROOT / f"docs/independent/variants_{name}.json"
    return next(v for v in json.loads(path.read_text())["variants"] if v["key"] == "no_editing")


GAP_NAMES = {
    "gain": "gain, %",
    "excess": "excess, cm^2",
    "growth": "growth, cm",
    "score": "score, cm",
}


def d_choice(bundle: dict) -> str:
    return at_reference(bundle)["measured"]["choice"]


def readme(all_: dict[str, dict]) -> str:
    """README.md with the part between the two markers replaced."""
    main, d = all_["main"], all_["main"]["observed"]["decision"]
    others = ", ".join(f"{d_choice(all_[n])} in `{n}`" for n in NAMES[1:])
    text = f"""{main["finding"]}

- **Choice at {d["km_at_reference"]:.1f} km:** {d_choice(main)}. {d["correlation_answer"]}
- **Other comparisons:** {others}. The first-peak rule reverses the choice.
- **At {d["by_length"][-1]["km"]:.1f} km:** {d["by_length"][-1]["measured"]["choice"]} (exploratory).
- **Left out:** pass {left_out(main)}.

Live page: <{SITE}>. All numbers: [`docs/RESULTS.md`](docs/RESULTS.md)."""
    path = ROOT / "README.md"
    before, rest = path.read_text(encoding="utf-8").split(START)
    _, after = rest.split(END)
    return f"{before}{START}\n{text}\n{END}{after}"


def main_band(bundle: dict, label: str) -> int:
    return next(i for i, b in enumerate(bundle["observed"]["bands"]) if b["label"] == label)


def documents() -> dict[Path, str]:
    all_ = load()
    return {
        ROOT / "docs/RESULTS.md": results(all_),
        ROOT / "docs/WALKTHROUGH.md": walkthrough(all_),
        ROOT / "README.md": readme(all_),
    }


if __name__ == "__main__":
    for path, text in documents().items():
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
