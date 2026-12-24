#!/usr/bin/env python3
"""Fetch workflow YAML at each commit SHA and compute structural + text fingerprints."""
import json, os, time, hashlib
import pandas as pd
import requests, yaml
from concurrent.futures import ThreadPoolExecutor, as_completed

ATOM = "data/atom_entries.jsonl"
OUT = "data/yaml_fps.jsonl"
WORKERS = 28
RETRIES = 4


def structural_fp(text):
    try:
        d = yaml.safe_load(text)
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    on = d.get(True, d.get("on"))
    struct = {"on": sorted(on.keys()) if isinstance(on, dict) else str(on),
              "perm": d.get("permissions"),
              "concurrency": str(d.get("concurrency"))[:200]}
    jobs = d.get("jobs") or {}
    js = {}
    if isinstance(jobs, dict):
        for k, v in jobs.items():
            if not isinstance(v, dict):
                continue
            steps = []
            for s in (v.get("steps") or []):
                if isinstance(s, dict):
                    steps.append([s.get("uses"), (s.get("run") or "")[:100],
                                  sorted((s.get("with") or {}).keys()),
                                  sorted((s.get("env") or {}).keys())])
            js[k] = [sorted(v.keys()), str(v.get("runs-on"))[:100],
                     str(v.get("strategy"))[:200], steps]
    struct["jobs"] = js
    return hashlib.sha1(json.dumps(struct, sort_keys=True).encode()).hexdigest()[:16]


def fetch_one(task):
    repo, path, sha, updated = task
    u = f"https://cdn.jsdelivr.net/gh/{repo}@{sha}/{path}"
    for attempt in range(RETRIES):
        try:
            r = requests.get(u, timeout=40)
            if r.status_code == 200:
                txt = r.text
                return {"repository": repo, "path": path, "sha": sha, "updated": updated,
                        "status": 200, "bytes": len(txt),
                        "text_hash": hashlib.sha1(txt.encode()).hexdigest()[:16],
                        "fp": structural_fp(txt)}
            if r.status_code == 404:
                return {"repository": repo, "path": path, "sha": sha, "updated": updated,
                        "status": 404, "bytes": 0, "text_hash": None, "fp": None}
        except Exception:
            time.sleep(1 + attempt)
    return {"repository": repo, "path": path, "sha": sha, "updated": updated,
            "status": -1, "bytes": 0, "text_hash": None, "fp": None}


done = set()
if os.path.exists(OUT):
    with open(OUT) as f:
        for line in f:
            try:
                d = json.loads(line); done.add((d["repository"], d["path"], d["sha"]))
            except Exception:
                pass

tasks = []
for line in open(ATOM):
    d = json.loads(line)
    branch = d.get("branch")
    if not branch:
        continue
    seen = set()
    for e in d["entries"][:20]:
        key = (d["repository"], d["path"], e["sha"])
        if key in done or key in seen:
            continue
        seen.add(key)
        tasks.append((d["repository"], d["path"], e["sha"], e["updated"]))

print(f"todo {len(tasks)}, done {len(done)}", flush=True)
t0 = time.time(); n = 0
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    futs = [ex.submit(fetch_one, t) for t in tasks]
    for fut in as_completed(futs):
        d = fut.result()
        f.write(json.dumps(d) + "\n"); f.flush(); n += 1
        if n % 500 == 0:
            rate = n / max(time.time() - t0, 1)
            print(f"{n}/{len(tasks)}  {rate:.1f}/s  eta {(len(tasks)-n)/max(rate,0.1)/60:.0f} min", flush=True)
print(f"done {n} in {(time.time()-t0)/60:.1f} min", flush=True)
