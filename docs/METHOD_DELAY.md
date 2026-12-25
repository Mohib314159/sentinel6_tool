# How the delay test works

Code: `src/s6retrack/delay.py` and `synthetic.py`. Tests: `tests/test_delay.py` and
`tests/test_synthetic.py`.

We take a real echo, move it by a known fraction of a gate, and ask the estimator where it is before
and after. The answer should change by exactly the amount we injected. This is a controlled change
to a copy. It is kept apart from the untouched mission echoes everywhere, including the site.

**Sign.** `delta > 0` moves the echo to later gates, so to a larger range:

    output(n) = input(n - delta)
    one-way range change = delta * spacing_s * c / 2

## The shift

A record that repeats every M gates is a sum of M waves. Delaying it by `delta` turns wave k by an
angle:

    Y[k] = X[k] * exp(-2 pi i k delta / M)

For even M, the wave at k = M/2 alternates +1, -1. Its sampled values cannot say which way it was
turned, so it is multiplied by `cos(pi delta)`. The output stays real. A half-gate shift removes that
one wave, which is why a round trip is not perfect to the last digit.

## The edge rule

An echo does not repeat. It ends well above the noise it starts with, and a plain FFT shift would
carry its end round to its start. In addition, many echoes fill only part of the window and the rest
is exact zeros. The step to zero is not part of the echo. So:

1. **Work on the recorded block only.** `block = (start, stop)` is a required input, per echo.
   `recorded_block` finds it. Gates outside come back unchanged and are never valid.
2. **Extend both ends of the block** by `pad` gates. `hold` repeats the end sample; `reflect` uses the
   mirror image. Both fade into the mean of the two end samples with

       w(j) = (1 + cos(pi j / (pad + 1))) / 2,    j = 1 ... pad

   so the two far ends meet and there is no step.
3. **Shift, then crop** back to the block. The block does not move with the echo.
4. **Mask** the gates that the invented samples may have changed.

`hold` with `pad` of half the block is the recommended setting. A long `reflect` pad brings a mirrored
copy of the leading edge back in. A short pad lets the two ends of the block see each other.

**The mask.** The ideal interpolator gives the j-th missing sample a weight of size
`|sin(pi delta)| / (pi (j + a))`, where `a` is the distance to the first missing gate, with
alternating sign. That falls off slowly. With `s = |sin(pi delta)| / pi` the error from one end is
estimated as

    3 sqrt(2) * scatter * s * sqrt(trigamma(a))  +  level * s * (psi((a+1)/2) - psi(a/2)) / 2

`scatter` and `level` come from the 16 gates just inside that end. The first term is speckle, the
second a wrong guess of the level. A gate is valid if the sum from both ends is at most 0.005 of the
echo's peak. That limit is a choice. To turn a power error into a position error, divide it by the
slope of the leading edge in peak fractions per gate.

The estimate is deliberately pessimistic, because it treats scatter as independent from gate to gate.
The tables below give the contamination actually left after masking, which is under the limit in every
case and far under it when the echo is well sampled. A few echoes with a restless tail lose most of
their gates for this reason and not because they are damaged.

## Is the echo sampled finely enough?

Interpolation is only meaningful if the samples determine the curve between them. Power is the
squared magnitude of a complex signal, and squaring doubles the bandwidth. More exactly, if each look
is a Fourier transform of N samples onto M gates, the spectrum of its power is the autocorrelation of
those N samples, which reaches lags of N - 1 both ways. It fits on M gates without folding only if

    M >= 2N - 1

- **M = N, no zero-padding.** The power is aliased. The interpolated curve is smooth and looks
  sensible, but it is not what the radar would have recorded for a surface `delta` further away. The
  speckle after a half-gate shift is wrong by about its own size and some power comes out negative.
- **M = 2N, zero-padding by 2 before squaring.** Nothing folds. Shifting the power gives the same
  answer as delaying the signal before detection, to rounding, and the result cannot be negative.
  `test_delaying_power_equals_delaying_before_detection_only_if_adequately_sampled` shows both cases.

Zero-padding after squaring does not repair anything.

