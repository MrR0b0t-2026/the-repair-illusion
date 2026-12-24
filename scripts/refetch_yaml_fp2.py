#!/usr/bin/env python3
"""Re-fetch workflow YAML and compute a full semantic fingerprint (parsed YAML minus display names)."""
import json, os, time, hashlib
import requests, yaml
from concurrent.futures import ThreadPoolExecutor, as_completed

ATOM = "data/atom_entries.jsonl"
OUT = "data/yaml_fps2.jsonl"
WORKERS = 16
RETRIES = 4


def strip_names(obj):
    if isinstance(obj, dict):
        return {k: strip_names(v) for k, v in obj.items() if k != "name"}
    if isinstance(obj, list):
        return [strip_names(v) for v in obj]
    return obj


def semantic_fp(text):
    try:
        d = yaml.safe_load(text)
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    return hashlib.sha1(json.dumps(strip_names(d), sort_keys=True, default=str).encode()).hexdigest()[:16]


def fetch_one(task):
    repo, path, sha, updated = task
    u = f"https://fastly.jsdelivr.net/gh/{repo}@{sha}/{path}"
    for attempt in range(RETRIES):
        try:
            r = requests.get(u, timeout=40)
            if r.status_code == 200:
                txt = r.text
                return {"repository": repo, "path": path, "sha": sha, "updated": updated,
                        "status": 200, "bytes": len(txt),
                        "text_hash": hashlib.sha1(txt.encode()).hexdigest()[:16],
                        "fp2": semantic_fp(txt)}
            if r.status_code == 404:
                return {"repository": repo, "path": path, "sha": sha, "updated": updated,
                        "status": 404, "bytes": 0, "text_hash": None, "fp2": None}
        except Exception:
            time.sleep(1 + attempt)
    return {"repository": repo, "path": path, "sha": sha, "updated": updated,
            "status": -1, "bytes": 0, "text_hash": None, "fp2": None}


done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        try:
            d = json.loads(line); done.add((d["repository"], d["path"], d["sha"]))
        except Exception:
            pass

tasks = []
for line in open(ATOM):
    d = json.loads(line)
    if not d.get("branch"):
        continue
    seen = set()
    for e in d["entries"][:20]:
        key = (d["repository"], d["path"], e["sha"])
        if key in done or key in seen:
            continue
        seen.add(key); tasks.append((d["repository"], d["path"], e["sha"], e["updated"]))

print("todo", len(tasks), flush=True)
t0 = time.time(); n = 0
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    futs = [ex.submit(fetch_one, t) for t in tasks]
    for fut in as_completed(futs):
        d = fut.result()
        f.write(json.dumps(d) + "\n"); f.flush(); n += 1
        if n % 1000 == 0:
            print(f"{n}/{len(tasks)}  {n/max(time.time()-t0,1):.1f}/s", flush=True)
print(f"done {n} in {(time.time()-t0)/60:.1f} min", flush=True)
