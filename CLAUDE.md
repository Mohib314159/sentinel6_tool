# Project rules

- Read PLAN.md, then DECISIONS.md. The study question and definitions live in docs/PREREGISTRATION.md once it is committed.
- src/s6retrack/contracts.py holds the shared types and sign conventions. Change it only with an entry in DECISIONS.md.
- Every physical convention carries a citation (document, section) or a NetCDF attribute. If neither exists it is UNRESOLVED, and code that needs it must refuse to run.
- No invented numbers, field names or results anywhere, including the site and commit messages. Published tables are generated from a run file, never typed.
- Never look at test-pass results before the pre-registration commit. Tune on development passes only.
- Failures stay in the denominator.
- The website shows result folders made by `s6retrack compare` and computes nothing. Results from development passes are never published.
- Keep observed, injected-delay and simulated evidence visibly apart.
- Mission NetCDF files and credentials are never committed.
- Architect work (physics, statistics, exclusions, claims) runs on Opus. Well-specified work goes to the `grunt` agent on Sonnet and is reviewed before it is accepted.
- Agents own separate files and do not commit. The lead reviews, runs the tests and commits.
- Independent work, not an ESA, EUMETSAT or NASA product. Never describe it as mission validation or a Sentinel-6 Next Generation model.
