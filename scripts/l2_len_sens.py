# -*- coding: utf-8 -*-
"""B12n-补：长度控制变量被 9,000 字上限截断，会不会改变四轴的增量结论？

问题：`chars_seg`（= `chars_seg9`）是**喂进模型的分段字数**，上限 9,000 字，撞上就砍头。
主帧 22,533 份里 1,345 份（5.97%）堆在 9,000 这个天花板（早段 11,090 份里 405 份 = 3.65%），
且按披露年单调上升（2020:139 → 2024:376）。这个变量同时是回归的**长度控制**——
一个 5.97% 质量挤在上界、且与年份相关的控制变量，本身就被截断了。

本脚本纯 CPU（不碰 GPU、不改 l2_v2_reg.py，免得动今晚接力链的产物）：
把长度控制从 ln(chars_seg9) 换成未截断口径 ln(chars_seg12)（`mda_len.csv` 已带），
在同一份样本上重跑「B1 → B1+轴」的 ΔR²/β/t，看结论是否换位。
`chars_seg12` 仍可能被 12,000 截（749/1,345），所以上界只能压低、消不干净——这点写进结论。

输出: 数据/l2_len_sens.csv
用法: python l2_len_sens.py [--src qwen]
"""
import argparse
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
from horse_race3 import fit, load  # noqa: E402
import l2_axes as A  # noqa: E402
import l2_v2_reg as R  # noqa: E402  复用 YS/CTRL/AX 与 bh()，不另立口径

OUT = os.path.join(DATA, "l2_len_sens.csv")
CAP_OLD, CAP_NEW = 9000, 12000


def wald_p(m, names):
    """被加变量的聚类 Wald 检验（实体聚类协方差，和主表同一 SE 口径）：W=b'V⁻¹b ~ χ²(k)。
    不能拿 ΔR² 当 p 值喂 BH——n=11k 时 1e-5 的 ΔR² 完全不显著，直接排序会把结论说反。"""
    from scipy import stats
    keep = [n for n in names if n in m.params.index]
    if not keep:
        return np.nan, np.nan, 0
    b = m.params[keep].to_numpy(float)
    V = m.cov.loc[keep, keep].to_numpy(float)
    try:
        W = float(b @ np.linalg.solve(V, b))
    except np.linalg.LinAlgError:
        W = float(b @ np.linalg.pinv(V) @ b)
    if not np.isfinite(W) or W < 0:
        return np.nan, np.nan, len(keep)
    return float(stats.chi2.sf(W, len(keep))), W, len(keep)


