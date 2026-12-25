# How the retracker works

Code: `src/s6retrack/retrack.py` and `filters.py`. Rules are tested in `tests/test_retrack.py`
and `tests/test_filters.py` on echoes whose answer can be worked out by hand.

A retracker finds the gate where the sea surface shows up in a radar echo. Ours takes the first
convincing peak and reports where the power climbed through half of that peak's height.

**Every parameter value here is provisional.** The gate count, noise gates, usable gates and
reference gate belong to the product and need a citation before use. The rest are tuned on
development passes and then frozen.

## The rules, in order

`x[g]` is the power in gate `g`. Gates count from 0 and gate 0 is centred on 0.0.

**1. Check the samples.** Any NaN, negative or infinite sample fails the echo, wherever it is. The
check is on the raw echo, so its outcome is the same for every filter.

**2. Remove padding and smooth.** Runs of exact zeros at either end are gates that were never
measured, so they become NaN. Then

    y[g] = x[g] + sum over k >= 1 of  w[k] * (x[g-k] - 2*x[g] + x[g+k])

This is the usual weighted average, rearranged. The kernels are none, [1,2,1]/4 and
[1,4,6,4,1]/16. All later steps use `y` only.

**3. Noise.** Over the noise gates,

    noise = mean(y),    scatter = standard deviation of y  (dividing by n - 1)

The mean is used because a symmetric filter preserves it. Radar noise is skewed, so its median lies
below its mean by an amount that shrinks as samples are averaged. A median floor would move when
the filter changed, and that would look like an effect on range.

**4. What counts as significant.** Height means power above noise. A local maximum counts if

    height >= max(peak_min_fraction * H,  peak_min_snr * scatter)

where `H` is the greatest height in the usable gates. If `H` itself fails the second test, the echo
fails.

**5. The peak** is the first significant local maximum. A local maximum is a run of equal samples,
usually one sample, with lower power next to it on both sides. A flat top is dated by its first
gate, the one beside the leading edge. A run touching the first or last usable gate has one side out
of sight. If it is the first significant one, the echo fails, because the real edge may be outside.

**6. Threshold.** `T = noise + threshold * (peak - noise)`, provisionally `threshold = 0.5`.

**7. Search backwards** from the peak to the last gate `b` with `y[b] <= T`. Everything after it, up
to the peak, is above `T`. An earlier wiggle through `T` is therefore ignored. A sample exactly
equal to `T` counts as "not above", so if the echo pauses at `T` the last gate of the pause wins.

**8. Interpolate.** Join gates `b` and `b+1` with a straight line:

    gate = b + (T - y[b]) / (y[b+1] - y[b])

With `interpolate=False` the answer is the nearer of the two gates, and exactly halfway goes to the
later one. Only `gate` changes: the other outputs and the flags keep the interpolated crossing.

## Flags

The first group sets the gate to NaN. Work stops at the first failure, and values found before it are
kept so that the failure can be examined.

| Flag | Raised when |
|---|---|
| `MISSING_SAMPLES` | A sample is NaN or masked, or padding reaches a usable gate after filtering |
| `INVALID_POWER` | A sample is negative or infinite, or the whole echo is zero |
| `NOISE_UNDEFINED` | Padding reaches a noise gate after filtering |
| `LOW_SNR` | The highest usable sample is not above the noise, or fails `peak_min_snr` |
| `NO_PEAK` | Every significant maximum touches the end of the usable gates. `EDGE_OF_WINDOW` always comes with it, because the highest sample is always significant |
| `NO_CROSSING` | Power stays above `T` all the way back to the first usable gate |
| `EDGE_OF_WINDOW` | The first significant maximum touches an end of the usable gates, or the crossing is exactly on the first one |

The second group is a warning and the gate is still reported.

| Flag | Raised when |
|---|---|
| `MULTI_PEAK` | Any other local maximum reaches `rival_fraction` of the chosen height |
| `NOISY_FLOOR` | `scatter > noisy_floor_ratio * height` of the chosen peak |
| `WIDE_EDGE` | Crossing to peak is longer than `max_edge_gates` |
| `NON_MONOTONIC_EDGE` | Power falls somewhere between the crossing and the peak |

A setting that is wrong for every echo, such as a window outside the waveform, raises an error.

## Edges and padding

There is one rule: **an output gate exists only if every sample under the kernel exists.** The first
and last 1 or 2 gates of a waveform, and of its signal block, have no output.

The alternative is to average whatever samples are there and rescale. That keeps a constant but bends
a ramp. For `x[g] = g` it gives 1/3 (three-gate) or 6/11 (five-gate) at gate 0 instead of 0. It is a
position error made by the filter, so it was rejected. Smoothing the zeros is worse: a constant 16
becomes 11, 15 at the start of the signal with the five-gate kernel.

The study's product has blank gates, and their number varies from echo to echo (DECISIONS.md, Gate A).
So padding is found separately in each echo. The tests use one shape seen in a real file: signal in
gates 20 to 263 of 512, exact zeros elsewhere.

Windows are never trimmed to fit. If they were, each filter and each echo would have its own window.
An echo whose blank gates reach a window is flagged and stays in the denominator. Choose windows at
least 2 gates inside the shortest signal block that should count, and all three filters see the same
gates.

Zeros between non-zero samples are kept as measurements, because integer products round small powers
to 0. A synthetic echo needs a floor above zero, or its flat start is read as padding.

## What does not matter

- **Scale.** Multiplying the echo by a constant multiplies the power outputs and changes nothing
  else. This is exact for powers of two. Other factors round in the last digits.
- **A constant floor.** Adding a constant to every sample shifts the power levels and nothing else,
  within rounding. The exception is an exact zero, which means "not measured" until something is
  added to it.

