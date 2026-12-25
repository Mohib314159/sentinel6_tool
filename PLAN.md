# Plan

**The decision.** At a fixed averaging distance along the track, does light smoothing of each echo improve range precision without a shift that depends on sea state? Does allowing for correlation between neighbouring echoes change which option you would pick?

**A** is the half-power crossing on the original echo. **B** is the same after a [1,2,1]/4 filter across range gates. Same echoes, same rules. A negative or unclear answer is a result.

This replaces an earlier, broader plan. The data path, the range formula, the retracker, matching, delay test and pass selection carried over. The quality-score study did not.

## How the tool is laid out

| Step | Module |
|---|---|
| Download, checksums, manifest | `download.py`, `provenance.py`, `schema.py` |
| Read and match one pass, refuse a file that breaks a convention | `passes.py`, `match.py`, `units.py` |
| Smooth an echo, find the crossing | `filters.py`, `retrack.py`, `estimators.py` (plug-in point) |
| Run A and B on one pass | `experiment.py` |
| Averaging and correlation | `averaging.py` |
| Known delays on real echoes, simulated echoes and tracks | `recovery.py`, `delay.py`, `simulated.py`, `synthetic.py` |
| Intervals over passes, decision, result folder | `metrics.py`, `bundle.py`, `plots.py` |
| Settings | `config/*.toml` |
| Website, shows result folders and computes nothing | `site/` |

One command makes one result folder: `uv run s6retrack compare config/main.toml`.

## Order of work

1. Units and data path on one real pair. Done.
2. Tune on 8 development passes only. Done.
3. Independent review of method and code, before anything is frozen.
4. Freeze settings and decision rule in `docs/PREREGISTRATION.md` and commit. The test echoes cannot be downloaded or run before that.
5. One run on 12 held-out passes.
6. Website, walkthrough, questions, and a trace of every published number to the result folder.

## If something is blocked

Correct data and units first, then paired real comparisons, known-delay recovery, covariance and held-out passes, then extra estimators and polish.
