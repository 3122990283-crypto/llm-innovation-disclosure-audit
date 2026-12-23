# -*- coding: utf-8 -*-
"""审稿修订③：ST 预警（RQ2 / 旧名 RQ4 H3）的三臂 + 四臂对照（回应 Major 4：ΔAUC 的方言来源）。

审稿人问：
  基准模型是什么？加入研发强度后的模型是什么？加入 LLM 语义分数后的模型是什么？
  报告的 ΔAUC 区间对应哪一组模型？
现状：`b10_mde_pooled.csv` 里 [−0.0068, +0.0072] 是 **RD_INTENSITY_w 随机效应** 的 CI
（RD_INTENSITY_w 对 Fin 的增量），**不是语义分数的**；语义分数 Innov 的随机效应 CI 是
[−0.0096, +0.0041]（同一文件另一行）。正文 v2 把 RDI 的区间错写成"信用边界"，须更正。

本脚本不覆盖已发布的 b10_mde.csv / b10_mde_pooled.csv（改数值会牵动已发布的表），
只做一份**三臂 + 四臂对照**的补充读数：
    M0 = CTRL（仅控制变量）
    M1 = CTRL + Fin
    M2 = CTRL + Fin + RD_INTENSITY_w          （M2 vs M1 → ΔAUC_RDI）
    M3 = CTRL + Fin + Innov                   （M3 vs M1 → ΔAUC_Innov）
    M4 = CTRL + Fin + RD_INTENSITY_w + Innov  （M4 vs M2 → 语义分在强度之上的增量，审稿人要的那一格）
逐年 2021–2024，logit（class_weight=balanced）、行业哑变量、StandardScaler，口径逐字复用
`b10_mde.py`（同一 h3.build() 样本：深市 00/30、t 年非 ST、test 年同一样本）。
逐年 DeLong SE → 固定效应 + DerSimonian–Laird 随机效应合并（同 b10_mde.pooled）。
自检闸门：M2 vs M1 逐年 dAUC/SE 必须复现 b10_mde.csv 的 RD_INTENSITY_w 行；M3 vs M1 必须复现 Innov 行
（dAUC 容差 1e-4、SE 容差 5e-4）；对不上非零退出。

用法: python l2_auc_arms.py
输出: 02_数据/l2_auc_arms.csv（逐年长表 + 合并块另存 l2_auc_arms_pooled.csv）
"""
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
D = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)

import b10_mde as B  # noqa: E402：复用 load() / delong() / se_diff() / _pow() / Z1 / Z08 / Z09

Z1 = B.Z1
TOL_D, TOL_SE = 1e-4, 5e-4


def arms(h3, df0):
    """逐年打分 → DeLong 成对协方差 → 三条臂的 ΔAUC / SE / CI。"""
    from sklearn.metrics import roc_auc_score  # noqa: F401 (B.score 内部用)

    dsz = df0[(df0["szse"]) & (df0["st_t"] == 0)]
    rows = []
    for ty in range(2021, 2025):
        sub = ["new_st_t1"] + h3.CTRL + ["Fin", "Innov", "RD_INTENSITY_w", "industry"]
        tr = dsz[(dsz["year"] >= 2020) & (dsz["year"] <= ty - 1)].dropna(subset=sub)
        te = dsz[dsz["year"] == ty].dropna(subset=sub).copy()
        inds = sorted(tr["industry"].unique())
        y = te["new_st_t1"].to_numpy(int)
        s0 = B.score(tr, te, h3.CTRL, inds)
        s1 = B.score(tr, te, h3.CTRL + ["Fin"], inds)
        s2 = B.score(tr, te, h3.CTRL + ["Fin", "RD_INTENSITY_w"], inds)
        s3 = B.score(tr, te, h3.CTRL + ["Fin", "Innov"], inds)
        s4 = B.score(tr, te, h3.CTRL + ["Fin", "RD_INTENSITY_w", "Innov"], inds)
        aucs, S, m, n = B.delong([s0, s1, s2, s3, s4], y)
        comp = [("M1_vs_M0_Fin", 1, 0), ("M2_vs_M1_RDI", 2, 1),
                ("M3_vs_M1_Innov", 3, 1), ("M4_vs_M2_Innov|RDI", 4, 2)]
        for tag, i, j in comp:
            se = B.se_diff(S, i, j)
            d = float(aucs[i] - aucs[j])
            rows.append({"test_year": ty, "arm": tag, "n": int(m + n), "pos": int(m),
                         "AUC_高": round(float(aucs[i]), 4), "AUC_低": round(float(aucs[j]), 4),
                         "dAUC": round(d, 4), "SE": round(se, 4),
                         "CI95_lo": round(d - Z1 * se, 4), "CI95_hi": round(d + Z1 * se, 4),
                         "MDE80": round((Z1 + B.Z08) * se, 4)})
        print("  %d n=%d pos=%d ｜ dAUC: Fin=%+.4f RDI=%+.4f Innov=%+.4f Innov|RDI=%+.4f"
              % (ty, m + n, m, aucs[1] - aucs[0], aucs[2] - aucs[1],
                 aucs[3] - aucs[1], aucs[4] - aucs[2]), flush=True)
    return pd.DataFrame(rows)