def build_frame(src="qwen"):
    """复刻 l2_v2_reg.main() 的建模帧（面板 load() 为主表，wide 只贴轴/长度列），
    再并 mda_len 的 chars_seg12——样本与主表逐行一致，两口径之差才只归因于变量本身。"""
    if not os.path.exists(A.OUT_WIDE):
        raise SystemExit("先跑 python l2_axes.py 生成 l2_v2_wide.csv")
    w = pd.read_csv(A.OUT_WIDE, encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].astype(str).str.zfill(6)
    suffix = "_ens" if src == "ens" else "__" + src
    have = [c for c in R.AX if c + suffix in w.columns]
    if not have:
        raise SystemExit("宽表里没有 src=%s 的轴列（%s）" % (src, [c + suffix for c in R.AX]))
    md = pd.read_csv(os.path.join(DATA, "mda_len.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    md["sec_code"] = md["sec_code"].astype(str).str.zfill(6)
    md = md.drop_duplicates(["year", "sec_code"])[["year", "sec_code", "chars_full", "chars_seg9", "chars_seg12"]]
    keep = ["year", "sec_code", "ln_chars", "chars_seg"] + [c + suffix for c in have]
    ren = {c + suffix: c for c in have}
    if "confidence" + suffix in w.columns:
        keep.append("confidence" + suffix)
        ren["confidence" + suffix] = "confidence"
    df = load()
    df["sec_code"] = df["sec_code"].astype(str).str.zfill(6)
    df = df.merge(w[[c for c in keep if c in w.columns]].rename(columns=ren),
                  on=["year", "sec_code"], how="left")
    df = df.merge(md[["year", "sec_code", "chars_seg12"]], on=["year", "sec_code"], how="left")
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype(int)
    df["ln_chars12"] = np.log(pd.to_numeric(df["chars_seg12"], errors="coerce"))
    df["cens9"] = (pd.to_numeric(df["chars_seg"], errors="coerce") >= CAP_OLD).astype(int)
    df["cens12"] = (pd.to_numeric(df["chars_seg12"], errors="coerce") >= CAP_NEW).astype(int)
    return df, have


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="qwen")
    ap.add_argument("--out", default="l2_len_sens.csv",
                    help="落盘名（配对表自动叫 <stem>_paired.csv）；留档口径另存，别覆盖已引用的那份")
    a = ap.parse_args()
    rows = []
    df, have = build_frame(a.src)
    print("面板 %d 行 ｜ 轴列 %s ｜ 撞 9k %d（%.2f%%）撞 12k %d"
          % (len(df), have, int(df["cens9"].sum()), 100 * float(df["cens9"].mean()),
             int(df["cens12"].sum())), flush=True)
    rows = []
    for y in R.YS:
        yt = y + "_t1"
        # 两口径共用同一个样本（同时要求 ln_chars 与 ln_chars12 非缺），ΔR² 之差才只归因于变量
        base = df.dropna(subset=[yt, "ln_chars", "ln_chars12"] + R.CTRL + ["industry"])
        for probe, ex in [("4-axis parallel", have)] + [(ax, [ax]) for ax in have]:
            d = base.dropna(subset=ex)
            if len(d) < 800:
                continue
            for tag, lc, cens in (("长度=seg9", "ln_chars", "cens9"),
                                  ("长度=seg12", "ln_chars12", "cens12")):
                m0 = fit(d, yt, ["Fin"] + R.CTRL + [lc], cluster_time=False)
                m1 = fit(d, yt, ["Fin"] + R.CTRL + [lc] + ex, cluster_time=False)
                p, W, k = wald_p(m1, ex)
                ts = [float(m1.tstats[e]) for e in ex if e in m1.params.index]
                rows.append({
                    "Y": y, "口径": tag, "轴": probe, "N": int(m1.nobs),
                    "R2_base": round(float(m0.rsquared), 5), "R2_aug": round(float(m1.rsquared), 5),
                    "dR2": round(float(m1.rsquared - m0.rsquared), 6),
                    "beta_len": round(float(m1.params[lc]), 4),
                    "t_len": round(float(m1.tstats[lc]), 2),
                    "beta轴": round(float(np.mean([m1.params[e] for e in ex if e in m1.params.index])), 4),
                    "t轴均值": round(float(np.mean(ts)), 2) if ts else np.nan,
                    "t轴最小绝对": round(float(np.min(np.abs(ts))), 2) if ts else np.nan,
                    "Wald_W": round(W, 2) if W == W else np.nan,
                    "Wald_df": k,
                    "p_wald": round(p, 5) if p == p else np.nan,
                    "撞上限占比": round(float(d[cens].mean()), 4),
                })
    out = pd.DataFrame(rows)
    # 同一 (Y,轴) 两口径配对，直接看 ΔR² 差与符号是否翻转；BH 各自在自己的口径内做（两族不可混）
    piv = out.pivot_table(index=["Y", "轴"], columns="口径", values="dR2").reset_index()
    piv["ΔR²差(12−9)"] = (piv["长度=seg12"] - piv["长度=seg9"]).round(6)
    piv["同号"] = np.sign(piv["长度=seg9"]) == np.sign(piv["长度=seg12"])
    for tag, qcol, pcol in (("长度=seg9", "q_seg9", "p_seg9"), ("长度=seg12", "q_seg12", "p_seg12")):
        sub = out[out["口径"] == tag]
        keyed, keyed_p = {}, {}
        for y, g in sub.groupby("Y"):
            q = R.bh(g["p_wald"].values)
            for ax, v, pv in zip(g["轴"], np.asarray(q, dtype=float), g["p_wald"].values):
                keyed["%s|%s" % (y, ax)] = None if v != v else round(float(v), 4)
                keyed_p["%s|%s" % (y, ax)] = None if pv != pv else round(float(pv), 5)
        piv[qcol] = [keyed.get("%s|%s" % (r.Y, r.轴), np.nan) for r in piv.itertuples()]
        piv[pcol] = [keyed_p.get("%s|%s" % (r.Y, r.轴), np.nan) for r in piv.itertuples()]
    stem = os.path.splitext(os.path.basename(a.out))[0]
    out.to_csv(os.path.join(DATA, a.out), index=False, encoding="utf-8-sig")
    ppath = stem + "_paired.csv"
    piv.to_csv(os.path.join(DATA, ppath), index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 220):
        print(piv.to_string(index=False))
    print("->", a.out, "/", ppath)
    print("注意：chars_seg12 仍有 %d/%d 撞 12,000 字上界，两口径都不算完全去截断。"
          % (int(df["cens12"].sum()), len(df)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
