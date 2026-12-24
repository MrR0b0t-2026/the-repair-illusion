#!/usr/bin/env python3
"""Regenerate every causal number reported in the paper (v0.4).

Outputs
-------
data/v04_numbers.json     matched, workflow-only, difference and tercile estimates
data/fe_results.csv       workflow fixed-effects estimates
data/design_ladder.csv    Fig. 4 input (five designs x two outcomes)
data/heterogeneity.csv    Fig. 5 input (pre-period terciles)

Run from the project root:  python3 scripts/analyze_v04.py
"""
import json
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

MDE_FACTOR = 2.8016  # two-sided alpha=.05, power=.80


def did(d, k):
    """Within-event difference-in-differences for outcome k in {f,s,e}."""
    return (d[f"ev_post_{k}"] - d[f"ev_pre_{k}"]) - (d[f"pl_post_{k}"] - d[f"pl_pre_{k}"])


def mean_ci(x):
    est = x.mean()
    se = x.std(ddof=1) / np.sqrt(len(x))
    return est, se, est - 1.96 * se, est + 1.96 * se


def tost(est, se, delta):
    return max(1 - stats.norm.cdf((delta - est) / se),
               stats.norm.cdf((-delta - est) / se))


# ---------------------------------------------------------------- matched sample
m = pd.read_csv("data/matched_placebo2.csv")
w = pd.read_csv("data/matched_placebo_wfonly.csv")
for d in (m, w):
    d["key"] = d.repo + "|" + d.path + "|" + pd.to_datetime(d.t, utc=True).astype(str)
m = m.drop_duplicates("key").reset_index(drop=True)
w = w.drop_duplicates("key").reset_index(drop=True)
m["wf_only"] = m.key.isin(set(w.key))

out = {"n_matched": len(m), "n_matched_flows": int(m.groupby(["repo", "path"]).ngroups),
       "n_wf_only": int(m.wf_only.sum())}

for k, lab in [("f", "failure"), ("s", "starts"), ("e", "ends")]:
    est, se, lo, hi = mean_ci(did(m, k))
    out[lab] = {"est": est * 100, "lo": lo * 100, "hi": hi * 100, "mde": MDE_FACTOR * se * 100,
                "tost2": tost(est, se, 0.02), "tost3": tost(est, se, 0.03), "tost4": tost(est, se, 0.04)}
    sub = m[m.wf_only]
    est, se, lo, hi = mean_ci(did(sub, k))
    out[f"wf_{lab}"] = {"est": est * 100, "lo": lo * 100, "hi": hi * 100, "mde": MDE_FACTOR * se * 100,
                        "tost2": tost(est, se, 0.02), "tost3": tost(est, se, 0.03), "tost4": tost(est, se, 0.04)}
    r = sm.OLS(did(m, k), sm.add_constant(m[["wf_only"]].astype(float))).fit(
        cov_type="cluster", cov_kwds={"groups": m.groupby(["repo", "path"]).ngroup()})
    out[f"diff_{lab}"] = {"b": r.params["wf_only"] * 100, "se": r.bse["wf_only"] * 100,
                          "p": r.pvalues["wf_only"]}

# ------------------------------------------------------------------- terciles
m["ter"] = pd.qcut(m.ev_pre_f, 3, labels=False, duplicates="drop")
rows = []
for t, g in m.groupby("ter"):
    est, se, lo, hi = mean_ci(did(g, "f"))
    out[f"ter{int(t)}"] = {"n": len(g), "pre": g.ev_pre_f.mean(), "est": est * 100,
                           "lo": lo * 100, "hi": hi * 100, "median": did(g, "f").median() * 100}
    rows.append({"tercile": int(t), "n": len(g), "pre_level": g.ev_pre_f.mean() * 100,
                 "did": est * 100, "lo": lo * 100, "hi": hi * 100,
                 "spread": did(g, "f").std(ddof=1) * 100})
pd.DataFrame(rows).to_csv("data/heterogeneity.csv", index=False)

# --------------------------------------------------------------- paired design
p = pd.read_csv("data/paired_structural_24h.csv")
paired = {}
for k, lab in [("fail", "failure"), ("start", "starts"), ("end", "ends")]:
    est, se, lo, hi = mean_ci(p[f"post_{k}"] - p[f"pre_{k}"])
    paired[lab] = {"est": est * 100, "lo": lo * 100, "hi": hi * 100}
out["paired"] = paired
out["n_paired"] = len(p)

