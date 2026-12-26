# Decisions

What, why, and what was rejected. Newest at the bottom.

## 2026-12-25: setup

- **The repo is `sentinel6_tool`, not `s6-retracking`.** The brief asks for a dedicated repo and this one was created for it. The package is `s6retrack`; the Render service is named `s6-retracking`.
- **Collections: G01, not F08.** NASA's catalogue lists both as available. G01 is the newer baseline, and its L1B and L2 collections are both marked ACTIVE. All passes in the study come from one baseline.
- **Gates are 0-based floats everywhere.** Any 1-based convention in a product document is converted once, where the file is read.
- **Two versions of the retracker.** A plain one-echo version that can be read line by line, and a fast array version. A test requires them to agree. This is also the "optimise one bottleneck, prove parity" item.
- **The site has no build step.** Plain HTML, CSS and JavaScript modules reading precomputed JSON. Rejected: a framework, because the site is one page and has to be fast on a phone.
- **Agents share one working tree with separate files.** Rejected: one git worktree per agent, because the files do not overlap and merging would cost more than it saves.

## 2026-12-25: rehearsal on a real pair (baseline F06)

- **Rehearse Gate A on F06, repeat it on G01.** A matched L1B and L2 pair (cycle 38, pass 18, baseline F06) is public without a login, in the PySAMOSA test data. It proves the method on real echoes. It is an older baseline, so none of its numbers enter the study, and every convention below is checked again on a G01 file.
- **Range equation, confirmed on that pair:** `range = tracker_range_calibrated + c * epoch / 2`. L2 range minus this is 0.0000 cm with a robust spread of 0.0043 cm over 56,160 records, which is the rounding of values stored to 0.1 mm. Reversing the sign misses by 58 m. Adding `net_instr_cor_range_ocean` again misses by 4 m, so the corrections are already inside the tracker range. Run `scripts/check_range_closure.py`.
- **Reference gate is 256, counting from 0,** in the 512-sample echo. Source: the file's own comments, "sample ns/2 from 0" (L1B) and "sample 128, counting from 0" (L2, native 256 samples).
- **Gate spacing is 0.1897 m one way** (395 MHz clock, oversampling factor 2). The file states the resolution separately: about 0.468 m from the 320 MHz chirp. Neighbouring gates are therefore not independent.
- **L1B and L2 records line up one to one in this pair:** 63,361 records each, identical `l1b_record_counter`, times within 0.6 microseconds.
- **L1B and L2 tracker ranges differ by up to 1.4 mm** because each uses its own Doppler correction. The study uses one of them for both sides.
- **268 of 512 gates are exactly zero in the ocean echoes sampled** (gates 0 to 19 and 264 to 511). The noise estimate and the delay padding must stay inside gates 20 to 263. The mask is read from each echo, not assumed.

## 2026-12-25: statistics

- **Main interval: Student t on one value per pass.** Simulated coverage of a nominal 95% interval with 8 passes is 94.8% (Gaussian) and 90.9% (skewed) for Student t, against 88.2% and 85.1% for the pass bootstrap (`docs/METHOD_STATS.md`). The bootstrap is reported second. To be fixed in the pre-registration.
- **At least 8 test passes, not 4.** With five or fewer passes the sign-flip test cannot reach p < 0.05 whatever the data say. The brief's minimum of 4 is too few for the claim it wants to test.
- **Matching gets a third check.** If time and position in one file were both off by one record, matching could not see it. The L1B record counter and the tracker ranges are compared too.
- **`contracts.py` docstring no longer names `io.py`,** which does not exist. No type changed.
- **Each correction is added unless it is given a sign of -1 explicitly.** The rule lives in `units.py`.
- **This project has its own cloud environment, `sentinel6_tool`,** limited to NASA, EUMETSAT and Copernicus hosts and package registries, so the NASA token is not shared with other projects.

## 2026-12-25: Gate A on the study's own baseline (G01), cycle 38 pass 18

