#!/usr/bin/env python3
"""Classify workflow changes as structural vs cosmetic directly from commit patch diffs."""
import json, os, re, time
import pandas as pd, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from scipy import stats

OUT = "data/patch_class.jsonl"
WORKERS = 12
MAX_BYTES = 4_000_000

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
targets = m[["repo", "path", "sha", "t"]].drop_duplicates(subset=["repo", "path", "sha"])
print("targets", len(targets), flush=True)

done = set()
if os.path.exists(OUT):
    for line in open(OUT):
        try:
            d = json.loads(line); done.add((d["repo"], d["sha"], d["path"]))
        except Exception:
            pass


def section(text, path):
    # return diff lines for the target file
    blocks = re.split(r"^diff --git ", text, flags=re.M)
    for b in blocks:
        if b.startswith(f"a/{path} "):
            return b
    return ""


def classify(repo, path, sha):
    u = f"https://github.com/{repo}/commit/{sha}.patch"
    for attempt in range(4):
        try:
            r = requests.get(u, timeout=60, headers={"User-Agent": "Mozilla/5.0"}, stream=True)
            if r.status_code == 404:
                return {"repo": repo, "path": path, "sha": sha, "status": 404}
            if r.status_code != 200:
                time.sleep(1 + attempt); continue
            buf = b""
            for ch in r.iter_content(65536):
                buf += ch
                if len(buf) > MAX_BYTES: break
            txt = buf.decode("utf-8", "ignore")
            sec = section(txt, path)
            if not sec:
                return {"repo": repo, "path": path, "sha": sha, "status": 200, "found": 0}
            changed = []
            for line in sec.splitlines():
                if line.startswith(("+++", "---")): continue
                if line[:1] in "+-":
                    s = line[1:].strip()
                    if not s or s.startswith("#"): continue
                    if re.match(r"^-?\s*name\s*:", s): continue
                    changed.append(s)
            # normalize whitespace-only changes
            substantive = [c for c in changed if re.sub(r"\s+", "", c) not in ("",)]
            keys = set()
            for c in substantive:
                mm = re.match(r"^-?\s*([A-Za-z0-9_.-]+)\s*:", c)
                if mm: keys.add(mm.group(1))
            return {"repo": repo, "path": path, "sha": sha, "status": 200, "found": 1,
                    "n_changed": len(substantive),
                    "structural": int(len(substantive) > 0),
                    "keys": sorted(keys)[:20]}
        except Exception:
            time.sleep(1 + attempt)
    return {"repo": repo, "path": path, "sha": sha, "status": -1}


todo = [r for _, r in targets.iterrows() if (r.repo, r.sha, r.path) not in done]
print("todo", len(todo), flush=True)
t0 = time.time(); n = 0
with open(OUT, "a") as f, ThreadPoolExecutor(WORKERS) as ex:
    for fut in as_completed([ex.submit(classify, r.repo, r.path, r.sha) for r in todo]):
        d = fut.result(); f.write(json.dumps(d) + "\n"); f.flush(); n += 1
        if n % 100 == 0:
            print(f"{n}/{len(todo)}  {n/max(time.time()-t0,1):.1f}/s", flush=True)
print(f"done {n} in {time.time()-t0:.0f}s", flush=True)

# merge and DiD
cl = pd.DataFrame([json.loads(l) for l in open(OUT)])
cl = cl[(cl.status == 200) & (cl.found == 1)]
m2 = m.merge(cl[["repo", "path", "sha", "structural"]], on=["repo", "path", "sha"], how="inner")
m2["kind2"] = m2.structural.map({1: "structural", 0: "cosmetic"})
print("\nclassified", len(m2), m2.kind2.value_counts().to_dict())
print(pd.crosstab(m2.kind, m2.kind2).to_string())
for col in ["start", "fail"]:
    m2[f"did_{col}"] = (m2[f"ev_post_{col}"] - m2[f"ev_pre_{col}"]) - (m2[f"pl14_post_{col}"] - m2[f"pl14_pre_{col}"])
    print(f"\n== {col} ==")
    for k, g in m2.groupby("kind2"):
        if len(g) >= 10:
            print(f"  {k}: n={len(g)} DiD={g[f'did_{col}'].mean():+.4f} p={stats.wilcoxon(g[f'did_{col}']).pvalue:.3g}")
m2.to_csv("data/patch_paired.csv", index=False)
