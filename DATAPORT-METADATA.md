# IEEE DataPort submission metadata

## Title (recommended)

**GitHub Actions CI Failure Streaks and Workflow Change Events: Derived Panel, Matched Samples, and Analysis Code**

Alternative titles, if the deposit should foreground the paper rather than the data:

1. *Replication Data for "The Repair Illusion: Selection and Heterogeneity in the Effect of CI
   Configuration Changes"*
2. *CI Failure Streak Panel and Matched Pseudo-Event Dataset for GitHub Actions (2026)*

The recommended title puts the searchable terms (GitHub Actions, CI failure, workflow change,
panel) first; DataPort indexes the title and keywords, and "replication data for X" is a poor
search target.

---

## Description (paste into the DataPort form)

This package contains the derived data and analysis code behind the study *The Repair Illusion:
Selection and Heterogeneity in the Effect of CI Configuration Changes* (submitted to IEEE
Transactions on Software Engineering).

It is built from GHARuns (DOI 10.5281/zenodo.23458821, CC BY 4.0), a public snapshot of
130,338,516 GitHub Actions workflow runs from 47,010 repositories over 238 days (1 February to
26 September 2026). The package provides:

1. **A workflow-level panel** (220,636 workflows) with run counts, failure rates, streak counts,
   streak lengths and durations, and a chronic-workflow flag.
2. **Run-level records** for the 1,006 event-sample workflows that have a usable commit history,
   with the hours elapsed since each workflow's most recent change.
3. **A change timeline** of 15,182 commits that touched workflow files, classified as substantive
   or cosmetic and as workflow-only or mixed.
4. **Matched and unmatched pseudo-event samples** (617 matched pairs, 372 workflow-only pairs,
   2,018 paired events, 838 unmatched windows) used to estimate the effect of a configuration
   change on the subsequent failure rate.
5. **All result tables and the analysis script** that reproduce every number and figure in the
   paper.

The data support research on CI failure persistence, cost attribution, regression to the mean in
observational software engineering, and the design of matched counterfactuals for change-impact
studies. Raw GHARuns files are not redistributed here; they should be obtained from their own DOI.

---

## Keywords

continuous integration; GitHub Actions; CI failure; workflow configuration; empirical software
engineering; mining software repositories; causal inference; regression to the mean; replication
package

## Category

Computer Science / Software Engineering

## Related publication

Yuanzhi Huo, Chuanhao Wei, Bin Wu, and Sicong You. *The Repair Illusion: Selection and
Heterogeneity in the Effect of CI Configuration Changes.* Manuscript submitted to IEEE
Transactions on Software Engineering, 2026.

## Funding (funder field)

The form searches the Crossref Funder Registry and accepts only a selected entry.

| Form field | Value |
|---|---|
| Funder 1 | China National Tobacco Corporation — `10.13039/501100008862` (registry id 501100008862) |
| Grant Number 1 | `BWLY202503` |
| Funder 2 | Henan Provincial Science and Technology Research Project — `10.13039/501100017700` (registry id 501100017700) |
| Grant Number 1 | `262102210008` |

Funder 1 is the parent body: Luoyang Cigarette Factory, China Tobacco Henan Industrial Co., Ltd.
has no registry entry, and the grant is administered within the China National Tobacco
Corporation group. Funder 2's registry alt-name is `河南省科技攻关项目` (Henan Provincial Science
and Technology Tackling Program), which matches the grant.

## Licence

- Data (`data/`): CC BY 4.0
- Code (`scripts/`): MIT

## Files in this deposit

| File | Size | Content |
|---|---|---|
| `README.md` | 9 KB | column dictionary, provenance, reproduction steps |
| `DATAPORT-METADATA.md` | 3 KB | this file |
| `LICENSE-DATA.txt`, `LICENSE-CODE.txt` | 2 KB | licences |
| `paper.pdf` | 350 KB | author preprint of the companion paper |
| `data/` (14 files) | 58 MB | panel, run records, change timeline, result tables |
| `scripts/` (17 files) | 80 KB | full pipeline, including `analyze_v04.py` |
