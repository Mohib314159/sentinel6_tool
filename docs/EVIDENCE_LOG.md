# Evidence log

Three separate lists. An item moves out of "unchecked" only when someone names the check that was done.

## Author's own work

- The brief: study question, methods required, what must not be claimed (2026-12-25).

## Assisted (written by Claude, to be read and defended by the author)

| Date | Item | Checked by author |
|---|---|---|
| 2026-12-25 | Scaffold, `contracts.py`, PLAN.md, DECISIONS.md | no |
| 2026-12-25 | Source research in `docs/research/` | no |
| 2026-12-25 | `download.py`, `schema.py`, `provenance.py`, `cli.py` and tests. Two real NASA files downloaded and matched to NASA's checksums | no |
| 2026-12-25 | `check_range_closure.py`, `first_echo.py`, `inventory.py`, F06 file listings, first echo figure | no |
| 2026-12-25 | `units.py`, `match.py`, `metrics.py`, `docs/METHOD_STATS.md`. Simulated and hand-computed tests only | no |
| 2026-12-25 | G01 file listings, first G01 echo, G01 range check | no |
| 2026-12-25 | `filters.py`, `retrack.py`, `docs/METHOD_RETRACKER.md` | no |
| 2026-12-25 | `docs/research/L1B_CONVENTIONS.md`, `check_ocog.py`, pass survey and selection | no |
| 2026-12-25 | `delay.py`, `synthetic.py`, `passes.py`, `docs/METHOD_DELAY.md`, `docs/research/L2_CONVENTIONS.md`, `docs/research/LITERATURE_AND_DESIGN.md` | no |
| 2026-12-25 | `averaging.py`, `estimators.py`, `experiment.py`, `recovery.py`, `simulated.py`, `stacking.py`, `bundle.py`, `config/`, `bench.py` | no |
| 2026-12-25 | `docs/PREREGISTRATION_DRAFT.md`, `docs/SOURCES.md`, `docs/FAILURE.md` | no |
| 2026-12-26 | Changes after the author's review: `averaging.py`, `metrics.ratio_of_means`, `simulated.scaling_test`, `bundle.decide`, `config.py`, `check_method_review.py`, `docs/PREREGISTRATION_DRAFT.md`. The author raised the eight points; the changes themselves are not yet checked | no |

## Checked, and how

| Claim | Check |
|---|---|
| Gate spacing 1.2658 ns (0.1897 m one way), later gate means longer range | File attributes, and independently from 7,796 G01 echoes: 1.2561 ns, 0.8% lower (`check_gate_spacing.py`) |
| Reference gate 256 from 0, 790 MHz, sign | OCOG recomputed from 63,240 G01 echoes, twice, by separate code (`check_ocog.py`): within 4e-7 gate |
| L2 range = tracker + c * epoch / 2 | 56,150 G01 records, to rounding (`check_range_closure.py`). This uses the epoch in seconds, so it does not test the gate spacing |
| Tracker range already contains the instrument corrections | Adding them again misses by 4 m on a G01 pair |
| The same gate axis on all 8 development passes | `passes.load_pass` repeats the OCOG, tracker and closure checks on every file and refuses a file that fails |
| L1B and L2 records share time tags | 63,361 of 63,361 on one G01 pair, within 0.6 microseconds |
| The averaging formulas | Compared with directly averaged blocks on every run; re-derived by a separate reviewer; simulated tracks with a known answer |
| The outlier rules do not favour B | Reviewer: A and B keep the same number of echoes within 5 per band; without the published-range rule the gain hardly changes |
| Part of the shift is echo shape, part is speckle | Averages of 64 aligned echoes, first by the reviewer and then by separate code in `stacking.py` |
| Predictions with missing values | Against covariance matrices written out for windows with gaps, to 12 digits (`tests/test_averaging.py`) |
| The scaling ratio cannot name a cause | Exact covariances and random tracks with a known cause (`simulated.scaling_test`, `tests/test_simulated.py`) |
| Ratio interval | Holds exactly the ratios that a t test accepts (`tests/test_metrics.py`) |
| 300 echoes and 3 windows are both enforced | Tests in which only one of the two fails (`tests/test_bundle.py`) |
| The fixed offset never sees a held-out pass | `calibrate` asks for development passes only (`tests/test_bundle.py`) |
| Two clean runs agree | `content_sha256` identical on development passes |
| The fast retracker equals the plain one | 1000 real echoes, identical flags and gates (`docs/BENCHMARK.json`) |

## Unchecked assumptions

| Assumption | What would settle it |
|---|---|
| Which gates are safe for the noise estimate | Product documentation, then development passes |
| The gap between the 50% crossing and L2 follows from the 84.22% level of the product's model. Matches a simple echo model on F06 | The same curve on G01 development passes |
| Plausibility limits in `units.py` (for example range 1000 to 2000 km) are our own, uncited. They only reject inputs | Compare with documented limits in the product specification |
| The wave-height term in the synthetic echo's edge width has no citation yet | A source for the relation, or drop the claim |
