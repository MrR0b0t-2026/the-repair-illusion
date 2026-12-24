#!/usr/bin/env python3
"""Exact distribution of failure-streak lengths over the full runs table (batched for memory)."""
import duckdb, os, shutil, pandas as pd

TMP = "data/tmp_duckdb"
shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP, exist_ok=True)
con = duckdb.connect(); con.execute("SET threads=3"); con.execute("SET memory_limit='4GB'")
con.execute(f"SET temp_directory='{TMP}'"); con.execute("SET preserve_insertion_order=false")

parts = []
for k in range(10):
    con.execute(f"""
    CREATE OR REPLACE TABLE b AS
    WITH base AS (
      SELECT repository, path, run_started_at, id,
             CASE WHEN conclusion='failure' THEN 1 ELSE 0 END AS f
      FROM read_parquet('data/runs.parquet')
      WHERE conclusion IN ('success','failure') AND hash(repository) % 10 = {k}
    ),
    marked AS (
      SELECT *, CASE WHEN f <> coalesce(lag(f) OVER (PARTITION BY repository,path ORDER BY run_started_at,id),1)
                     THEN 1 ELSE 0 END AS chg FROM base
    )
    SELECT *, sum(chg) OVER (PARTITION BY repository,path ORDER BY run_started_at,id) AS sid FROM marked
    """)
    con.execute("""
    CREATE OR REPLACE TABLE s AS
    SELECT repository, path, sid, count(*) AS n, sum(f) AS fails
    FROM b GROUP BY 1,2,3 HAVING sum(f) > 0
    """)
    con.execute("""
    CREATE OR REPLACE TABLE agg AS
    SELECT CASE WHEN n=1 THEN '1' WHEN n=2 THEN '2' WHEN n<5 THEN '3-4'
                WHEN n=5 THEN '5' WHEN n<10 THEN '6-9' WHEN n=10 THEN '10'
                WHEN n<51 THEN '11-50' ELSE '>50' END AS bucket,
           count(*) AS streaks, sum(n) AS runs, sum(fails) AS fails
    FROM s GROUP BY 1
    """)
    d = con.execute("SELECT * FROM agg").fetchdf(); d["batch"] = k; parts.append(d)
    print(f"batch {k}: {int(d.streaks.sum()):,} streaks", flush=True)

out = pd.concat(parts).groupby("bucket", as_index=False).sum(numeric_only=True)
order = ["1", "2", "3-4", "5", "6-9", "10", "11-50", ">50"]
out["bucket"] = pd.Categorical(out.bucket, order, ordered=True)
out = out.sort_values("bucket")
print(out.to_string(index=False))
out.to_csv("data/streak_distribution.csv", index=False)
print("totals", int(out.streaks.sum()), int(out.fails.sum()))