def pool(tab):
    """DerSimonian–Laird 随机效应 + 固定效应（与 b10_mde.pooled 同一套公式）。"""
    out = []
    for arm, g in tab.groupby("arm"):
        w = 1.0 / g["SE"].to_numpy(float) ** 2
        mu = float((w * g["dAUC"]).sum() / w.sum())
        se = float(np.sqrt(1.0 / w.sum()))
        Q = float((w * (g["dAUC"] - mu) ** 2).sum())
        k = len(g)
        C = w.sum() - (w ** 2).sum() / w.sum()
        tau2 = max(0.0, (Q - (k - 1)) / C) if C > 0 else 0.0
        wr = 1.0 / (g["SE"].to_numpy(float) ** 2 + tau2)
        mu_r = float((wr * g["dAUC"]).sum() / wr.sum())
        se_r = float(np.sqrt(1.0 / wr.sum()))
        out.append({"arm": arm, "年数": k, "正例合计": int(g["pos"].sum()),
                    "FE_dAUC": round(mu, 4), "FE_SE": round(se, 4),
                    "FE_CI95": "[%.4f, %.4f]" % (mu - Z1 * se, mu + Z1 * se),
                    "FE_MDE80": round((Z1 + B.Z08) * se, 4),
                    "RE_dAUC": round(mu_r, 4), "RE_SE": round(se_r, 4),
                    "RE_CI95": "[%.4f, %.4f]" % (mu_r - Z1 * se_r, mu_r + Z1 * se_r),
                    "RE_MDE80": round((Z1 + B.Z08) * se_r, 4),
                    "Q": round(Q, 2), "I2": round(max(0.0, (Q - (k - 1)) / Q) if Q > 0 else 0.0, 3)})
    return pd.DataFrame(out)


def main():
    h3, df0 = B.load()
    tab = arms(h3, df0)

    # ---- 自检：复现 b10_mde.csv 的逐年 RD / Innov 行 ----
    ref = pd.read_csv(os.path.join(D, "b10_mde.csv"), encoding="utf-8-sig")
    bad = []
    for arm, tag in (("M2_vs_M1_RDI", "RD_INTENSITY_w"), ("M3_vs_M1_Innov", "Innov")):
        a = tab[tab["arm"] == arm].set_index("test_year")
        b = ref[ref["测度"] == tag].set_index("test_year")
        for ty in a.index:
            if ty not in b.index:
                bad.append("%s %d 无参照" % (arm, ty))
                continue
            if abs(float(a.loc[ty, "dAUC"]) - float(b.loc[ty, "dAUC"])) > TOL_D:
                bad.append("%s %d dAUC %.4f≠%.4f" % (arm, ty, a.loc[ty, "dAUC"], b.loc[ty, "dAUC"]))
            if abs(float(a.loc[ty, "SE"]) - float(b.loc[ty, "SE_DeLong"])) > TOL_SE:
                bad.append("%s %d SE %.4f≠%.4f" % (arm, ty, a.loc[ty, "SE"], b.loc[ty, "SE_DeLong"]))
    if bad:
        raise SystemExit("自检 FAIL：\n  " + "\n  ".join(bad))
    print("自检 PASS：M2_vs_M1_RDI / M3_vs_M1_Innov 逐年复现 b10_mde.csv（dAUC ±%.4f，SE ±%.4f）"
          % (TOL_D, TOL_SE), flush=True)

    pol = pool(tab)
    tab.to_csv(os.path.join(D, "l2_auc_arms.csv"), index=False, encoding="utf-8-sig")
    pol.to_csv(os.path.join(D, "l2_auc_arms_pooled.csv"), index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 240):
        print(pol.to_string(index=False))
    print("-> l2_auc_arms.csv / l2_auc_arms_pooled.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
