#!/usr/bin/env python3
"""Matched placebo: compare each change event to a no-change date with a similar pre-window failure rate."""
import numpy as np
import pandas as pd
from scipy import stats

runs = pd.read_parquet("data/run_events.parquet")
runs["ts"] = pd.to_datetime(runs.ts, utc=True)
tl = pd.read_parquet("data/change_timeline.parquet"); tl["ts"] = pd.to_datetime(tl.ts, utc=True)
cl = pd.DataFrame([__import__("json").loads(l) for l in open("data/patch_class.jsonl")])
cl = cl[(cl.status == 200) & (cl.found == 1)]

ev = tl[tl.structural_change][["repository", "path", "sha", "ts"]].merge(
    cl[["repo", "path", "sha", "structural"]], left_on=["repository", "path", "sha"],
    right_on=["repo", "path", "sha"], how="inner")
ev = ev[ev.structural == 1]

H = np.timedelta64(24, "h")
import os
CALIPER = float(os.environ.get("CALIPER", "0.05"))


def workflow_windows(r):
    t = r.ts.values.astype("datetime64[ns]")
    f = r.f.values.astype(float)
    st = r.start.values.astype(float)
    n = len(t)
    pf = np.concatenate([[0], np.cumsum(f)])
    ps = np.concatenate([[0], np.cumsum(st)])
    lo = np.searchsorted(t, t - H, side="left")
    hi = np.searchsorted(t, t + H, side="right")
    cnt_pre = np.arange(n) - lo
    cnt_post = hi - np.arange(n)
    with np.errstate(invalid="ignore", divide="ignore"):
        pre_f = (pf[np.arange(n)] - pf[lo]) / cnt_pre
        post_f = (pf[hi] - pf[np.arange(n)]) / cnt_post
        pre_s = (ps[np.arange(n)] - ps[lo]) / cnt_pre
        post_s = (ps[hi] - ps[np.arange(n)]) / cnt_post
    ok = (cnt_pre >= 5) & (cnt_post >= 5)
    return t, pre_f, post_f, pre_s, post_s, ok


rows = []
for (repo, path), evg in ev.groupby(["repository", "path"]):
    r = runs[(runs.repository == repo) & (runs.path == path)].sort_values("ts")
    if len(r) < 20:
        continue
    t, pre_f, post_f, pre_s, post_s, ok = workflow_windows(r)
    ev_times = np.array(sorted(evg.ts.values.astype("datetime64[ns]")))
    for _, e in evg.iterrows():
        et = np.datetime64(e.ts)
        cand = ok & (np.abs((t - et) / np.timedelta64(1, "D")) >= 14)
        # not within 3 days of any event
        for x in ev_times:
            cand &= np.abs((t - x) / np.timedelta64(1, "D")) >= 3
        cand &= np.abs(pre_f - np.nanmean(pre_f[np.argmin(np.abs(t - et))])) <= 0.05 if False else True
        # event's own pre value (nearest run index before event)
        i = np.searchsorted(t, et, side="left") - 1
        if i < 0 or not ok[i]:
            continue
        pe = pre_f[i]
        cand &= np.abs(pre_f - pe) <= CALIPER
        if not cand.any():
            continue
        # nearest in time among matches
        idx = np.where(cand)[0]
        j = idx[np.argmin(np.abs(t[idx] - et))]
        rows.append({"repo": repo, "path": path, "t": e.ts,
                     "ev_pre_f": pre_f[i], "ev_post_f": post_f[i],
                     "ev_pre_s": pre_s[i], "ev_post_s": post_s[i],
                     "pl_pre_f": pre_f[j], "pl_post_f": post_f[j],
                     "pl_pre_s": pre_s[j], "pl_post_s": post_s[j]})

d = pd.DataFrame(rows)
print("matched events", len(d), "workflows", d.groupby(["repo", "path"]).ngroups if len(d) else 0)
if len(d):
    for m in ["f", "s"]:
        de = d[f"ev_post_{m}"] - d[f"ev_pre_{m}"]
        dp = d[f"pl_post_{m}"] - d[f"pl_pre_{m}"]
        diff = de - dp
        print(f"\n{m}: event d={de.mean():+.4f} placebo d={dp.mean():+.4f} DiD={diff.mean():+.4f} "
              f"p={stats.wilcoxon(diff).pvalue:.3g} (n={len(diff)})")
    d["ter"] = pd.qcut(d.ev_pre_f, 3, labels=False, duplicates="drop")
    for m in ["f", "s"]:
        print(f"\n{m} by pre-fail tercile:")
        for k, g in d.groupby("ter", observed=True):
            de = g[f"ev_post_{m}"] - g[f"ev_pre_{m}"]
            dp = g[f"pl_post_{m}"] - g[f"pl_pre_{m}"]
            print(f"  {k}: n={len(g)} event {de.mean():+.4f} placebo {dp.mean():+.4f} DiD {(de-dp).mean():+.4f}")
    d.to_csv(f"data/matched_placebo_{CALIPER}.csv", index=False)
