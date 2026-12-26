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

Code: `src/s6retrack/averaging.py`, `experiment.py`, `bundle.py`. Development numbers below come from
`python scripts/check_method_review.py config/main.toml`. They were used for tuning and are not results.

Sea level is altitude minus range minus mean sea surface. Inside each window of W = 256 records
(about 78 km) a straight line is removed. The scatter for averages of n neighbours is the root mean
square of the block means that remain. It is given three ways, for the same quantity:

    unrelated neighbours   s^2 = g0 * K
    with correlation       s^2 = sum over k < n of w_k g_k
    measured               s^2 = mean of (block mean)^2

g_k is the measured covariance of records k apart. For complete blocks, K is close to
(1/n - 2/W) / (1 - 2/W) and the second line is the usual [n g0 + 2 sum (n - k) g_k] / n^2.

### Blocks with missing values

A block of 16 counts with 12 or more values, so a fixed n is not quite right. With N values in the
window at centred positions t, S = sum of t^2, and a block of c values with mean position b, a
fitted line leaves

    variance of the block mean = g0' * (1/c - 1/N - b^2/S)
    mean variance of one value = g0' * (N - 2) / N

K is the ratio of the two, averaged over the blocks really used. The weights w_k count the pairs that
are really there: w_0 = mean of 1/c, w_k = mean of 2 p_k / c^2 with p_k pairs at lag k. Both are
checked against covariance matrices written out for windows with gaps.

On development passes blocks are 98.6% full and the variance for unrelated neighbours is 1.6% higher
than with a fixed n, which is 0.8% in scatter. In the gain predicted for unrelated neighbours, K
cancels exactly, because A and B use the same echoes. It does not cancel in the scores and in the
scaling below.

### What the correlation is

Mostly what A and B share, above all the real sea, which is smooth over kilometres. It is not
evidence that the noise of neighbouring echoes is correlated.

### Does the removed variance average down like unrelated noise?

Let A = S + a and B = S + b, with S the sea and a, b the errors. A bar is a block mean, D = B - A =
b - a. Then

    var(A) - var(B)             = var(a) - var(b) - 2 cov(S, D)
    var(A bar) - var(B bar)     = var(a bar) - var(b bar) - 2 cov(S bar, D bar)

The variance of S cancels. The covariance of S with D does not, unless it is zero. Let h_k be the
autocovariance of A minus that of B at lag k:

    h_k = [c_a(k) - c_b(k)] - [cov(S_i, D_i+k) + cov(D_i, S_i+k)]

    excess = [var(A bar) - var(B bar)] - K * [var(A) - var(B)]
           = sum over k >= 1 of w_k h_k        (up to the removed line)
    ratio  = 1 + excess / (K * [var(A) - var(B)])

So the test of excess = 0 asks one thing: does this weighted sum over lags vanish? To read more into
it one needs assumptions:

1. S and D are uncorrelated at every lag. Then only c_a - c_b is left.
2. What B removes, r = a - b, is a separate piece of noise, uncorrelated with b. Then c_a - c_b = c_r.

Only with both does the ratio speak about the removed noise. Even then **positive correlation puts it
above 1**. An earlier version of these notes said that a ratio below 1 shows correlated noise. That
was wrong in the cause and in the direction.

Neither assumption can be taken for granted here:

- Assumption 2 fails on development passes. It implies var(A bar) - var(B bar) = var(D bar). We
  measure 0.73 cm^2 against 0.23 cm^2.
- Assumption 1 is doubtful. The shift D changes with wave height, and wave height and sea level can
  both change inside a window. The part of the removed variance that follows the published wave
  height is -0.025 cm^2 (-0.045 to -0.005) in `main` and +0.76 cm^2 (+0.35 to +1.18) in `first_peak`.
  With wave height from the wave model it is 0.000 and +0.12 cm^2. The published height shares its
  echo with the range, so it is no clean witness either.

**Counterexample** (`simulated.scaling_test`, exact covariances, n = 16, W = 256). All errors are
unrelated from echo to echo, and B shows 2% more of every sea-level change than A. The ratio is 0.72.
With related noise (0.3 between neighbours) and no coupling it is 1.78. With both, and a coupling of
5.6%, it is exactly 1.

