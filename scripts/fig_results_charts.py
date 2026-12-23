# -*- coding: utf-8 -*-
"""结果数据图（替代表 7、表 8 —— 图与表不重复）：
  图2：并列 vs 合成（样本内 ΔR²，三维维度 = 资本开支/营收、在建工程/总资产、研发人员数 ln）
  图3：全维并列滚动样本外 DM 检验（对两个基准，标注 BH 校正 q）
数字全部运行时读 CSV，脚本内不重打；图内文字用 ASCII（Times New Roman 无 CJK 字形），中文进图注。
"""
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import scienceplots  # noqa: F401  注册 science / ieee 样式

DATA = "F:/期刊论文2/02_数据"
OUTDIR = r"F:\期刊论文2\01_稿子\图表"

PVW = pd.read_csv(os.path.join(DATA, "parallel_vs_weighted.csv"), encoding="utf-8-sig")
DM = pd.read_csv(os.path.join(DATA, "bh_dm.csv"), encoding="utf-8-sig")

plt.style.use(["science", "ieee"])
matplotlib.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman"],
    "mathtext.fontset": "stix",
    "text.usetex": False,
    "font.size": 10,
    "axes.linewidth": 0.8,
    "grid.linestyle": "-",
})

YS = ["YSTZ", "ROE", "XSMLL"]
YLAB = {"YSTZ": "GROWTH", "ROE": "ROE", "XSMLL": "GROSS MARGIN"}


# ---------------------------------------------------------------- 图 2：并列 vs 合成
def fig_parallel():
    fig, axes = plt.subplots(1, 3, figsize=(7.1, 2.9))
    fig.subplots_adjust(wspace=0.30, top=0.76, bottom=0.18, left=0.07, right=0.99)
    for ax, yk in zip(axes, YS):
        r = PVW[PVW.Y == yk].iloc[0]
        n = int(r["N"])
        par, wgt = float(r["dR2_parallel_3col"]), float(r["dR2_weighted_1col"])
        ratio = par / wgt
        net = (par - 3.0 / n) / (wgt - 1.0 / n)
        retain = float(r["retention_rate"])
        bars = ax.bar([0, 1], [par, wgt], width=0.58,
                      color=["#2c5d87", "#c9a86a"], edgecolor="none")
        ax.set_ylim(0, par * 1.42)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Parallel\n(3 cols)", "Composite\n(1 col)"], fontsize=8.5)
        ax.set_yticks([0, par / 2, par])
        ax.yaxis.set_major_formatter(lambda v, p: "%.5f" % v)
        ax.tick_params(axis="y", labelsize=7.5)
        ax.set_title("%s  (N = %s)" % (YLAB[yk], f"{n:,}"), fontsize=10, pad=6)
        ax.set_xlim(-0.65, 1.65)
        for b, v in zip(bars, (par, wgt)):
            ax.annotate("%.5f" % v, (b.get_x() + b.get_width() / 2, v),
                        xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8)
        ax.text(0.5, 0.97, "ratio %.2f$\\times$\nretain %.1f%%" % (ratio, retain * 100),
                transform=ax.transAxes, ha="center", va="top", fontsize=8.5, fontweight="bold")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.grid(False)
        print("%s: par=%.6f wgt=%.6f ratio=%.2f net=%.2f retain=%.3f R2_base=%.6f" % (
            yk, par, wgt, ratio, net, retain, r["R2_base"]))
    axes[0].set_ylabel("Incremental $R^2$", fontsize=9)
    handles = [plt.Rectangle((0, 0), 1, 1, color="#2c5d87"), plt.Rectangle((0, 0), 1, 1, color="#c9a86a")]
    fig.legend(handles, ["Parallel (3 columns)", "Composite (1 column)"],
               loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=2, frameon=False, fontsize=9.5)
    stem = os.path.join(OUTDIR, "图2_并列vs合成_20261222")
    fig.savefig(stem + ".pdf", bbox_inches="tight")
    fig.savefig(stem + ".png", dpi=600, bbox_inches="tight")
    plt.close(fig)
    print("saved:", stem)


# ---------------------------------------------------------------- 图 3：样本外 DM
def fig_dm():
    sub = DM[DM.model == "Fin+RDI+full"].set_index("Y")
    specs = [("DM_vs_Fin+RDI", "p_DM_vs_Fin+RDI", "q_vs_RDI",
              "vs. Financial controls + R&D intensity"),
             ("DM_vs_Fin+legacy_Innov", "p_DM_vs_Fin+legacy_Innov", "q_vs_innov",
              "vs. Financial controls + legacy index")]
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.55))
    fig.subplots_adjust(wspace=0.38, top=0.72, bottom=0.22, left=0.11, right=0.98)
    for ax, (dc, pc, qc, ttl) in zip(axes, specs):
        ys_pos = np.arange(len(YS))[::-1]
        for yi, yk in zip(ys_pos, YS):
            r = sub.loc[yk]
            v = float(r[dc]); q = float(r[qc]); p = float(r[pc])
            col = "#1f3a64" if q < 0.05 else "#9aa3ad"
            ax.barh(yi, v, height=0.52, color=col, edgecolor="none")
            qtxt = "%.4f" % q
            ptxt = "%.4f" % p if p >= 0.001 else "%.2e" % p
            ax.text(v / 2.0, yi, "DM = %.2f\nq = %s" % (v, qtxt), va="center", ha="center",
                    fontsize=7.4, color=("#ffffff" if q < 0.05 else "#1f1f1f"))
            print("%s | %s: DM=%.4f p=%s q=%s R2_oos=%.4f n=%d" % (ttl, yk, v, ptxt, qtxt, r["R2_oos"], int(r["n"])))
        ax.axvline(0, color="#444", lw=0.8)
        ax.set_yticks(list(ys_pos))
        ax.set_yticklabels(["GROWTH", "ROE", "MARGIN"], fontsize=8.5)
        ax.set_xlim(-5.6, 0.3)
        ax.set_xlabel("Diebold–Mariano statistic (negative = better)", fontsize=8)
        ax.set_xticks([-6, -4, -2, 0])
        ax.set_title(ttl, fontsize=9, pad=8)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.grid(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color="#1f3a64"), plt.Rectangle((0, 0), 1, 1, color="#9aa3ad")]
    fig.legend(handles, ["BH q < 0.05 (family = 81)", "BH q ≥ 0.05"],
               loc="upper center", bbox_to_anchor=(0.5, 0.99), ncol=2, frameon=False, fontsize=9)
    stem = os.path.join(OUTDIR, "图3_样本外DM_20261222")
    fig.savefig(stem + ".pdf", bbox_inches="tight")
    fig.savefig(stem + ".png", dpi=600, bbox_inches="tight")
    plt.close(fig)
    print("saved:", stem)


if __name__ == "__main__":
    fig_parallel()
    fig_dm()
