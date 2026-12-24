#!/usr/bin/env python3
"""Build a workflow-level panel (one row per repository+path) from GHARuns runs.parquet."""
import sys, os, time
import duckdb

INP = sys.argv[1] if len(sys.argv) > 1 else "data/runs.parquet"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/workflow_panel.parquet"
TMP = "data/tmp_duckdb"
os.makedirs(TMP, exist_ok=True)

con = duckdb.connect()
con.execute("SET threads=4")
con.execute("SET memory_limit='6GB'")
con.execute(f"SET temp_directory='{TMP}'")
con.execute("SET preserve_insertion_order=false")

t = time.time()
print("scanning runs ...", flush=True)
con.execute(f"""
CREATE OR REPLACE TABLE base AS
SELECT repository, path, run_started_at, conclusion, run_attempt, event, head_branch, id,
       CASE WHEN conclusion='failure' THEN 1 ELSE 0 END AS f
FROM read_parquet('{INP}')
WHERE conclusion IN ('success','failure')
""")
print(f"base rows: {con.execute('SELECT count(*) FROM base').fetchone()[0]:,}  ({time.time()-t:.0f}s)", flush=True)

print("building streaks ...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE streaks AS
WITH marked AS (
  SELECT *,
         CASE WHEN f <> coalesce(lag(f) OVER (PARTITION BY repository, path ORDER BY run_started_at, id), 1)
              THEN 1 ELSE 0 END AS chg
  FROM base
),
grp AS (
  SELECT *, sum(chg) OVER (PARTITION BY repository, path ORDER BY run_started_at, id) AS sid
  FROM marked
)
SELECT repository, path, sid,
       count(*) AS n,
       sum(f) AS fails,
       min(run_started_at) AS s,
       max(run_started_at) AS e
FROM grp
GROUP BY 1,2,3
HAVING sum(f) > 0
""")
print(f"streaks: {con.execute('SELECT count(*) FROM streaks').fetchone()[0]:,}  ({time.time()-t:.0f}s)", flush=True)

print("aggregating panel ...", flush=True)
con.execute(f"""
COPY (
WITH wf AS (
  SELECT repository, path,
         count(*) AS runs_sf,
         sum(f) AS failures,
         min(run_started_at) AS first_ts,
         max(run_started_at) AS last_ts,
         avg(CASE WHEN run_attempt > 1 THEN 1.0 ELSE 0 END) AS rerun_share,
         avg(CASE WHEN event='push' THEN 1.0 ELSE 0 END) AS push_share,
         avg(CASE WHEN event='pull_request' THEN 1.0 ELSE 0 END) AS pr_share,
         avg(CASE WHEN event='schedule' THEN 1.0 ELSE 0 END) AS schedule_share,
         count(DISTINCT head_branch) AS n_branches
  FROM base GROUP BY 1,2
),
st AS (
  SELECT repository, path,
         count(*) AS n_streaks,
         max(n) AS max_streak,
         sum(CASE WHEN n>=2 THEN fails ELSE 0 END) AS fails_in_ge2,
         sum(CASE WHEN n>=5 THEN fails ELSE 0 END) AS fails_in_ge5,
         sum(CASE WHEN n>=10 THEN fails ELSE 0 END) AS fails_in_ge10,
         max(epoch(CAST(e AS TIMESTAMP)) - epoch(CAST(s AS TIMESTAMP)))/3600.0 AS max_streak_dur_h,
         sum(epoch(CAST(e AS TIMESTAMP)) - epoch(CAST(s AS TIMESTAMP)))/3600.0 AS total_streak_dur_h
  FROM streaks GROUP BY 1,2
)
SELECT wf.*,
       wf.failures * 1.0 / wf.runs_sf AS failure_rate,
       coalesce(st.n_streaks,0) AS n_streaks,
       coalesce(st.max_streak,0) AS max_streak,
       coalesce(st.fails_in_ge2,0) AS fails_in_ge2,
       coalesce(st.fails_in_ge5,0) AS fails_in_ge5,
       coalesce(st.fails_in_ge10,0) AS fails_in_ge10,
       coalesce(st.max_streak_dur_h,0) AS max_streak_dur_h,
       coalesce(st.total_streak_dur_h,0) AS total_streak_dur_h
FROM wf LEFT JOIN st USING (repository, path)
) TO '{OUT}' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
n = con.execute(f"SELECT count(*) FROM read_parquet('{OUT}')").fetchone()[0]
print(f"panel rows: {n:,}  -> {OUT}  ({time.time()-t:.0f}s)", flush=True)
