# Results on the held-out passes

Written by `scripts/write_results.py` from `bundles/test/`. Rules: [`PREREGISTRATION.md`](PREREGISTRATION.md), committed and pushed as `72a83929ce9d515d5b8f49427d0055ccbb7f3123` before the echoes were downloaded. The page with the same numbers: <https://s6-retracking.onrender.com>

## In short

On 11 held-out passes, B lowers the scatter of 5 km averages by 5.6% (95% interval 5.4 to 5.9). Its range reads 2.2 cm shorter in 1 to 2 m waves and 3.4 cm shorter in 4 to 6 m waves, so the shift depends on sea state.

- **Is smoothing more precise at 4.9 km?** Yes, a little: 5.6% (95% interval 5.4 to 5.9) less scatter, confirmed. In centimetres that is about 2.49 against 2.34, mean of the four bands.
- **Without a shift that depends on sea state?** No. The shift changes by -1.29 (-1.39 to -1.19) cm from calm to rough seas, confirmed.
- **Does correlation change the choice?** No. Allowing for correlation leaves the choice the same: B. It does change the size of the benefit: 8.9% if neighbours were unrelated, 5.6% measured.
- **Does the choice depend on how the peak is picked?** Yes. With the first-peak rule the choice is A.

## The three confirmatory tests (`main`)

One value per pass, 11 passes. Intervals are for each number on its own. "Confirmed" follows the corrected p-value.

| Number | Mean (95% interval) | p, corrected | p, sign flips, corrected | Result |
| --- | --- | --- | --- | --- |
| Gain in scatter, % | +5.6 (+5.4 to +5.9) | below 0.0001 | 0.0029 | confirmed, positive |
| Scaling excess, cm^2 | -0.005 (-0.053 to +0.042) | 0.8051 | 0.7988 | not confirmed |
| Growth of the shift, 4-6 m minus 1-2 m, cm | -1.29 (-1.39 to -1.19) | below 0.0001 | 0.0029 | confirmed, negative |

| Pass | Gain in scatter, % | Scaling excess, cm^2 | Growth of the shift, 4-6 m minus 1-2 m, cm |
| --- | --- | --- | --- |
| 049_017 | +5.4 | -0.047 | -1.15 |
| 051_062 | +5.9 | +0.104 | -1.28 |
| 060_086 | +5.5 | -0.039 | -1.28 |
| 068_077 | +6.0 | +0.054 | -1.53 |
| 071_039 | +5.6 | +0.035 | -1.18 |
| 075_082 | +6.4 | +0.061 | -1.36 |
| 116_049 | +5.4 | +0.019 | -1.44 |
| 116_167 | +5.8 | -0.061 | -1.22 |
| 132_044 | +4.9 | +0.022 | -1.10 |
| 136_150 | +5.8 | -0.131 | -1.47 |
| 143_250 | +5.4 | -0.076 | -1.17 |

The scaling test found no departure from unrelated averaging. That is not proof that the noise is unrelated: it could not have seen a departure much smaller than its interval, and two effects can cancel ([why](METHOD_STATS.md)).

## The choice, all four comparisons

A rule for picking, not a significance test. Averages of 16 records. Negative scores favour B.

| Comparison | Gain, % | Shift in 1-2 m, cm | Shift in 4-6 m, cm | Score B minus A, cm | Choice | Without / with correlation |
| --- | --- | --- | --- | --- | --- | --- |
| `main` (headline) | +5.6 (+5.4 to +5.9) | -2.16 (-2.19 to -2.13) | -3.45 (-3.54 to -3.35) | -0.090 (-0.099 to -0.081) | **B** | B / B |
| `first_peak` | +17.1 (+16.1 to +18.1) | -1.96 (-2.01 to -1.90) | +8.05 (+7.20 to +8.91) | +1.100 (+0.940 to +1.261) | **A** | A / A |
| `five_gate` | +8.5 (+8.1 to +8.9) | -3.80 (-3.86 to -3.74) | -5.35 (-5.48 to -5.21) | -0.130 (-0.143 to -0.116) | **B** | B / B |
| `edge_fit` | +7.3 (+6.6 to +8.0) | -1.29 (-1.31 to -1.27) | -1.74 (-1.81 to -1.66) | -0.195 (-0.221 to -0.170) | **B** | B / B |

Only `main` was tested. The other three are described. Their intervals are not corrected.

