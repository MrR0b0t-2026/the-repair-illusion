#!/usr/bin/env python3
"""Select a stratified sample of workflows for the YAML-change event study."""
import pandas as pd
import numpy as np

N_MAIN = 1000
N_CHRONIC = 200
CAP_PER_REPO = 5
SEED = 20261106

p = pd.read_parquet("data/workflow_panel.parquet")
elig = p[p.event_study_eligible & (p.failures > 0)].copy()
elig["trigger"] = np.where(elig.push_share >= 0.5, "push",
                    np.where(elig.schedule_share >= 0.5, "schedule", "other"))
elig["fail_bin"] = pd.qcut(elig.failures, 4, labels=["q1", "q2", "q3", "q4"], duplicates="drop")

main = elig[~elig.chronic]
chronic = elig[elig.chronic]

def stratified(df, n):
    parts = []
    per_cell = max(1, n // (df.fail_bin.nunique() * df.trigger.nunique()))
    for (fb, tr), g in df.groupby(["fail_bin", "trigger"], observed=True):
        g = g.sample(frac=1, random_state=SEED)
        g = g.groupby("repository").head(CAP_PER_REPO)  # repo diversity
        parts.append(g.head(per_cell))
    out = pd.concat(parts)
    if len(out) < n:
        rest = df.drop(out.index).sample(n=min(n - len(out), len(df) - len(out)), random_state=SEED)
        out = pd.concat([out, rest])
    return out.head(n)

s_main = stratified(main, N_MAIN).assign(stratum="main")
s_chr = stratified(chronic, N_CHRONIC).assign(stratum="chronic")
s = pd.concat([s_main, s_chr]).drop_duplicates(subset=["repository", "path"])
s[["repository", "path", "stratum", "runs_sf", "failures", "failure_rate",
   "max_streak", "max_streak_dur_h", "push_share", "pr_share", "schedule_share", "chronic"]].to_csv(
    "data/event_sample.csv", index=False)
print(s.groupby("stratum").agg(workflows=("path", "size"), failures=("failures", "sum"),
                               median_fail=("failures", "median"), repos=("repository", "nunique")).to_string())
print("-> data/event_sample.csv", len(s))
