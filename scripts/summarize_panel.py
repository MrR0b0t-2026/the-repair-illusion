#!/usr/bin/env python3
"""Summarize a workflow panel: coverage, failure concentration, streak structure."""
import sys
import pandas as pd
import numpy as np

INP = sys.argv[1] if len(sys.argv) > 1 else "data/workflow_panel.parquet"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/panel_summary.csv"

p = pd.read_parquet(INP)
rows = []
def add(k, v): rows.append((k, v))

add("workflows", len(p))
add("repositories", p.repository.nunique())
add("runs_success_or_failure", int(p.runs_sf.sum()))
add("failures", int(p.failures.sum()))
add("failure_rate", round(p.failures.sum() / p.runs_sf.sum(), 4))
add("workflows_with_failure", int((p.failures > 0).sum()))
add("median_workflow_failure_rate", round(p.loc[p.failures > 0, "failure_rate"].median(), 4))
for k in [10, 30, 50, 100]:
    add(f"workflows_failures_ge{k}", int((p.failures >= k).sum()))
add("workflows_streak_ge10", int((p.max_streak >= 10).sum()))
add("workflows_streak_ge50", int((p.max_streak >= 50).sum()))
add("workflows_streak_dur_ge24h", int((p.max_streak_dur_h >= 24).sum()))
add("workflows_streak_dur_ge7d", int((p.max_streak_dur_h >= 168).sum()))
add("chronic_workflows", int(((p.failure_rate >= 0.8) & (p.failures >= 30)).sum()))
add("chronic_failure_share", round(p.loc[(p.failure_rate >= 0.8) & (p.failures >= 30), "failures"].sum() / p.failures.sum(), 4))
add("event_study_eligible", int(((p.failures >= 30) & (p.runs_sf >= 100) & (p.max_streak >= 2)).sum()))
add("fails_in_streaks_ge2", int(p.fails_in_ge2.sum()))
add("fails_in_streaks_ge10", int(p.fails_in_ge10.sum()))
add("share_fails_in_ge2", round(p.fails_in_ge2.sum() / p.failures.sum(), 4))
add("share_fails_in_ge10", round(p.fails_in_ge10.sum() / p.failures.sum(), 4))

# concentration across workflows (by failure count)
f = np.sort(p.loc[p.failures > 0, "failures"].values)[::-1]
cum = np.cumsum(f) / f.sum()
for q in [0.01, 0.05, 0.10]:
    k = max(1, int(len(f) * q))
    add(f"top_{q:.2f}_workflows_failure_share", round(cum[k - 1], 4))

# concentration across streak-bearing workflows by failing time
d = p[p.total_streak_dur_h > 0].sort_values("total_streak_dur_h", ascending=False)
tot = d.total_streak_dur_h.sum()
for q in [0.01, 0.05, 0.10]:
    k = max(1, int(len(d) * q))
    add(f"top_{q:.2f}_workflows_failtime_share", round(d.total_streak_dur_h.head(k).sum() / tot, 4))

add("first_ts", p.first_ts.min())
add("last_ts", p.last_ts.max())

df = pd.DataFrame(rows, columns=["metric", "value"])
df.to_csv(OUT, index=False)
print(df.to_string(index=False))
print(f"\n-> {OUT}")
