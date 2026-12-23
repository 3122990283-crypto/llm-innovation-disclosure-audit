# -*- coding: utf-8 -*-
"""审稿修订②：跨模型一致性（ρs 与 ICC(2,1)）的公司聚类 bootstrap 置信区间。

为什么必须补：正文规划表 A 里写着 `0.864 [0.858,0.870]` 这类区间，但**全项目没有任何脚本或 CSV
产生过这些区间**（`l2_v2_divergence.csv` 只有点估计列，无 CI 列）。无源数字比缺数字更贵——审稿人
一复算就暴露。本脚本把 CI 真算出来，并先自检点估计能复现已发布值。

口径：单位＝公司年；聚类＝公司（`sec_code`）；重抽＝按公司整簇有放回；1,000 次；种子 20261221；
区间＝2.5/97.5 百分位。ρs 为 Spearman；ICC(2,1) 用双向随机效应、一致性、单次测量公式（k=2 评审者）。

自检闸门：全样本点估计必须复现 `l2_v2_divergence.csv` 的 rho（容差 0.005），否则非零退出。

用法: python l2_divergence_ci.py [--reps 1000]
输出: 02_数据/l2_v2_divergence_ci.csv
"""
import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SEED = 20261221
WIDE = os.path.join(DATA, "l2_v2_wide.csv")
REF = os.path.join(DATA, "l2_v2_divergence.csv")
OUT = os.path.join(DATA, "l2_v2_divergence_ci.csv")
TOL = 0.005

PAIRS = [("F1 R&D intensity", "rd_semantic_intensity"), ("F2 specificity", "specificity"),
         ("F3 novelty", "novelty"), ("F5 commercialization distance", "commercialization_distance"),
         ("F6 risk disclosure", "risk_tone"), ("F7 digital transformation", "digital_transform"),
         ("Information intensity axis", "L2_info"), ("Deployment progress axis", "L2_prog"),
         ("Risk disclosure axis", "L2_risk"), ("Digital axis", "L2_digital"),
         ("3-axis composite", "L2_all")]


def icc21(a, b):
    """ICC(2,1)：双向随机效应、一致性、单次测量（k=2）。"""
    n = len(a)
    m = np.column_stack([a, b])
    gm = m.mean()
    rm = m.mean(axis=1)
    cm = m.mean(axis=0)
    sst = float(((m - gm) ** 2).sum())
    ssr = float(2.0 * ((rm - gm) ** 2).sum())
    ssc = float(n * ((cm - gm) ** 2).sum())
    sse = sst - ssr - ssc
    df_r, df_c, df_e = n - 1, 1, (n - 1) * (2 - 1)
    if df_e <= 0 or df_r <= 0:
        return np.nan
    msr, msc, mse = ssr / df_r, ssc / df_c, sse / df_e
    den = msr + (2 - 1) * mse + (2.0 / n) * (msc - mse)
    return float((msr - mse) / den) if den != 0 else np.nan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=1000)
    a = ap.parse_args()
    t0 = time.time()

    w = pd.read_csv(WIDE, encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].astype(str).str.zfill(6)
    ref = pd.read_csv(REF, encoding="utf-8-sig")
    ref_rho = {(r["项目"], r["pair"]): float(r["rho"]) for _, r in ref.iterrows()}

    rows, bad = [], []
    rng = np.random.default_rng(SEED)
    for label, col in PAIRS:
        ca, cb = col + "__qwen", col + "__gemma"
        if ca not in w.columns or cb not in w.columns:
            print("  跳过 %s（缺列）" % label, flush=True)
            continue
        d = w[[ca, cb, "sec_code"]].dropna()
        x, y = d[ca].to_numpy(float), d[cb].to_numpy(float)
        codes = d["sec_code"].to_numpy()
        rho0 = float(pd.Series(x).corr(pd.Series(y), method="spearman"))
        icc0 = icc21(x, y)
        for key, got, want in (("rho", rho0, ref_rho.get((label, "qwen~gemma"))),
                               ("icc", icc0, ref_rho.get((label, "ICC(2,1)/齐全")))):
            if want == want and want is not None and abs(got - want) > TOL:
                bad.append("%s/%s 本脚本 %.4f ≠ 发布 %.4f" % (label, key, got, want))
        groups = pd.Series(codes).groupby(codes).indices
        idx = list(groups.values())
        rs, is_ = np.empty(a.reps), np.empty(a.reps)
        for i in range(a.reps):
            pick = rng.integers(0, len(idx), len(idx))
            pos = np.concatenate([idx[j] for j in pick])
            xs, ys = x[pos], y[pos]
            rs[i] = pd.Series(xs).corr(pd.Series(ys), method="spearman")
            is_[i] = icc21(xs, ys)
        lo_r, hi_r = np.nanpercentile(rs, [2.5, 97.5])
        lo_i, hi_i = np.nanpercentile(is_, [2.5, 97.5])
        rows.append({"项目": label, "列": col, "n": len(d), "公司数": len(idx),
                     "rho": round(rho0, 3), "rho_CI95": "[%.3f, %.3f]" % (lo_r, hi_r),
                     "ICC21": round(icc0, 3), "ICC_CI95": "[%.3f, %.3f]" % (lo_i, hi_i),
                     "boot_n": a.reps})
        print("  %-12s n=%6d ρs=%.3f [%.3f,%.3f]  ICC=%.3f [%.3f,%.3f]  (%.0fs)"
              % (label, len(d), rho0, lo_r, hi_r, icc0, lo_i, hi_i, time.time() - t0), flush=True)
    if bad:
        raise SystemExit("自检 FAIL（点估计未复现已发布值）：\n  " + "\n  ".join(bad))
    pd.DataFrame(rows).to_csv(OUT, index=False, encoding="utf-8-sig")
    print("自检 PASS（点估计逐条复现 l2_v2_divergence.csv）｜ -> %s ｜ 总用时 %.1f min"
          % (os.path.basename(OUT), (time.time() - t0) / 60), flush=True)


if __name__ == "__main__":
    main()