**Which case holds is measured, not assumed.** `sampling_diagnostic` subtracts neighbouring echoes,
which leaves speckle, and looks at the top of its spectrum. A flat spectrum means aliased. A triangle
that reaches zero at or before Nyquist means adequate. It has one blind spot: smoothing the power
after detection also empties the top, so "adequate" is necessary but not sufficient. The processing
documents must agree with it.

## What this test does and does not show

- **It measures the estimator, not range noise.** The speckle moves with the echo, so the same noise
  is present before and after. What is left is how evenly the estimator responds: interpolation
  between gates, and the peak and threshold changing as the samples fall in different places.
- **0 and +/-1 gate are checks, not results.** At a whole gate the samples are identical, only
  relabelled. Any estimator that treats all gates alike recovers it exactly, good or bad.
- **+0.5 and -0.5 are one experiment, not two.** They differ by a whole gate.
- **Smoothing and delaying can be done in either order** with the same result. A smoothed estimator
  that recovers the delay better does so because its peak and crossing are easier to locate between
  samples. That says nothing about whether it is closer to the sea surface.
- **Real surfaces are not tested.** A true change of range would come with new speckle. The Monte
  Carlo on synthetic echoes covers that, within its own simplifications.
- **Small negative power is kept.** It is an artefact and is reported. The retracker fails any echo
  with a negative sample, so such an echo counts as a failure caused by the test, not by the sea.
  Only negatives below 1e-12 of the peak are set to zero, because they are rounding.
- **Nothing is repaired.** A missing sample inside the block makes the whole output NaN.

## The second implementation

`delay_crosscheck` adds up neighbouring samples with a Kaiser-windowed sinc, 64 gates long. It uses no
Fourier transform and no padding, and returns NaN wherever it would need a missing sample. It shares
no code with the main one. It rolls off close to Nyquist, so the two agree only if the echo has
nothing there. Its own precision is about 3e-5 gate at the default length.

## Artefacts on synthetic echoes

Printed by `python -m s6retrack.delay`; a test fails if this section differs from the output. The
block and the peak position copy the shape seen in F06 ocean echoes. Looks (64), edge width, decay and
noise floor are arbitrary round numbers and **not** Sentinel-6 values.

"Exact answer" is the same echo delayed before detection. "Contamination" is the difference from the
same shift done with knowledge of the echo beyond the block. "Overshoot" is a peak that lies between
two gates and becomes visible after the shift. For well-sampled power that is real, not an artefact.

<!-- tables:start -->

**Usable gates 40 to 223.** Fractions of the peak, rms / max.

