#!/usr/bin/env python3
"""Fetch per-workflow commit history (Atom feed) for sampled workflows."""
import json, os, re, time, sys
import pandas as pd, requests
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

NS = {"a": "http://www.w3.org/2005/Atom"}
OUT = "data/atom_entries.jsonl"
SAMPLE = "data/event_sample.csv"
BRANCHES = "data/repo_default_branch.csv"
WORKERS = 12
RETRIES = 4

sample = pd.read_csv(SAMPLE)
try:
    bmap = pd.read_csv(BRANCHES).set_index("repository").head_branch.to_dict()
except Exception:
    bmap = {}

done = set()
if os.path.exists(OUT):
    with open(OUT) as f:
        for line in f:
            try:
                d = json.loads(line); done.add((d["repository"], d["path"]))
            except Exception:
                pass
print(f"already done: {len(done)}", flush=True)


def get_feed(repo, path):
    branches = []
    if repo in bmap and isinstance(bmap[repo], str):
        branches.append(bmap[repo])
    for b in ("main", "master", "develop", "trunk"):
        if b not in branches:
            branches.append(b)
    for b in branches:
        u = f"https://github.com/{repo}/commits/{b}/{path}.atom"
        for attempt in range(RETRIES):
            try:
                r = requests.get(u, timeout=40, headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 200:
                    root = ET.fromstring(r.content)
                    ents = []
                    for e in root.findall("a:entry", NS):
                        link = e.find("a:link", NS).get("href")
                        m = re.search(r"/commit/([0-9a-f]{40})", link)
                        upd = e.find("a:updated", NS).text
                        if m:
                            ents.append({"sha": m.group(1), "updated": upd})
                    return b, ents
                if r.status_code == 404:
                    break
            except Exception:
                time.sleep(1 + attempt)
    return None, []


def work(row):
    repo, path = row.repository, row.path
    if (repo, path) in done:
        return None
    b, ents = get_feed(repo, path)
    return {"repository": repo, "path": path, "branch": b, "entries": ents}


t0 = time.time()
rows = [r for _, r in sample.iterrows() if (r.repository, r.path) not in done]
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    futs = [ex.submit(work, r) for r in rows]
    n = 0
    for fut in as_completed(futs):
        d = fut.result()
        if d is None:
            continue
        f.write(json.dumps(d) + "\n"); f.flush(); n += 1
        if n % 50 == 0:
            print(f"{n}/{len(rows)}  {time.time()-t0:.0f}s", flush=True)
print(f"done {n}, elapsed {time.time()-t0:.0f}s", flush=True)
