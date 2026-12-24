#!/usr/bin/env python3
"""Regenerate all paper figures from the derived data files.

Inputs are produced by scripts/analyze_v04.py and the panel pipeline; no number
in a figure is hard-coded here.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
    "font.size": 8,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "legend.fontsize": 7,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42,
    "mathtext.fontset": "stix",
})

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "figures")
os.makedirs(OUT, exist_ok=True)
C1, C2, C3 = "#2F6D9E", "#B9D3E8", "#C0392B"

# ---------------------------------------------------------------- concentration
p = pd.read_parquet(os.path.join(ROOT, "data/workflow_panel.parquet"))
s = pd.read_csv(os.path.join(ROOT, "data/streak_distribution.csv"))
fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.05))

f = np.sort(p.loc[p.failures > 0, "failures"].values)[::-1]
cum = np.cumsum(f) / f.sum()
x = np.arange(1, len(f) + 1) / len(f) * 100
ax[0].plot(x, cum * 100, color=C1, lw=1.2)
ax[0].plot([0, 100], [0, 100], ":", color="grey", lw=0.8)
k = int(len(f) * 0.01)
ax[0].scatter([1], [cum[k - 1] * 100], s=12, color=C3, zorder=5)
ax[0].annotate(f"top 1% = {cum[k-1]*100:.1f}%", (1, cum[k - 1] * 100),
               xytext=(12, -18), textcoords="offset points", fontsize=6.5)
ax[0].set_xlabel("Workflows ranked by failures (%)")
ax[0].set_ylabel("Cumulative failures (%)")
ax[0].set_title("(a) Concentration across workflows")
ax[0].set_xlim(0, 100); ax[0].set_ylim(0, 100)

ths = [10, 30, 50, 100]
cnt = [(p.failures >= t).sum() for t in ths]
ax[1].bar([str(t) for t in ths], cnt, color=C1, width=0.65)
for i, c in enumerate(cnt):
    ax[1].text(i, c * 1.02, f"{c:,}", ha="center", va="bottom", fontsize=6.5)
ax[1].set_xlabel("Minimum failures per workflow")
ax[1].set_ylabel("Workflows")
ax[1].set_title("(b) Workflows by failure-count threshold")
ax[1].set_ylim(0, max(cnt) * 1.18)

shares = s.fails / s.fails.sum() * 100
bars = ax[2].bar([str(b).replace("-", "–") for b in s.bucket], shares,
                 color=[C2, "#7FA8C9", "#4C86B0", C1, "#1F4E6E", "#173B52", "#0F2A3A", C3])
for i, v in enumerate(shares):
    ax[2].text(i, v + 0.7, f"{v:.1f}", ha="center", fontsize=5.8, rotation=90, va="bottom")
ax[2].set_xlabel("Failure streak length")
ax[2].set_ylabel("Share of failures (%)")
ax[2].set_title("(c) Share of failures by streak length")
ax[2].set_ylim(0, 30)
ax[2].tick_params(axis="x", labelsize=6)

fig.tight_layout(pad=0.4)
fig.savefig(os.path.join(OUT, "fig_concentration.pdf"), bbox_inches="tight")
plt.close(fig)

# ----------------------------------------------------------------------- cost
c = pd.read_csv(os.path.join(ROOT, "data/job_hours_by_streak.csv")).set_index("bucket").loc[["1", "2-9", "10-49", "50+"]]
fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.2))
x = np.arange(len(c)); w = 0.38
ax[0].bar(x - w / 2, c.job_hours / 1e6, w, label="All jobs in failed runs", color=C2)
ax[0].bar(x + w / 2, c.failed_job_hours / 1e6, w, label="Failed jobs", color=C1)
for i, v in enumerate(c.job_hours / 1e6):
    ax[0].text(i - w / 2, v + 0.07, f"{v:.2f}", ha="center", fontsize=6.5)
ax[0].set_xticks(x); ax[0].set_xticklabels(["1", "2–9", "10–49", r"$\geq$50"])
ax[0].set_xlabel("Failure streak length"); ax[0].set_ylabel("Million job-hours")
ax[0].set_title("(a) Job-hours by streak length")
ax[0].legend(frameon=False, fontsize=6.5, loc="upper left")
ax[0].set_ylim(0, 4.6)

sh = c.job_hours / c.job_hours.sum() * 100
sf = c.failed_job_hours / c.failed_job_hours.sum() * 100
ax[1].bar(x - w / 2, sh, w, label="Share of all job-hours", color=C2)
ax[1].bar(x + w / 2, sf, w, label="Share of failed job-hours", color=C1)
for i, (a, b) in enumerate(zip(sh, sf)):
    ax[1].text(i - w / 2, a + 0.8, f"{a:.1f}%", ha="center", fontsize=6.2)
    ax[1].text(i + w / 2, b + 0.8, f"{b:.1f}%", ha="center", fontsize=6.2)
ax[1].set_xticks(x); ax[1].set_xticklabels(["1", "2–9", "10–49", r"$\geq$50"])
ax[1].set_xlabel("Failure streak length"); ax[1].set_ylabel("Share (%)")
ax[1].set_title("(b) Share of job-hours")
ax[1].legend(frameon=False, fontsize=6.5, loc="upper left")
ax[1].set_ylim(0, 42)

fig.tight_layout(pad=0.4)
fig.savefig(os.path.join(OUT, "fig_cost.pdf"), bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------ design ladder
L = pd.read_csv(os.path.join(ROOT, "data/design_ladder.csv"))
designs = ["Fixed effects", "Paired pre/post", "Unmatched pseudo-event",
           "Matched pseudo-event", "Matched, workflow-only"]
fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.15))
for i, outcome in enumerate(["Failure rate", "Streak starts"]):
    d = L[L.outcome == outcome].set_index("design").loc[designs]
    y = np.arange(len(designs))
    ax[i].errorbar(d.est, y, xerr=[d.est - d.lo, d.hi - d.est], fmt="o", color=C1,
                   capsize=2, ms=3, lw=1)
    ax[i].axvline(0, color=C3, lw=0.8, ls="--")
    ax[i].set_yticks(y)
    ax[i].set_yticklabels(designs if i == 0 else [""] * len(designs))
    ax[i].set_xlabel("Effect (percentage points, 95% int.)")
    ax[i].set_title(f"({'ab'[i]}) {outcome}")
    ax[i].grid(axis="x", alpha=0.25, lw=0.5)
    ax[i].set_ylim(-0.6, len(designs) - 0.4)
    ax[i].invert_yaxis()
fig.tight_layout(pad=0.4)
fig.savefig(os.path.join(OUT, "fig_did.pdf"), bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------- heterogeneity
H = pd.read_csv(os.path.join(ROOT, "data/heterogeneity.csv"))
fig, ax = plt.subplots(figsize=(3.45, 1.9))
ax.errorbar(H.pre_level, H.did, yerr=[H.did - H.lo, H.hi - H.did], fmt="o",
            color=C1, capsize=2, ms=3.5, lw=1)
for _, r in H.iterrows():
    ax.annotate(f"n={int(r.n)}", (r.pre_level, r.hi), xytext=(0, 3),
                textcoords="offset points", fontsize=6, ha="center")
ax.axhline(0, color=C3, lw=0.8, ls="--")
ax.set_xlabel("Pre-change failure rate (%)")
ax.set_ylabel("Matched DiD (percentage points)")
ax.set_xlim(-5, 110)
ax.set_ylim(H.lo.min() - 2.5, H.hi.max() + 3.5)
ax.set_title("Effect of a change by pre-change failure level")
fig.tight_layout(pad=0.2)
fig.savefig(os.path.join(OUT, "fig_hetero.pdf"), bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------------------ design schematic
fig, ax = plt.subplots(figsize=(3.45, 1.35))
ax.set_xlim(-16.6, 2.4); ax.set_ylim(-1.35, 1.15)
ax.axis("off")
ax.add_patch(Rectangle((-15, -0.22), 1, 0.44, color="#B9D3E8", alpha=0.95))
ax.add_patch(Rectangle((-14, -0.22), 1, 0.44, color="#7FA8C9", alpha=0.95))
ax.axvline(-14, color=C1, lw=1.4, ls="--")
ax.text(-14.5, 0.36, "pre", ha="center", fontsize=7)
ax.text(-13.5, 0.36, "post", ha="center", fontsize=7)
ax.text(-14, -0.62, "pseudo-event $t-14$d", ha="center", fontsize=7, color=C1)
ax.add_patch(Rectangle((-1, -0.22), 1, 0.44, color="#F2C9C2", alpha=0.95))
ax.add_patch(Rectangle((0, -0.22), 1, 0.44, color="#D9887B", alpha=0.95))
ax.axvline(0, color=C3, lw=1.4)
ax.text(-0.5, 0.36, "pre", ha="center", fontsize=7)
ax.text(0.5, 0.36, "post", ha="center", fontsize=7)
ax.text(0, -0.62, "change $t$", ha="center", fontsize=7, color=C3)
ax.annotate("", xy=(-14, 0.86), xytext=(0, 0.86),
            arrowprops=dict(arrowstyle="<->", lw=0.8, ls="--", color="black"))
ax.text(-7, 0.94, "14 days", ha="center", fontsize=7)
ax.text(-8, -1.15, "windows: 24 hours each", ha="center", fontsize=6.5, color="grey")
fig.tight_layout(pad=0.1)
fig.savefig(os.path.join(OUT, "fig_design.pdf"), bbox_inches="tight")
plt.close(fig)

print("figures written")
