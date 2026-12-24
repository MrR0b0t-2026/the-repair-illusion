#!/usr/bin/env python3
"""Fetch YAML for placebo-matched events + predecessors, classify with full semantic fingerprint."""
import json, os, time, hashlib
import requests, yaml
import pandas as pd
import numpy as np
from scipy import stats
from concurrent.futures import ThreadPoolExecutor, as_completed

TASKS = "data/fp2_tasks.json"
OUT = "data/fp2_events.jsonl"
WORKERS = 24


def strip_names(obj):
    if isinstance(obj, dict):
        return {k: strip_names(v) for k, v in obj.items() if k != "name"}
    if isinstance(obj, list):
        return [strip_names(v) for v in obj]
    return obj


def fp2(text):
    try:
        d = yaml.safe_load(text)
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    return hashlib.sha1(json.dumps(strip_names(d), sort_keys=True, default=str).encode()).hexdigest()[:16]


def fetch(t):
    u = f"https://cdn.jsdelivr.net/gh/{t['repository']}@{t['sha']}/{t['path']}"
    for attempt in range(4):
        try:
            r = requests.get(u, timeout=40)
            if r.status_code == 200:
                return {**t, "status": 200, "fp2": fp2(r.text),
                        "text_hash": hashlib.sha1(r.text.encode()).hexdigest()[:16]}
            if r.status_code == 404:
                return {**t, "status": 404, "fp2": None, "text_hash": None}
        except Exception:
            time.sleep(1 + attempt)
    return {**t, "status": -1, "fp2": None, "text_hash": None}


tasks = json.load(open(TASKS))
done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        d = json.loads(line); done.add((d["repository"], d["path"], d["sha"]))
tasks = [t for t in tasks if (t["repository"], t["path"], t["sha"]) not in done]
print("todo", len(tasks), flush=True)

t0 = time.time(); n = 0
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    for fut in as_completed([ex.submit(fetch, t) for t in tasks]):
        d = fut.result(); f.write(json.dumps(d) + "\n"); f.flush(); n += 1
print(f"done {n} in {time.time()-t0:.0f}s", flush=True)

# ---- classify and re-run DiD ----
fps = pd.DataFrame([json.loads(l) for l in open(OUT)])
fps = fps[fps.status == 200].dropna(subset=["fp2"])
fmap = {(r.repository, r.path, r.sha): r.fp2 for _, r in fps.iterrows()}

atom = {}
for line in open("data/atom_entries.jsonl"):
    d = json.loads(line)
    if d.get("branch"):
        atom[(d["repository"], d["path"])] = sorted(d["entries"], key=lambda e: e["updated"], reverse=True)

tl = pd.read_parquet("data/change_timeline.parquet"); tl["ts"] = pd.to_datetime(tl.ts, utc=True)
ev = tl[tl.structural_change | tl.cosmetic_change][["repository", "path", "sha", "ts"]]

pl = pd.read_csv("data/placebo_dates.csv")
pl = pl[pl.pl14_ok == True].copy(); pl["t"] = pd.to_datetime(pl.t, utc=True)
m = pl.merge(ev, left_on=["repo", "path", "t"], right_on=["repository", "path", "ts"], how="inner")

rows = []
for _, r in m.iterrows():
    ents = atom.get((r.repository, r.path))
    if not ents: continue
    idx = next((i for i, e in enumerate(ents) if e["sha"] == r.sha), None)
    if idx is None or idx + 1 >= len(ents): continue
    a = fmap.get((r.repository, r.path, ents[idx]["sha"]))
    b = fmap.get((r.repository, r.path, ents[idx + 1]["sha"]))
    if a is None or b is None: continue
    rows.append({**r.to_dict(), "kind2": "structural" if a != b else "cosmetic"})
d = pd.DataFrame(rows)
print("\nclassified", len(d), d.kind2.value_counts().to_dict())
print("confusion (old kind x new kind):")
print(pd.crosstab(d.kind, d.kind2).to_string())

for mcol in ["start", "fail"]:
    de = d[f"ev_post_{mcol}"] - d[f"ev_pre_{mcol}"]
    dp = d[f"pl14_post_{mcol}"] - d[f"pl14_pre_{mcol}"]
    d[f"did_{mcol}"] = de - dp
    print(f"\n== {mcol} ==")
    for k, g in d.groupby("kind2"):
        if len(g) >= 10:
            x = g[f"did_{mcol}"]
            print(f"  {k}: n={len(g)} event d={ (g[f'ev_post_{mcol}']-g[f'ev_pre_{mcol}']).mean():+.4f} "
                  f"placebo d={ (g[f'pl14_post_{mcol}']-g[f'pl14_pre_{mcol}']).mean():+.4f} "
                  f"DiD={x.mean():+.4f} p={stats.wilcoxon(x).pvalue:.3g}")

d.to_csv("data/fp2_paired.csv", index=False)
