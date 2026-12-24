#!/usr/bin/env python3
"""Matched placebo with additional matching on run density and hour-of-week."""
import json
import numpy as np
import pandas as pd
from scipy import stats

runs = pd.read_parquet("data/run_events.parquet")
runs["ts"] = pd.to_datetime(runs.ts, utc=True)
tl = pd.read_parquet("data/change_timeline.parquet"); tl["ts"] = pd.to_datetime(tl.ts, utc=True)
cl = pd.DataFrame([json.loads(l) for l in open("data/patch_class.jsonl")])
cl = cl[(cl.status == 200) & (cl.found == 1)]

ev = tl[tl.structural_change][["repository", "path", "sha", "ts"]].merge(
    cl[["repo", "path", "sha", "structural"]], left_on=["repository", "path", "sha"],
    right_on=["repo", "path", "sha"], how="inner")
ev = ev[ev.structural == 1]
import os
if os.environ.get("WF_ONLY") == "1":
    cf = pd.DataFrame([json.loads(l) for l in open("data/commit_files.jsonl")])
    cf = cf[(cf.status == 200) & (cf.workflow_only == 1)]
    ok = set(zip(cf.repo, cf.sha))
    ev = ev[[ (r, s) in ok for r, s in zip(ev.repository, ev.sha) ]]

H = np.timedelta64(24, "h")


def windows(r):
    t = r.ts.values.astype("datetime64[ns]")
    f = r.f.values.astype(float); st = r.start.values.astype(float); en = r.end.values.astype(float)
    n = len(t); pf = np.concatenate([[0], np.cumsum(f)]); ps = np.concatenate([[0], np.cumsum(st)]); pe_ = np.concatenate([[0], np.cumsum(en)])
    lo = np.searchsorted(t, t - H, side="left"); hi = np.searchsorted(t, t + H, side="right")
    cp = np.arange(n) - lo; cq = hi - np.arange(n)
    with np.errstate(invalid="ignore", divide="ignore"):
        pre_f = (pf[np.arange(n)] - pf[lo]) / cp; post_f = (pf[hi] - pf[np.arange(n)]) / cq
        pre_s = (ps[np.arange(n)] - ps[lo]) / cp; post_s = (ps[hi] - ps[np.arange(n)]) / cq
        pre_e = (pe_[np.arange(n)] - pe_[lo]) / cp; post_e = (pe_[hi] - pe_[np.arange(n)]) / cq
    ok = (cp >= 5) & (cq >= 5)
    hour = (t.astype("datetime64[h]").astype(int) % (24 * 7))
    return t, pre_f, post_f, pre_s, post_s, pre_e, post_e, cp.astype(float), hour, ok


def circ(a, b):
    d = np.abs(a - b) % (24 * 7)
    return np.minimum(d, 24 * 7 - d)


rows = []
for (repo, path), evg in ev.groupby(["repository", "path"]):
    r = runs[(runs.repository == repo) & (runs.path == path)].sort_values("ts")
    if len(r) < 20:
        continue
    t, pre_f, post_f, pre_s, post_s, pre_e, post_e, npre, hour, ok = windows(r)
    ev_times = np.array(sorted(evg.ts.values.astype("datetime64[ns]")))
    for _, e in evg.iterrows():
        et = np.datetime64(e.ts)
        i = np.searchsorted(t, et, side="left") - 1
        if i < 0 or not ok[i]:
            continue
        pe, ne, he = pre_f[i], npre[i], hour[i]
        cand = ok & (np.abs((t - et) / np.timedelta64(1, "D")) >= 14)
        for x in ev_times:
            cand &= np.abs((t - x) / np.timedelta64(1, "D")) >= 3
        cand &= np.abs(pre_f - pe) <= 0.05
        cand &= np.abs(np.log1p(npre) - np.log1p(ne)) <= 0.5
        cand &= circ(hour, he) <= 6
        if not cand.any():
            cand = ok & (np.abs((t - et) / np.timedelta64(1, "D")) >= 14) & (np.abs(pre_f - pe) <= 0.10)
            for x in ev_times:
                cand &= np.abs((t - x) / np.timedelta64(1, "D")) >= 3
            if not cand.any():
                continue
        idx = np.where(cand)[0]; j = idx[np.argmin(np.abs(t[idx] - et))]
        rows.append({"repo": repo, "path": path, "t": e.ts,
                     "ev_pre_f": pre_f[i], "ev_post_f": post_f[i], "ev_pre_s": pre_s[i], "ev_post_s": post_s[i],
                     "ev_pre_e": pre_e[i], "ev_post_e": post_e[i],
                     "pl_pre_f": pre_f[j], "pl_post_f": post_f[j], "pl_pre_s": pre_s[j], "pl_post_s": post_s[j],
                     "pl_pre_e": pre_e[j], "pl_post_e": post_e[j]})

d = pd.DataFrame(rows)
print("matched events", len(d), "workflows", d.groupby(["repo", "path"]).ngroups if len(d) else 0)
for m in ["f", "s", "e"]:
    de = d[f"ev_post_{m}"] - d[f"ev_pre_{m}"]; dp = d[f"pl_post_{m}"] - d[f"pl_pre_{m}"]
    diff = de - dp; se = diff.std(ddof=1) / np.sqrt(len(diff))
    print(f"{m}: event d={de.mean():+.4f} placebo d={dp.mean():+.4f} DiD={diff.mean():+.4f} "
          f"CI=[{diff.mean()-1.96*se:+.4f},{diff.mean()+1.96*se:+.4f}] p={stats.wilcoxon(diff).pvalue:.3g}")
if len(d):
    d.to_csv(os.environ.get("OUT","data/matched_placebo2.csv"), index=False)