**A second look that hardly reacts to the sea.** var(D bar) against K var(D). S drops out of D
exactly. If B follows the sea with a factor 1 + d, only d^2 var(S) is left. In the counterexample
this ratio is 1.00, and 1.80 in the case that cancels. It describes B minus A, not the noise of A or
of B.

**Wording.** Excess different from zero: the removed variance does not average down like unrelated
noise, cause not identified. Not different: no departure found. On development passes the interval is
-0.095 to +0.030 cm^2 around a removed variance of 0.73 cm^2, so departures under roughly a tenth
could not have been seen.

### Why a difference is tested and not the ratio

The ratio has no meaning when the variance removed from single echoes is near zero or negative, which
happens if B does not help. The mean of ratios can then be anything, and leaving such passes out would
choose the answer. The excess has the same null hypothesis, no denominator, and exists for every pass.

The ratio is still printed: ratio of the means over passes, with Fieller's interval, the set of all r
for which mean(top - r * bottom) is not clearly different from zero. If the bottom is not clearly
above zero that set is not a finite interval, and the ratio is printed as not defined, next to both
variances.

### Two offsets, two questions

The leftover shift is x - c, with x the mean shift in one band of one pass and c the offset.

- **Fixed c, from development passes.** The score estimates the cost of switching on a new pass with
  the offset one would really have. Passes stay independent, because nothing is fitted to them. The
  interval holds for this c. It does not include that c was estimated.
- **c refitted on the scored passes.** The mean of (x - c)^2 is var(x) + (mean(x) - c)^2, and
  refitting sets the second part to zero. It answers how good B could look with perfect calibration.
  It uses the scores twice and ties the passes together through one shared estimate.

On development passes both are equal by construction. Leaving each pass out of its own offset changes
the score in `main` from -0.0905 to -0.0904 cm, so eight passes pin the offset well enough here.

### Which echoes stand for a band

Averages need 256 records in a row, so a window goes to the band of its median wave height. On
development passes 89% of its echoes lie in that band. The score adds scatter and shift as if they
belonged to the same averages, so both come from the same windows. With the shift taken from single
echoes of the band instead, the score in `main` is -0.0931 instead of -0.0905 cm. No choice changes
in any comparison.

Same windows does not mean identical echoes:

- the **shift** is the mean of B minus A over every common echo in the qualifying windows, each echo
  with equal weight;
- the **measured scatter** uses only blocks with at least 12 of 16 values, each block with equal
  weight. Echoes in emptier blocks count in the shift, in the straight line and in the single-echo
  variance, but not in the scatter of the averages.

On development passes, in the four primary bands of `main`, 28 of 16,736 blocks are left out. They
hold 218 of 263,791 common echoes (0.08%). Leaving these out of the shift as well would move no band
of any pass by more than 0.0015 cm (0.008 cm in `first_peak`). The method keeps them in.

The growth of the shift from calm to rough seas is a statement about wave height, so it uses single
echoes, each in its own band. That also keeps the echoes outside complete windows.

One consequence for eligibility: a window can sit in a band that holds few of its echoes, so 3 windows
do not guarantee 300 echoes. Both are required.

### When can correlation change the choice?

In one band, B wins if (leftover shift)^2 < var(A bar) - var(B bar). For unrelated neighbours the right
side is K [var(A) - var(B)], with correlation it is that plus the excess. So the choice can turn only if
the squared leftover shift lies between the two. The variance of the shared sea is in neither. It can
shrink the margin and widen the interval, but not turn the sign.

### Limits

- The gain in percent depends on W. A longer window lets in more real sea, which both share, and the
  percentage falls. The variance removed, in cm^2, does not have this problem and is reported too.
- g_k is measured after the line was removed, so the second line is slightly low for long blocks. We
  stop at 32 records. The comparison is meaningless near W/2.
- Different window lengths, tried on development passes, give different percentages. The rules fix one
  before the held-out passes.
