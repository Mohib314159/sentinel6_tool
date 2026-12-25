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

## Checked, and how

| Claim | Check |
|---|---|
| Gate spacing 1.2658 ns (0.1897 m one way), later gate means longer range | File attributes, and independently from 7,796 G01 echoes: 1.2561 ns, 0.8% lower (`check_gate_spacing.py`) |
| Reference gate 256, counting from 0 | File comments in L1B and L2 only. The echoes agree to within a few gates, which is not a precise test |
| L2 range = tracker + c * epoch / 2 | 56,150 G01 records, to rounding (`check_range_closure.py`). This uses the epoch in seconds, so it does not test the gate spacing |
| Tracker range already contains the instrument corrections | Adding them again misses by 4 m on a G01 pair |
| L1B and L2 records share time tags | 63,361 of 63,361 on one G01 pair, within 0.6 microseconds |

## Unchecked assumptions

| Assumption | What would settle it |
|---|---|
| Which gates are safe for the noise estimate | Product documentation, then development passes |
| The 50% crossing is 55.8 cm (F06) and 56.6 cm (G01) nearer than L2, on one echo each. Expected in direction, not yet explained in size | A cited account of where the L2 epoch sits on a SAR leading edge, and the same difference against wave height |
| Plausibility limits in `units.py` (for example range 1000 to 2000 km) are our own, uncited. They only reject inputs | Compare with documented limits in the product specification |