- **The range equation holds in G01.** L2 range minus (tracker + c * epoch / 2) is 0.0000 cm, robust spread 0.0043 cm, 56,150 records. Records match one to one: 63,361 each, same counters, times within 0.6 microseconds. Reference gate 256, spacing 0.1897 m and oversampling 2 are unchanged from F06.
- **G01 has two published ocean ranges.** `range_ocean` and a new `range_ocean_nr` from a numerical retracker. Both close to within rounding (0.01 cm at most for the second). On screened echoes of this pass the second is 1.53 cm shorter in the median, spread 0.65 cm. Which one is the comparator is fixed in the pre-registration, before the study runs. The gap between them also shows how far two official answers differ.
- **The number of blank gates varies.** Of 36,338 screened echoes, 35,944 have 268 blank gates, 209 have none (a different on-board mode, RAW instead of RMC) and the rest have up to 322. A fixed mask would be wrong, so each echo's own block is used. Whether RAW echoes stay in the study is decided in the pre-registration.
- **This pass is a development pass.** Its results have been looked at, so it can never be a test pass.
- **Gate spacing is tested separately.** The range equation cannot test it, because the published epoch is in seconds. Fitting the half-power crossing of 7,796 echoes against the epoch gives 1.2561 ns against 1.2658 ns in the file, 0.8% lower. That rules out a missed factor of 2 or a 320 MHz spacing. It does not explain the 0.8%; wave height varying along the pass is one candidate.

## 2026-12-25: retracker accepted

- **Smoothing does two different things, and they pull in opposite directions.** It lowers the peak, which moves the half-power crossing earlier. It can also erase an early bump so that a later peak is chosen, which moves the crossing later. On 3,000 rehearsal echoes (F06, untuned) the three-gate filter gave -0.17 gate from the first and +0.09 from the second; five gates gave -0.29 and +0.10. The study reports both parts, never only the total.
- **`peak_min_fraction` can decide the sign of the headline result,** so it is fixed in the pre-registration, and the study also reports what happens at other values.
- **Noise level is a mean, not a median.** A median floor would move when the filter changes and look like an effect of smoothing on range.
- **Filter outputs exist only where every sample under the kernel exists.** Rejected: rescaling at the edges, which moves a straight ramp by up to 0.55 gate.
- **`MULTI_PEAK` is a weak quality rule as it stands.** It fires on about half of ordinary ocean echoes. The quality rule needs a better score, chosen on development passes.
- **Checked by the lead:** the predicted -1/4 and -3/8 gate shifts on a triangular echo, recomputed without using the package.

## 2026-12-25: gate axis settled, gap to L2 explained, passes chosen

- **Range formula:** `range = tracker_range_calibrated + (gate - 256) * c / (2 * 790 MHz)`, gates from 0. Sources by section are in `docs/research/L1B_CONVENTIONS.md`.
- **Tested with no freedom left.** The product's simple OCOG retracker was recomputed from 63,240 raw echoes. A free fit gives reference gate 256.0000000 and 790.0000000 MHz, and no echo is more than 4e-7 gate away (`scripts/check_ocog.py`, written separately from the agent's version). This replaces the half-power fit above. Its 0.8% came from that method, not from the spacing.
- **Why the 50% crossing is shorter than L2.** The product's physical model puts its epoch at 84.22% of the peak, not 50% (sources in `docs/research/LITERATURE_AND_DESIGN.md`). A simple echo model with that level gives about -51 cm at 2.4 m wave height, and real F06 echoes gave the same. The gap grows with wave height by about 15 cm per metre. It is a definition difference and is reported as a curve, not corrected away.
- **Two official ranges:** `range_ocean_nr` has a known constant error of about -4 mm in this baseline (Product Notice v10C, section 5.4), so `range_ocean` is the main comparator.
- **Passes chosen before any of their echoes were opened,** from published wave heights only: `scripts/survey_passes.py`, `scripts/select_passes.py`, `data/selection/`. 8 development, 12 test, four half-years, no shared ground track. `scripts/fetch_passes.py` refuses to fetch test echoes until the pre-registration is committed.

## 2026-12-25: what the development passes decided

Eight development passes, 324,000 open-ocean echoes. These are tuning numbers, not results.