# ------------------------------------------------------------ unmatched design
pd_ = pd.read_csv("data/placebo_dates.csv")
u = pd_[ (pd_.kind == "structural") & (pd_.pl14_ok == True) ]
unmatched = {}
for k, lab in [("fail", "failure"), ("start", "starts")]:
    x = (u[f"ev_post_{k}"] - u[f"ev_pre_{k}"]) - (u[f"pl14_post_{k}"] - u[f"pl14_pre_{k}"])
    est, se, lo, hi = mean_ci(x)
    unmatched[lab] = {"est": est * 100, "lo": lo * 100, "hi": hi * 100}
out["unmatched"] = unmatched
out["n_unmatched"] = len(u)

json.dump(out, open("data/v04_numbers.json", "w"), indent=1)

# ------------------------------------------------------------ fixed effects
r = pd.read_parquet("data/run_events.parquet")
r = r[r.h_struct.notna()].copy()
r["f"] = pd.to_numeric(r.f, errors="coerce").fillna(0).astype(float)
r["prev_f"] = pd.to_numeric(r.prev_f, errors="coerce").fillna(-1).astype(float)
r["start"] = ((r.f == 1) & (r.prev_f == 0)).astype(float)
r["end"] = ((r.f == 0) & (r.prev_f == 1)).astype(float)
h = r.h_struct.astype(float).values
r["b1"] = (h < 24).astype(float)
r["b2"] = ((h >= 24) & (h < 72)).astype(float)
r["b3"] = ((h >= 72) & (h < 168)).astype(float)


def fe(y):
    d = r.groupby("wid")[[y, "b1", "b2", "b3"]].transform(lambda x: x - x.mean())
    X, Y = d[["b1", "b2", "b3"]].values, d[y].values
    XtX = X.T @ X
    beta = np.linalg.solve(XtX, X.T @ Y)
    resid = Y - X @ beta
    g = pd.factorize(r.repository.values)[0]
    G = g.max() + 1
    n, k = X.shape
    meat = np.zeros((k, k))
    df = pd.DataFrame(X * resid[:, None]); df["g"] = g
    for _, sub in df.groupby("g"):
        s = sub.iloc[:, :k].sum().values
        meat += np.outer(s, s)
    bread = np.linalg.inv(XtX)
    V = bread @ meat @ bread * (G / (G - 1)) * ((n - 1) / (n - k))
    se = np.sqrt(np.diag(V))
    return beta * 100, se * 100, 2 * (1 - stats.norm.cdf(np.abs(beta / se)))


fe_rows = []
for y, lab in [("f", "failure"), ("start", "starts"), ("end", "ends")]:
    b, se, pv = fe(y)
    for i, win in enumerate(["0-24h", "24-72h", "72-168h"]):
        fe_rows.append({"outcome": lab, "window": win, "est_pp": b[i], "se_pp": se[i], "p": pv[i]})
pd.DataFrame(fe_rows).to_csv("data/fe_results.csv", index=False)

# ------------------------------------------------------------- figure 4 input
ladder = []
for lab, key in [("Failure rate", "failure"), ("Streak starts", "starts")]:
    ladder.append({"outcome": lab, "design": "Fixed effects",
                   "est": float(np.mean([x["est_pp"] for x in fe_rows if x["outcome"] == key and x["window"] == "0-24h"])),
                   "lo": float(np.mean([x["est_pp"] - 1.96 * x["se_pp"] for x in fe_rows if x["outcome"] == key and x["window"] == "0-24h"])),
                   "hi": float(np.mean([x["est_pp"] + 1.96 * x["se_pp"] for x in fe_rows if x["outcome"] == key and x["window"] == "0-24h"]))})
    ladder.append({"outcome": lab, "design": "Paired pre/post", **{"est": paired[key]["est"], "lo": paired[key]["lo"], "hi": paired[key]["hi"]}})
    ladder.append({"outcome": lab, "design": "Unmatched pseudo-event", **{"est": unmatched[key]["est"], "lo": unmatched[key]["lo"], "hi": unmatched[key]["hi"]}})
    ladder.append({"outcome": lab, "design": "Matched pseudo-event", **{"est": out[key]["est"], "lo": out[key]["lo"], "hi": out[key]["hi"]}})
    ladder.append({"outcome": lab, "design": "Matched, workflow-only", **{"est": out[f"wf_{key}"]["est"], "lo": out[f"wf_{key}"]["lo"], "hi": out[f"wf_{key}"]["hi"]}})
pd.DataFrame(ladder).to_csv("data/design_ladder.csv", index=False)

print(json.dumps(out, indent=1)[:1200])
print(pd.DataFrame(fe_rows).to_string(index=False))