| echo | delta | against exact answer | round trip | composition | two implementations | edge rule (max) | new negative power (max, echoes) | overshoot (max) | variance above 0.9 Nyquist |
|---|---|---|---|---|---|---|---|---|---|
| no speckle | 0.1 | 1e-07 / 3e-07 | 7e-08 / 2e-07 | 2e-08 / 4e-08 | 4e-07 / 9e-07 | 3e-07 | 0 (0.0%) | 0 | <1e-12 |
| no speckle | 0.25 | 2e-07 / 6e-07 | 4e-07 / 9e-07 | 1e-07 / 2e-07 | 8e-07 / 2e-06 | 6e-07 | 0 (0.0%) | 0 | <1e-12 |
| no speckle | 0.5 | 3e-07 / 9e-07 | 1e-06 / 2e-06 | 4e-07 / 8e-07 | 1e-06 / 2e-06 | 9e-07 | 0 (0.0%) | 0 | <1e-12 |
| no speckle | 1 | <1e-12 / <1e-12 | <1e-12 / <1e-12 | 8e-07 / 2e-06 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | 0 | <1e-12 |
| speckle, spectrum ends at 0.8 Nyquist | 0.1 | 4e-06 / 2e-05 | 3e-06 / 1e-05 | 6e-07 / 3e-06 | 4e-06 / 2e-05 | 2e-05 | 0 (0.0%) | 1e-02 | 1e-12 |
| speckle, spectrum ends at 0.8 Nyquist | 0.25 | 9e-06 / 5e-05 | 1e-05 / 7e-05 | 4e-06 / 2e-05 | 9e-06 / 5e-05 | 6e-05 | 0 (0.0%) | 3e-02 | 1e-12 |
| speckle, spectrum ends at 0.8 Nyquist | 0.5 | 1e-05 / 8e-05 | 3e-05 / 2e-04 | 1e-05 / 6e-05 | 1e-05 / 8e-05 | 8e-05 | 0 (0.0%) | 4e-02 | 1e-12 |
| speckle, spectrum ends at 0.8 Nyquist | 1 | <1e-12 / <1e-12 | <1e-12 / <1e-12 | 3e-05 / 1e-04 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | <1e-12 | 1e-12 |
| speckle, spectrum ends at Nyquist | 0.1 | 3e-05 / 1e-04 | 1e-05 / 4e-05 | 3e-06 / 1e-05 | 7e-04 / 2e-03 | 2e-04 | 0 (0.0%) | 3e-02 | 1e-03 |
| speckle, spectrum ends at Nyquist | 0.25 | 7e-05 / 2e-04 | 7e-05 / 2e-04 | 2e-05 / 7e-05 | 2e-03 / 5e-03 | 4e-04 | 0 (0.0%) | 6e-02 | 1e-03 |
| speckle, spectrum ends at Nyquist | 0.5 | 1e-04 / 3e-04 | 1e-04 / 5e-04 | 7e-05 / 2e-04 | 2e-03 / 8e-03 | 5e-04 | 0 (0.0%) | 7e-02 | 1e-03 |
| speckle, spectrum ends at Nyquist | 1 | <1e-12 / <1e-12 | <1e-12 / <1e-12 | 1e-04 / 4e-04 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | <1e-12 | 1e-03 |
| speckle, aliased | 0.1 | 1e-02 / 9e-02 | 1e-04 / 3e-04 | 3e-05 / 8e-05 | 1e-03 / 6e-03 | 3e-04 | 0 (0.0%) | 3e-02 | 5e-03 |
| speckle, aliased | 0.25 | 3e-02 / 2e-01 | 6e-04 / 2e-03 | 2e-04 / 5e-04 | 3e-03 / 1e-02 | 8e-04 | 4e-03 (9.4%) | 6e-02 | 5e-03 |
| speckle, aliased | 0.5 | 4e-02 / 3e-01 | 1e-03 / 4e-03 | 6e-04 / 2e-03 | 5e-03 / 2e-02 | 1e-03 | 1e-02 (25.0%) | 8e-02 | 5e-03 |
| speckle, aliased | 1 | <1e-12 / <1e-12 | <1e-12 / <1e-12 | 1e-03 / 3e-03 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | <1e-12 | 5e-03 |

**Edge gates: the rest of the block.** Same units.

| echo | delta | against exact answer | round trip | composition | two implementations | edge rule (max) | new negative power (max, echoes) | overshoot (max) | variance above 0.9 Nyquist |
|---|---|---|---|---|---|---|---|---|---|
| no speckle | 0.5 | 7e-06 / 4e-05 | 2e-05 / 1e-04 | 3e-06 / 1e-05 | 1e-06 / 1e-06 | 4e-05 | 0 (0.0%) | 6e-04 | n/a |
| no speckle | 1 | 1e-06 / 8e-06 | 6e-05 / 5e-04 | 6e-06 / 3e-05 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | 1e-03 | n/a |
| speckle, spectrum ends at 0.8 Nyquist | 0.5 | 2e-04 / 3e-03 | 6e-04 / 1e-02 | 1e-04 / 1e-03 | 4e-05 / 1e-04 | 3e-03 | 0 (0.0%) | 2e-02 | n/a |
| speckle, spectrum ends at 0.8 Nyquist | 1 | 2e-04 / 3e-03 | 2e-03 / 3e-02 | 2e-04 / 2e-03 | <1e-12 / <1e-12 | 3e-03 | 0 (0.0%) | 2e-02 | n/a |
| speckle, spectrum ends at Nyquist | 0.5 | 5e-04 / 5e-03 | 8e-04 / 1e-02 | 2e-04 / 2e-03 | 5e-04 / 1e-03 | 5e-03 | 0 (0.0%) | 2e-02 | n/a |
| speckle, spectrum ends at Nyquist | 1 | 2e-04 / 6e-03 | 2e-03 / 4e-02 | 3e-04 / 3e-03 | <1e-12 / <1e-12 | 5e-03 | 0 (0.0%) | 1e-02 | n/a |
| speckle, aliased | 0.5 | 1e-02 / 5e-02 | 2e-03 / 2e-02 | 8e-04 / 4e-03 | 2e-03 / 5e-03 | 8e-03 | 0 (0.0%) | 1e-02 | n/a |
| speckle, aliased | 1 | 2e-04 / 5e-03 | 2e-03 / 4e-02 | 2e-03 / 9e-03 | <1e-12 / <1e-12 | 5e-03 | 0 (0.0%) | 2e-02 | n/a |