- **Peak rule: the highest peak is the main rule.** The brief's rule, the first peak above half of the highest, is kept as a second, equal arm. The choice was made on unsmoothed echoes only, so it cannot favour smoothing. From 1 m wave height upwards the highest peak gives fewer jumps in every band; at 6 to 8 m, 8% of echoes jump by more than 30 cm against 39%. Below 1 m the first-peak rule is better, and that is reported too.
- **Population is defined by place, not by the echo:** open ocean, 20 km from land, no sea ice. L2's own 20 Hz quality flag is an outlier filter on the L2 answer, so screening on it would flatter every comparison. It is used only where a difference from L2 is taken, and the result is repeated without it.
- **Wave height for binning is a running median over 21 records,** because a single L2 wave height shares its error with the range from the same echo. The wave-model height is the independent repeat.
- **Repeatability is measured without L2,** from neighbouring values of altitude minus range minus mean sea surface.
- **Quality rule: compare an echo's edge width with the median of its neighbours.** Chosen from nine scores. The obvious score, how far smoothing moves the answer, threw away far more rough-sea echoes and is kept as the counter-example. The best-scoring one used the range itself and was rejected as circular.
- **Rejected as a quality rule:** `MULTI_PEAK`, which flags nearly every rough-sea echo.
- An agent's file search opened one L2 file outside the study (cycle 118 pass 57, counts only). It is not a study pass.

## 2026-12-25: the brief changed

- **New question, same data.** The first brief led to a study of quality rules. The author's intended brief asks for a tool that compares two configurations at a fixed averaging distance and asks whether correlation changes the choice. Carried over unchanged: download, checksums, range formula, matching, retracker, delay test, pass selection. Dropped: the quality-score study and the technical note.
- **Same repository.** The brief asks for a separate `s6-performance` repository. The author chose to stay here because the website is already connected to it, and this repository is already separate from Otherwise.
- **Highest peak stays the main rule,** the brief's "first credible peak" being the one that must pass the noise test. Taking the first peak above half height is kept as its own comparison (`config/first_peak.toml`), because on development passes it mistakes early bumps for the edge in rough seas, and smoothing then looks better than it is.
- **Scatter is the standard deviation of block averages of altitude minus range minus mean sea surface,** in windows of 256 records with a straight line removed. It is shown three ways for the same quantity: neighbours unrelated, with measured correlation, and measured directly. Because a line was removed, the first uses `(1/n - 2/W) / (1 - 2/W)` instead of `1/n`; without that the three would not describe the same thing.
- **A rule against long disturbances was added.** See `docs/FAILURE.md`.
- **An upper limit on the local spread was added.** One icy window in the Labrador Sea (pass 056/091) scatters so much that five spreads exclude nothing. The neighbourhood must now scatter by less than 30 cm in the published sea level. The largest spread in windows used on development passes was 24.5 cm, so the number was tuned there.
- **The shift is charged to B only after one constant is removed.** A constant can be calibrated out. The part that varies with sea state cannot, without a further correction.
- **No threshold for "worth it".** An early draft had one (5% gain). It was dropped because the development value sat right on it, so the answer would have been decided by the threshold.

## 2026-12-25: after an independent review of the method, before any held-out echo

A separate reviewer re-derived the averaging, reran 10 variants on the development passes and tried to break the claims. The arithmetic held. These changed:

- **"Correlation" mostly means the shared sea.** The gain shrinks with averaging because A and B see the same ocean, not because neighbouring noise is correlated. The second primary number is now the variance B removes, divided by what unrelated noise predicts, tested against 1. The old one tested something that could only come out one way.
- **"Changes the choice" means A against B.** One clear and one unclear answer used to count as a change. It is now called undecided.
- **Only 16 records decides.** The other lengths are exploratory. At 32 records the answer depends on the window length.
- **The leftover shift is a cost of switching, not an error of B.** A has its own sea-state shift. The score without the charge is reported beside it.
- **The reason for the shift.** Our first explanation, speckle alone, was wrong in calm seas. Averages of 64 aligned echoes still show most of the shift there, because calm-sea echoes have a sharp peak that smoothing lowers. In rough seas most of the shift goes away with the speckle. The tool now measures this on every run (`stacking.py`).
- **Simulated errors are split** into the part that exists without noise (half power is not the epoch) and the part caused by noise. Before, the first part made A look better for the wrong reason. A sharp-peaked echo was added.
- **`main` is the only headline.** `first_peak` reverses the choice on development passes and must be shown beside it.

