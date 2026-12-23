# -*- coding: utf-8 -*-
"""图 2（H2 样本内+样本外双面板）与图 3（H3 三态定界森林图），JTAER 英文 Times 风格。

数据全部运行时读已核验 CSV（Panel A CI 来自 compute_h2_panelA_ci.py 的 1,000 次公司簇 bootstrap）。
图 3 不画已撤回的 δ_lit；参考线为 δ_main 与各结局 δ_rel，右侧双列色块分别给主界/相对界判定。
"""
import os
import re

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import scienceplots  # noqa: F401
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.transforms import blended_transform_factory
from matplotlib.ticker import FormatStrFormatter, MaxNLocator

DATA = r"F:\期刊论文2\02_数据"
OUTDIR = r"F:\期刊论文2\01_稿子\图表"

plt.style.use(["science", "ieee"])
matplotlib.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman"],
    "mathtext.fontset": "stix",
    "text.usetex": False,
    "font.size": 10,
    "axes.linewidth": 0.8,
    "axes.grid": False,
    "grid.linestyle": "-",
    "figure.constrained_layout.use": False,
})

YS = ["YSTZ", "ROE", "XSMLL"]


# ============================================================
# 图 2：H2 样本内 + 样本外联合双面板（上下排布）
# ============================================================
def build_fig2():
    ci = pd.read_csv(os.path.join(DATA, "h2_parallel_composite_ci.csv"), encoding="utf-8-sig").set_index("Y")
    pv = pd.read_csv(os.path.join(DATA, "parallel_vs_weighted.csv"), encoding="utf-8-sig").set_index("Y")
    dm = pd.read_csv(os.path.join(DATA, "bh_dm.csv"), encoding="utf-8-sig")
    dm_full = dm[dm.model == "Fin+RDI+full"].set_index("Y")

    fig = plt.figure(figsize=(7.2, 7.8))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.12, 1.0], left=0.085, right=0.985, top=0.855, bottom=0.075, hspace=0.56)

    # ---------- Panel A：3 结局分面样本内柱形 + CI + k/n 机械期望 ----------
    gs_a = gs[0].subgridspec(1, 3, wspace=0.34)
    axes_a = [fig.add_subplot(gs_a[0, i]) for i in range(3)]
    titles_a = ["Revenue growth", "ROE", "Gross margin"]
    par_color, cmp_color = "#2c5d87", "#c9a86a"

    for i, (ax, yk) in enumerate(zip(axes_a, YS)):
        rp = pv.loc[yk]
        r = ci.loc[yk]
        assert abs(float(r["par_point"]) - float(rp["dR2_parallel_3col"])) < 5e-7
        assert abs(float(r["cmp_point"]) - float(rp["dR2_weighted_1col"])) < 5e-7
        n = int(rp["N"])
        par, cmp_ = float(rp["dR2_parallel_3col"]), float(rp["dR2_weighted_1col"])
        par_lo, par_hi = float(r["par_lo"]), float(r["par_hi"])
        cmp_lo, cmp_hi = float(r["cmp_lo"]), float(r["cmp_hi"])
        net = (par - 3.0 / n) / (cmp_ - 1.0 / n)
        raw_ratio = par / cmp_

        bars = ax.bar([0, 1], [par, cmp_], width=0.56, color=[par_color, cmp_color], edgecolor="none", zorder=2)
        # 零假设机械期望 k/n 用底色斜纹垫在柱底 + 深色虚线标位
        ax.bar([0, 1], [3.0 / n, 1.0 / n], width=0.56, color="white", alpha=0.30, hatch="///",
               edgecolor="white", linewidth=0.0, zorder=3)
        for xpos, mech in [(0, 3.0 / n), (1, 1.0 / n)]:
            ax.plot([xpos - 0.28, xpos + 0.28], [mech, mech], color="#222222", ls="--", lw=1.1, zorder=4)

        ax.errorbar([0, 1], [par, cmp_],
                    yerr=[[par - par_lo, cmp_ - cmp_lo], [par_hi - par, cmp_hi - cmp_]],
                    fmt="none", ecolor="#1a1a1a", elinewidth=1.1, capsize=3.5, capthick=1.0, zorder=5)

        # 规范整刻度纵轴，关闭右侧与顶部悬空刻度
        ax.set_ylim(0, par_hi * 1.52)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=4, prune=None))
        fmt = "%.4f"
        ax.yaxis.set_major_formatter(FormatStrFormatter(fmt))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.minorticks_off()
        ax.tick_params(axis="both", which="both", left=True, bottom=True, right=False, top=False, labelsize=8.5)
        ax.set_xlim(-0.58, 1.58)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["Parallel\n(3 cols)", "Composite\n(1 col)"], fontsize=8.5)
        ax.set_title("%s\n$N = %s$" % (titles_a[i], f"{n:,}"), fontsize=10, pad=5)
        if i == 0:
            ax.set_ylabel(r"Incremental $\Delta R^2$", fontsize=10)

        # 数值与净优势标注放在最高误差棒上方
        top_err = max(par_hi, cmp_hi)
        ax.text(0, par_hi + top_err * 0.03, "%.6f" % par, ha="center", va="bottom", fontsize=7.3, color=par_color)
        ax.text(1, cmp_hi + top_err * 0.03, "%.6f" % cmp_, ha="center", va="bottom", fontsize=7.3, color="#7d5a1e")
        ax.text(0.5, top_err * 1.24, "raw %.2f$\\times$\nnet %.2f$\\times$" % (raw_ratio, net),
                ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#1a1a1a",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.85))

    # Panel A 图例（框外顶部无边框）
    handles_a = [
        Patch(facecolor=par_color, label="Parallel (3 cols)"),
        Patch(facecolor=cmp_color, label="Composite (1 col)"),
        Line2D([0], [0], color="#1a1a1a", lw=1.3, label="95% cluster CI"),
        Line2D([0], [0], color="#222222", ls="--", lw=1.1, label=r"Null $E[\Delta R^2]=k/n$"),
    ]
    fig.text(0.085, 0.99, "A. In-sample incremental $R^2$: parallel vs. composite", fontsize=10.5, fontweight="bold", va="top")
    fig.legend(handles=handles_a, loc="upper left", bbox_to_anchor=(0.075, 0.975), ncol=4,
               frameon=False, fontsize=8.3, columnspacing=1.0, handletextpad=0.4)
    fig.text(0.985, 0.94, "Independent $y$-scales (~32$\\times$ magnitude range across facets)",
             ha="right", va="top", fontsize=8.2, style="italic", color="#444444")

    # ---------- Panel B：滚动样本外 DM 棒棒糖图（两个基准） ----------
    ax_b = fig.add_subplot(gs[1])
    y_base = np.array([2.0, 1.0, 0.0])
    off_main, off_weak = 0.22, -0.22
    lbl_ys = ["Revenue growth (YSTZ)", "ROE", "Gross margin (XSMLL)"]

    # 竖零线与 -1.96 参考线
    ax_b.axvline(0.0, color="#222222", lw=1.0, ls="-", zorder=1)
    ax_b.axvline(-1.96, color="#888888", lw=0.9, ls=":", zorder=1)
    ax_b.text(-1.96 - 0.08, 2.62, "$-1.96$", ha="right", va="center", fontsize=8.0, color="#555555", bbox=dict(fc="white", ec="none", pad=0.5))

    c_main, c_weak = "#1b4f72", "#b07d2b"
    for yb, yk in zip(y_base, YS):
        row = dm_full.loc[yk]
        entries = [
            (yb + off_main, float(row["DM_vs_Fin+RDI"]), float(row["q_vs_RDI"]), c_main, "main"),
            (yb + off_weak, float(row["DM_vs_Fin+legacy_Innov"]), float(row["q_vs_innov"]), c_weak, "weak"),
        ]
        for yy, dm_val, q_val, col, tag in entries:
            ax_b.plot([0.0, dm_val], [yy, yy], color=col, lw=1.8, ls="-", zorder=2)
            sig = q_val < 0.05
            ax_b.plot(dm_val, yy, marker="o", markersize=7.5,
                      markerfacecolor=(col if sig else "white"), markeredgecolor=col,
                      markeredgewidth=1.3, zorder=4)
            # 标签统一放棒棒糖点左侧（右对齐），避免与零线重叠
            qtxt = "%.4f" % q_val
            ax_b.text(dm_val - 0.12, yy, "$\\mathrm{DM}=%.2f$\n$q=%s$" % (dm_val, qtxt),
                      ha="right", va="center", fontsize=8.2, color="#1a1a1a", linespacing=1.15)

    ax_b.set_yticks(y_base)
    ax_b.set_yticklabels(lbl_ys, fontsize=9.5)
    ax_b.set_ylim(-1.38, 2.82)
    ax_b.set_xlim(-7.15, 0.55)
    ax_b.set_xticks([-6, -4, -2, 0])
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)
    ax_b.minorticks_off()
    ax_b.tick_params(axis="both", which="both", left=True, bottom=True, right=False, top=False, labelsize=9)
    ax_b.set_xlabel("Diebold–Mariano statistic (negative = lower MSE than benchmark)", fontsize=10)

    handles_b = [
        Line2D([0], [0], color=c_main, lw=1.8, marker="o", markerfacecolor=c_main, label="vs. Fin + RDI (main baseline)"),
        Line2D([0], [0], color=c_weak, lw=1.8, marker="o", markerfacecolor=c_weak, label="vs. Fin + legacy entropy index"),
        Line2D([0], [0], color="#444444", lw=0, marker="o", markerfacecolor="#444444", markeredgecolor="#444444", label="$q_{BH}<0.05$ (81-test family)"),
        Line2D([0], [0], color="#444444", lw=0, marker="o", markerfacecolor="white", markeredgecolor="#444444", label="$q_{BH}\\geq0.05$"),
    ]
    fig.text(0.085, 0.48, "B. Rolling out-of-sample Diebold–Mariano tests (full-parallel 5-variable model)",
             fontsize=10.5, fontweight="bold", va="top")
    fig.legend(handles=handles_b, loc="upper left", bbox_to_anchor=(0.075, 0.46), ncol=2,
               frameon=False, fontsize=8.3, columnspacing=1.2, handletextpad=0.4)

    ax_b.text(0.985, 0.035, "11/12 year$\\times$outcome cells\nbeat Fin+RDI in MSE",
              transform=ax_b.transAxes, ha="right", va="bottom", fontsize=8.8, fontweight="bold",
              color="#1b4f72", bbox=dict(boxstyle="round,pad=0.3", fc="#f4f8fb", ec="#9db8cc", lw=0.7))

    stem = os.path.join(OUTDIR, "图2_H2样本内外联合_20261223")
    fig.savefig(stem + ".pdf", bbox_inches="tight")
    fig.savefig(stem + ".png", dpi=600, bbox_inches="tight")
    fig.savefig(stem + "_preview.png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("saved:", stem)


# ============================================================
# 图 3：H3 三态定界与相对界森林图（3 结局竖向分面，双口径错开 + 双列色块）
# ============================================================
def tri_badge_style(code):
    # code 由发布判定字符串映射为短码
    return {
        "T1 sufficient": ("T1", "#1e8449", "white"),
        "T1 narrow": ("T1n", "#7dcea0", "#103020"),
        "T2": ("T2", "#f0b44c", "#2b2100"),
        "T3": ("T3", "#b2babb", "#1c2833"),
    }[code]


def build_fig3():
    q = pd.read_csv(os.path.join(DATA, "l2_tost_progdrop_qwen.csv"), encoding="utf-8-sig")
    e = pd.read_csv(os.path.join(DATA, "l2_tost_progdrop_ens.csv"), encoding="utf-8-sig")
    rel = pd.read_csv(os.path.join(DATA, "l2_delta_relative_sens.csv"), encoding="utf-8-sig")

    qmap = {(r.Y, r["probe"]): r for _, r in q.iterrows()}
    emap = {(r.Y, r["probe"]): r for _, r in e.iterrows()}

    def get_ci(src, y, pg_col):
        r = src[(src.Y == y) & (src["probe"] == pg_col)].iloc[0]
        m = re.findall(r"[+-]?\d+\.?\d*", str(r["CI95"]))
        lo, hi = float(m[0]), float(m[1])
        return float(r["ΔR²"]), lo, hi, float(r["upper95"]), float(r["MDE80"])

    probes = [
        ("3-axis composite", "3-axis composite", "3-axis composite", "Composite"),
        ("Parallel (3 axes)", "3-axis", "3-axis parallel", "P3"),
        ("Parallel (4 axes)", "4-axis", "4-axis parallel", "P4"),
    ]
    drel_map = {"YSTZ": 0.0016001, "ROE": 0.0002728, "XSMLL": 0.0000279}
    drel_lbl = {"YSTZ": "$\\delta_{\\mathrm{rel}}=0.0016$", "ROE": "$\\delta_{\\mathrm{rel}}=2.73\\times10^{-4}$",
                "XSMLL": "$\\delta_{\\mathrm{rel}}=2.79\\times10^{-5}$"}
    band_titles = {"YSTZ": "Revenue growth (YSTZ)", "ROE": "Return on equity (ROE)", "XSMLL": "Gross margin (XSMLL)"}

    fig, axes = plt.subplots(3, 1, sharex=True, figsize=(7.4, 8.2))
    plt.subplots_adjust(left=0.20, right=0.80, top=0.85, bottom=0.09, hspace=0.34)

    c_q, c_e = "#1b4f72", "#2e86ab"
    tf_main = "$\\delta_{\\mathrm{main}}$"

    for idx, (ax, yk) in enumerate(zip(axes, YS)):
        for gi, (ylab, pg_col, rel_col, _) in enumerate(probes):
            y0 = float(2 - gi)  # 顶部 Composite 在上 (y=2)，依次往下 (1, 0)
            for dy, src, col, mfc, tag in [(0.17, "q", c_q, c_q, "Qwen"), (-0.17, "e", c_e, "white", "Ens")]:
                yv = y0 + dy
                pt, lo, hi, ub, mde = get_ci(q if tag == "Qwen" else e, yk, pg_col)
                # 95% CI 横线
                ax.plot([lo, hi], [yv, yv], color=col, lw=1.6, ls="-", zorder=3)
                # 95% 上界重点加粗端帽
                ax.plot([hi, hi], [yv - 0.095, yv + 0.095], color=col, lw=2.4, ls="-", zorder=5)
                ax.plot([lo, lo], [yv - 0.055, yv + 0.055], color=col, lw=1.0, ls="-", zorder=4)
                # 点估计实心/空心圆（Qwen 实心，双模型空心）
                ax.plot(pt, yv, marker="o", markersize=5.2, markerfacecolor=mfc, markeredgecolor=col,
                        markeredgewidth=1.3, zorder=6)
                # MDE80 空心菱形
                ax.plot(mde, yv, marker="D", markersize=5.0, markerfacecolor="white", markeredgecolor=col,
                        markeredgewidth=1.2, zorder=6)

                # 双列色块：主界判定与相对界判定（均取自发布 l2_delta_relative_sens.csv）
                rr_q = rel[(rel["arm_or_spec"] == ("Qwen" if tag == "Qwen" else "ens")) &
                           (rel["outcome"] == {"YSTZ": "Revenue growth", "ROE": "Earnings quality", "XSMLL": "Gross margin"}[yk]) &
                           (rel["probe"] == rel_col)].iloc[0]
                tf = blended_transform_factory(ax.transAxes, ax.transData)
                for x_chip, code_raw in [(1.045, rr_q["main_bound_verdict"]), (1.165, rr_q["relative_bound_verdict"])]:
                    short, fc, tc = tri_badge_style(code_raw)
                    rect = Rectangle((x_chip, yv - 0.125), 0.105, 0.25, transform=tf,
                                     facecolor=fc, edgecolor="none", clip_on=False, zorder=8)
                    ax.add_patch(rect)
                    ax.text(x_chip + 0.0525, yv, short, transform=tf, ha="center", va="center",
                            fontsize=8.0, fontweight="bold", color=tc, clip_on=False, zorder=9)

        # 竖向参考虚线：δ_main 与 δ_rel（不画已撤回的 δ_lit）
        ax.axvline(0.0016, color="#b03a2e", lw=1.4, ls="--", zorder=2)
        ax.axvline(drel_map[yk], color="#1e8449", lw=1.4, ls="--", zorder=2)

        ax.set_xlim(0.0, 0.00245)
        ax.set_ylim(-0.58, 2.92)
        ax.set_yticks([0.0, 1.0, 2.0])
        ax.set_yticklabels([p[0] for p in reversed(probes)], fontsize=9.0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.minorticks_off()
        ax.tick_params(axis="both", which="both", left=True, bottom=True, right=False, top=False, labelsize=9)
        ax.tick_params(top=False, right=False)
        if idx < len(axes) - 1:
            ax.tick_params(axis="x", which="both", bottom=False, top=False, labelbottom=False)
        ax.xaxis.set_major_formatter(FormatStrFormatter("%.4f"))
        ax.set_xticks([0.0, 0.0005, 0.0010, 0.0015, 0.0020])
        ax.set_title(band_titles[yk], fontsize=10.5, fontweight="bold", loc="left", pad=6)

        # 参考线标签放在顶部标记上方的空白区，错峰放置不重叠
        if yk == "YSTZ":
            ax.text(0.0016 - 0.00003, 2.80, "$\\delta_{\\mathrm{main}}=0.0016\\approx\\delta_{\\mathrm{rel}}$",
                    ha="right", va="center", fontsize=8.5, fontweight="bold", color="#b03a2e",
                    bbox=dict(fc="white", ec="none", pad=0.6))
        else:
            ax.text(0.0016 - 0.00003, 2.78, "$\\delta_{\\mathrm{main}}=0.0016$",
                    ha="right", va="center", fontsize=8.5, fontweight="bold", color="#b03a2e",
                    bbox=dict(fc="white", ec="none", pad=0.6))
            ax.text(drel_map[yk] + 0.00003, 2.50, drel_lbl[yk],
                    ha="left", va="center", fontsize=8.5, fontweight="bold", color="#1e8449",
                    bbox=dict(fc="white", ec="none", pad=0.6))

        if idx == 0:
            # 右侧色块列标题只在最上面分面给一次（并说明色块规则）
            tf = blended_transform_factory(ax.transAxes, ax.transData)
            ax.text(1.045 + 0.0525, 2.96, "$\\delta_{\\mathrm{main}}$", transform=tf, ha="center", va="bottom",
                    fontsize=8.3, fontweight="bold", clip_on=False)
            ax.text(1.165 + 0.0525, 2.96, "$\\delta_{\\mathrm{rel}}$", transform=tf, ha="center", va="bottom",
                    fontsize=8.3, fontweight="bold", clip_on=False)

    axes[-1].set_xlabel(r"Incremental $\Delta R^2$ (95% bootstrap CI; right cap = upper 95%)", fontsize=10)

    # 顶部总图例（无边框，两行紧凑排布）
    leg1 = [
        Line2D([0], [0], color=c_q, lw=1.6, marker="o", markersize=5.5, markerfacecolor=c_q, label="Qwen main (N=21,242)"),
        Line2D([0], [0], color=c_e, lw=1.6, marker="o", markersize=5.5, markerfacecolor="white", markeredgecolor=c_e, label="Two-model mean (N=21,255)"),
        Line2D([0], [0], color="#444444", lw=0, marker="D", markersize=5.5, markerfacecolor="white", markeredgecolor="#444444", label="$\\mathrm{MDE}_{80}$"),
        Line2D([0], [0], color="#b03a2e", lw=1.4, ls="--", label=r"$\delta_{\mathrm{main}}=0.0016$"),
        Line2D([0], [0], color="#1e8449", lw=1.4, ls="--", label=r"$\delta_{\mathrm{rel}}$"),
    ]
    leg2 = [
        Patch(facecolor="#1e8449", label="T1: T1 sufficient"),
        Patch(facecolor="#7dcea0", label="T1n: T1 narrow"),
        Patch(facecolor="#f0b44c", label="T2: borderline"),
        Patch(facecolor="#b2babb", label="T3: unjudgeable"),
    ]
    fig.legend(handles=leg1, loc="upper left", bbox_to_anchor=(0.01, 0.995), ncol=5, frameon=False,
               fontsize=8.2, columnspacing=0.85, handletextpad=0.35, handlelength=1.4)
    fig.legend(handles=leg2, loc="upper left", bbox_to_anchor=(0.01, 0.972), ncol=4, frameon=False,
               fontsize=8.2, columnspacing=1.2, handletextpad=0.4)
    fig.text(0.01, 0.925, "Right-hand color chips give the tri-state verdict under $\\delta_{\\mathrm{main}}$ (left chip) and $\\delta_{\\mathrm{rel}}$ (right chip) for each offset row.",
             fontsize=8.0, style="italic", color="#333333", va="top")

    stem = os.path.join(OUTDIR, "图3_H3三态定界森林图_20261223")
    fig.savefig(stem + ".pdf", bbox_inches="tight")
    fig.savefig(stem + ".png", dpi=600, bbox_inches="tight")
    fig.savefig(stem + "_preview.png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("saved:", stem)


if __name__ == "__main__":
    build_fig2()
    build_fig3()
