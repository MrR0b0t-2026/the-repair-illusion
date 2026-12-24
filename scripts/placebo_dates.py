#!/usr/bin/env python3
"""Compare real workflow-change events with pseudo-events 14/28 days earlier (regression-to-the-mean test)."""
import numpy as np
import pandas as pd
from scipy import stats

runs = pd.read_parquet("data/run_events.parquet")
runs["ts"] = pd.to_datetime(runs.ts, utc=True)
tl = pd.read_parquet("data/change_timeline.parquet")
tl["ts"] = pd.to_datetime(tl.ts, utc=True)


def window_stats(r, t, hours=24, min_runs=5):
    lo, hi = t - pd.Timedelta(hours=hours), t + pd.Timedelta(hours=hours)
    pre = r[(r.ts >= lo) & (r.ts < t)]
    post = r[(r.ts >= t) & (r.ts < hi)]
    if len(pre) < min_runs or len(post) < min_runs:
        return None
    return dict(pre_start=pre.start.mean(), post_start=post.start.mean(),
                pre_fail=pre.f.mean(), post_fail=post.f.mean(),
                n_pre=len(pre), n_post=len(post))


rows = []
for (repo, path), ev in tl[tl.structural_change | tl.cosmetic_change].groupby(["repository", "path"]):
    r = runs[(runs.repository == repo) & (runs.path == path)]
    if len(r) == 0:
        continue
    times = ev.ts.sort_values().tolist()
    for t in times:
        real = window_stats(r, t)
        if real is None:
            continue
        rec = {"repo": repo, "path": path, "t": t, "kind": "structural" if bool(ev[ev.ts==t].structural_change.iloc[0]) else "cosmetic", **{f"ev_{k}": v for k, v in real.items()}}
        for lag in (14, 28):
            p = t - pd.Timedelta(days=lag)
            if any(abs((p - x).total_seconds()) < 3 * 86400 for x in times):
                rec[f"pl{lag}_ok"] = False
                continue
            st = window_stats(r, p)
            if st is None:
                rec[f"pl{lag}_ok"] = False
                continue
            rec[f"pl{lag}_ok"] = True
            rec.update({f"pl{lag}_{k}": v for k, v in st.items()})
        rows.append(rec)

d = pd.DataFrame(rows)
print("events", len(d))
for lag in (14, 28):
    ok = d[d[f"pl{lag}_ok"] == True].copy()
    if len(ok) < 20:
        continue
    for m in ("start", "fail"):
        de = ok[f"ev_post_{m}"] - ok[f"ev_pre_{m}"]
        dp = ok[f"pl{lag}_post_{m}"] - ok[f"pl{lag}_pre_{m}"]
        diff = de - dp
        print(f"\nlag {lag}d | {m}: events {len(ok)}")
        print(f"  event  pre {ok[f'ev_pre_{m}'].mean():.4f} -> post {ok[f'ev_post_{m}'].mean():.4f}  d={de.mean():+.4f}")
        print(f"  placebo pre {ok[f'pl{lag}_pre_{m}'].mean():.4f} -> post {ok[f'pl{lag}_post_{m}'].mean():.4f}  d={dp.mean():+.4f}")
        print(f"  DiD {diff.mean():+.4f}  p={stats.wilcoxon(diff).pvalue:.3g}")
    # stratify by event pre-fail
    ok["ter"] = pd.qcut(ok.ev_pre_fail, 3, labels=False, duplicates="drop")
    print("  by pre-fail tercile and kind (start DiD):")
    for (k, kind), g in ok.groupby(["ter", "kind"], observed=True):
        if len(g) >= 8:
            dd = (g.ev_post_start - g.ev_pre_start) - (g[f"pl{lag}_post_start"] - g[f"pl{lag}_pre_start"])
            print(f"    tercile={k} kind={kind}: n={len(g)} event d={ (g.ev_post_start-g.ev_pre_start).mean():+.4f} "
                  f"placebo d={ (g[f'pl{lag}_post_start']-g[f'pl{lag}_pre_start']).mean():+.4f} DiD={dd.mean():+.4f}")

d.to_csv("data/placebo_dates.csv", index=False)
