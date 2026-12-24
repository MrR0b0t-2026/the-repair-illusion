#!/usr/bin/env python3
"""Memory-safe, batched attribution of job-hours to failure-streak lengths."""
import duckdb, os, time, pandas as pd, shutil

TMP = "data/tmp_duckdb"
shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP, exist_ok=True)
con = duckdb.connect()
con.execute("SET threads=3")
con.execute("SET memory_limit='4GB'")
con.execute(f"SET temp_directory='{TMP}'")
con.execute("SET preserve_insertion_order=false")

t = time.time()
print("aggregating jobs by check suite ...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE suite_hours AS
SELECT check_suite_id,
       count(*) AS jobs,
       sum(greatest(epoch(try_cast(completed_at AS TIMESTAMP))-epoch(try_cast(started_at AS TIMESTAMP)),0))/3600.0 AS hours,
       sum(CASE WHEN upper(conclusion)='FAILURE' THEN 1 ELSE 0 END) AS failed_jobs,
       sum(CASE WHEN upper(conclusion)='FAILURE'
                THEN greatest(epoch(try_cast(completed_at AS TIMESTAMP))-epoch(try_cast(started_at AS TIMESTAMP)),0)
                ELSE 0 END)/3600.0 AS failed_hours
FROM read_parquet('data/jobs.parquet')
WHERE check_suite_id IS NOT NULL
GROUP BY 1
""")
print(f"suite_hours {con.execute('SELECT count(*) FROM suite_hours').fetchone()[0]:,} ({time.time()-t:.0f}s)", flush=True)
con.execute("COPY suite_hours TO 'data/suite_hours.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")

parts = []
for k in range(10):
    print(f"batch {k} ...", flush=True)
    con.execute(f"""
    CREATE OR REPLACE TABLE b AS
    WITH base AS (
      SELECT id, check_suite_id, repository, path, run_started_at,
             CASE WHEN conclusion='failure' THEN 1 ELSE 0 END AS f
      FROM read_parquet('data/runs.parquet')
      WHERE conclusion IN ('success','failure') AND hash(repository) % 10 = {k}
    ),
    marked AS (
      SELECT *, CASE WHEN f <> coalesce(lag(f) OVER (PARTITION BY repository,path ORDER BY run_started_at,id),1)
                     THEN 1 ELSE 0 END AS chg
      FROM base
    ),
    grp AS (
      SELECT *, sum(chg) OVER (PARTITION BY repository,path ORDER BY run_started_at,id) AS sid
      FROM marked
    )
    SELECT id, check_suite_id, f,
           count(*) OVER (PARTITION BY repository,path,sid) AS streak_n
    FROM grp
    """)
    con.execute("""
    CREATE OR REPLACE TABLE agg AS
    SELECT CASE WHEN b.streak_n=1 THEN '1' WHEN b.streak_n<10 THEN '2-9'
                WHEN b.streak_n<50 THEN '10-49' ELSE '50+' END AS bucket,
           sum(s.jobs) AS jobs, sum(s.hours) AS job_hours,
           sum(s.failed_jobs) AS failed_jobs, sum(s.failed_hours) AS failed_job_hours
    FROM b JOIN read_parquet('data/suite_hours.parquet') s USING (check_suite_id)
    WHERE b.f=1
    GROUP BY 1
    """)
    d = con.execute("SELECT * FROM agg").fetchdf()
    d["batch"] = k; parts.append(d)
    print(f"  batch {k}: {d.job_hours.sum():,.0f} job-hours ({time.time()-t:.0f}s)", flush=True)

out = pd.concat(parts).groupby("bucket", as_index=False).sum(numeric_only=True)
print(out.to_string(index=False), flush=True)
out.to_csv("data/job_hours_by_streak.csv", index=False)
print(f"done ({time.time()-t:.0f}s)", flush=True)