**What the mask removes** at delta = 0.5, and what it leaves.

| echo | tolerance | edge gates masked | usable gates masked | largest contamination left |
|---|---|---|---|---|
| no speckle | 1e-03 | 35% | 0% | 3e-05 |
| no speckle | 2e-03 | 17% | 0% | 3e-05 |
| no speckle | 5e-03 | 7% | 0% | 3e-05 |
| no speckle | 1e-02 | 3% | 0% | 3e-05 |
| speckle, spectrum ends at 0.8 Nyquist | 1e-03 | 100% | 100% | n/a |
| speckle, spectrum ends at 0.8 Nyquist | 2e-03 | 82% | 34% | 9e-05 |
| speckle, spectrum ends at 0.8 Nyquist | 5e-03 | 31% | 0% | 3e-04 |
| speckle, spectrum ends at 0.8 Nyquist | 1e-02 | 10% | 0% | 6e-04 |
| speckle, spectrum ends at Nyquist | 1e-03 | 100% | 100% | n/a |
| speckle, spectrum ends at Nyquist | 2e-03 | 83% | 34% | 6e-04 |
| speckle, spectrum ends at Nyquist | 5e-03 | 31% | 0% | 2e-03 |
| speckle, spectrum ends at Nyquist | 1e-02 | 10% | 0% | 2e-03 |
| speckle, aliased | 1e-03 | 100% | 100% | n/a |
| speckle, aliased | 2e-03 | 80% | 31% | 9e-04 |
| speckle, aliased | 5e-03 | 30% | 0% | 3e-03 |
| speckle, aliased | 1e-02 | 10% | 0% | 4e-03 |

**Shifting across the step to zero** at delta = 0.5: largest error, fraction of peak.

| echo | all 512 gates, usable | all 512 gates, last 8 of block | block only, usable | block only, last 8 of block |
|---|---|---|---|---|
| no speckle | 4e-04 | 2e-02 | 3e-05 | 4e-05 |
| speckle, spectrum ends at 0.8 Nyquist | 6e-04 | 2e-02 | 8e-05 | 3e-03 |
| speckle, spectrum ends at Nyquist | 6e-04 | 2e-02 | 3e-04 | 5e-03 |
| speckle, aliased | 2e-03 | 2e-02 | 1e-03 | 1e-02 |

**Sampling diagnostic** on synthetic speckle.

| gates per independent complex sample | tail ratio | lag-1 correlation | expected lag-1 | verdict |
|---|---|---|---|---|
| 1 | 1.02 | 0.00 | 0.00 | aliased |
| 1.25 | 1.00 | 0.05 | 0.05 | aliased |
| 1.5 | 0.82 | 0.17 | 0.17 | aliased |
| 2 | 0.10 | 0.41 | 0.41 | adequate |
| 2.5 | 0.00 | 0.57 | 0.57 | adequate |

<!-- tables:end -->

## Rehearsal on real F06 echoes

