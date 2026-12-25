# Literature and study design

Written 2026-12-25. Sources are in square brackets and listed in section 7, with how much of each
was read. **Inference** marks our own reasoning. **Model** marks our simulation (Appendix A).
**F06 check** marks real echoes from the rehearsal pair (cycle 38, pass 18; Appendix B). That pair
is not a study pass and its numbers are not results.

Sign convention: negative means an earlier crossing and a shorter range. One gate is 18.97 cm.

## Short answers

1. **Novelty: modest.** Every ingredient is known. We found no published test of small symmetric
   smoothing kernels against wave height for a 50% threshold on Sentinel-6 ocean echoes. This is a
   careful measurement of a known kind of effect, not a new method.
2. **Smoothing shifts the 50% crossing earlier, by centimetres.** Expect about -2 to -5 cm for the
   3-gate filter and -4 to -7 cm for the 5-gate filter, if the peak is the highest gate.
3. **The peak rule matters more than the filter.** With "first local maximum above half of the
   highest", speckle bumps on the leading edge are taken as the peak in rough seas. In the F06 check
   this moved 47% of raw echoes at 5 to 6 m by more than 10 cm.
4. **A 50% threshold is not the L2 epoch.** It sits about 29 cm earlier at 0.7 m wave height and
   92 cm earlier at 5.1 m. That offset is 6 to 30 times the smoothing shift.
5. **Inference: one number per pass per wave-height bin, then Student t across passes.** Use at
   least 8 test passes.
6. **Bins: 0-1, 1-2, 2-3, 3-4, 4-6, 6-8 m.** Above 8 m, describe only.

## 1. Retrackers and prior art

### 1.1 Definitions

| Method | Peak and noise | Smoothing | Level | Source |
|---|---|---|---|---|
| OCOG / ICE-1 | Amplitude of a box with the same centre of gravity as the echo, not the highest gate | None in the basic form | A fraction of the box amplitude, for example 25% | [Helm 2014], [Deng 2025] |
| Threshold | Highest gate, above a noise level from early gates | None in the basic form | 10, 25 and 50% compared | [Xiao 2017] |
| TFMRA, original | First local maximum above noise + 15% of the highest. Noise is the mean of the first 6 gates | Oversample x10, then a boxcar 15 fine bins wide (1.5 gates) | 25% (LRM), 40% (SAR) | [Helm 2014] |
| TFMRA, sea ice | Same idea, first 5 gates | Oversample x10, then an 11-bin running mean (about 1 gate) | 40, 50 and 80% compared; 50% used later | [Ricker 2014], [Paul 2018] |
| Ice-sheet variant | First peak found on a **heavily smoothed copy**; the level is timed on the lightly filtered echo | Two separate filters | 20% | [Nilsson 2016] |
| Primary peak | Start and stop gates from the spread of gate-to-gate power differences | None described | 50% of the sub-echo's box amplitude; 75% on one poster | [Schulz 2016], [Jain poster] |
| MWaPP (inland water) | Peak found on an average of neighbouring echoes, then a sub-echo is cut from the original | Along-track averaging, for peak finding only | 80% of the sub-echo's box amplitude | [Deng 2025] |
| SAMOSA2 (physical) | Model fit, no threshold | None | The fitted epoch falls at 84.22% of the peak | [Passaro 2022], [Schlembach 2023] |

Two corrections to common shorthand:

- The 3-point step in TFMRA is the **derivative**. The boxcar is 10 to 15 oversampled bins wide.
- We found no opened source for an 87% threshold. The nearest documented figure is SAMOSA2's 84.22%.

The best level depends on roughness. Over sea ice, physical models put it above 85% for smooth ice
and near 70% once roughness passes 40 cm. A fixed 50% level gave elevations up to 30 cm too high
over rough old ice [Landy 2020].

### 1.2 Has smoothing versus wave height been studied?

What already exists:

- **Smoothing can bias a threshold range.** An even-length window caused a small range bias in the
  AWI sea-ice product and was replaced by an odd one. The authors say the size "depends on the
  steepness of the leading edge" [Hendricks 2016]. This is the closest prior art. Their cause was
  an off-centre window; ours is a centred one.
- **Empirical and physical SAR retrackers differ by a wave-height-dependent offset.** Shown for
  CryoSat-2 with a curve in SWH and SWH squared [Schulz 2016], and handled in ALES+SAR with its own
  sea-state correction [Passaro 2022].
- **Range noise versus wave height is published for Sentinel-6** [Ehlers 2026], [Jiang 2023].
- **Threshold levels have been compared on SAR ocean echoes** near coasts. SAMOSA+ beat 10, 20 and
  30% thresholds [Idris 2023].

What we did not find: a controlled comparison of small symmetric kernels, by wave height, for a 50%
threshold on SAR-mode ocean echoes. Five web searches returned none. That is not a systematic
review, so write "we found no published example", never "first".

## 2. What the 50% threshold measures

### 2.1 The echo and its offset from the L2 epoch

The SAR ocean echo is a flat-sea response blurred by the wave heights and the pulse. In the model of
[Ray 2015 slides] the blur grows as the square root of (pulse width squared + look-angle term
squared + (SWH/4) squared). Higher waves make the leading edge less steep and the trailing edge
decay more slowly [Schlembach 2023]. So the 50% point moves earlier as waves grow, while the 84.22%
point stays near mean sea level.

| SWH (m) | 50% crossing, model (cm from mean sea level) | 84.22% crossing, model | 50% minus 84.22% |
|---|---|---|---|
| 1 | -36.1 | -2.3 | -34 |
| 2 | -50.6 | -1.9 | -49 |
| 3 | -66.1 | -1.8 | -64 |
| 4 | -82.1 | -2.0 | -80 |
| 5 | -98.7 | -2.4 | -96 |
| 6 | -115.5 | -2.8 | -113 |
| 7 | -132.7 | -3.4 | -129 |
| 8 | -150.0 | -4.1 | -146 |

The model puts the 84.22% crossing within about 4 cm of mean sea level at every wave height. That
independently supports using it as a stand-in for the SAMOSA epoch.

**F06 check** (raw 50% crossing on the highest peak, minus the L2 epoch):

| Median SWH (m) | 0.67 | 1.31 | 2.38 | 3.72 | 4.39 | 5.14 |
|---|---|---|---|---|---|---|
| Real echoes (cm) | -28.7 | -36.8 | -51.4 | -69.7 | -80.5 | -92.5 |
| Model with speckle (cm) | -28.5 | -36.5 | -51.7 | -71.2 | -80.2 | -90.1 |

The slope is about 15 cm per metre of wave height. [Schulz 2016] Fig. 7-2 reads about 7 cm at 0 m
rising to 47 cm at 3 m for a similar comparison on CryoSat-2 (read off the figure, one track,
different retracker).

**Consequence.** The difference from L2 is dominated by the choice of 50%. Report it as an offset
curve against wave height. Judge smoothing on the paired smoothed-minus-raw shift.

### 2.2 Does a symmetric filter bias the crossing? Yes, two ways

**Inference.** For a centred kernel with variance `v` (gates squared), smoothing adds about
`(v/2) * P''` to the echo. With the peak at `p` and the half-power crossing at `x`:

    shift = -(v/2) * [ P''(x) - 0.5 * P''(p) ] / P'(x)