### Other ways to charge the shift

| Charge | `main` | `first_peak` | `five_gate` | `edge_fit` |
| --- | --- | --- | --- | --- |
| Offset fixed on development passes (**decides**) | -0.090 (-0.099 to -0.081) B | +1.100 (+0.940 to +1.261) A | -0.130 (-0.143 to -0.116) B | -0.195 (-0.221 to -0.170) B |
| Offset refitted on these passes | -0.089 (-0.098 to -0.080) B | +1.162 (+0.996 to +1.327) A | -0.128 (-0.142 to -0.114) B | -0.195 (-0.220 to -0.169) B |
| Fixed offset, shift over single echoes of each band | -0.092 (-0.101 to -0.082) B | +1.088 (+0.920 to +1.255) A | -0.133 (-0.148 to -0.119) B | -0.196 (-0.222 to -0.170) B |
| No charge for the shift | -0.143 (-0.150 to -0.136) B | -0.684 (-0.737 to -0.632) B | -0.214 (-0.224 to -0.204) B | -0.203 (-0.228 to -0.179) B |

| Offset of B | Fixed beforehand, cm | Refitted here, cm | Difference (95% interval), cm |
| --- | --- | --- | --- |
| `main` | -2.605 | -2.625 | -0.020 (-0.045 to +0.006) |
| `first_peak` | +1.267 | +1.525 | +0.258 (+0.079 to +0.438) |
| `five_gate` | -4.255 | -4.282 | -0.027 (-0.063 to +0.010) |
| `edge_fit` | -1.461 | -1.493 | -0.033 (-0.061 to -0.004) |

### Other averaging lengths (exploratory)

| Records | km | `main`: gain %, choice | `first_peak`: gain %, choice | `five_gate`: gain %, choice | `edge_fit`: gain %, choice |
| --- | --- | --- | --- | --- | --- |
| 1 | 0.3 | 8.9, B | 22.1, B | 13.6, B | 10.5, B |
| 2 | 0.6 | 8.2, B | 21.1, B | 12.7, B | 10.1, B |
| 4 | 1.2 | 7.5, B | 20.0, B | 11.6, B | 9.3, B |
| 8 | 2.4 | 6.6, B | 18.5, A | 10.1, B | 8.0, B |
| 16 (decides) | 4.9 | 5.6, B | 17.1, A | 8.5, B | 7.3, B |
| 32 | 9.8 | 4.2, no clear choice | 15.5, A | 6.3, no clear choice | 5.8, B |

## Does the removed variance average down like unrelated noise?

| Comparison | Variance B removes, cm^2 | If unrelated, cm^2 | Ratio (95% interval) | Same ratio for B minus A |
| --- | --- | --- | --- | --- |
| `main` | +0.755 (+0.696 to +0.814) | +0.760 (+0.743 to +0.778) | 0.99 (0.93 to 1.05) | 1.02 (1.00 to 1.05) |
| `first_peak` | +5.433 (+4.802 to +6.064) | +5.057 (+4.725 to +5.388) | 1.07 (0.99 to 1.16) | 1.00 (0.96 to 1.04) |
| `five_gate` | +1.106 (+1.019 to +1.192) | +1.125 (+1.099 to +1.151) | 0.98 (0.92 to 1.04) | 1.01 (0.99 to 1.04) |
| `edge_fit` | +1.137 (+0.955 to +1.319) | +1.056 (+1.007 to +1.106) | 1.08 (0.94 to 1.21) | 1.02 (0.98 to 1.06) |

A ratio away from 1 would not say why, and a ratio near 1 proves nothing.

## By sea state (`main`)

| Waves | Passes | Echoes attempted | Used by both | Shift, cm | 95% of echoes within, cm | Shift left after averaging 64 echoes, cm |
| --- | --- | --- | --- | --- | --- | --- |
| 0 to 1 m | 11 | 38,126 | 35,895 | -2.93 (-3.32 to -2.55) | 4.8 | -2.62 |
| 1 to 2 m | 11 | 147,570 | 144,048 | -2.16 (-2.19 to -2.13) | 4.0 | -1.47 |
| 2 to 3 m | 12 | 126,042 | 123,546 | -2.25 (-2.27 to -2.23) | 4.8 | -1.02 |
| 3 to 4 m | 12 | 86,157 | 84,417 | -2.67 (-2.69 to -2.64) | 6.2 | -0.79 |
| 4 to 6 m | 12 | 86,645 | 85,022 | -3.46 (-3.56 to -3.37) | 8.6 | -0.71 |
| 6 to 8 m | 10 | 16,369 | 15,893 | -4.47 (-4.69 to -4.25) | 11.5 | -0.82 |

