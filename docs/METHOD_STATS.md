# How the numbers are defined

Code: `src/s6retrack/units.py`, `match.py`, `metrics.py`. All results are in centimetres of
one-way range. A failed estimate is NaN and is counted in every denominator.

## From gate to range

A gate is a two-way delay. The pulse travels down and back, so the range changes by half the
light distance:

    range = tracker_range + (c / 2) * spacing_s * (gate - ref_gate) + sum(sign * correction)

A later echo has a larger gate and a longer range. `range_from_gate` returns every term with its
sign, and corrections are added unless a sign of -1 is given explicitly.

**Limits.** Gate spacing, reference gate and the list of corrections are product facts. The code
refuses to run until they carry a citation. Range and altitude are both about the same size, so a
size check cannot tell them apart. It does catch a sea-surface height, a value in km or mm, a
fill value, and float32 storage, which cannot hold a centimetre at this distance.

## Matching two record sets

Records a and b are the same echo if each is the other's only candidate and both checks pass:

    |t_b - t_a| <= time_tol    and    great_circle(a, b) <= distance_tol

Time finds the partner and position confirms it. If a clock is off by exactly one sample, times
agree perfectly and only the position shows the error. Tolerances of half a step or more could let
that through, so they are refused. When two partners are possible, none is chosen, even if one is
nearer. Each record ends with exactly one status: matched, no candidate, position rejected,
ambiguous, duplicate time, or invalid.

**Limits.** If time and position in one file are both shifted by the same record, the two checks
agree and the slip is invisible. Only a comparison of the measured quantities can show that.
Float64 seconds since 2000 step by about 0.12 us, so smaller residuals mean nothing. The result
reports this resolution.

## Bias, spread and large errors

For the differences d of the valid echoes:

    median       = median(d)
    robust spread = 1.4826 * median(|d - median(d)|)
    p95          = 95th percentile of |d|
    valid fraction = valid / attempted

The factor 1.4826 makes the spread equal the standard deviation for Gaussian data. A few wild
values barely move the spread, which is why p95 is reported with it. The median is not removed
before p95, so a constant offset counts as error there.

**Limits.** The first three describe only the echoes that worked. An estimator can improve all
three by failing on hard echoes, so they are never quoted without the valid fraction. Estimators
are compared on echoes where all of them succeeded (`common_valid`).

## Short-scale variability

Differences between neighbouring residuals r, only inside an uninterrupted run and only between
valid echoes:

    first  = robust spread of (r[i+1] - r[i]) / sqrt(2)
    second = robust spread of (r[i+2] - 2 r[i+1] + r[i]) / sqrt(6)

**This is not instrument noise.** The divisors are right only if errors are independent from echo
to echo, and they are not:

- Waves and swell change the real surface and the echo shape at this scale. That is ocean, not
  noise.
- Neighbouring echoes are correlated. With lag-1 correlation r1, the first-difference value is
  `sigma * sqrt(1 - r1)`, which is too low.
- Averaging neighbouring echoes anywhere in the processing adds correlation. It lowers this number
  without improving any single range.
- Noise that our estimate shares with the reference cancels in the residual and is never seen.

A straight trend changes neither form. A bending one raises the first more than the second. If the
two disagree, the errors are not independent and neither is a noise level.

## Correlation and effective sample size

With r_k the correlation of residuals k echoes apart, inside one pass:

    n_effective = n / (1 + 2 * sum((1 - k/n) * r_k)),  up to the first r_k <= 0

**Limits.** It is an estimate for the mean of one pass. If the correlation has not died out by the
largest lag, `converged` is false and the value is too large. It shows why echoes cannot be
counted as separate evidence. It is not used to build an interval.

## Differences between estimators, pass by pass

Each pass j gives one number, from echoes valid in both estimators:

    D_j = statistic(a in pass j) - statistic(b in pass j)

For a spread, negative D means a is more repeatable. Each pass has equal weight, however many
echoes it has. The code only accepts one number per pass here and refuses an array of echoes.

**Limits.** Passes are treated as independent. Passes close in time or on the same ground track
share weather and are less independent than that. The passes also have to represent the seas the
claim is about: resampling cannot add conditions that were never observed.

### Cluster bootstrap interval

Draw whole passes with replacement, average D, repeat, and take the middle 95 %:

    interval = [2.5th, 97.5th percentile] of mean(D*)

With few passes this interval is **too narrow**. How often a nominal 95 % interval contained the
true value on simulated passes:

