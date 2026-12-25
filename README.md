# GitHub Actions CI Failure Streaks and Workflow Change Events

Derived dataset and analysis code for the manuscript *The Repair Illusion: Selection and
Heterogeneity in the Effect of CI Configuration Changes* (Huo Yuanzhi, Wei Chuanhao, Wu Bin,
You Sicong; submitted to IEEE Transactions on Software Engineering, 2026).

This package contains every table and figure input needed to reproduce the paper. It does **not**
redistribute the raw GHARuns release (about 5.5 GB of `runs.parquet` and `jobs.parquet`), which is
third-party data under CC BY 4.0 and should be obtained from its own DOI.

---

## 0. Open access and version history

| Location | Identifier | Notes |
|---|---|---|
| GitHub | `https://github.com/MrR0b0t-2026/the-repair-illusion` | full commit history |
| Zenodo | DOI `10.5281/zenodo.25627037` | archived releases, versioned DOI |
| IEEE DataPort | DOI 10.21227/b7fg-db79 | mirror of the submitted package |

The tag `v1.0-submission` is the snapshot submitted on 8 November 2026. Commits after it record
the revision prepared after the TSE-2026-11-1225 decision; `CHANGELOG.md` lists what changed.
The analysis pipeline was written and run between 6 and 8 November 2026, and the repository was
initialised from the submitted snapshot on 24 December 2026, so development before that date is
not recorded as commits.

---

## 1. Provenance

| Item | Value |
|---|---|
| Raw source | GHARuns: A Large Dataset of GitHub Actions Workflow Execution Metadata |
| Raw DOI | 10.5281/zenodo.23458821 (version 2026-10-19, the latest release) |
| Raw licence | CC BY 4.0 |
| Observation window | 2026-02-01 to 2026-09-26 (238 days) |
| Raw coverage | 130,338,516 runs, 221,534,997 jobs, 47,010 repositories |
| Commit histories | Public GitHub Atom feeds (`commits/<branch>/<path>.atom`) and commit patches (`github.com/<repo>/commit/<sha>.patch`), retrieved October–November 2026 |
| Derived by | `scripts/` in this package; see Section 4 |

**Important.** Commit histories were retrieved at a fixed point in time. GitHub's Atom feeds return
at most the twenty most recent commits that touched a file, so re-running the retrieval later yields
a different event sample. The derived files here are the archived state that produced the paper.
The GHARuns tables themselves are versioned and can be re-downloaded exactly.

---

## 2. Definitions

**Failure streak.** For a workflow, consider only runs whose conclusion is `success` or `failure`,
ordered by start time and then by run identifier. A failure streak is a maximal consecutive
subsequence of failures. Its length is the number of runs in it. Cancelled, skipped,
action-required, and startup-failure runs are removed from the sequence: they neither extend nor
break a streak.

**Change event.** A commit that touched the workflow file and modified at least one line that is
not blank, not a comment, and not a `name:` field (*structural* change). Commits that modify only
files under `.github/workflows/` are *workflow-only*; commits that also modify other files are
*mixed*.

**Streak-start rate.** The fraction of runs that are failures preceded by a success.
**Streak-end rate.** The fraction of runs that are successes preceded by a failure.

---

## 3. Files

### 3.1 `data/workflow_panel.parquet` — 220,636 workflows × 21 columns

One row per (repository, workflow path). Covers every workflow in the GHARuns release with at
least one run.

| Column | Meaning |
|---|---|
| `repository` | `owner/name` |
| `path` | workflow file path, e.g. `.github/workflows/ci.yml` |
| `runs_sf` | runs with conclusion success or failure |
| `failures` | failed runs |
| `first_ts`, `last_ts` | first and last run timestamps (UTC) |
| `rerun_share` | share of runs with `run_attempt > 1` |
| `push_share`, `pr_share`, `schedule_share` | share of runs by trigger |
| `n_branches` | distinct head branches |
| `failure_rate` | `failures / runs_sf` |
| `n_streaks` | number of failure streaks |
| `max_streak` | longest streak (runs) |
| `fails_in_ge2`, `fails_in_ge5`, `fails_in_ge10` | failed runs inside streaks of length ≥ 2, ≥ 5, ≥ 10 |
| `max_streak_dur_h`, `total_streak_dur_h` | streak duration in hours, from first to last run of the streak |
| `chronic` | `failure_rate ≥ 0.8` and `failures ≥ 30` |
| `event_study_eligible` | `failures ≥ 30`, `runs_sf ≥ 100`, `max_streak ≥ 2` |

### 3.2 `data/run_events.parquet` — 1,388,142 runs

Run-level records for the 1,006 workflows of the event sample that have a usable commit history.
Each row carries the outcome of one run and the time elapsed since the most recent workflow change.

| Column | Meaning |
|---|---|
| `repository`, `path`, `wid` | workflow identifiers (`wid = repository + "|" + path`) |
| `id`, `ts`, `start`, `end` | run identifier and timestamps (UTC) |
| `conclusion`, `f` | original conclusion and failure indicator (1 = failure) |
| `prev_f` | failure indicator of the preceding run in the same workflow |
| `last_struct`, `h_struct` | timestamp of the most recent structural change and hours since it |
| `last_cosmetic`, `h_cosmetic` | same, for cosmetic changes |
| `first_commit`, `last_commit` | bounds of the retrieved commit history |
| `run_started_at` | raw timestamp string |

### 3.3 `data/change_timeline.parquet` — 15,182 events, 1,085 workflows