- **Threshold lowering.** The echo curves down at the peak, so smoothing lowers the peak, lowers the
  50% level, and moves the crossing earlier.
- **Curvature.** At half power the edge is still curving upward, so smoothing lifts it and the
  crossing is also earlier.

Both terms push the same way. `v` is 0.5 for `[1,2,1]/4` and 1.0 for `[1,4,6,4,1]/16`, so the 5-gate
shift is about twice the 3-gate shift. Without noise both shrink as waves broaden the edge.

**Model, no noise:**

| SWH (m) | 3-gate (gates) | 3-gate (cm) | 5-gate (gates) | 5-gate (cm) | 5-gate split: curvature / peak (cm) |
|---|---|---|---|---|---|
| 1 | -0.101 | -1.92 | -0.192 | -3.65 | -1.66 / -1.99 |
| 2 | -0.057 | -1.08 | -0.113 | -2.14 | -0.81 / -1.33 |
| 4 | -0.031 | -0.59 | -0.062 | -1.17 | -0.38 / -0.78 |
| 6 | -0.021 | -0.41 | -0.043 | -0.81 | -0.26 / -0.56 |
| 8 | -0.017 | -0.31 | -0.033 | -0.63 | -0.20 / -0.43 |

The closed form gives -2.05, -1.08, -0.59 and -0.31 cm for the 3-gate filter at 1, 2, 4 and 8 m. The
shift nearly vanishes for a level near 80 to 87% of the peak and reverses above that (model, section
B of the output). The bias belongs to the 50% level, not to smoothing as such.

### 2.3 Speckle adds a third mechanism, and it grows with waves

**Inference and model.** The highest gate of a speckled echo is biased high, so the raw 50% level is
too high and the raw crossing too late. Smoothing removes part of that. The extra shift is also
negative and grows with wave height, because a broad peak offers more gates to pick from. It outweighs
the shrinking noise-free term.

Median smoothed minus raw, highest gate used as the peak:

| Median SWH (m) | 0.67 | 1.31 | 2.38 | 3.72 | 4.39 | 5.14 |
|---|---|---|---|---|---|---|
| 3-gate, model (cm) | -2.8 | -2.3 | -2.2 | -2.5 | -2.7 | -3.1 |
| 3-gate, F06 (cm) | -2.6 | -2.2 | -2.1 | -2.5 | -2.7 | -2.9 |
| 5-gate, model (cm) | -5.0 | -4.0 | -3.6 | -4.0 | -4.2 | -4.9 |
| 5-gate, F06 (cm) | -4.8 | -4.0 | -3.6 | -4.0 | -4.4 | -4.8 |

At 8 m the model gives -4.5 cm (3-gate) and -7.0 cm (5-gate). F06 has no echoes there.

**Prediction for the study:** a shallow U. Smallest near 2 m, larger in calm and rough seas, negative
throughout.

### 2.4 The peak rule can reverse the sign

`RetrackConfig.peak_min_fraction` is 0.5 by default. `src/s6retrack/retrack.py` then takes the first
local maximum above half of the highest, with no test of how far it stands out from its neighbours.
On a long, speckled leading edge a small bump qualifies.

**F06 check:**

| SWH bin (m) | Raw echoes moved >10 cm earlier by the 0.5 rule | 5-gate echoes moved | Mean 3-gate shift, highest peak / 0.5 rule (cm) | p95 of the 3-gate shift, highest / 0.5 rule (cm) |
|---|---|---|---|---|
| 1-2 | 0.2% | 0.0% | -2.2 / -2.2 | 3.8 / 3.8 |
| 2-3 | 2.4% | 0.0% | -2.2 / -1.4 | 4.4 / 5.1 |
| 3-4 | 16.6% | 0.7% | -2.6 / +0.9 | 5.9 / 19.0 |
| 4-5 | 30.3% | 2.2% | -2.9 / +3.4 | 7.0 / 30.8 |
| 5-6 | 47.0% | 5.6% | -3.3 / +8.5 | 7.7 / 46.8 |

With the 0.5 rule, smoothing looks far better in rough seas because it removes false peaks. That is a
finding about the peak rule, not about noise. Choices, to be settled on development passes:

1. Use the highest peak as the main estimator for open ocean, or
2. Require prominence, or raise the fraction. At 0.8 the model still shows false peaks from 4 m up.
3. Find the peak on a smoothed copy and time the crossing on the raw echo, as [Nilsson 2016] does.

Whichever is chosen, run every filter with the same rule and report the highest-peak result too.

### 2.5 How much can smoothing help?

Neighbouring gates are not independent. The 395 MHz sampling is zero-padded by two, while the
320 MHz bandwidth resolves 0.468 m, about 2.5 gates. Zero-padding "does not create information"
[Moreau 2014]. Speckle follows a sinc-squared correlation in range [Ehlers 2023], which gives 0.56
between neighbours and 0.05 two gates apart. The F06 check measured 0.61 and 0.08.

| Filter | Noise left per gate, if gates were independent | With real gate correlation |
|---|---|---|
| `[1,2,1]/4` | 61% | 81% |
| `[1,4,6,4,1]/16` | 52% | 73% |

The gain in range is smaller still, because it depends on the fit of the whole edge. In F06, with the
highest-peak rule, the variability proxy fell 10 to 12% for the 3-gate filter and 12 to 18% for the
5-gate filter.

**Nearest-gate threshold (inference).** Rounding to a gate adds an error of 18.97 / sqrt(12) = 5.5 cm.
Taking the first gate above the level also adds about half a gate, +9.5 cm. Expect the interpolated
version to beat it in every bin, most clearly in calm seas.

## 3. Range noise, waves and correlation

### 3.1 Published 20 Hz range noise, Sentinel-6 SAR mode

| SWH (m) | [Ehlers 2026] Fig. 14a (cm) | Speckle-only model, same figure (cm) | [Jiang 2023] (cm) |
|---|---|---|---|
| 1 | 2.7 | - | - |
| 2 | 3.2 | 2.7 | 3.07 (stated) |
| 4 | 4.9 | 3.6 | 4.8 |
| 6 | 7.0 | 4.3 | 7.1 |
| 8 | 9.9 | 4.9 | 10 |

All values are read off figures except the 3.07 cm. Both papers used the operational physical
retracker on older baselines, so check G01 separately.

How it is computed: the standard deviation of 20 Hz values about a smooth 1 Hz curve. [Ehlers 2026]
uses a low-pass filter and a 1 s window. [Jiang 2023] uses a straight-line fit per second. Our
successive-difference number is a different quantity and must not be put in the same column.

In the F06 check the raw 50% threshold was 1.5 to 2 times more variable than L2 on the same echoes
(for example 6.1 against 3.5 cm at 2 to 3 m).

### 3.2 What else is in the number

- **Waves, not only speckle.** Above about 3 m the measured noise rises well over the speckle model.
  At 8 m about half of the standard deviation is attributed to waves [Ehlers 2026].
- **Swell direction.** SAR range spread is higher when waves travel along the track [Jiang 2023].
  20 Hz sampling aliases long swell [Rieu 2019 slides], [Ehlers 2023].
- **Spectral hump.** The 5 to 30 km hump appears in low-resolution data and is absent in Sentinel-6
  SAR data [Jiang 2023]. Its cause there is uneven backscatter inside a disc footprint
  [Poisson 2013, abstract]. It is not our main worry; swell is.
