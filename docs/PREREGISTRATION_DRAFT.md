# Rules fixed before the held-out passes

Everything here was decided on 8 development passes. The echo files of the 12 held-out passes had not been downloaded when this file was committed, and the code refuses to download or run them until it is. Their published range files were read once, for wave heights and quality flags only, to choose passes with several sea states (`data/selection/`).

## Question

At a fixed averaging distance along the track, does light smoothing of each echo improve range precision without a shift that depends on sea state? Does allowing for correlation between neighbouring echoes change which option we pick?

**A**: half-power crossing on the original echo. **B**: the same after [1,2,1]/4 across range gates.

## Settings

All numbers live in `config/`. The tool runs held-out passes only for settings whose fingerprint (`uv run s6retrack fingerprint config/main.toml`) is in this table.

| File | Role | Fingerprint |
|---|---|---|
| `config/main.toml` | The headline. Peak = highest sample. A: original, B: [1,2,1]/4 | `0aa5db0bde86f2d07e3fe9443a9745c52e91ad2e0478bce183ee4c8042413021` |
| `config/first_peak.toml` | Supporting. Peak = first one above half of the highest. Printed beside the headline because it reversed the choice on development passes | `08f656f2545b24fb4fef31afc45893ec06c925302251e2cac20ccbb11cd42f09` |
| `config/five_gate.toml` | Supporting. B: stronger smoothing, [1,4,6,4,1]/16 | `195ed5c153a98449b78613e6fb8aba3288c90cf6119832c493fae6857cd7f3e2` |
| `config/edge_fit.toml` | Supporting. A second estimator: a fitted edge instead of a half-power crossing | `796094f52ee70cb4b43b50d8a7420a55c67f731bd5ea047065e48a09389e004f` |

`main` is the only headline. No result of the other three replaces it, whatever they show.

## Which echoes count

- **Attempted:** open ocean, more than 20 km from land, no sea ice at the nearest 1 Hz points, wave height known. No rule here looks at A or B. An echo without an answer stays in the count.
- **Steady:** the published range is marked usable, lies within 5 local robust spreads of the median of its 129 neighbours, and those neighbours scatter by less than 30 cm. The same mask serves A and B. Reason: rain cells, slicks and ice edges put the range metres off for tens of kilometres, in the published range too (`docs/FAILURE.md`).
- **Kept:** steady, answered, and within 5 local robust spreads in that configuration's own sea level.
- **Common:** kept by A and by B. All paired numbers use these.
- **Bands of wave height:** 0-1, 1-2, 2-3, 3-4, 4-6, 6-8 m, from the published 20 Hz value, median of 21 records. The four primary bands run from 1 to 6 m and have equal weight.
- **Averaging:** windows of 256 records (about 78 km) with at least 90% common echoes and a straight line removed.

## The three primary numbers

One value per pass, averaged over the four primary bands. Averaging length: 16 records, about 5 km.

1. **Gain (%).** How much smaller the measured scatter of block averages is in B than in A. Tested against 0.
2. **Noise removed (ratio).** The variance B removes from the block averages, divided by what unrelated noise would predict from single echoes. Tested against 1. Below 1: the noise that smoothing removes is itself correlated along the track.
3. **Growth of the shift (cm).** Mean of B minus A at 4-6 m, minus the same at 1-2 m. Tested against 0.

Each gets a mean over passes, a 95% Student interval over passes, and a Holm-corrected p-value for the three together. The sign-flip p-value is printed beside it. A pass without enough data in all four bands (300 common echoes and 3 windows in each) is left out of these three and named. From the published wave heights we already know that this will probably happen to pass 147/133.

## The choice

    score A = scatter of A
    score B = sqrt(scatter of B squared + leftover shift squared)

The leftover shift is the band's mean B minus A after one constant has been removed. A constant can be calibrated out. The part that changes with the sea cannot, without a further correction. It is the cost of switching from A to B without refitting that correction. It is not B's error: A has a sea-state shift of its own. The score without this charge is reported beside it.

We choose B if the 95% interval of score B minus score A lies below zero, A if it lies above, otherwise "no clear choice". **Only 16 records decides.** The other lengths (1, 2, 4, 8, 32) are exploratory.

**Correlation changes the choice** only if the prediction with unrelated neighbours says A and the prediction with measured correlation says B, or the other way round. If one is clear and the other is not, we call it undecided. We expect little from this test: the sea that A and B share cancels in the sign of the score, so correlation can shrink the margin but hardly turn it round.

## How each outcome will be worded

- **"Smoothing improves precision at 5 km":** the interval of number 1 lies above zero.
- **"Without a shift that depends on sea state":** if the interval of number 3 excludes zero, the answer to this half of the question is no, even if B wins the choice. If it includes zero, we say that no growth was detected and give the interval. We never say that there is none.
- **"No clear answer":** any other interval that includes zero (or 1 for the ratio). It is published as such.

## Also reported, without a test

- All bands, including 0-1 and 6-8 m, with their pass and echo counts. Fewer than 6 passes: marked weak, no interval.
- The gain when each configuration keeps its own echoes, and with no outlier rule at all. If the gain appears on one support only, we say so.
- The variance removed in cm squared, because the percentage depends on the window length.
- Failures and lost echoes by band and configuration, the 95th percentile and median of the shift, and correlation along the track.
- The largest relative gap between the covariance formula and directly averaged blocks.
- The shift that is left in averages of 64 aligned echoes, which separates echo shape from speckle, approximately.
- Known delays of 0, a quarter, a half and one gate in both directions on 100 clean echoes per band and pass.
- Simulated echoes and tracks. They use no mission data and are not held out.
- The three supporting comparisons. No corrected p-values are claimed for them.

## What we expect, from development

B lowers the scatter at 5 km, by less than for single echoes. The ratio is close to 1. B reads shorter than A, and more so in rough seas, so the second half of the question comes out as no. The choice in `main` is B with and without correlation. In `first_peak` it is A.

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
- Twelve passes from two years. No statement about the whole mission, and none about Sentinel-6 Next Generation.