The passes differ from band to band, so a mean here can differ slightly from the tests above, which use only the passes that count.

### With other outlier rules

The rules ask for this. Gain of B in averages of 16 records, by wave height.

| Comparison, waves | As registered, % | Each keeps its own echoes, % | No rule, % |
| --- | --- | --- | --- |
| `main`, 1 to 2 m | +4.6 (+3.8 to +5.4) | +4.6 (+3.8 to +5.4) | +3.8 (+1.5 to +6.0) |
| `main`, 2 to 3 m | +5.8 (+5.2 to +6.5) | +5.8 (+5.2 to +6.4) | +3.6 (+1.1 to +6.1) |
| `main`, 3 to 4 m | +5.9 (+5.1 to +6.7) | +5.9 (+5.1 to +6.6) | +4.9 (+3.5 to +6.4) |
| `main`, 4 to 6 m | +6.5 (+5.9 to +7.1) | +6.5 (+5.9 to +7.0) | +6.3 (+5.5 to +7.1) |
| `first_peak`, 1 to 2 m | +6.3 (+5.0 to +7.6) | +6.3 (+4.9 to +7.7) | +10.0 (-3.0 to +23.0) |
| `first_peak`, 2 to 3 m | +12.3 (+10.7 to +13.9) | +12.3 (+10.7 to +13.8) | +12.1 (+6.8 to +17.4) |
| `first_peak`, 3 to 4 m | +19.3 (+16.2 to +22.3) | +19.2 (+16.1 to +22.3) | +18.2 (+13.6 to +22.7) |
| `first_peak`, 4 to 6 m | +30.4 (+28.7 to +32.1) | +30.5 (+28.8 to +32.2) | +30.4 (+29.0 to +31.8) |
| `five_gate`, 1 to 2 m | +7.3 (+6.0 to +8.6) | +7.3 (+6.0 to +8.6) | +5.8 (+2.8 to +8.9) |
| `five_gate`, 2 to 3 m | +8.9 (+8.0 to +9.7) | +8.9 (+8.0 to +9.7) | +15.5 (+2.5 to +28.6) |
| `five_gate`, 3 to 4 m | +8.8 (+7.6 to +10.0) | +8.7 (+7.5 to +9.9) | +7.8 (+6.1 to +9.5) |
| `five_gate`, 4 to 6 m | +9.4 (+8.7 to +10.1) | +9.4 (+8.7 to +10.0) | +11.3 (+7.2 to +15.5) |
| `edge_fit`, 1 to 2 m | +2.8 (+1.7 to +3.8) | +2.7 (+1.7 to +3.8) | +4.3 (+1.9 to +6.6) |
| `edge_fit`, 2 to 3 m | +6.7 (+5.5 to +7.9) | +6.7 (+5.5 to +7.9) | +7.5 (+4.1 to +11.0) |
| `edge_fit`, 3 to 4 m | +8.2 (+6.6 to +9.8) | +8.2 (+6.6 to +9.8) | +6.3 (+3.5 to +9.1) |
| `edge_fit`, 4 to 6 m | +12.3 (+11.1 to +13.4) | +12.2 (+11.1 to +13.4) | +14.1 (+10.7 to +17.5) |

## What was left out, and what failed

- **Passes:** 12 run, 0 files refused, 11 used for the tests and the choice. Left out: 147_133 (265 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed). The rules named this pass as likely to drop out before its echoes were seen. It still counts in every band where it has data.
- **Records:** 752,700 in the files, 501,483 in the study area (open ocean, more than 20 km from land, no sea ice, wave height known). 574 of these lie above 8 m waves, outside every band.
- **Echoes in a band:** 500,909 attempted, 489,125 in a steady scene, 488,821 used by both A and B (97.6%).

| Comparison | Attempted | No answer, A | No answer, B | Used by both | Share used, % | Left out |
| --- | --- | --- | --- | --- | --- | --- |
| `main` | 500,909 | 13 | 13 | 488,821 | 97.6 | 147_133 (265 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed) |
| `first_peak` | 500,909 | 2 | 1 | 488,668 | 97.6 | 147_133 (265 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed) |
| `five_gate` | 500,909 | 13 | 10 | 488,820 | 97.6 | 147_133 (265 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed) |
| `edge_fit` | 500,909 | 13 | 7,896 | 482,123 | 96.2 | 147_133 (259 common echoes at 1 to 2 m, 300 needed and 0 windows at 1 to 2 m, 3 needed) |

