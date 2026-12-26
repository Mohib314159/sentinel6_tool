# Rules fixed before the held-out passes

Everything here was decided on 8 development passes. The echo files of the 12 held-out passes had not been downloaded when this file was committed, and the code refuses to download or run them until it is. Their published range files were read once, for wave heights and quality flags only, to choose passes with several sea states (`data/selection/`).

## Question

At a fixed averaging distance along the track, does light smoothing of each echo improve range precision without a shift that depends on sea state? Does allowing for correlation between neighbouring echoes change which option we pick?

**A**: half-power crossing on the original echo. **B**: the same after [1,2,1]/4 across range gates.

## Settings

All numbers live in `config/`. The tool runs held-out passes only for settings whose fingerprint (`uv run s6retrack fingerprint config/main.toml`) is in this table, and only if code, settings and pass list have no uncommitted change. The offset is part of the fingerprint.

| File | Role | Fixed offset of B, cm | Fingerprint |
|---|---|---|---|
| `config/main.toml` | **Confirmatory.** Peak = highest sample. A: original, B: [1,2,1]/4 | -2.6047 | `d56bde77b2008cdeec94395771860807a76ab3e9cc544037a83ca348c7b2f56b` |
| `config/first_peak.toml` | Supporting. Peak = first one above half of the highest. Printed beside the headline because it reversed the choice on development passes | 1.2668 | `0c1001f3594ec5a3fc0a86fc02e1e14c1da2a085d31d2a17a2ba93a19b52abde` |
| `config/five_gate.toml` | Supporting. B: stronger smoothing, [1,4,6,4,1]/16 | -4.2554 | `01a019eb6b9dd59e06e83c4ef3026c40057c035e6f6636834662a697d62d8515` |
| `config/edge_fit.toml` | Supporting. A second estimator: a fitted edge instead of a half-power crossing | -1.4606 | `fd8ff8e82c8cb0fc7aef62bbc796e86fef64db16b1a57e8254fd9abb3161b4cb` |

`main` is the only headline. No result of the other three replaces it, whatever they show. All four are published.

## Which echoes count

- **Attempted:** open ocean, more than 20 km from land, no sea ice at the nearest 1 Hz points, wave height known. No rule here looks at A or B. An echo without an answer stays in the count.
- **Steady:** the published range is marked usable, lies within 5 local robust spreads of the median of its 129 neighbours, and those neighbours scatter by less than 30 cm. The same mask serves A and B. Reason: rain cells, slicks and ice edges put the range metres off for tens of kilometres, in the published range too (`docs/FAILURE.md`).
- **Kept:** steady, answered, and within 5 local robust spreads in that configuration's own sea level.
- **Common:** kept by A and by B. All paired numbers use these.
- **Bands of wave height:** 0-1, 1-2, 2-3, 3-4, 4-6, 6-8 m, from the published 20 Hz value, median of 21 records. The four primary bands run from 1 to 6 m and have equal weight.
- **Windows:** 256 records (about 78 km) with at least 90% common echoes and a straight line removed. A window belongs to the band of its median wave height.
- **Blocks:** 16 records in a row inside a window. A block counts with at least 12 common echoes. Predictions use the number that is really there.

## Which passes count

A pass enters the three primary numbers and the choice only if **every** primary band has at least **300 common echoes and 3 windows**. Both are checked, because one does not imply the other. A pass that fails is left out of all of them together and named with the reason. From the published wave heights we already know that this will probably happen to pass 147/133. With fewer than 6 passes there is no interval, no test and no choice.

No pass is left out for any other reason, and never because of its result.

## The three primary numbers

One value per pass, the mean over the four primary bands. Averaging length: 16 records, about 5 km. Each is tested against zero.

1. **Gain (%).** How much smaller the measured scatter of block averages is in B than in A.
2. **Scaling excess (cm squared).** The variance B removes from the block averages, minus what it would be if it averaged down like unrelated noise, starting from single echoes.
3. **Growth of the shift (cm).** Mean of B minus A at 4-6 m, minus the same at 1-2 m, over single echoes in their own band.

## What counts as confirmed

- Only in `main`, only on the held-out passes, only for these three numbers.
- Test: two-sided Student t over passes. **Confirmed means: the p-value is below 0.05 after Holm's correction for the three.** The direction is the sign of the mean.
- The 95% intervals are printed for each number on its own. They are not corrected and confirm nothing. If an interval leaves out zero and Holm's test does not confirm, we write "not confirmed" and say why.
- Sign-flip p-values, corrected the same way, are a check that assumes less. If they disagree with a confirmed effect, the finding says so.
- Everything else on the page is description: other lengths, other bands, the three supporting comparisons, the choice, and whether correlation changes it.

