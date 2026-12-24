#!/usr/bin/env python3
"""Retry failed Atom fetches using the repository's real default branch (from GitHub HTML)."""
import json, re, time
import requests
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed

NS = {"a": "http://www.w3.org/2005/Atom"}
PATH = "data/atom_entries.jsonl"
WORKERS = 10


def default_branch(repo):
    try:
        r = requests.get(f"https://github.com/{repo}", timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code == 200:
            m = re.search(r'"defaultBranch":"([^"]+)"', r.text)
            if m:
                return m.group(1)
    except Exception:
        pass
    return None


def feed(repo, path, branch):
    u = f"https://github.com/{repo}/commits/{branch}/{path}.atom"
    for attempt in range(3):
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
                return ents
            if r.status_code == 404:
                return []
        except Exception:
            time.sleep(1 + attempt)
    return []


def work(row):
    repo, path = row["repository"], row["path"]
    br = default_branch(repo)
    if not br:
        return row
    ents = feed(repo, path, br)
    if ents:
        row["branch"] = br
        row["entries"] = ents
    return row


rows = [json.loads(l) for l in open(PATH)]
todo = [r for r in rows if not r.get("branch")]
print(f"retry {len(todo)} of {len(rows)}", flush=True)
t0 = time.time(); fixed = 0
with ThreadPoolExecutor(WORKERS) as ex:
    futs = {ex.submit(work, r): i for i, r in enumerate(todo)}
    for fut in as_completed(futs):
        r = fut.result()
        if r.get("branch"):
            # replace in rows by identity of repo/path
            for j, old in enumerate(rows):
                if old["repository"] == r["repository"] and old["path"] == r["path"]:
                    rows[j] = r; break
            fixed += 1
        if fixed % 50 == 0 and fixed:
            print(f"fixed {fixed}  {time.time()-t0:.0f}s", flush=True)
with open(PATH, "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print(f"fixed {fixed}, remaining {sum(1 for r in rows if not r.get('branch'))}", flush=True)