The largest single disagreement between A and B in `main` is 23.4 m, on an echo that the rules leave out. Among the echoes used it is 1.7 m. Both are on the page.

## Against B, or against us

- **The shift is not free.** It grows with the waves, which is the confirmed answer to half of the question.
- **The benefit is small.** The score improves by 0.9 mm at 4.9 km.
- **The choice fades with distance.** At 32 records (10 km) it is "no clear choice" in `main` and "no clear choice" in `five_gate`.
- **It reverses under another peak rule.** In `first_peak` B has 17.1% (95% interval 16.1 to 18.1) less scatter, but its shift runs from -2.0 cm in calm to +8.1 cm in rough seas, and A wins.
- **A fixed offset does not always carry over.** In `first_peak` the offset on these passes differs from the one fixed beforehand by +0.26 (+0.08 to +0.44) cm, in `edge_fit` by -0.033 (-0.061 to -0.004) cm. Both intervals leave out zero.
- **The fitted edge fails more often.** In `edge_fit` B gives no answer on 7,896 echoes, A on 13. 7,140 of them are in waves below 1 m, which do not count in the choice. Its better score says nothing about those.
- **The reversal needs the outlier rules.** Without any of them the independent program finds "no clear choice" in `first_peak`, and still B in `main`. That look was not registered.
- **Correlation did not change a single choice** at the length that decides.

## What this does not show

Which of A or B is closer to the true range. Instrument noise on its own. A total sea-level uncertainty. Anything about the whole mission or about Sentinel-6 Next Generation.

## Checked by separate code

`scripts/recompute_from_rules.py` was written from the written rules by a separate AI agent that had not seen the tool's code or its results. It shares no code with the tool.

**`main`**, means over the passes that count:

| Calculation | Gain, % | Scaling excess, cm^2 | Growth, cm | Score B minus A, cm | Choice |
| --- | --- | --- | --- | --- | --- |
| **This tool** | +5.64 | -0.005 | -1.290 | -0.090 | B |
| The rules as the independent author read them | +5.58 | -0.015 | -1.291 | -0.088 | B |
| Windows start again after every gap in the file | +5.61 | -0.007 | -1.291 | -0.090 | B |
| Neighbours are never taken from the other side of a gap | +5.58 | -0.015 | -1.291 | -0.088 | B |
| Local spread: distance of each neighbour from its own local median | +5.59 | -0.015 | -1.292 | -0.089 | B |
| Neighbours of A and B may be echoes that are not steady | +5.58 | -0.015 | -1.289 | -0.088 | B |
| Neighbours of the published range may lie outside the study area | +5.58 | -0.015 | -1.293 | -0.088 | B |
| At least 32 of the 129 neighbours must be there | +5.58 | -0.015 | -1.292 | -0.088 | B |
| Median wave height of a window over attempted, not common, echoes | +5.57 | -0.016 | -1.291 | -0.088 | B |
| Sea ice from the AMR flag only, and one 1 Hz point further on each side | +5.58 | -0.015 | -1.291 | -0.088 | B |
| Wave height only from values marked usable, at least 11 of 21 | +5.58 | -0.015 | -1.291 | -0.088 | B |
| Published range is usable only if the echo has no waveform warning | +5.58 | -0.015 | -1.291 | -0.088 | B |
| No steady or outlier rule at all. Not registered, added afterwards | +4.60 | +29.080 | -1.294 | -0.399 | B |
| All of the tool's unwritten choices together | +5.64 | -0.005 | -1.290 | -0.090 | B |

Largest difference for any single pass, read as written: 0.34 (gain, %), 0.099 (excess, cm^2), 0.012 (growth, cm), 0.013 (score, cm). With every unwritten choice adopted: 5e-07 (gain, %), 1e-06 (excess, cm^2), 5e-07 (growth, cm), 3e-08 (score, cm).

**`first_peak`**, means over the passes that count:

