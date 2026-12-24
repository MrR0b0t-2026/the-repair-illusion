# Changelog

## v2.0 — revision (2026-12)

Revision prepared after the decision on TSE-2026-11-1225 (24 December 2026).

- Added citation and discussion of the concurrent study *Stuck on Red? Understanding GitHub
  Actions Failing Streaks* (arXiv:2610.41863): Introduction, a new Related Work subsection
  "Failure Streaks", and the RQ1/RQ2 results, with an explicit comparison of numbers.
- Reworded the contribution claims: the streak characterization is now presented as a
  replication and extension; the causal identification remains the novel contribution.
- Manuscript source added under `manuscript/`.

## v1.0 — submission snapshot (2026-11-08)

State of the package submitted to IEEE Transactions on Software Engineering on 8 November 2026
(original log TSE-2026-11-1225), later deposited at IEEE DataPort (DOI 10.21227/b7fg-db79).

- `data/`: 14 files (panel, run events, change timeline, matched samples, result tables).
- `scripts/`: 18 files including `analyze_v04.py`, the analysis entry point.
- `figures/`: Figures 1–5 as PDF.
- `paper.pdf`: author preprint as submitted.

The pipeline was written and run between 6 and 8 November 2026; the file timestamps inside the
`v1.0-submission` tag reflect that. The git repository itself was initialised from the submitted
snapshot on 24 December 2026, so changes made before that date are not recorded as commits.