- **Range and wave-height errors are linked.** Their 20 Hz correlation is about -0.38 (sea level
  against SWH) [Ehlers 2026]. F06 gives -0.39 to -0.57, or about -6 to -7 cm of sea level per metre
  of SWH error.

### 3.3 Correlation between records

- At 20 Hz, neighbouring speckle errors are essentially uncorrelated. A 0.75 threshold decorrelates
  faster along the track than SAMOSA2, near zero by 200 to 300 m [Ehlers 2023]. 20 Hz spacing is
  about 290 m.
- At 140 Hz neighbouring records are strongly correlated. Averaging them to 20 Hz adds 0.07 to 0.12
  to the neighbour correlation [Ehlers 2026].
- F06, after removing a 1 s running median: raw threshold -0.05 to 0.07, L2 0.02 to 0.19.

**What this means for the variability proxy (inference).** The spread of neighbour differences over
sqrt(2) equals the per-echo spread only if errors are independent and the sea does not change between
records. The first is roughly true. The second fails above about 3 m, because waves and swell pass
straight through. Call it "along-track variability", never "instrument noise". If waves add 5.5 cm at
6 m (the gap between the two published columns above), a filter that removes 15% of the speckle part
shows up as less than 15% in the proxy.

**What it means for sample size (inference).** Independent echo noise does not make 100,000 echoes
100,000 samples of the claim. Offsets that depend on weather, swell direction or orbit are shared by
a whole pass. The count that matters is passes.

## 4. Statistics for few passes

### 4.1 The options

| Approach | What the literature says | Verdict here |
|---|---|---|
| Treat echoes as independent | No support | Never |
| Bootstrap over passes | Resampling clusters can reject too often or too rarely, and no cluster count is safe in general [MacKinnon 2022]. **Model:** a nominal 95% interval covers 80% with 4 passes and 89% with 8 | Report second, with its coverage |
| Wild cluster bootstrap | Needs clusters that are alike. Over-rejects by at most 0.008 with 8 clusters [Canay 2021]. Two-point weights give only 2^G samples; six-point weights help below about 11 clusters [Webb 2014] | Unneeded for a simple mean |
| Sign-flip test over passes | Valid when passes have different spreads, if each is symmetric about zero. Never rejects at 5% with 4 groups [Canay 2014 draft] | Companion test |
| Hierarchical model | Uses all bins at once, but the pass-to-pass spread is poorly known from 8 passes (inference) | Description only |
| **Student t on one value per pass** | Stays conservative at the 5% level even when group spreads differ, for any count from 2 up, if the values are Gaussian [Ibragimov 2010] | **Primary** |

### 4.2 Recommendation

**One value per pass and bin, then a t interval with (passes - 1) degrees of freedom.**

1. In each pass and bin, compute one number: the median paired shift, or the log ratio of smoothed to
   raw variability. Use echoes where both estimators succeeded.
2. Interval: mean of those numbers plus or minus t times their standard deviation over sqrt(passes).
3. For the question "as waves increase", take the rough-minus-calm difference **inside each pass**
   and apply the same interval. Suggested bins: 4-6 minus 1-2. Many passes cross both.
4. Show every pass as a dot. Give the exact sign-flip p beside the interval.
5. Correct for multiple claims with Holm. Name two or three primary claims before the test passes are
   opened. Everything else is descriptive.

**Model, coverage of a nominal 95% interval:**

| Test passes | Smallest sign-flip p | t half-width (in pass-to-pass SD) | t coverage: equal / one pass 4x noisier / skewed | Bootstrap coverage, same three |
|---|---|---|---|---|
| 4 | 0.125 | 1.59 | 95 / 98 / 87% | 80 / 81 / 74% |
| 5 | 0.0625 | 1.24 | 95 / 97 / 88% | 84 / 83 / 79% |
| 6 | 0.031 | 1.05 | 95 / 97 / 88% | 85 / 86 / 80% |
| 8 | 0.0078 | 0.84 | 95 / 97 / 90% | 89 / 89 / 84% |
| 12 | 0.0005 | 0.64 | 95 / 96 / 91% | 91 / 89 / 87% |

`docs/METHOD_STATS.md` reaches the same conclusion with separate code.

### 4.3 Limits

- With 4 or 5 passes the sign-flip test cannot reach 5%, whatever the data say.
- With skewed pass values even t falls to about 87 to 90%. Look at the dots.
- Eight passes detect an effect of about 1.2 pass-to-pass SDs with 80% power (inference, standard t
  power). The paired shift of 2 to 5 cm should be easy. A 10% change in variability may not be.
- Passes in the same storm or on the same track are not independent. Spread them in date and basin.
- The intervals speak for seas like the ones sampled, not for the ocean.
- A bin reached by fewer than 6 passes gets dots and no interval.

## 5. Wave-height bins and where to find the waves

### 5.1 Bins

| Bin (m) | Why |
|---|---|
| 0-1 | Steep edge, few gates. The noise-free smoothing shift is largest and grows sharply below 1 m |
| 1-2 | Calm reference, next to the global peak |
| 2-3 | The global SWH histogram peaks near 2 m [Ehlers 2026]; mission requirements are set at 2 m [Donlon 2021] |
| 3-4 | Wave-driven variability starts to exceed speckle |
| 4-6 | Rough. Wide enough for several passes to reach it |
| 6-8 | Very rough. Expect few passes |
| >8 | Describe only |

A round-robin on wave-height retrackers used 0-2, 2-5 and above 5 m, and warned that its highest
class had too few samples [Schlembach 2020]. Our bins are finer because the peak-rule effect sets in
between 2 and 5 m.

**Minimum per pass and bin (inference): 300 valid echoes**, about 15 s or 86 km. The robust spread is
then known to about 7%. That is close to the size of the effect, so aim for 1,000 (about 4%).

**Do not bin on the raw 20 Hz L2 wave height.** Its error is tied to the range error (section 3.2).
F06 shows a 20 Hz spread of 0.2 to 0.3 m, so picking echoes with high SWH also picks a 1 to 2 cm
range error. Bin on a running median over at least 1 s, and repeat the main result with an
independent wave height (model or reanalysis) if one is available.

### 5.2 Where and when

| Need | Place and season | Evidence |
|---|---|---|
| Above 5 m | Southern Ocean, Indian sector, June to September | July to September mean up to 5.0-5.5 m; daily-maximum 95th percentile 8-10 m [Laloue 2024]. August monthly means above 5 m south of 40S in every year studied [Josberger 1996, abstract] |
| Above 5 m | North Atlantic, December to March | January to March mean up to 4.5-5.0 m; 95th percentile 9-10 m [Laloue 2024] |
| Above 5 m | North Pacific, December to March | Mean 4.0-4.5 m; 95th percentile 8-9 m [Laloue 2024] |
| 0-2 m | Tropics and sheltered seas | Inference from the same maps |

The orbit reaches 66 degrees and repeats every 9.92 days [Donlon 2021], so one half-orbit crosses the
tropics and a storm belt. Our F06 pass runs from calm water to 5 to 6 m, with only 443 records there.

**Suggested set (16 passes):** 4 development and 12 test, or 8 test at the very least. For the test
passes take 6 in the southern winter, 4 in the northern winter and 2 elsewhere. Use at least 6
different dates more than 10 days apart. Stay equatorward of about 55-58S in southern winter to avoid
sea ice (inference; use the surface flag as well).