Printed by `python -m s6retrack.delay FILE` with FILE =
`S6A_P4_1B_HR______20211120T051224_20211120T060836_20220430T212619_3372_038_018_009_EUM__REP_NT_F06.nc`.
F06 is an older baseline: this checks the method and is not a study result. It must be repeated on
G01 development passes. Echoes are picked by shape alone, not by the study's exclusion rules.

The file says that the sampling clock is 395 MHz, the chirp bandwidth 320 MHz and the oversampling
factor 2, "used in the range compression (FFT)" (`/global/ku/range_oversampling_factor`, attributes
`comment` and `long_name`). The power spectrum should then end at 320 / 395 = 0.81 of Nyquist. The
measured one does.

<!-- rehearsal:start -->

151 runs of 200 consecutive echoes (30200 echoes).
Median level of the last 8 block gates: 0.12 of peak.
Verdicts: {'adequate': 151}. Median lag-1 correlation: 0.67.

| fraction of Nyquist | speckle spectrum, relative to 0.5 |
|---|---|
| 0.10 | 5e+00 |
| 0.20 | 3e+00 |
| 0.30 | 2e+00 |
| 0.40 | 1e+00 |
| 0.50 | 1e+00 |
| 0.60 | 6e-01 |
| 0.70 | 3e-01 |
| 0.75 | 1e-01 |
| 0.80 | 1e-02 |
| 0.85 | 8e-05 |
| 0.90 | 1e-05 |
| 0.95 | 1e-07 |

| region | delta | round trip | composition | two implementations | edge rule (max) | new negative power (max, echoes) | overshoot (max) | variance above 0.9 Nyquist | masked |
|---|---|---|---|---|---|---|---|---|---|
| usable | 0.1 | 1e-06 / 2e-05 | 4e-07 / 6e-06 | 2e-06 / 5e-05 | 5e-05 | 0 (0.0%) | 5e-02 | 1e-09 | 0.0% |
| edge | 0.1 | 1e-05 / 5e-04 | 3e-06 / 1e-04 | 7e-06 / 7e-05 | 2e-03 | 4e-07 (0.0%) | 9e-03 | n/a | 5.2% |
| usable | 0.25 | 8e-06 / 1e-04 | 2e-06 / 4e-05 | 6e-06 / 1e-04 | 1e-04 | 0 (0.0%) | 1e-01 | 1e-09 | 0.0% |
| edge | 0.25 | 8e-05 / 3e-03 | 2e-05 / 6e-04 | 2e-05 / 1e-04 | 5e-03 | 0 (0.0%) | 2e-02 | n/a | 13.0% |
| usable | 0.5 | 2e-05 / 3e-04 | 8e-06 / 1e-04 | 8e-06 / 2e-04 | 2e-04 | 0 (0.0%) | 1e-01 | 1e-09 | 0.0% |
| edge | 0.5 | 3e-04 / 1e-02 | 5e-05 / 2e-03 | 2e-05 / 2e-04 | 6e-03 | 0 (0.0%) | 6e-02 | n/a | 20.6% |
| usable | 1 | <1e-12 / <1e-12 | 2e-05 / 3e-04 | <1e-12 / <1e-12 | <1e-12 | 0 (0.0%) | <1e-12 | 1e-09 | 0.0% |
| edge | 1 | 9e-04 / 5e-02 | 1e-04 / 4e-03 | <1e-12 / <1e-12 | 9e-03 | 0 (0.0%) | 1e-01 | n/a | 1.7% |

<!-- rehearsal:end -->

## Synthetic echoes

`sar_like_echoes` is **not physical**. It is a noise floor plus an edge and a decaying tail, times
speckle. The width of the edge follows wave height:

    sigma_t^2 = sigma_ptr^2 + (2 sigma_h / c)^2,    sigma_h = SWH / 4

This is the standard textbook relation. **Its citation is still missing** and has to be added before
the write-up relies on it. Speckle is gamma distributed with mean 1 and variance 1/looks, optionally
correlated between gates as if the signal had been oversampled before detection. The gate spacing, the
number of looks and the width of the point response have no defaults, so nobody can take them for
mission values. It leaves out antenna pattern, delay-Doppler geometry, mispointing, skewness, sea-state
bias and looks that vary with range.
