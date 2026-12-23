# -*- coding: utf-8 -*-
"""单面板图 2：H2 样本内并列 3 列 vs 合成 1 列 ΔR²（95% CI + k/n 机械期望），英文 Times 风格。"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import scienceplots  # noqa: F401
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FormatStrFormatter, MaxNLocator

DATA = r"F:\期刊论文2\02_数据"
OUTDIR = r"F:\期刊论文2\01_稿子\图表"

plt.style.use(["science", "ieee"])
matplotlib.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman"],
    "mathtext.fontset": "stix", "text.usetex": False,
    "font.size": 10, "axes.linewidth": 0.8, "axes.grid": False,
    "grid.linestyle": "-", "figure.constrained_layout.use": False,
})

ci = pd.read_csv(os.path.join(DATA, "h2_parallel_composite_ci.csv"), encoding="utf-8-sig").set_index("Y")
pv = pd.read_csv(os.path.join(DATA, "parallel_vs_weighted.csv"), encoding="utf-8-sig").set_index("Y")

fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.25))
fig.subplots_adjust(left=0.08, right=0.985, top=0.77, bottom=0.19, wspace=0.34)

titles = ["Revenue growth (YSTZ)", "ROE", "Gross margin (XSMLL)"]
par_color, cmp_color = "#2c5d87", "#c9a86a"

for i, (ax, yk) in enumerate(zip(axes, ["YSTZ", "ROE", "XSMLL"])):
    rp, r = pv.loc[yk], ci.loc[yk]
    n = int(rp["N"])
    par, cmp_ = float(rp["dR2_parallel_3col"]), float(rp["dR2_weighted_1col"])
    par_lo, par_hi = float(r["par_lo"]), float(r["par_hi"])
    cmp_lo, cmp_hi = float(r["cmp_lo"]), float(r["cmp_hi"])
    assert abs(float(r["par_point"]) - par) < 5e-7 and abs(float(r["cmp_point"]) - cmp_) < 5e-7
    raw_ratio = par / cmp_
    net = (par - 3.0 / n) / (cmp_ - 1.0 / n)

    ax.bar([0, 1], [par, cmp_], width=0.56, color=[par_color, cmp_color], edgecolor="none", zorder=2)
    ax.bar([0, 1], [3.0 / n, 1.0 / n], width=0.56, color="white", alpha=0.30, hatch="///", edgecolor="white", lw=0, zorder=3)
    for xpos, mech in [(0, 3.0 / n), (1, 1.0 / n)]:
        ax.plot([xpos - 0.28, xpos + 0.28], [mech, mech], color="#222222", ls="--", lw=1.1, zorder=4)
    ax.errorbar([0, 1], [par, cmp_], yerr=[[par - par_lo, cmp_ - cmp_lo], [par_hi - par, cmp_hi - cmp_]],
                fmt="none", ecolor="#1a1a1a", elinewidth=1.1, capsize=3.5, capthick=1.0, zorder=5)

    ax.set_ylim(0, par_hi * 1.52)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, prune=None))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.4f"))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.minorticks_off()
    ax.tick_params(axis="both", which="both", left=True, bottom=True, right=False, top=False, labelsize=8.5)
    ax.set_xlim(-0.58, 1.58)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Parallel\n(3 cols)", "Composite\n(1 col)"], fontsize=9)
    ax.set_title("%s\n$N = %s$" % (titles[i], f"{n:,}"), fontsize=10, pad=4)
    if i == 0:
        ax.set_ylabel(r"Incremental $\Delta R^2$", fontsize=10)

    top_err = max(par_hi, cmp_hi)
    ax.text(0, par_hi + top_err * 0.03, "%.6f" % par, ha="center", va="bottom", fontsize=7.4, color=par_color)
    ax.text(1, cmp_hi + top_err * 0.03, "%.6f" % cmp_, ha="center", va="bottom", fontsize=7.4, color="#7d5a1e")
    ax.text(0.5, top_err * 1.24, "raw %.2f$\\times$\nnet %.2f$\\times$" % (raw_ratio, net),
            ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#1a1a1a",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

handles = [
    Patch(facecolor=par_color, label="Parallel (3 cols)"),
    Patch(facecolor=cmp_color, label="Composite (1 col)"),
    Line2D([0], [0], color="#1a1a1a", lw=1.3, label="95% cluster CI"),
    Line2D([0], [0], color="#222222", ls="--", lw=1.1, label=r"Null $E[\Delta R^2]=k/n$"),
]
fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.07, 0.995), ncol=4,
           frameon=False, fontsize=8.6, columnspacing=1.1, handletextpad=0.45)
fig.text(0.985, 0.905, "Independent $y$-scales (~32$\\times$ range)",
         ha="right", va="top", fontsize=8.5, style="italic", color="#444444")

stem = os.path.join(OUTDIR, "图2_样本内并列vs合成_20261223")
fig.savefig(stem + ".pdf", bbox_inches="tight")
fig.savefig(stem + ".png", dpi=600, bbox_inches="tight")
fig.savefig(stem + "_preview.png", dpi=170, bbox_inches="tight")
plt.close(fig)
print("saved single-panel Fig 2:", stem)
