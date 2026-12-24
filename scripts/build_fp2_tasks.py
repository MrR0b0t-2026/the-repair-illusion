#!/usr/bin/env python3
"""Build a task list: for each placebo-matched event, fetch YAML at the commit and its predecessor."""
import json
import pandas as pd

atom = {}
for line in open("data/atom_entries.jsonl"):
    d = json.loads(line)
    if d.get("branch"):
        atom[(d["repository"], d["path"])] = sorted(d["entries"], key=lambda e: e["updated"], reverse=True)

tl = pd.read_parquet("data/change_timeline.parquet")
tl["ts"] = pd.to_datetime(tl.ts, utc=True)
ev = tl[tl.structural_change | tl.cosmetic_change][["repository", "path", "sha", "ts"]]

pl = pd.read_csv("data/placebo_dates.csv")
pl = pl[pl.pl14_ok == True][["repo", "path", "t"]]
pl["t"] = pd.to_datetime(pl.t, utc=True)
m = pl.merge(ev, left_on=["repo", "path", "t"], right_on=["repository", "path", "ts"], how="inner")
print("matched events", len(m))

tasks = {}
skipped = 0
for _, r in m.iterrows():
    ents = atom.get((r.repository, r.path))
    if not ents:
        skipped += 1; continue
    idx = next((i for i, e in enumerate(ents) if e["sha"] == r.sha), None)
    if idx is None or idx + 1 >= len(ents):
        skipped += 1; continue
    for e in (ents[idx], ents[idx + 1]):
        tasks[(r.repository, r.path, e["sha"])] = {"repository": r.repository, "path": r.path,
                                                   "sha": e["sha"], "updated": e["updated"]}
print("tasks", len(tasks), "skipped events", skipped)
json.dump(list(tasks.values()), open("data/fp2_tasks.json", "w"))