| Passes | Pass offsets | Bootstrap coverage | Student t coverage | Repeats |
|---|---|---|---|---|
| 4 | gaussian | 79.8% | 95.2% | 4000 |
| 8 | gaussian | 88.2% | 94.8% | 4000 |
| 12 | gaussian | 91.1% | 95.0% | 4000 |
| 4 | skewed | 75.5% | 90.0% | 4000 |
| 8 | skewed | 85.1% | 90.9% | 4000 |
| 12 | skewed | 87.5% | 91.1% | 4000 |

`python -m s6retrack.metrics` prints this table in about 10 seconds. The seed is fixed and a test
fails if the table and the code disagree. Counting error is at most 0.7 points (one sigma).

How to read it:

- With 4 passes, a "95 %" interval misses about one time in five, or one in four if the passes are
  skewed. Do not use it to support a claim.
- With 8 passes it misses about one time in eight. With 12, about one in ten.
- The code warns below 10 passes. Passing 10 does not make the interval accurate.
- Student's t on the same pass values is closer to 95 % in every row. The comparison tool uses it
  (`student_t_interval`), with the sign-flip test beside it.

Simulation settings: 200 echoes per pass, echo noise 2 cm with lag-1 correlation 0.5, pass offsets
of standard deviation 1 cm, median per pass, 2000 resamples. "Skewed" is a centred exponential,
like one stormy pass among calm ones. Echo noise is kept small so that pass offsets dominate, as
they do when a pass has thousands of echoes. These are invented data, not mission results. Real
passes may be more skewed, and then coverage is lower.

### Sign-flip test

If a and b do not differ, each D_j is as likely to be negative as positive. Flip the signs in all
2^n ways:

    p = share of sign patterns with |mean| >= the observed |mean|

All patterns are counted up to 16 passes, so p is exact. Beyond that 100 000 random patterns are
used.

**Limits.** The smallest possible p is 2 / 2^n: 0.125 for 4 passes, 0.0625 for 5, 0.031 for 6. With
five passes or fewer, p < 0.05 cannot happen, so a large p there is not evidence of no difference.
The test assumes the differences are symmetric about zero when there is no effect.

### Leave one pass out

    range = [min, max] over j of mean(D without pass j)

It shows whether one pass carries the result, and `sign_changes` says whether removing one pass
flips it. It is not a confidence interval.

## Retention curve

Keep the echoes with the best quality scores and measure the error of what is left:

    retained fraction = echoes with score >= threshold / attempted echoes

Failed echoes cannot be kept, so the curve ends at the valid fraction and not at 1. Echoes with
equal scores are kept or dropped together, because a threshold cannot separate them.

The same fraction is given for each wave-height bin. If the rough bins empty much faster, the rule
is discarding rough seas, and the lower error comes from an easier ocean. Compare the error inside
each wave-height bin before crediting the rule.

**Limits.** A threshold picked from this curve looks better on these data than on new passes, so
choose it on development passes. The score must not use the difference it is judged on.

## Averaging along the track

Code: `src/s6retrack/averaging.py`, `experiment.py`, `bundle.py`.

Sea level is altitude minus range minus mean sea surface. Inside each window of W = 256 records
(about 78 km) a straight line is removed. The scatter for averages of n neighbours is the root mean
square of the block means that remain. It is given three ways, for the same quantity:

    unrelated neighbours   s^2 = g0 * (1/n - 2/W) / (1 - 2/W)
    with correlation       s^2 = [n g0 + 2 * sum_{k=1}^{n-1} (n - k) g_k] / n^2
    measured               s^2 = mean of (block mean)^2

g_k is the measured covariance of records k apart. The first line has 2/W in it because removing a
line also removes two degrees of freedom from the block means.

**What the correlation is.** Mostly the real sea, which is smooth over kilometres and the same in A
and B. It is not evidence that the noise of neighbouring echoes is correlated. That is tested
separately:

    ratio = (sA_n^2 - sB_n^2) / [(sA_1^2 - sB_1^2) * (1/n - 2/W) / (1 - 2/W)]

The shared sea cancels in the differences. A ratio of 1 means that the noise B removes averages down
like unrelated noise.

**Limits.**

- The gain in percent depends on W. A longer window lets in more real sea, which both share, and the
  percentage falls. The variance removed, in cm^2, does not have this problem and is reported too.
- Near n = W/4 the first two lines differ from the measured value by a few percent, and the
  comparison is meaningless near W/2. We stop at 32 records.
- For a fixed band, the shared sea cancels in the sign of (score B - score A). So correlation can
  shrink the margin and widen the interval, but it can hardly turn B into A. We say so instead of
  presenting it as a discovery.
- Different window lengths, tried on development passes, give different percentages. The rule in
  `PREREGISTRATION.md` fixes one before the held-out passes.
