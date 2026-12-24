#!/usr/bin/env python3
"""Fetch commit patches for paired-analysis events and classify workflow-only vs mixed commits."""
import json, os, re, time
import pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor, as_completed

TL = "data/change_timeline.parquet"
PAIR = ["data/paired_structural_24h.csv", "data/paired_cosmetic_24h.csv"]
OUT = "data/commit_files.jsonl"
WORKERS = 14
MAX_BYTES = 4_000_000

tl = pd.read_parquet(TL)
tl["ts"] = pd.to_datetime(tl.ts, utc=True)
ev = tl[tl.structural_change | tl.cosmetic_change][["repository", "path", "sha", "ts"]]

targets = []
for f in PAIR:
    if not os.path.exists(f):
        continue
    d = pd.read_csv(f)
    if len(d) == 0:
        continue
    d["t"] = pd.to_datetime(d.t, utc=True)
    m = d.merge(ev, left_on=["repo", "path", "t"], right_on=["repository", "path", "ts"], how="inner")
    targets.append(m[["repo", "sha"]])
t = pd.concat(targets).drop_duplicates() if targets else pd.DataFrame(columns=["repo", "sha"])
print("unique repo-sha", len(t), flush=True)

done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        try:
            d = json.loads(line); done.add((d["repo"], d["sha"]))
        except Exception:
            pass


def fetch(row):
    repo, sha = row.repo, row.sha
    if (repo, sha) in done:
        return None
    u = f"https://github.com/{repo}/commit/{sha}.patch"
    for attempt in range(4):
        try:
            r = requests.get(u, timeout=60, headers={"User-Agent": "Mozilla/5.0"}, stream=True)
            if r.status_code == 404:
                return {"repo": repo, "sha": sha, "status": 404, "n_files": 0, "n_wf": 0, "n_code": 0}
            if r.status_code != 200:
                time.sleep(1 + attempt); continue
            buf = b""
            for chunk in r.iter_content(65536):
                buf += chunk
                if len(buf) > MAX_BYTES:
                    break
            txt = buf.decode("utf-8", "ignore")
            files = re.findall(r"^diff --git a/(.+?) b/", txt, re.M)
            wf = [f for f in files if f.startswith(".github/workflows/")]
            code = [f for f in files if not f.startswith(".github/workflows/")]
            return {"repo": repo, "sha": sha, "status": 200, "n_files": len(files),
                    "n_wf": len(wf), "n_code": len(code),
                    "workflow_only": int(len(files) > 0 and len(code) == 0),
                    "truncated": int(len(buf) >= MAX_BYTES)}
        except Exception:
            time.sleep(1 + attempt)
    return {"repo": repo, "sha": sha, "status": -1, "n_files": 0, "n_wf": 0, "n_code": 0}


rows = [r for _, r in t.iterrows() if (r.repo, r.sha) not in done]
print("todo", len(rows), flush=True)
t0 = time.time(); n = 0
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    futs = [ex.submit(fetch, r) for r in rows]
    for fut in as_completed(futs):
        d = fut.result()
        if d is None:
            continue
        f.write(json.dumps(d) + "\n"); f.flush(); n += 1
        if n % 200 == 0:
            print(f"{n}/{len(rows)}  {n/max(time.time()-t0,1):.1f}/s", flush=True)
print(f"done {n} in {(time.time()-t0)/60:.1f} min", flush=True)
