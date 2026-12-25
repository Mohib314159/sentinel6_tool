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

## Unchecked assumptions

| Assumption | What would settle it |
|---|---|
| Reference gate, gate spacing and oversampling of the G01 HR echo | Product specification section plus attributes in a real file |
| Which corrections are already inside the L1B tracker range and the L2 range | Same, plus the residual on one matched pair |
| L1B and L2 20 Hz records share time tags | Matching residuals on one pair |
| Which gates are safe for the noise estimate | Product documentation, then development passes |
