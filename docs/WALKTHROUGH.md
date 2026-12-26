# Showing and defending it

Written by `scripts/write_results.py`. The numbers come from `bundles/test/`.

## Sixty seconds

> Sentinel-6A measures the sea surface by timing a radar echo. Two people can time the same echo differently and get different heights. I compared two ways. A takes the half-power point of the raw echo. B smooths the echo lightly first.
>
> The rules were fixed on 8 passes and published before 12 new ones were downloaded. Averaged over 5 kilometres, smoothing cuts the scatter by 5.6 percent. But it also makes the range 2.2 centimetres shorter in calm seas and 3.4 in rough ones, so it is not free.
>
> If you treat neighbouring echoes as unrelated, you would promise 8.9 percent. Most of what is left after averaging is common to both, probably the sea itself, and smoothing cannot remove that. The choice stays B either way. But if you pick the peak by another rule, the choice flips to A.
>
> What I cannot say is which one is closer to the truth. For that you need an outside reference.

## Screen recording, about 70 seconds

Window 1440 by 900, page freshly loaded: <https://s6-retracking.onrender.com>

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
3. Why is the gain 5.6% and not 8.9%?
4. Why did correlation not change the choice? Could it have?
5. You have 500,909 echoes. Why do you say n = 11?
6. The interval for the gain leaves out zero. Why do you need Holm's correction as well?
7. Your scaling ratio is close to 1. So the noise is unrelated?
8. Why did you fix the offset on other passes instead of fitting it here?
9. Which of the two is right?
10. Tell me about something that went wrong.

### Answers

1. 0.1897 m. The pulse goes down and back, so range is c/2 times the delay: 299,792,458 / 2 x 1.2658e-9. A later gate is a longer range, and a longer range is a lower sea.
2. The half-power level is set by the highest sample. Smoothing lowers that sample, so the level drops and the rising edge crosses it earlier. Two causes: the shape of the echo, and speckle that makes the highest sample read too high. Averaging 64 aligned echoes removes most speckle. In 4-6 m waves the shift falls from -3.47 to -0.71 cm, in 1-2 m only from -2.15 to -1.47 cm. So speckle dominates in rough seas and shape in calm ones, approximately.
3. Write the variance of an average as S + noise/n. S is the slow part that A and B share, probably the sea itself. It barely shrinks over 5 km. Smoothing only reduces the noise part, so the larger n gets, the more S hides the benefit. 8.9% is what you get if everything shrank like 1/n.
4. In one band B wins if the squared leftover shift is smaller than the variance B removes. The variance of the shared sea is in neither side. Correlation can turn the choice only if the squared shift lies between the variance removed with and without it. It could have happened, but was unlikely, and the rules said so before the run.
5. Echoes within a pass share weather, sea state and orbit. They are not separate evidence. Each pass gives one number and the interval describes the spread between passes. 12 were run. Pass 147_133 had too little calm sea and is named as left out.
6. Three numbers are tested. At 5% each, the chance of at least one false alarm is up to 15%. Holm keeps it at 5% for the three together. The intervals are printed one by one and are not corrected, so they do not confirm anything.
7. No. The ratio also contains the covariance between the sea and B minus A. In a made-up case with unrelated noise, where B follows the sea 2% more than A, the ratio is 0.72. In another, with related noise, both effects cancel and it is 1.00. So it can be 1 for the wrong reason. All we say is that no departure was found.
8. A fitted offset uses the scores twice and makes the leftover shift as small as one constant can. That answers how good B could look, not what switching would cost. In `main` it hardly matters (-2.60 against -2.62 cm). In `first_peak` the offset moved by 0.26 cm.
9. I cannot tell. Only their difference is measured on real echoes. A has a sea-state shift of its own. You would need tide gauges, a transponder or crossovers, and the correction refitted for each option.
10. The first run said calm seas scatter more than rough ones. The cause was rain and slicks that put the range metres off for tens of kilometres. Our outlier rule compared each echo with neighbours that were just as wrong. A longer neighbourhood and a limit on local scatter fixed it, with a test for each (`docs/FAILURE.md`). A later one: the rules demanded 300 echoes and 3 windows per band, and the code checked only the windows. My review of the rules caught that before the held-out run.

## Two CV bullets

Both rest only on published numbers. The code was written with AI coding tools, and the bullets say so.

- Built, with AI coding tools, a tested Python tool and interactive website comparing two ways of timing Sentinel-6A radar echoes. On 11 of 12 held-out passes (about 500,000 ocean echoes), with rules published beforehand, light smoothing cut the scatter of 5 km averages by 5.6% (95% interval 5.4 to 5.9) but added a range shift that grows by 1.3 cm from calm to rough seas.
- Reviewed the statistical rules before the held-out data were opened. Had three faults corrected: an exclusion rule the code did not enforce, an offset fitted on the scored data and an overstated claim about noise. Showed that ignoring correlation would have promised 8.9% instead of 5.6%, and reported the peak rule that reverses the recommendation.

**Before using them,** do these three things yourself, so that every word is something you have checked: run `uv run pytest`; run `uv run s6retrack replay bundles/test/main/examples/typical_rough.json` and work the range out by hand from the gate; derive answer 3 on paper.

## Measured, inferred, assumed

**Measured** (on real echoes, in `bundles/test/`)

- The scatter of A and B, and the gain at every length.
- The shift of B against A in every band.
- How many echoes and passes were lost, and why.

**Known by construction** (injected delays and simulations, shown apart)

- Both options recover a delay added to a real echo. The median error is at most 0.065 cm. Single echoes miss by more: 95% are within 3.5 cm in the worst case.
- On made-up tracks the measured scatter is within 1.3% of the exact answer.

**Inferred**

- Smoothing shortens the range because it lowers the peak. The split between shape and speckle is approximate.
- What limits the gain is mostly real sea level. We see a slow part common to A and B, not its origin.
- The first-peak rule reverses the choice because in rough seas it takes early bumps for the peak.

**Assumed**

- Passes are independent of each other.
- The published wave height is good enough to sort echoes into bands. It comes from the same echo as the range.
- A constant offset can be calibrated out, and nobody refits the sea-state correction.
- A straight line over 78 km removes orbit and large-scale ocean, and nothing that matters here.
