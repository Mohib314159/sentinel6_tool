# Decisions

What, why, and what was rejected. Newest at the bottom.

## 2026-12-25: setup

- **The repo is `sentinel6_tool`, not `s6-retracking`.** The brief asks for a dedicated repo and this one was created for it. The package is `s6retrack`; the Render service is named `s6-retracking`.
- **Collections: G01, not F08.** NASA's catalogue lists both as available. G01 is the newer baseline, and its L1B and L2 collections are both marked ACTIVE. All passes in the study come from one baseline.
- **Gates are 0-based floats everywhere.** Any 1-based convention in a product document is converted once, where the file is read.
- **Two versions of the retracker.** A plain one-echo version that can be read line by line, and a fast array version. A test requires them to agree. This is also the "optimise one bottleneck, prove parity" item.
- **The site has no build step.** Plain HTML, CSS and JavaScript modules reading precomputed JSON. Rejected: a framework, because the site is one page and has to be fast on a phone.
- **Agents share one working tree with separate files.** Rejected: one git worktree per agent, because the files do not overlap and merging would cost more than it saves.