| Calculation | Gain, % | Scaling excess, cm^2 | Growth, cm | Score B minus A, cm | Choice |
| --- | --- | --- | --- | --- | --- |
| **This tool** | +17.09 | +0.376 | +10.009 | +1.100 | A |
| The rules as the independent author read them | +17.03 | +0.376 | +10.015 | +1.101 | A |
| Windows start again after every gap in the file | +17.04 | +0.383 | +10.015 | +1.101 | A |
| Neighbours are never taken from the other side of a gap | +17.03 | +0.376 | +10.015 | +1.101 | A |
| Local spread: distance of each neighbour from its own local median | +17.02 | +0.371 | +10.011 | +1.101 | A |
| Neighbours of A and B may be echoes that are not steady | +17.06 | +0.368 | +10.014 | +1.100 | A |
| Neighbours of the published range may lie outside the study area | +17.03 | +0.376 | +10.013 | +1.101 | A |
| At least 32 of the 129 neighbours must be there | +17.03 | +0.376 | +10.013 | +1.101 | A |
| Median wave height of a window over attempted, not common, echoes | +17.08 | +0.383 | +10.015 | +1.099 | A |
| Sea ice from the AMR flag only, and one 1 Hz point further on each side | +17.03 | +0.376 | +10.014 | +1.101 | A |
| Wave height only from values marked usable, at least 11 of 21 | +17.03 | +0.376 | +10.015 | +1.101 | A |
| Published range is usable only if the echo has no waveform warning | +17.03 | +0.376 | +10.015 | +1.101 | A |
| No steady or outlier rule at all. Not registered, added afterwards | +17.68 | +15.030 | +9.897 | +0.424 | no clear choice |
| All of the tool's unwritten choices together | +17.09 | +0.376 | +10.009 | +1.100 | A |

Largest difference for any single pass, read as written: 1.4 (gain, %), 0.65 (excess, cm^2), 0.044 (growth, cm), 0.04 (score, cm). With every unwritten choice adopted: 5e-06 (gain, %), 8e-06 (excess, cm^2), 4e-06 (growth, cm), 5e-07 (score, cm).

Only the row read from the rules is independent evidence. The other rows come from `scripts/explain_independent_check.py`, which was written afterwards, with the tool's code open, to explain the differences. A single choice can move a pass further from ours, because the choices partly cancel. Only the last row tests agreement.

The conclusions agree. The numbers agree closely only after the second program adopts choices that the tool makes and the written rules do not state. That is a gap in our rules. The code was committed together with them, so these choices were fixed beforehand, but nobody could have known them from the text. The size of the scaling excess in a single pass is fragile: it can change sign with the place where the windows start.

## Reproduce it

The first run was made at the locked commit. A second run from a fresh clone of that commit, with its own installation, gave the same fingerprints. The published folders are from the second run, because the first was marked as modified: its output folder sat inside the repository.

| Comparison | Settings fingerprint | Result fingerprint (`content_sha256`) |
| --- | --- | --- |
| `main` | `d56bde77b2008cdeec94395771860807a76ab3e9cc544037a83ca348c7b2f56b` | `acadc3a518471c134fd6819cf3c39d1b82475fc673a3b1a6095909b780f729ba` |
| `first_peak` | `0c1001f3594ec5a3fc0a86fc02e1e14c1da2a085d31d2a17a2ba93a19b52abde` | `63f3b878f2bb3b772082bc8e3beea6106768e14897856cfae8ebfbe9f2b96341` |
| `five_gate` | `01a019eb6b9dd59e06e83c4ef3026c40057c035e6f6636834662a697d62d8515` | `c1193b100f278d66313ea7d92e83a2b1a9ddc514a9a0d1fa805a77eb96fdfda1` |
| `edge_fit` | `fd8ff8e82c8cb0fc7aef62bbc796e86fef64db16b1a57e8254fd9abb3161b4cb` | `edc69415ca2ea3368c7dd43ab802bf07fe0b03a3c1f4108c4a623bedb81c92b7` |

```bash
git clone https://github.com/Mohib314159/sentinel6_tool && cd sentinel6_tool && git checkout 72a83929ce9d515d5b8f49427d0055ccbb7f3123
```

```bash
uv sync --locked && uv run python scripts/fetch_passes.py test
```

```bash
uv run s6retrack compare config/main.toml --role test --out runs/scratch/again
```

Then compare `content_sha256` in `runs/scratch/again/test/main/bundle.json` with the table. The input files and their SHA-256 are listed in every `bundle.json`.
