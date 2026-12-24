#!/usr/bin/env python3
"""Parallel, resumable downloader for the GHARuns parquet files (Zenodo is heavily throttled)."""
import os, sys, time, json, shutil
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://zenodo.org/api/records/23458821/files"
OUT_DIR = "/home/user/ClawsGO/project-20261106-1/data"
CHUNK = 1 * 1024 * 1024
WORKERS = 32
RETRIES = 12


def head_size(url):
    r = requests.head(url, timeout=60, allow_redirects=True)
    r.raise_for_status()
    return int(r.headers["Content-Length"])


def fetch_chunk(url, idx, size, part_dir):
    start = idx * CHUNK
    end = min(start + CHUNK, size) - 1
    want = end - start + 1
    path = os.path.join(part_dir, f"part_{idx:06d}.bin")
    if os.path.exists(path) and os.path.getsize(path) == want:
        return idx, want, True
    tmp = path + ".tmp"
    for attempt in range(RETRIES):
        try:
            r = requests.get(url, headers={"Range": f"bytes={start}-{end}"}, timeout=300)
            if r.status_code in (200, 206) and len(r.content) == want:
                with open(tmp, "wb") as f:
                    f.write(r.content)
                os.replace(tmp, path)
                return idx, want, False
        except Exception:
            pass
        time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"chunk {idx} failed after {RETRIES} attempts")


def main(fname):
    url = f"{BASE}/{fname}/content"
    size = head_size(url)
    n = (size + CHUNK - 1) // CHUNK
    part_dir = os.path.join(OUT_DIR, f"parts_{fname}")
    os.makedirs(part_dir, exist_ok=True)
    print(f"[{time.strftime('%H:%M:%S')}] {fname}: {size/1e9:.2f} GB, {n} chunks, {WORKERS} workers", flush=True)

    done = 0
    t0 = time.time()
    last = t0
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(fetch_chunk, url, i, size, part_dir) for i in range(n)]
        for fut in as_completed(futs):
            idx, want, cached = fut.result()
            done += want
            now = time.time()
            if now - last >= 30 or done == size:
                speed = done / max(now - t0, 1) / 1024
                pct = done / size * 100
                eta = (size - done) / max(done / max(now - t0, 1), 1) / 60
                print(f"[{time.strftime('%H:%M:%S')}] {pct:5.1f}%  {done/1e9:.2f}/{size/1e9:.2f} GB  "
                      f"{speed:.0f} KB/s  ETA {eta:.0f} min", flush=True)
                last = now

    out = os.path.join(OUT_DIR, fname)
    tmp_out = out + ".assembling"
    with open(tmp_out, "wb") as w:
        for i in range(n):
            with open(os.path.join(part_dir, f"part_{i:06d}.bin"), "rb") as r:
                shutil.copyfileobj(r, w, 8 * 1024 * 1024)
    os.replace(tmp_out, out)
    actual = os.path.getsize(out)
    print(f"[{time.strftime('%H:%M:%S')}] assembled {out}: {actual} bytes (expected {size})", flush=True)
    if actual != size:
        raise SystemExit("size mismatch")
    shutil.rmtree(part_dir)
    print(f"[{time.strftime('%H:%M:%S')}] done in {(time.time()-t0)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "runs.parquet")