| Result | What we will write |
|---|---|
| Number 1 confirmed, positive | Smoothing lowers the scatter of 5 km averages |
| Number 1 confirmed, negative | Smoothing raises it |
| Number 1 not confirmed | No confirmed effect, with the interval |
| Number 3 confirmed | The shift depends on sea state, so the answer to "without a shift that depends on sea state" is no, even if B wins the choice |
| Number 3 not confirmed | A change of the shift is not confirmed, with the interval. Never "there is none" |
| Number 2 confirmed | The removed variance does not average down like unrelated noise. The cause is not identified |
| Number 2 not confirmed | No departure found. Never "the noise is unrelated" |

**Why number 2 cannot name a cause.** With a common sea S and errors a and b, var(A) - var(B) = var(a) - var(b) - 2 cov(S, b - a). The variance of S cancels, its covariance with b - a need not. Related noise and a B that follows the sea differently both move the number, in either direction, and can cancel (`docs/METHOD_STATS.md`, with simulated examples of each).

The **ratio** of the two variances is printed as a description: ratio of the means over passes, with Fieller's 95% interval. If the lower number is not clearly above zero, that interval has no ends and the ratio is printed as "not defined", with both variances beside it. No pass is dropped to rescue it. The same ratio is printed for the variance of B minus A.

## The choice

This is an engineering rule, separate from the tests. It has no p-value and is never called significant.

    score A = scatter of A
    score B = sqrt(scatter of B squared + leftover shift squared)

Scatter and shift come from the same windows of a band, but not from identical echoes. The **shift** is the mean of B minus A over every common echo in those windows. The **measured scatter** uses only blocks with at least 12 of 16 common echoes, so echoes in emptier blocks count in the shift and not in the scatter. The leftover shift is that mean after the **fixed offset** from the table above has been taken out. That offset was estimated once, on development passes, for each comparison: the mean over passes and primary bands.

We choose B if the 95% interval over passes of score B minus score A lies below zero, A if it lies above, otherwise "no clear choice". **Only 16 records decides.** The other lengths (1, 2, 4, 8, 32) are exploratory.

The score is the cost of switching from A to B with a known offset and the old sea-state correction. It is not B's error: A has a sea-state shift of its own.

**Printed beside it, without deciding:**

- the offset refitted on the held-out passes. This asks how good B could look with perfect calibration. It uses the scored passes twice and makes the squared leftover shift as small as one constant can;
- the shift taken over single echoes in their own band;
- no charge for the shift at all.

If any of these gives another choice, the page says so next to the choice.

**Correlation changes the choice** only if the prediction with unrelated neighbours says A and the prediction with measured correlation says B, or the other way round. If one is clear and the other is not, we call it undecided. We expect little from this: in one band, correlation can turn the choice only if the squared leftover shift lies between the variance removed with and without correlation.

## Also reported, without a test

- All bands, including 0-1 and 6-8 m, with their pass and echo counts. Fewer than 6 passes: marked weak, no interval.
- The gain when each configuration keeps its own echoes, and with no outlier rule at all. If the gain appears on one support only, we say so.
- The variance removed in cm squared, because the percentage depends on the window length.
- Failures and lost echoes by band and configuration, the 95th percentile and median of the shift, and correlation along the track.
- The largest relative gap between the covariance formula and directly averaged blocks.
- How full the blocks are, and the share of the windows' common echoes that lie in the band of their window.
- The shift that is left in averages of 64 aligned echoes, which separates echo shape from speckle, approximately.
- Known delays of 0, a quarter, a half and one gate in both directions on 100 clean echoes per band and pass.
- Simulated echoes, tracks and errors. They use no mission data and are not held out.

## What we expect, from development

B lowers the scatter at 5 km, by less than for single echoes. The scaling excess is not distinguishable from zero. B reads shorter than A, and more so in rough seas, so the second half of the question comes out as no. The choice in `main` is B with and without correlation. In `first_peak` it is A, and B if the shift costs nothing.

If the held-out passes disagree, that is the result.

## What happens after this commit

- The 12 passes are downloaded and all four comparisons run once. Nothing above changes.
- A file that fails the loading checks is downloaded again. If it still fails, it is left out, named and not replaced.
- If we find a bug, we fix it, run everything again, and publish both sets of numbers with the reason.
- Later analyses are labelled as added afterwards.

## Limits known in advance

- A minus B shows how much the processing matters. It does not show which one is right.
- Scatter contains real sea-level structure, the same in A and B. It is not instrument noise.
- Wave height comes from the same echo as the range.
- The interval of the choice describes new passes with this offset. It does not include that the offset itself was estimated from 8 passes.
- Twelve passes from two years. No statement about the whole mission, and none about Sentinel-6 Next Generation.
