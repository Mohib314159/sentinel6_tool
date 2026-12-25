# Plan

**Question.** As waves get higher, does smoothing a radar echo make a simple range estimate more repeatable, and does it shift the answer? Can a quality rule remove large errors without just throwing away rough seas?

**Data.** Sentinel-6A Poseidon-4 HR, baseline G01: L1B echoes (`10.5067/S6AP4-1BHNTR-G01`) and the matching L2 ocean product (`10.5067/S6AP4-2HSNTR-G01`).

## How the work is split

Speed comes from running in parallel everything that does not depend on real data, and from never letting two agents edit the same file. Correctness comes from four gates that nothing skips.

| Wave | What | Who | Needs |
|---|---|---|---|
| 0 | Scaffold, shared types, signs, deploy config | lead | nothing |
| 1 | Research: L1B conventions, L2 conventions, prior art and design, access and licence | 3 Opus, 1 Sonnet | nothing |
| 1 | Build on analytic signals: retracker, delay engine, matching with metrics, download with schema report | 3 Opus, 1 Sonnet | wave 0 |
| **Gate A** | **One matched pair, one echo, gate to metres, every term cited** | lead, then a red team | NASA login, wave 1 |
| 2 | Pre-registration, pass selection, development and test split | lead, then a red team | Gate A |
| **Gate B** | **Pre-registration committed before any test pass is opened** | author signs off | wave 2 |
| 3 | Study on real passes, delay recovery on real echoes, timing | lead, one process per pass | Gate B |
| **Gate C** | **Red team attacks physics, statistics and code, each separately** | 3 Opus, read only | wave 3 |
| 4 | Site, technical note, walkthrough, questions, CV bullets, evidence log | 1 Opus, 2 Sonnet | Gate C |
| **Gate D** | **Every number on the site and in the note traced to the run file** | 1 Opus, read only | wave 4 |

## File ownership

| Files | Owner |
|---|---|
| `contracts.py`, `config/`, `docs/PREREGISTRATION.md`, `DECISIONS.md` | lead only |
| `retrack.py`, `filters.py` and their tests | retracker agent |
| `delay.py`, `synthetic.py` and their tests | delay agent |
| `units.py`, `match.py`, `metrics.py` and their tests | matching agent |
| `download.py`, `schema.py`, `provenance.py`, `cli.py` and their tests | data agent (Sonnet) |
| `docs/research/*` | one file per research agent |
| `site/` | site agent, after Gate C |

## If absolute range does not close

If the L1B and L2 ranges cannot be reconciled from documented terms, the study drops absolute comparison and reports only paired differences from the same echo, where every shared term cancels. The gap is reported. It is not fitted away.

## If time runs short

Validated units and matched data, then the paired comparison, then delay recovery, then defensible results, then site polish.
