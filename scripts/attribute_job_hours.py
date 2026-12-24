#!/usr/bin/env python3
"""Attribute job-hours to failure-streak lengths (singleton vs long streaks)."""
import duckdb, time, os

TMP = "data/tmp_duckdb"
os.makedirs(TMP, exist_ok=True)
con = duckdb.connect()
con.execute("SET threads=4")
con.execute("SET memory_limit='6GB'")
con.execute(f"SET temp_directory='{TMP}'")
con.execute("SET preserve_insertion_order=false")

t = time.time()
print("building run-level streaks ...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE run_streaks AS
WITH base AS (
  SELECT id, check_suite_id, repository, path, run_started_at,
         CASE WHEN conclusion='failure' THEN 1 ELSE 0 END AS f
  FROM read_parquet('data/runs.parquet')
  WHERE conclusion IN ('success','failure')
),
marked AS (
  SELECT *,
         CASE WHEN f <> coalesce(lag(f) OVER (PARTITION BY repository,path ORDER BY run_started_at,id),1)
              THEN 1 ELSE 0 END AS chg
  FROM base
),
grp AS (
  SELECT *, sum(chg) OVER (PARTITION BY repository,path ORDER BY run_started_at,id) AS sid
  FROM marked
)
SELECT id, check_suite_id, repository, path, run_started_at, f, sid,
       count(*) OVER (PARTITION BY repository,path,sid) AS streak_n
FROM grp
""")
n = con.execute("SELECT count(*) FROM run_streaks").fetchone()[0]
print(f"run_streaks {n:,}  ({time.time()-t:.0f}s)", flush=True)
con.execute("COPY run_streaks TO 'data/run_streaks.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
print(f"written parquet ({time.time()-t:.0f}s)", flush=True)

print("joining jobs to failed runs ...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE failed_runs AS
SELECT id, check_suite_id, streak_n FROM run_streaks WHERE f=1 AND check_suite_id IS NOT NULL
""")
con.execute("""
CREATE OR REPLACE TABLE job_attr AS
SELECT
  CASE WHEN r.streak_n=1 THEN '1'
       WHEN r.streak_n<10 THEN '2-9'
       WHEN r.streak_n<50 THEN '10-49'
       ELSE '50+' END AS bucket,
  count(*) AS jobs,
  sum(greatest(epoch(try_cast(j.completed_at AS TIMESTAMP))-epoch(try_cast(j.started_at AS TIMESTAMP)),0))/3600.0 AS job_hours,
  sum(CASE WHEN upper(j.conclusion)='FAILURE' THEN 1 ELSE 0 END) AS failed_jobs,
  sum(CASE WHEN upper(j.conclusion)='FAILURE' THEN greatest(epoch(try_cast(j.completed_at AS TIMESTAMP))-epoch(try_cast(j.started_at AS TIMESTAMP)),0) ELSE 0 END)/3600.0 AS failed_job_hours
FROM failed_runs r
JOIN read_parquet('data/jobs.parquet') j ON j.check_suite_id = r.check_suite_id
GROUP BY 1
""")
df = con.execute("SELECT * FROM job_attr ORDER BY bucket").fetchdf()
print(df.to_string(index=False), flush=True)
df.to_csv("data/job_hours_by_streak.csv", index=False)
print(f"done ({time.time()-t:.0f}s)", flush=True)