**Choosing without peeking.** Read SWH, position, date and surface flags from the small L2 files
only. Rank candidates by how many bins they fill. Fix the list, then open the L1B files. Choosing by
wave height is fine if it is stated. Choosing after seeing range differences is not.

We could not verify a figure for the share of the ocean above 5 m, so none is given.

## 6. Ten ways a reviewer would attack this

| # | Attack | Defence |
|---|---|---|
| 1 | **L2 is not truth.** It is another estimate from the same echo | Say "difference from L2", never "error". The main result is smoothed minus raw, which needs no truth. Recovery of a known delay is the only accuracy test |
| 2 | **Your bias is just 50% against 84%.** | Yes. Show the offset curve for the raw estimator first (section 2.1), then the added shift from smoothing. In F06 the L2 range is tracker plus epoch with no sea-state correction (`DECISIONS.md`). Confirm on G01 |
| 3 | **The improvement comes from your peak rule.** Smoothing removes false peaks that your own rule created | Run highest-peak and first-peak side by side. Claim noise reduction only from the highest-peak version |
| 4 | **The quality rule throws away storms.** | Report the kept fraction per bin beside every score, and scores inside each bin. Set the cut-off per bin or require the kept fraction in the roughest bin to stay within a fixed margin of the calmest |
| 5 | **Regression to the mean.** If the rule uses quantities that share the raw echo's error, removing its extremes must lower the spread | Pick the rule on development passes, freeze it, test on others. Use a score that does not contain the range difference. Compare with random removal at the same kept fraction per bin |
| 6 | **Wave height comes from the same echo as the range.** | Bin on along-track smoothed SWH. Repeat with an independent SWH. Note that wave motion biased SAR-mode SWH by 10 to 59 cm in an early Sentinel-6 baseline [Cadier 2022 slides], so check what G01 corrects |
| 7 | **100,000 echoes is false precision.** | Passes are the unit. One value per pass and bin, t interval, every pass shown |
| 8 | **Your variability is swell, not noise.** | Call it along-track variability. Use paired ratios, which share the same sea. Compare the raw curve with published ones and report where they part |
| 9 | **Zero-padded gates make `[1,2,1]` a weak filter, and centimetres are a tenth of a gate.** | Agree and quantify it: 19% less speckle per gate, not 39%. Give shifts in gates and cm. Note that the kernel spans about one resolution cell |
| 10 | **The delay test is circular.** Shifting an echo by its own spectrum moves signal and speckle together, so recovery looks perfect | Say it tests arithmetic and interpolation, not noise. Add simulated echoes with fresh speckle and a known mean. Use fractional delays that are not multiples of the zero-padding step |

**Shared tracker range** deserves its own line. It cancels in smoothed minus raw, and also in
threshold minus L2. That is why the differences are small, and it hides any tracker or orbit error.
Small differences here say nothing about absolute accuracy.

Also expect: too many comparisons (name the primary claims first), one baseline and one satellite
(limit the claim), noise gates chosen by eye (fix them on development passes), and filter edges
(return missing values, never pad).

**Evidence for attacks 4 and 5, F06 check.** One pooled cut-off keeping the 80% of echoes with the
smallest raw-minus-5-gate difference (6.8 cm):

| SWH bin (m) | 0-1 | 1-2 | 2-3 | 3-4 | 4-5 | 5-6 |
|---|---|---|---|---|---|---|
| Kept | 93% | 97% | 93% | 76% | 62% | 48% |
| p95 deviation from L2, all -> kept (cm) | 7.1 -> 6.7 | 8.7 -> 8.4 | 13.9 -> 12.3 | 25.1 -> 17.7 | 34.1 -> 21.8 | 47.6 -> 26.1 |
| Echoes with the `MULTI_PEAK` flag | 4% | 15% | 46% | 80% | 90% | 98% |

(Deviation means raw 50% minus L2, after removing a 1 s running median. Peak rule 0.5.)

- Pooled p95 fell from 25.0 to 16.6 cm. Dropping echoes **at random** with the same per-bin losses
  already gives 23.3 cm. So about a fifth of the gain is only the loss of rough seas.
- The rest is partly built in, because the raw estimate is in both the score and the error.
- **`MULTI_PEAK` must not be used as a rejection rule.** It would remove nearly every rough echo.

## 7. Sources

**Read** means the full text was opened and the parts used here were read. All were opened on
2026-12-25.

### Retrackers and smoothing

