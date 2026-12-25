# Evidence log

Three separate lists. An item moves out of "unchecked" only when someone names the check that was done.

## Author's own work

- The brief: study question, methods required, what must not be claimed (2026-12-25).

## Assisted (written by Claude, to be read and defended by the author)

| Date | Item | Checked by author |
|---|---|---|
| 2026-12-25 | Scaffold, `contracts.py`, PLAN.md, DECISIONS.md | no |
| 2026-12-25 | Source research in `docs/research/` | no |
| 2026-12-25 | `download.py`, `schema.py`, `provenance.py`, `cli.py` and tests. Offline tests only: no real NASA download tried yet | no |
| 2026-12-25 | `check_range_closure.py`, `first_echo.py`, `inventory.py`, F06 file listings, first echo figure | no |
| 2026-12-25 | `units.py`, `match.py`, `metrics.py`, `docs/METHOD_STATS.md`. Simulated and hand-computed tests only | no |

## Unchecked assumptions

| Assumption | What would settle it |
|---|---|
| Reference gate, gate spacing and oversampling: confirmed in an F06 file, not yet in G01 | The same attributes in a G01 file |
| Which corrections are already inside the L1B tracker range and the L2 range | Confirmed on an F06 pair. Repeat `check_range_closure.py` on G01 |
| L1B and L2 20 Hz records share time tags | Confirmed on an F06 pair (0.6 microseconds at most). Repeat on G01 |
| Which gates are safe for the noise estimate | Product documentation, then development passes |
| The 50% crossing is 55.8 cm nearer than L2 on the first echo. Expected in direction, not yet explained in size | A cited account of where the L2 epoch sits on a SAR leading edge, and the same difference against wave height |
| Plausibility limits in `units.py` (for example range 1000 to 2000 km) are our own, uncited. They only reject inputs | Compare with documented limits in the product specification |