## How much the noise gates matter

Since `T = 0.5 * peak + 0.5 * noise`, an error `dN` in the noise moves the threshold by `dN/2` and

    crossing moves by  0.5 * dN / (slope of the edge at the crossing)

Too high a floor gives a later crossing. If the floor climbs before the echo arrives, later noise
gates give a higher floor, and climbing also adds to the scatter. The choice therefore shifts all
results slightly. It has the most effect on gently sloping edges, meaning high waves. Comparing two
filters with the same noise gates cancels nearly all of it.

## Why symmetric smoothing can move the crossing

A symmetric filter does not shift a sine wave, yet it can shift our answer. The threshold depends on
the peak, and smoothing changes the peak.

**Step 1.** For a smooth echo, `x[g-k] - 2*x[g] + x[g+k]` is about `k**2 * x''(g)`. Write `v` for the
kernel's variance, `v = 2 * sum of w[k] * k**2`. It is 1/2 for three gates and 1 for five. Then

    y = x + (v/2) * x''

Smoothing adds curvature. Tops are lowered, hollows are filled, straight parts stay.

**Step 2.** Let the peak be at `p` and the raw crossing at `c`. The floor is flat, so the noise is
unchanged. The peak changes by `(v/2) x''(p)`, and the threshold by half of that.

**Step 3.** The new crossing `c + d` satisfies new power = new threshold. To first order

    x'(c) * d + (v/2) * x''(c) = 0.5 * (v/2) * x''(p)

    d = (v/2) * [ 0.5 * x''(p) - x''(c) ] / x'(c)

**Signs.** `x'(c)` is positive because the edge rises.

- *Peak lowering.* `x''(p)` is negative at a rounded top, so this term is always negative: **earlier
  crossing, shorter range.**
- *Curvature at the crossing.* If the edge is hollow there (`x'' > 0`), also earlier. If it is domed
  (`x'' < 0`), later.

If half height is near the point where the edge changes from hollow to domed, the second term is
small. **Prediction: on a clean echo with a rounded or sharp peak, smoothing moves the crossing
earlier.** With a flat top and a straight edge it moves nothing.

**Checks, all in the tests.** A triangular echo gives exactly -1/4 gate (three-gate) and -3/8 gate
(five-gate). A hollow and a domed edge with a flat top move by equal and opposite amounts. A Gaussian
pulse of width `s` moves by about `-sqrt(2 ln 2) * (sqrt(s**2 + v) - s)`, close to `-0.59 * v / s`.

**With wave height.** If higher waves only stretched the echo by a factor `s`, slopes would fall as
`1/s` and curvatures as `1/s**2`, so `d` would shrink as `1/s`. Real echoes also change shape, so
this is a guide and has to be measured.

## Smoothing can also pick a different peak

The derivation keeps the peak fixed. Real echoes have speckle, and rule 5 takes the *first* bump that
is high enough. If smoothing removes an early bump, a later and higher peak is used, and the crossing
jumps later. That is a separate effect and it can be larger than the first.

`split_shift` separates them. It finds the highest raw sample under the kernel centred on the smoothed
peak, then retracks the raw echo from there:

    total    = smoothed gate - raw gate
    switched = raw gate from that peak - raw gate          (0 if the peak is the same)
    filtered = smoothed gate - raw gate from that peak

    total = switched + filtered, exactly

A test shows each one alone. Another uses a wide noisy edge with `peak_min_fraction = 0.5`: the
filter part is earlier, the switching part is later and wins. With `peak_min_fraction = 1.0` the
total is earlier again. **So the sign of the smoothing effect can depend on `peak_min_fraction`.**
Report both parts, never the total alone.

## The second estimator: `edge_fit`

It uses the same noise, peak and crossing, then fits a least-squares line to the gates around the
crossing whose height is between 20% and 80% of the peak. The answer is where the line meets the
threshold. `rms_residual` says how far the samples lie from the line, in units of peak height.

With fewer than 3 gates, or a line that meets the threshold outside the fitted gates, the gate is NaN
and `NO_CROSSING` is set. `n_fit` tells the two cases apart.

## How wide the filters are

| Kernel | Response to frequency `f` (cycles per gate) | `rms_width` | `effective_width` |
|---|---|---|---|
| none | 1 | 0 | 1 |
| [1,2,1]/4 | cos(pi f)^2 | sqrt(1/2) | 8/3 |
| [1,4,6,4,1]/16 | cos(pi f)^4 | 1 | 128/35 |

Both widths are in gates. Compare `rms_width` with native resolution: variances add, so a response of
width `s` becomes `sqrt(s**2 + rms_width**2)`. `effective_width` is the factor by which the variance
of independent noise falls. In an oversampled product neighbouring gates share noise, so the real
gain is smaller.

## Limits to keep in mind

- `peak_min_snr` uses the scatter of the smoothed floor, so smoothing makes the test easier to pass.
  Success rates of different filters are not a like-for-like comparison for this reason.
- `peak_min_snr = 5` does not reject single-look noise. Its best of 300 samples beats the mean by five
  standard deviations about half the time.
- With speckle, `MULTI_PEAK` is raised by ordinary wiggles near the top. Check how often it fires
  before using it as a quality rule.
- If the leading edge starts inside the noise gates the floor is too high. `NOISY_FLOOR` and `LOW_SNR`
  catch strong cases only.

## Two versions

`retrack_one` is the reference and is written to be read. `retrack` does the same with array
operations. The test compares them on 2760 echoes and six configurations, including ties, padding, bad
samples and peaks on the boundary, and requires that every flag appears at least once.