## 2026-12-26: the author's review of the rules, still before any held-out echo

The author reviewed the draft rules and the code and asked for eight points to be checked and challenged. The held-out echoes had not been downloaded. Numbers are from development passes (`scripts/check_method_review.py`), so they are tuning numbers, not results. Derivations are in `docs/METHOD_STATS.md`.

- **The scaling ratio does not name a cause.** Our text said that a ratio below 1 shows correlated noise. That was wrong twice: coupling between the sea and B minus A moves it too, and correlated noise pushes it above 1. The number stays, with neutral wording, a simulated counterexample, and a second ratio for B minus A that hardly reacts to the sea.
- **It is now tested as a difference in cm squared, not as a ratio.** Same null hypothesis, no denominator, no pass lost. The ratio is printed as ratio of the means with Fieller's interval, or as "not defined".
- **Eligibility bug fixed.** `decide` took a pass if it had 3 windows in every primary band and never looked at the 300 echoes. Both are now required in one place and the reason is printed. It changed nothing on development passes, where the smallest primary band has 2,909 common echoes and 12 windows.
- **The offset is fixed on development passes,** one per comparison, inside the settings and their fingerprint (`s6retrack calibrate`). The tool refuses an offset that belongs to other settings. The refitted offset is printed beside it and does not decide.
- **Only Holm's test confirms.** The headline used plain 95% intervals. It now follows the corrected p-values, in `main` only. The choice is a separate rule and is never called significant.
- **Missing values enter the predictions exactly.** With a fixed n the predicted scatter was 0.8% too low.
- **The score takes scatter and shift from the same windows.** Not from identical echoes: the shift averages every common echo in the windows, the measured scatter leaves out blocks with fewer than 12 of 16. That concerns 0.08% of the echoes and at most 0.0015 cm in `main`. The author asked for this to be said exactly; the calculation is unchanged. Using the windows is slightly less kind to B (-0.0905 instead of -0.0931 cm in `main`). The growth of the shift keeps single echoes in their own band, because it is a statement about wave height.
- **All four comparisons stay,** including the one that reverses the choice.
- **The tool now refuses held-out passes if code, settings or pass list have uncommitted changes.**
- None of this changed a choice on development passes: B in `main`, `five_gate` and `edge_fit`, A in `first_peak`.
- **Approved.** The author approved the rules after that clarification. `docs/PREREGISTRATION.md` is committed and pushed before any held-out echo is downloaded.

## 2026-12-26: the held-out run

- **Order of events.** Rules, code and settings pushed as `72a83929ce9d515d5b8f49427d0055ccbb7f3123` at 01:15:50 UTC. The 24 held-out files were downloaded from 01:15:58 to 01:16:18 UTC and all matched NASA's checksums. The four comparisons ran once after that.
- **Run twice, same result.** The first run was stamped as modified, because its output folder lay untracked inside the repository. Code, settings and pass list were unchanged. To have a clean stamp we ran again from a fresh clone of the commit with its own installation. All four `content_sha256` are equal. The second copy is published.
- **Nothing in the method changed after the results.** Changed afterwards, for display only: the page names the passes left out and why, states the choice at the other averaging lengths, links to the rules at the locked commit, and long answers wrap on phones.
- **The choice at 32 records is on the first screen.** It is exploratory, but `main` has no clear winner there, and a reader should not have to look for that.
- **A gap in our rules, found afterwards by an independent recalculation.** The written rules leave out details that the code decides: where the windows start after a time gap, which echoes count as neighbours, how their spread is measured, extra product flags, and a few smaller ones (ten in all). The conclusions do not depend on them. The rules stay as they were and the list with the size of each effect is in `docs/RESULTS.md`.
