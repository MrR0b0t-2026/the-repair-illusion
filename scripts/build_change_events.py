#!/usr/bin/env python3
"""Build run-level exposure dataset and estimate how workflow changes affect streak starts/ends."""
import json
import numpy as np
import pandas as pd
import duckdb
import pyfixest as pf

SAMPLE = "data/event_sample.csv"
YAML = "data/yaml_fps.jsonl"
OUT_EVENTS = "data/change_timeline.parquet"
OUT_RUNS = "data/run_events.parquet"


def build_timeline():
    rows = []
    with open(YAML) as f:
        for line in f:
            d = json.loads(line)
            if d.get("status") == 200 and d.get("fp"):
                rows.append(d)
    y = pd.DataFrame(rows)
    y["ts"] = pd.to_datetime(y.updated, utc=True, errors="coerce")
    y = y.dropna(subset=["ts"]).sort_values(["repository", "path", "ts"])
    y = y.drop_duplicates(["repository", "path", "sha"])
    g = y.groupby(["repository", "path"], sort=False)
    y["prev_fp"] = g.fp.shift()
    y["prev_text"] = g.text_hash.shift()
    y["structural_change"] = (y.fp != y.prev_fp) & y.prev_fp.notna()
    y["cosmetic_change"] = (y.fp == y.prev_fp) & (y.text_hash != y.prev_text) & y.prev_text.notna()
    y.to_parquet(OUT_EVENTS, index=False)
    print("timeline rows", len(y), "workflows", y.groupby(["repository", "path"]).ngroups,
          "structural changes", int(y.structural_change.sum()),
          "cosmetic changes", int(y.cosmetic_change.sum()), flush=True)
    return y


def build_runs(sample):
    con = duckdb.connect(); con.execute("SET threads=4")
    con.execute("CREATE TEMP TABLE s(repository VARCHAR, path VARCHAR)")
    con.executemany("INSERT INTO s VALUES (?,?)", list(zip(sample.repository, sample.path)))
    q = """
    WITH r AS (
      SELECT repository, path, run_started_at, conclusion,
             CASE WHEN conclusion='failure' THEN 1 ELSE 0 END AS f, id
      FROM read_parquet('data/runs.parquet')
      WHERE conclusion IN ('success','failure')
        AND (repository, path) IN (SELECT (repository, path) FROM s)
    ),
    o AS (
      SELECT *, row_number() OVER (PARTITION BY repository,path ORDER BY run_started_at, id) rn
      FROM r
    )
    SELECT repository, path, run_started_at, conclusion, f,
           lag(f) OVER (PARTITION BY repository,path ORDER BY rn) AS prev_f,
           id
    FROM o
    """
    d = con.execute(q).fetchdf()
    d["ts"] = pd.to_datetime(d.run_started_at, utc=True)
    d["start"] = ((d.f == 1) & (d.prev_f == 0)).fillna(False).astype(int)
    d["end"] = ((d.f == 0) & (d.prev_f == 1)).fillna(False).astype(int)
    print("runs", len(d), "workflows", d.groupby(["repository", "path"]).ngroups, flush=True)
    return d


def add_exposure(runs, tl):
    out = []
    for (repo, path), r in runs.groupby(["repository", "path"], sort=False):
        t = tl[(tl.repository == repo) & (tl.path == path)].sort_values("ts")
        if len(t) == 0:
            continue
        r = r.sort_values("ts").copy()
        for kind, col, hcol in [("structural_change", "last_struct", "h_struct"), ("cosmetic_change", "last_cosmetic", "h_cosmetic")]:
            ev = t[t[kind]][["ts"]].rename(columns={"ts": col})
            if len(ev):
                r = pd.merge_asof(r, ev, left_on="ts", right_on=col, direction="backward")
                r[hcol] = (r.ts - r[col]).dt.total_seconds() / 3600
            else:
                r[hcol] = np.nan
        r["first_commit"] = t.ts.min()
        r["last_commit"] = t.ts.max()
        out.append(r)
    d = pd.concat(out, ignore_index=True)
    d["wid"] = d.repository + "|" + d.path
    d.to_parquet(OUT_RUNS, index=False)
    print("exposure rows", len(d), flush=True)
    return d


def add_windows(d, col, prefix):
    d = d.copy()
    d[f"{prefix}_0_24"] = ((d[col] >= 0) & (d[col] < 24)).astype(int)
    d[f"{prefix}_24_72"] = ((d[col] >= 24) & (d[col] < 72)).astype(int)
    d[f"{prefix}_72_168"] = ((d[col] >= 72) & (d[col] < 168)).astype(int)
    return d


def fit(d, outcome, prefix, label):
    m = pf.feols(f"{outcome} ~ {prefix}_0_24 + {prefix}_24_72 + {prefix}_72_168 | wid",
                 data=d, vcov={"CRV1": "repository"})
    print(f"\n== {label} | {outcome} (ref: >168h) ==")
    print(m.tidy().round(5).to_string())
    print("N =", m._N)
    return m


def main():
    sample = pd.read_csv(SAMPLE)
    sample["wid"] = sample.repository + "|" + sample.path
    tl = build_timeline()
    runs = build_runs(sample)
    d = add_exposure(runs, tl)
    d = d[d.ts >= d.first_commit].copy()
    d = add_windows(d, "h_struct", "s")
    d = add_windows(d, "h_cosmetic", "c")

    main = d[d.wid.isin(sample.loc[sample.stratum == "main", "wid"])].copy()
    chronic = d[d.wid.isin(sample.loc[sample.stratum == "chronic", "wid"])].copy()

    ms = main[main.h_struct.notna()].copy()
    print("\nmain runs with structural exposure", len(ms), "workflows", ms.wid.nunique(),
          "start rate", round(ms.start.mean(), 5), "end rate", round(ms.end.mean(), 5))
    fit(ms, "start", "s", "main: structural")
    fit(ms, "end", "s", "main: structural")
    mc = main[main.h_cosmetic.notna()].copy()
    print("\nmain runs with cosmetic exposure", len(mc), "workflows", mc.wid.nunique())
    fit(mc, "start", "c", "main: cosmetic placebo")
    if len(chronic):
        cs = chronic[chronic.h_struct.notna()]
        print("\nchronic runs with structural exposure", len(cs), "workflows", cs.wid.nunique())
        fit(cs, "start", "s", "chronic: structural")


if __name__ == "__main__":
    main()