| Column | Meaning |
|---|---|
| `repository`, `path`, `sha`, `ts` | workflow, commit, and commit timestamp |
| `updated` | commit date reported by the feed |
| `status`, `bytes`, `text_hash` | patch retrieval status and size |
| `fp`, `prev_fp` | semantic fingerprint of the workflow file before and after the change (parsed YAML, `name` fields removed) |
| `prev_text` | previous file content (first 2,000 characters) |
| `structural_change`, `cosmetic_change` | classification flags |

### 3.4 Result tables (direct inputs to the paper)

| File | Rows | Used for |
|---|---|---|
| `streak_distribution.csv` | 8 buckets | Table III |
| `job_hours_by_streak.csv` | 4 buckets | Table IV |
| `event_sample.csv` | 1,200 | Table II (sampled workflows) |
| `paired_structural_24h.csv` | 2,018 | Table V, paired pre/post row |
| `placebo_dates.csv` | 838 | Table V, unmatched pseudo-event row |
| `matched_placebo2.csv` | 617 | Tables V and VI, full matched sample |
| `matched_placebo_wfonly.csv` | 372 | Tables V and VI, workflow-only subset |
| `design_ladder.csv` | 10 | Figure 4 |
| `heterogeneity.csv` | 3 | Figure 5 and Section V-E |
| `fe_results.csv` | 9 | Table V, fixed-effects row |
| `v04_numbers.json` | — | Every estimate quoted in the text |

### 3.5 `scripts/`

| Script | Role |
|---|---|
| `download_gharuns.py` | parallel ranged download of the GHARuns parquet files |
| `build_workflow_panel.py` | builds `workflow_panel.parquet` (streak segmentation in DuckDB) |
| `summarize_panel.py` | panel-level summary statistics |
| `select_event_sample.py` | stratified draw of the 1,200 workflows |
| `fetch_atom.py`, `repair_atom.py` | commit history retrieval from Atom feeds |
| `fetch_yaml_fingerprints.py`, `refetch_yaml_fp2.py` | workflow file fingerprints |
| `fetch_commit_files.py`, `classify_from_patch.py` | workflow-only vs mixed classification |
| `build_change_events.py` | assembles `change_timeline.parquet` |
| `placebo_dates.py` | unmatched pseudo-event windows |
| `matched_placebo2.py` | three-caliper matching (`WF_ONLY=1` for the subset) |
| `event_paired.py` | paired pre/post design |
| `streak_distribution.py` | Table III |
| `attribute_job_hours_batched.py` | job-hours by streak length (Table IV) |
| **`analyze_v04.py`** | **recomputes every causal estimate and writes the four analysis outputs; run this one** |
| `make_figures.py` | regenerates Figures 1–5 from the analysis outputs |

---

## 4. Reproducing the numbers

From the package root:

```bash
python3 scripts/analyze_v04.py
```

This reads `data/matched_placebo2.csv`, `data/matched_placebo_wfonly.csv`,
`data/paired_structural_24h.csv`, `data/placebo_dates.csv`, and `data/run_events.parquet`, and
rewrites `data/v04_numbers.json`, `data/fe_results.csv`, `data/design_ladder.csv`, and
`data/heterogeneity.csv`. Running it reproduces every estimate in the paper.

To regenerate the figures:

```bash
python3 scripts/make_figures.py     # writes figures/*.pdf
```

Rebuilding the panel from raw GHARuns (not included) requires `download_gharuns.py` followed by
`build_workflow_panel.py`, about 5.5 GB of downloads and roughly one hour of computation.

---

## 5. Known limitations

- **Reruns.** Each run is stored once, with the outcome of its last attempt; 2.33% of runs were
  executed more than once, and their earlier attempts are not visible. A run that failed and was
  rerun into a success therefore appears as a success, which understates streak length slightly.
- **Commit history depth.** Atom feeds return at most twenty commits per file, so highly active
  workflows have shorter observable histories.
- **Event sample.** Estimates are local to workflows with at least 30 failures, 100 runs, and one
  streak of length at least two. They do not describe the long tail of low-activity workflows.
- **Matching.** Calipers match the pre-change failure rate, run density, and hour of week. The
  pre-change *slope* is not matched; the paper treats this as the main open threat.

---

## 6. Licence and citation

- **Data** (`data/*`): CC BY 4.0, inherited from GHARuns.
- **Code** (`scripts/*`): MIT.
- **Paper** (`paper.pdf`): author preprint; please cite the journal version when available.

The dataset is openly archived on Zenodo (DOI 10.5281/zenodo.25627037) with a mirror at IEEE DataPort under DOI 10.21227/b7fg-db79.

If you use this dataset, please cite:

> Yuanzhi Huo, Chuanhao Wei, Bin Wu, and Sicong You. *The Repair Illusion: Selection and
> Heterogeneity in the Effect of CI Configuration Changes.* Submitted to IEEE Transactions on
> Software Engineering, 2026.

and the underlying dataset:

> Aref Talebzadeh Bardsiri, Tom Mens, and Alexandre Decan. *GHARuns: A Large Dataset of GitHub
> Actions Workflow Execution Metadata.* ICSME 2026, Tool Demonstration and Data Showcase Track.
> DOI: 10.5281/zenodo.23458821.

---

## 7. Contact

Huo Yuanzhi — College of Information Engineering, Henan University of Science and Technology,
Luoyang 471000, China — yuanzhihuo@haust.edu.cn