- **[Helm 2014]** Helm, V., Humbert, A., Miller, H. Elevation and elevation change of Greenland and
  Antarctica derived from CryoSat-2. The Cryosphere 8, 1539-1559.
  [10.5194/tc-8-1539-2014](https://doi.org/10.5194/tc-8-1539-2014). Read (Appendix A).
- **[Ricker 2014]** Ricker, R., Hendricks, S., Helm, V., Skourup, H., Davidson, M. Sensitivity of
  CryoSat-2 Arctic sea-ice freeboard and thickness on radar-waveform interpretation. The Cryosphere
  8, 1607-1622. [10.5194/tc-8-1607-2014](https://doi.org/10.5194/tc-8-1607-2014). Read.
- **[Paul 2018]** Paul, S., et al. Empirical parametrization of Envisat freeboard retrieval of Arctic
  and Antarctic sea ice based on CryoSat-2. The Cryosphere 12, 2437-2460.
  [10.5194/tc-12-2437-2018](https://doi.org/10.5194/tc-12-2437-2018). Read (retracking).
- **[Hendricks 2016]** Hendricks, S., Ricker, R., Helm, V. User Guide, AWI CryoSat-2 Sea Ice
  Thickness Data Product (v1.2). [epic.awi.de/41242](https://epic.awi.de/id/eprint/41242/). Read.
- **[Nilsson 2016]** Nilsson, J., Gardner, A., Sandberg Sorensen, L., Forsberg, R. Improved retrieval
  of land ice topography from CryoSat-2 data and its impact for volume-change estimation of the
  Greenland Ice Sheet. The Cryosphere 10, 2953-2969.
  [10.5194/tc-10-2953-2016](https://doi.org/10.5194/tc-10-2953-2016). Read (retracking).
- **[Xiao 2017]** Xiao, F., et al. Analysis of waveform retracking methods in Antarctic ice sheet
  based on CryoSat-2 data. ISPRS Archives XLII-2/W7, 1561.
  [10.5194/isprs-archives-XLII-2-W7-1561-2017](https://doi.org/10.5194/isprs-archives-XLII-2-W7-1561-2017).
  Skimmed.
- **[Deng 2025]** Deng, X., Ke, L., Jiang, L., et al. A review of altimetry waveform retracking for
  inland water levels. Geodesy and Geodynamics 16, 488-508.
  [10.1016/j.geog.2025.02.001](https://doi.org/10.1016/j.geog.2025.02.001). Read (section 4).
- **[Schulz 2016]** Schulz, A.-T. SAR Retracking in the Arctic. MSc thesis, TU Delft.
  [repository.tudelft.nl](http://repository.tudelft.nl/), record
  88602e19-96f4-4b14-a59a-976a3f1dc3cf. Read (chapters 5 to 7).
- **[Jain poster]** Jain, M., Andersen, O. B., Stenseng, L. Sea surface height determination in the
  Arctic Ocean from CryoSat2 SAR data, the impact of using different empirical retrackers. DTU
  Space, undated. **Poster only.**
- **[Landy 2020]** Landy, J. C., Petty, A. A., Tsamados, M., Stroeve, J. C. Sea ice roughness
  overlooked as a key source of uncertainty in CryoSat-2 ice freeboard retrievals. JGR Oceans 125,
  e2019JC015820. [10.1029/2019JC015820](https://doi.org/10.1029/2019JC015820). Read (section 4).
- **[Passaro 2022]** Passaro, M., et al. Validation of an empirical subwaveform retracking strategy
  for SAR altimetry. Remote Sensing 14, 4122.
  [10.3390/rs14164122](https://doi.org/10.3390/rs14164122). Read.
- **[Idris 2023]** Idris, N. H., Vignudelli, S., Deng, X. Assessment of retracked sea levels from
  Sentinel-3A SAR mode altimetry over the marginal seas at Southeast Asia.
  [arXiv:2307.04564](https://arxiv.org/abs/2307.04564). Read (methods and conclusions).

### Sentinel-6, noise and waves

- **[Ehlers 2026]** Ehlers, F., Rodet, L., Alves, M., Moreau, T., Slobbe, C., Verlaan, M., Maraldi,
  C., Borde, F. Modeling the SAR altimetry noise: from high posting rates to precision gains.
  Advances in Space Research 77(2), 1404-1422.
  [10.1016/j.asr.2025.11.103](https://doi.org/10.1016/j.asr.2025.11.103). Read. Noise values read off
  Fig. 14a, good to about 0.2 cm.
- **[Ehlers 2023]** Ehlers, F., Slobbe, C., Verlaan, M., Kleinherenbrink, M. A noise autocovariance
  model for SAR altimeter measurements with implications for optimal sampling. Advances in Space
  Research 71(10), 3951-3967.
  [10.1016/j.asr.2023.02.043](https://doi.org/10.1016/j.asr.2023.02.043). Read.
- **[Jiang 2023]** Jiang, M., Xu, K., Wang, J. Evaluation of Sentinel-6 altimetry data over ocean.
  Remote Sensing 15, 12. [10.3390/rs15010012](https://doi.org/10.3390/rs15010012). Read. Values other
  than 2 m read off Fig. 2a.
- **[Donlon 2021]** Donlon, C. J., et al. The Copernicus Sentinel-6 mission: enhanced continuity of
  satellite sea level measurements from space. Remote Sensing of Environment 258, 112395.
  [10.1016/j.rse.2021.112395](https://doi.org/10.1016/j.rse.2021.112395). Read (parts).
- **[Schlembach 2023]** Schlembach, F. Development of a novel coastal retracking algorithm for SAR
  satellite altimetry. PhD thesis, TU Munich.
  [mediatum.ub.tum.de/doc/1706529](https://mediatum.ub.tum.de/doc/1706529/). Read (parts).
- **[Schlembach 2020]** Schlembach, F., et al. Round robin assessment of radar altimeter low
  resolution mode and delay-Doppler retracking algorithms for significant wave height. Remote
  Sensing 12(8), 1254. [10.3390/rs12081254](https://doi.org/10.3390/rs12081254). Read (parts).
- **[Ray 2015 slides]** Ray, C., Egido, A. Waveform model for fully focused SAR altimetry. OSTST
  2015. **Slides only.**
- **[Moreau 2014]** Moreau, T., Desjonqueres, J.-D., Aublanc, J., Thibaut, P., Boy, F. Impact of the
  oversampling method on the radar altimeter estimates. OSTST 2014. **Poster only.**
- **[Rieu 2019 slides]** Rieu, P., et al. First SAR altimeter tandem phase. OSTST 2019. **Slides
  only.**
- **[Cadier 2022 slides]** Cadier, E., et al. Leveraging Sentinel-6A interleaved mode to characterize
  high resolution error budget over ocean. OSTST 2022. **Slides only.**
- **[Poisson 2013]** Poisson, J.-C., et al. EGU2013-11202. **Abstract only.**

### Wave climate

- **[Laloue 2024]** Laloue, A., Ghantous, M., Faugere, Y., Dalphinet, A., Aouf, L. Statistical
  analysis of global ocean significant wave heights from satellite altimetry over the past 2 decades.
  State of the Planet 4-osr8, 6.
  [10.5194/sp-4-osr8-6-2024](https://doi.org/10.5194/sp-4-osr8-6-2024). Read.
- **[Josberger 1996]** Josberger, E., Mognard, N. M. Southern Ocean monthly wave fields for austral
  winters 1985-1988 by Geosat radar altimeter. JGR Oceans 101(C3), 6689-6696.
  [10.1029/95JC02963](https://doi.org/10.1029/95JC02963). **Abstract only** (USGS record).

### Statistics

- **[Ibragimov 2010]** Ibragimov, R., Muller, U. K. t-statistic based correlation and heterogeneity
  robust inference. JBES 28, 453-468.
  [10.1198/jbes.2009.08046](https://doi.org/10.1198/jbes.2009.08046). Read (main results).
- **[Canay 2014 draft]** Canay, I. A., Romano, J. P., Shaikh, A. M. Randomization tests under an
  approximate symmetry assumption. Draft of 19 December 2014 read, not the version later published
  in Econometrica 85(3), [10.3982/ECTA13081](https://doi.org/10.3982/ECTA13081).
- **[Canay 2021]** Canay, I. A., Santos, A., Shaikh, A. M. The wild bootstrap with a "small" number of
  "large" clusters. Review of Economics and Statistics 103(2), 346-363.
  [10.1162/rest_a_00887](https://doi.org/10.1162/rest_a_00887). Read (main results).
- **[MacKinnon 2022]** MacKinnon, J. G., Nielsen, M. O., Webb, M. D. Cluster-robust inference: a guide
  to empirical practice. [arXiv:2205.03285](https://arxiv.org/abs/2205.03285). Read (sections 4 to 6).
- **[Webb 2014]** Webb, M. D. Reworking wild bootstrap based inference for clustered errors. Queen's
  Economics Department Working Paper 1315. **Abstract only.**

### Wanted but not opened

Do not cite these as read.

- Ray et al. 2015 (SAMOSA), Dinardo et al. 2023, Egido et al. 2021, Rieu et al. 2021, Moreau et al.
  2021, Dibarboure et al. 2014, Smith and Scharroo 2015, Davis 1997, Wingham et al. 1986, Jain et al.
  2015, Villadsen et al. 2016, Schulz and Naeije 2018, Sandwell and Smith 2005.
- EUMETSAT's G01 calibration and validation report: the server cut the download twice.
- Late in the work the session's network was limited to agency hosts, so a last batch of 16 requests
  was refused. They were not retried.

## Appendix A. Echo model

Simplified and invented: flat-sea response, Gaussian wave heights, sinc-squared pulse, 322
independent looks, 1% noise floor. It has no swell, no wave motion, no skewness and no real
instrument. It took 7 to 51 s on this machine, depending on load. It prints every **model** number
above except the last row of the first F06 table and the model rows of section 2.3. Those come from
the second, shorter script. Save the first as `s6model.py`.

```python
"""S6-like SAR ocean echo: smoothing bias, noise, peak rule, quality rule, few-pass intervals.
Simplified model, invented data. Range axis r in metres; r = 0 is mean sea level."""
import time; from math import comb; import numpy as np
C=299792458.; GATE=C/(4*395e6); LR=C/(2*320e6)                # 0.1897 m gate, 0.468 m resolution
H,V,KAP,LX,NL,PRB=1347e3,6967.,1.21,306.,322,140.; HALF=np.deg2rad(1.34/2)
DR=.01; r=np.arange(-40,90,DR); F=np.fft.rfftfreq(r.size,DR); rc=(np.arange(r.size)-r.size//2)*DR
K={"raw":np.ones(1),"3":np.array([1,2,1])/4,"5":np.array([1,4,6,4,1])/16,"box5":np.ones(5)/5}
def stack(swh,nu=21):                                         # mean power of nu look angles
    x=(np.arange(nu)+.5)/nu*(NL/2)/PRB*V/KAP; e=np.clip(r,0,None)
    s=2*(np.sqrt(np.clip(r+DR,0,None))-np.sqrt(e))/DR*2.**(-4*e/(H*KAP)/HALF**2)
    P=np.fft.rfft(np.fft.ifftshift(np.sinc(rc/LR)**2)); P/=P[0].real; S=np.fft.rfft(s)
    return np.clip([2.**(-2*(xl/H)**2/HALF**2)*np.fft.irfft(S*P*np.exp(-2*(np.pi*F*np.hypot(swh/4,KAP*xl/H*.513*LX))**2),r.size) for xl in x],0,None)
sm=lambda y,k:np.convolve(y,k,"same")
def at(y,lvl,p):                                              # last upward crossing before gate p
    i=p
    while i>0 and y[i]>lvl: i-=1
    return i+(lvl-y[i])/(y[i+1]-y[i])
def mean_shift(w,k,f=.5):                                     # averaged over sub-gate phase, cm
    o=[]
    for ph in np.arange(0,1,.1):
        g=np.arange(-30,60,GATE)+ph*GATE; y=np.interp(g,r,w); z=sm(y,k); p,q=y.argmax(),z.argmax()
        a=at(y,f*y[p],p); c=at(z,f*y[p],q); b=at(z,f*z[q],q); o.append((g[0]+a*GATE,(b-a)*GATE,(c-a)*GATE,(b-c)*GATE,z[q]/y[p]-1))
    return np.mean(o,0)*100
def echoes(swh,n,rng,lo=-14.,hi=28.,floor=.01):               # 322 looks, exponential speckle, gate-correlated
    g=np.arange(lo,hi,GATE); m=stack(swh); d=np.arange(g.size)*GATE/LR; w,U=np.linalg.eigh(np.sinc(d[:,None]-d)); k=w>1e-6
    R=(U[:,k]*np.sqrt(w[k])).astype(np.float32); L=np.arange(NL)%len(m); pk=m.sum(0).max()/len(m); ph=rng.random(n); E=np.empty((n,g.size))
    for i in range(n):
        mu=np.array([np.interp(g+ph[i]*GATE,r,a) for a in m])[L]+floor*pk
        z=rng.standard_normal((2,NL,R.shape[1]),dtype=np.float32)@R.T; E[i]=(mu*(z**2).sum(0)/2).mean(0)
    return g,ph,E
def peak(h,rule):                                             # first local maximum at or above rule * highest
    j=np.arange(3,h.size-3); c=j[(h[j]>h[j-1])&(h[j]>=h[j+1])&(h[j]>=rule*h[3:-3].max()-1e-12)]; return c[0]
med=np.median; rs=lambda x:1.4826*med(abs(x-med(x)))
if __name__=="__main__":
    t0=time.time(); c=np.sinc(np.arange(5)*GATE/LR)**2; print("gate-to-gate speckle power correlation",c[:3].round(3))
    for k,v in K.items(): print(f"  {k:5}noise factor: independent gates {np.sqrt(v@v):.3f}, S6 gates {np.sqrt(sum(v[a]*v[b]*c[abs(a-b)] for a in range(v.size) for b in range(v.size))):.3f}")
    print("\nA. No noise, 50% level. cm unless stated\nSWH  50%cross 84.22%cross | 3-gate 5-gate box5 | in gates 3,5 | 5-gate split: crossing, peak; peak loss %")
    for s in (.5,1,2,3,4,5,6,7,8):
        w=stack(s).sum(0); a,b,x=(mean_shift(w,K[k]) for k in("3","5","box5")); e=mean_shift(w,K["raw"],.8422)[0]
        print(f"{s:3} {a[0]:8.1f} {e:8.1f} | {a[1]:6.2f} {b[1]:6.2f} {x[1]:6.2f} | {a[1]/GATE/100:6.3f} {b[1]/GATE/100:6.3f} | {b[2]:6.2f} {b[3]:6.2f} {b[4]:5.1f}")
    print("\nB. No noise, 3-gate shift in cm when the threshold is 25,50,70,80,87,95 % of peak")
    for s in (1,2,4,8): print(s,[round(float(mean_shift(stack(s).sum(0),K["3"],f)[1]),2) for f in(.25,.5,.7,.8,.87,.95)])
    for s in (1,2,4,8):                                       # closed form of section 2.2 on the mean echo
        w=stack(s).sum(0); d1=np.gradient(w,r); d2=np.gradient(np.gradient(sm(w,np.ones(9)/9),r),r); p=w.argmax(); i=round(at(w,.5*w[p],p))
        print(f"   closed form at 50%, SWH {s}: {-GATE**2/4*(d2[i]-.5*d2[p])/d1[i]*100:.2f}")
    print("\nC. Speckle, 500 echoes each, cm. early% = more than 3 robust sd before the raw highest-peak median"); rng=np.random.default_rng(20261225); Q=[]
    for s in (1,2,4,6,8):
        g,ph,E=echoes(s,500,rng); base=(g[0]+ph*GATE)*100
        for rule in (1.,.8,.5):
            X={}
            for k in("raw","3","5"):
                X[k]=[]
                for y in E:
                    h=sm(y,K[k]); h=h-h[3:30].mean(); p=peak(h,rule); X[k].append(at(h,.5*h[p],p))
                X[k]=np.array(X[k])*GATE*100+base
            if rule==1.: ref=(med(X["raw"]),rs(X["raw"])); top=X
            print(f"SWH {s} peak rule {rule}: "+"; ".join(f"{k} med {med(x):7.1f} rsd {rs(x):5.2f} early {100*np.mean(x<ref[0]-3*ref[1]):4.1f}%" for k,x in X.items())+" | "+"; ".join(f"d{k} med {med(X[k]-X['raw']):6.2f} mean {np.mean(X[k]-X['raw']):6.2f} p95 {np.percentile(abs(X[k]-X['raw']),95):5.1f}" for k in("3","5")))
        o=[]
        for y in E:
            y=y-y[3:30].mean(); z=sm(y,K["3"]); p,q=peak(y,1.),peak(z,1.); a=at(y,.5*y[p],p); o.append((at(z,.5*y[p],q)-a,at(y,.5*z[q],p)-a))
        print("   3-gate split: smooth crossing only %.2f, smooth peak only %.2f"%tuple(med(o,0)*GATE*100))
        Q.append((abs(top["raw"]-top["5"]),abs(top["raw"]-med(top["raw"]))))
    print("\nD. Quality rule 'keep the 80% with the smallest |raw - 5-gate|', one cut-off pooled over all wave heights")
    cut=np.percentile(np.concatenate([q for q,_ in Q]),80); q=np.concatenate([a for a,_ in Q]); e=np.concatenate([b for _,b in Q])
    print("   kept per wave height %:",[round(100*float(np.mean(a<=cut))) for a,_ in Q],f"| pooled p95 error {np.percentile(e,95):.1f} -> {np.percentile(e[q<=cut],95):.1f}")
    print("   p95 error inside each wave height, all -> kept:",[f"{np.percentile(b,95):.1f}->{np.percentile(b[a<=cut],95):.1f}" for a,b in Q])
    print("\nE. Coverage of nominal 95% intervals over q passes: t, bootstrap over passes [equal | one pass 4x noisier | skewed]")
    for n,t in {4:3.182,5:2.776,6:2.571,8:2.365,12:2.201}.items():
        o=[]
        for kind in range(3):
            x=rng.standard_normal((4000,n)); x[:,0]*=4 if kind==1 else 1
            if kind==2: x=rng.exponential(1,(4000,n))-1
            b=np.array([y[rng.integers(0,n,(999,n))].mean(1) for y in x]); lo,hi=np.percentile(b,[2.5,97.5],axis=1)
            o.append(f"{np.mean(abs(x.mean(1))<=t*x.std(1,ddof=1)/n**.5):.3f} {np.mean((lo<=0)&(hi>=0)):.3f}")
        print(f"  q={n:2d} smallest sign-flip p {2/2**n:.4f}, distinct bootstrap samples {comb(2*n-1,n)}, t half-width {t/n**.5:.2f} sd |"," | ".join(o))
    print("seconds",round(time.time()-t0,1))
```

<details><summary>Output, speckle and quality-rule sections</summary>

```text
C. Speckle, 500 echoes each, cm. early% = more than 3 robust sd before the raw highest-peak median
SWH 1 peak rule 1.0: raw med   -34.8 rsd  3.75 early  0.2%; 3 med   -37.1 rsd  3.31 early  0.4%; 5 med   -39.1 rsd  2.89 early  0.6% | d3 med  -2.31 mean  -2.41 p95   4.2; d5 med  -4.14 mean  -4.29 p95   7.1
SWH 1 peak rule 0.8: raw med   -34.9 rsd  3.81 early  0.2%; 3 med   -37.1 rsd  3.31 early  0.4%; 5 med   -39.1 rsd  2.89 early  0.6% | d3 med  -2.30 mean  -2.38 p95   4.1; d5 med  -4.13 mean  -4.26 p95   7.1
SWH 1 peak rule 0.5: raw med   -34.9 rsd  3.81 early  0.2%; 3 med   -37.1 rsd  3.31 early  0.4%; 5 med   -39.1 rsd  2.89 early  0.6% | d3 med  -2.30 mean  -2.38 p95   4.1; d5 med  -4.13 mean  -4.26 p95   7.1
   3-gate split: smooth crossing only -0.89, smooth peak only -1.35
SWH 2 peak rule 1.0: raw med   -48.3 rsd  4.23 early  0.2%; 3 med   -50.4 rsd  4.08 early  0.2%; 5 med   -51.9 rsd  3.76 early  0.8% | d3 med  -2.01 mean  -2.16 p95   4.5; d5 med  -3.42 mean  -3.60 p95   6.8
SWH 2 peak rule 0.8: raw med   -48.9 rsd  4.87 early  1.0%; 3 med   -50.5 rsd  4.13 early  0.4%; 5 med   -51.9 rsd  3.74 early  0.8% | d3 med  -1.76 mean  -1.51 p95   4.8; d5 med  -3.09 mean  -2.90 p95   6.9
SWH 2 peak rule 0.5: raw med   -48.9 rsd  4.87 early  1.0%; 3 med   -50.5 rsd  4.13 early  0.4%; 5 med   -51.9 rsd  3.74 early  0.8% | d3 med  -1.76 mean  -1.51 p95   4.8; d5 med  -3.09 mean  -2.90 p95   6.9
   3-gate split: smooth crossing only -0.41, smooth peak only -1.54
SWH 4 peak rule 1.0: raw med   -76.7 rsd  8.02 early  0.0%; 3 med   -79.3 rsd  7.18 early  0.0%; 5 med   -80.6 rsd  6.63 early  0.0% | d3 med  -2.68 mean  -2.82 p95   6.6; d5 med  -4.31 mean  -4.38 p95   9.6
SWH 4 peak rule 0.8: raw med   -80.5 rsd 10.05 early  2.4%; 3 med   -80.3 rsd  8.05 early  0.8%; 5 med   -80.9 rsd  6.82 early  0.0% | d3 med  -1.86 mean   0.22 p95  14.2; d5 med  -2.14 mean  -0.45 p95  13.9
SWH 4 peak rule 0.5: raw med   -81.5 rsd 11.27 early  8.2%; 3 med   -80.3 rsd  8.12 early  1.0%; 5 med   -80.9 rsd  6.82 early  0.0% | d3 med  -1.59 mean   2.37 p95  23.0; d5 med  -1.47 mean   1.80 p95  22.7
   3-gate split: smooth crossing only -0.23, smooth peak only -2.25
SWH 6 peak rule 1.0: raw med  -106.7 rsd 10.59 early  0.2%; 3 med  -110.4 rsd  8.74 early  0.2%; 5 med  -112.5 rsd  8.45 early  0.2% | d3 med  -3.37 mean  -3.96 p95   9.6; d5 med  -5.38 mean  -5.99 p95  14.8
SWH 6 peak rule 0.8: raw med  -117.4 rsd 15.07 early  6.2%; 3 med  -115.1 rsd 11.67 early  3.0%; 5 med  -114.6 rsd  9.86 early  1.0% | d3 med  -1.54 mean   2.07 p95  24.2; d5 med  -1.30 mean   2.51 p95  24.5
SWH 6 peak rule 0.5: raw med  -129.0 rsd 23.81 early 34.6%; 3 med  -115.7 rsd 12.43 early  6.6%; 5 med  -114.6 rsd  9.98 early  1.4% | d3 med   4.42 mean  15.40 p95  63.7; d5 med  11.23 mean  17.11 p95  62.4
   3-gate split: smooth crossing only -0.23, smooth peak only -2.99
SWH 8 peak rule 1.0: raw med  -135.8 rsd 13.42 early  0.0%; 3 med  -140.8 rsd 11.74 early  0.0%; 5 med  -143.1 rsd 10.91 early  0.0% | d3 med  -4.49 mean  -5.49 p95  13.3; d5 med  -6.95 mean  -7.93 p95  19.1
SWH 8 peak rule 0.8: raw med  -159.5 rsd 18.67 early 16.2%; 3 med  -153.4 rsd 17.95 early 10.4%; 5 med  -149.0 rsd 14.70 early  4.2% | d3 med  -1.89 mean   3.82 p95  37.3; d5 med   2.36 mean   7.14 p95  35.8
SWH 8 peak rule 0.5: raw med  -185.6 rsd 35.51 early 62.2%; 3 med  -158.5 rsd 21.93 early 23.6%; 5 med  -149.4 rsd 15.32 early  6.4% | d3 med  20.02 mean  27.07 p95  88.4; d5 med  34.86 mean  36.86 p95  90.8
   3-gate split: smooth crossing only -0.38, smooth peak only -3.66

D. Quality rule 'keep the 80% with the smallest |raw - 5-gate|', one cut-off pooled over all wave heights
   kept per wave height %: [96, 98, 85, 68, 53] | pooled p95 error 19.8 -> 16.4
   p95 error inside each wave height, all -> kept: ['7.7->6.6', '9.0->8.8', '14.7->13.4', '22.0->19.8', '26.4->24.2']
```

</details>

The same model at the six F06 median wave heights:

```python
import numpy as np; from s6model import *
rng=np.random.default_rng(5)
for s in(.67,1.31,2.38,3.72,4.39,5.14):
    ref=mean_shift(stack(s).sum(0),K["raw"],.8422)[0]; g,ph,E=echoes(s,500,rng); base=(g[0]+ph*GATE)*100; r_=f"{s}: "
    for rule in(1.,.5):
        X={k:np.array([(lambda h:at(h,.5*h[peak(h,rule)],peak(h,rule)))((lambda q:q-q[3:30].mean())(sm(y,K[k]))) for y in E])*GATE*100+base for k in("raw","3","5")}
        if rule==1.: T=X["raw"]
        r_+=f"rule {rule} raw-ref {med(X['raw'])-ref:6.1f} d3 {med(X['3']-X['raw']):5.2f} d5 {med(X['5']-X['raw']):5.2f} rsd {rs(X['raw']):.1f} {rs(X['3']):.1f} {rs(X['5']):.1f}; "
    print(r_+f"rule .5 >10cm earlier {100*np.mean(T-X['raw']>10):.0f}%")
```

## Appendix B. F06 check

Reads the rehearsal pair with the repo's own retracker, open ocean only, more than 50 km from land,
latitude below 60 degrees: 23,156 records. Runs in about 7 s. It depends on
`src/s6retrack/retrack.py` as of commit `f7f30e7`.

```python
"""F06 rehearsal pair, not a study pass. usage: python -I f06_short.py REPO_SRC L1B.nc L2.nc   (read only)"""
import sys, warnings; import numpy as np, netCDF4; warnings.simplefilter("ignore"); sys.path.insert(0,sys.argv[1])
from s6retrack.retrack import retrack; from s6retrack.contracts import RetrackConfig, Flag
from s6retrack.filters import IDENTITY, THREE_GATE, FIVE_GATE
a,b=(netCDF4.Dataset(p)["data_20/ku"] for p in sys.argv[2:4]); col=lambda n:np.ma.filled(b[n][:].astype("f8"),np.nan)
CM=299792458/(4*395e6)*100; med=np.nanmedian; rs=lambda v:1.4826*med(abs(v-med(v)))          # cm per gate
ok=(col("surface_classification_flag")==0)&(col("range_ocean_qual")==1)&(col("swh_ocean_qual")==1)&(col("waveform_qual")==0)&(col("distance_to_coast")>50e3)&(abs(col("latitude"))<60)
def run(x): return med(np.lib.stride_tricks.sliding_window_view(np.pad(np.where(ok,x,np.nan),10,constant_values=np.nan),21),1)  # 1 s running median
swh=col("swh_ocean"); sw=run(swh); ep=256+col("epoch_ocean")*790e6; ssh0=(col("altitude")-col("tracker_range_calibrated")-col("mean_sea_surface_sol1"))*100
i=np.flatnonzero(ok); P=np.ma.filled(a["power_waveform"][:].astype("f8"),np.nan)[i]; G={}
for f in(1.,.5):
    for n,k in(("raw",IDENTITY),("3",THREE_GATE),("5",FIVE_GATE)):
        q=retrack(P,RetrackConfig(noise_gates=(25,45),usable_gates=(22,262),kernel=k,peak_min_fraction=f)); x=np.full(ok.size,np.nan); x[i]=np.where(q.valid,q.gate,np.nan); G[f,n]=x
        if f==.5 and n=="raw": mp=np.full(ok.size,np.nan); mp[i]=(q.flags&int(Flag.MULTI_PEAK))!=0
def sd(x,m): h=x-run(x); h=np.where(m,h,np.nan); return rs(np.diff(h))/2**.5                 # successive-difference proxy
def ac(x,m): h=x-run(x); h=np.where(m,h,np.nan); u,v=h[:-1],h[1:]; g=np.isfinite(u*v)&(abs(u)<4*rs(h))&(abs(v)<4*rs(h)); return np.corrcoef(u[g],v[g])[0,1]
d=abs(G[.5,"raw"]-G[.5,"5"])*CM; keep=d<=np.nanpercentile(d,80); t=(G[.5,"raw"]-ep)*CM; err=abs(t-run(t)); print("records",i.size,"pooled 80%% cut %.1f cm"%np.nanpercentile(d,80))
print("peak rule 1.0 = highest peak, 0.5 = first local maximum above half of the highest")
for lo in range(6):
    m=(sw>=lo)&(sw<lo+1)&ok; print(f"SWH {lo}-{lo+1}: n {m.sum()}, median {med(sw[m]):.2f} m, L2 SSH proxy {sd(ssh0-(ep-256)*CM,m):.1f} cm, lag-1 corr L2 {ac(ssh0-ep*CM,m):.2f} raw {ac(ssh0-G[1.,'raw']*CM,m):.2f}")
    for f in(1.,.5):
        x,y,z=(G[f,n] for n in("raw","3","5")); print(f"   rule {f}: raw-epoch {med((x-ep)[m])*CM:6.1f}; 3-raw med {med((y-x)[m])*CM:5.2f} mean {np.nanmean((y-x)[m])*CM:5.2f} p95 {np.nanpercentile(abs(y-x)[m],95)*CM:4.1f}; 5-raw med {med((z-x)[m])*CM:5.2f} mean {np.nanmean((z-x)[m])*CM:5.2f} p95 {np.nanpercentile(abs(z-x)[m],95)*CM:4.1f}; proxy raw,3,5 "+" ".join(f"{sd(ssh0-v*CM,m):.1f}" for v in(x,y,z)))
    h=ssh0-ep*CM; h=(h-run(h))[m]; s=(swh-sw)[m]; g=(abs(h)<30)&(abs(s)<2)
    print(f"   first-peak rule >10 cm earlier: raw {100*np.nanmean(((G[1.,'raw']-G[.5,'raw'])*CM>10)[m]):.1f}% 5-gate {100*np.nanmean(((G[1.,'5']-G[.5,'5'])*CM>10)[m]):.1f}%; MULTI_PEAK {100*np.nanmean(mp[m]):.0f}%; kept by pooled cut {100*keep[m].mean():.0f}%; p95 error {np.nanpercentile(err[m],95):.1f}->{np.nanpercentile(err[m&keep],95):.1f}; L2 SSH-SWH corr {np.corrcoef(h[g],s[g])[0,1]:.2f} slope {np.polyfit(s[g],h[g],1)[0]:.1f} cm/m")
print("p95 error, all bins: %.1f -> %.1f"%(np.nanpercentile(err[ok],95),np.nanpercentile(err[ok&keep],95)))
j=np.flatnonzero(np.diff(i)==1); u=((P[j+1]-P[j])/(P[j+1]+P[j]))[:,130:200]; u=u[np.isfinite(u).all(1)]; t=np.linspace(-1,1,70); V=np.linalg.qr(np.vander(t,6))[0]; u=u-(u@V)@V.T
print("gate-to-gate speckle correlation, lags 1-3, trailing edge, slow trend removed:",[round(float((u[:,:-l]*u[:,l:]).mean()/(u**2).mean()),2) for l in(1,2,3)])
```
