#!/usr/bin/env python3
"""Paired pre/post analysis around workflow change events (structural vs cosmetic placebo)."""
import numpy as np
import pandas as pd
from scipy import stats

runs = pd.read_parquet("data/run_events.parquet")
tl = pd.read_parquet("data/change_timeline.parquet")
runs["ts"] = pd.to_datetime(runs.ts, utc=True)
tl["ts"] = pd.to_datetime(tl.ts, utc=True)


def paired(kind, hours=24, min_runs=5):
    ev = tl[tl[kind]].copy()
    out = []
    for (repo, path), g in ev.groupby(["repository", "path"]):
        r = runs[(runs.repository == repo) & (runs.path == path)]
        if len(r) == 0:
            continue
        ts = r.ts.values
        for t in g.ts.tolist():
            lo, hi = t - pd.Timedelta(hours=hours), t + pd.Timedelta(hours=hours)
            pre = r[(r.ts >= lo) & (r.ts < t)]
            post = r[(r.ts >= t) & (r.ts < hi)]
            if len(pre) < min_runs or len(post) < min_runs:
                continue
            out.append({"repo": repo, "path": path, "t": t,
                        "pre_start": pre.start.mean(), "post_start": post.start.mean(),
                        "pre_end": pre.end.mean(), "post_end": post.end.mean(),
                        "pre_fail": pre.f.mean(), "post_fail": post.f.mean(),
                        "n_pre": len(pre), "n_post": len(post)})
    d = pd.DataFrame(out)
    if len(d) == 0:
        print(kind, "no events"); return d
    for m in ["start", "end", "fail"]:
        d[f"d_{m}"] = d[f"post_{m}"] - d[f"pre_{m}"]
    print(f"\n== {kind} | ±{hours}h | events {len(d)} | workflows {d.groupby(['repo','path']).ngroups} ==")
    for m in ["start", "end", "fail"]:
        x = d[f"d_{m}"].dropna()
        if len(x) < 5:
            continue
        w = stats.wilcoxon(x) if len(x) >= 10 else None
        print(f"{m}: pre {d[f'pre_{m}'].mean():.4f}  post {d[f'post_{m}'].mean():.4f}  "
              f"diff {x.mean():+.4f}  median {x.median():+.4f}  "
              f"share+ {(x>0).mean():.2%}  p={w.pvalue:.3g}" if w else f"{m}: diff {x.mean():+.4f}")
    return d


for hrs in [24, 72]:
    s = paired("structural_change", hrs)
    c = paired("cosmetic_change", hrs)
    if len(s) and len(c):
        print(f"\n[{hrs}h] structural vs cosmetic start effect: "
              f"{s.d_start.mean():+.4f} vs {c.d_start.mean():+.4f}")
    s.to_csv(f"data/paired_structural_{hrs}h.csv", index=False)
    c.to_csv(f"data/paired_cosmetic_{hrs}h.csv", index=False)
