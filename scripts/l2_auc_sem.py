# -*- coding: utf-8 -*-
"""审稿修订③b：**L2 语义分数的 ST 预警 ΔAUC**（RQ2 信用边界）——此前从未算过。

背景（Major 4 的核查结果）：
  `b10_mde_pooled.csv` 的 [−0.0068, +0.0072] 是 **RD_INTENSITY_w 随机效应**
  （研发强度对 Fin 的增量）；`Innov` 行 [−0.0096, +0.0041] 的 Innov 是**旧熵权合成指数**
  （L0 层：RESEARCH_EXPENSE / RD_INTENSITY / RESEARCH_YOY 三个结构化指标，`score_rolling.py:28`），
  **不是** L2 大模型语义分数。也就是说，RQ2 的"语义分数对 ST 预警有没有 AUC 增量"**此前没有实测**。
  v2 正文把 RDI 的区间写成"语义分数的信用边界"、把 Innov 当成语义分数，两处都要更正。

本脚本补齐 L2 语义分数在**同一 ST 预警帧**（深市 00/30、t 年非 ST、逐年 2021–2024、
logit class_weight=balanced、行业哑变量、StandardScaler、CTRL + Fin）上的 ΔAUC：
    M1 = CTRL + Fin                       （基准，与 b10_mde 相同）
    B_RDI = CTRL + Fin + RD_INTENSITY_w   （既有判据，与 b10_mde 相同）
    B_INN = CTRL + Fin + Innov            （旧熵权合成指数，与 b10_mde 相同）
    B_L2c = CTRL + Fin + L2_all_qwen      （三轴合成总分，主口径）
    B_L2p = CTRL + Fin + 三轴并列（L2_info, L2_risk, L2_digital）
    B_RDI_L2c = CTRL + Fin + RD_INTENSITY_w + L2_all_qwen   （审稿人要的：强度之上的语义增量）
逐年 DeLong 成对协方差 → 固定效应 + DerSimonian–Laird 随机效应合并（复用 b10_mde.pooled 公式）。

自检闸门（必须逐位复现）：
  · B_RDI vs M1 逐年 dAUC/SE 复现 b10_mde.csv 的 RD_INTENSITY_w 行（dAUC ±1e-4、SE ±5e-4）
  · B_INN vs M1 复现 Innov 行（同上容差）
  · 这一点同时证明本脚本的样本/打分口径与已发布 b10_mde 是同一套（否则不加语义列也会对不上）

用法: python l2_auc_sem.py
输出: 02_数据/l2_auc_sem.csv（逐年）, 02_数据/l2_auc_sem_pooled.csv（合并）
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

import b10_mde as B  # noqa: E402
from b10_mde import Z1, Z08  # noqa: E402

TOL_D, TOL_SE = 1e-4, 5e-4
L2COLS = ["L2_all__qwen", "L2_info__qwen", "L2_risk__qwen", "L2_digital__qwen"]


def load_sem():
    """h3.build() 的样本（含 st_t/szse/new_st_t1）+ L2 宽表列。"""
    h3, df0 = B.load()          # 复用 b10 的 load（内部调 h3.build()）
    w = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].astype(str).str.zfill(6)
    w = w[["year", "sec_code"] + L2COLS].drop_duplicates(["year", "sec_code"])
    df = df0.merge(w, on=["year", "sec_code"], how="left")
    return h3, df


def arms(h3, df, l2_sub=True):
    """l2_sub=False → 全样本（等价 b10 的样本，用于自检）；True → 同帧 L2 子样本（语义臂可比）。"""
    dsz = df[(df["szse"]) & (df["st_t"] == 0)]
    rows = []
    for ty in range(2021, 2025):
        sub = ["new_st_t1"] + h3.CTRL + ["Fin", "Innov", "RD_INTENSITY_w", "industry"]
        req = sub + (L2COLS if l2_sub else [])
        tr = dsz[(dsz["year"] >= 2020) & (dsz["year"] <= ty - 1)].dropna(subset=req)
        te = dsz[dsz["year"] == ty].dropna(subset=req).copy()
        inds = sorted(tr["industry"].unique())
        y = te["new_st_t1"].to_numpy(int)
        base = h3.CTRL + ["Fin"]
        sc = {
            "M1_Fin": base,
            "M2_RDI": base + ["RD_INTENSITY_w"],
            "M2_Innov": base + ["Innov"],
        }
        if l2_sub:
            sc.update({
                "M3_L2c": base + ["L2_all__qwen"],
                "M3_L2p": base + ["L2_info__qwen", "L2_risk__qwen", "L2_digital__qwen"],
                "M4_RDI_L2c": base + ["RD_INTENSITY_w", "L2_all__qwen"],
            })
        preds = {k: B.score(tr, te, ex, inds) for k, ex in sc.items()}
        aucs, S, m, n = B.delong([preds[k] for k in sc], y)
        idx = {k: i for i, k in enumerate(sc)}
        pairs = [("RDI_vs_Fin", "M2_RDI", "M1_Fin"), ("Innov_vs_Fin", "M2_Innov", "M1_Fin")]
        if l2_sub:
            pairs += [("L2c_vs_Fin", "M3_L2c", "M1_Fin"), ("L2p_vs_Fin", "M3_L2p", "M1_Fin"),
                      ("L2c_vs_RDI", "M4_RDI_L2c", "M2_RDI")]
        for tag, hi, lo in pairs:
            se = B.se_diff(S, idx[hi], idx[lo])
            d = float(aucs[idx[hi]] - aucs[idx[lo]])
            rows.append({"sub": "L2" if l2_sub else "full", "test_year": ty, "arm": tag,
                         "n": int(m + n), "pos": int(m),
                         "dAUC": round(d, 4), "SE": round(se, 4),
                         "CI95_lo": round(d - Z1 * se, 4), "CI95_hi": round(d + Z1 * se, 4),
                         "MDE80": round((Z1 + Z08) * se, 4)})
        if l2_sub:
            print("  %d n=%d pos=%d ｜ RDI=%+.4f Innov=%+.4f L2c=%+.4f L2p=%+.4f L2c|RDI=%+.4f"
                  % (ty, m + n, m, aucs[idx["M2_RDI"]] - aucs[idx["M1_Fin"]],
                     aucs[idx["M2_Innov"]] - aucs[idx["M1_Fin"]],
                     aucs[idx["M3_L2c"]] - aucs[idx["M1_Fin"]],
                     aucs[idx["M3_L2p"]] - aucs[idx["M1_Fin"]],
                     aucs[idx["M4_RDI_L2c"]] - aucs[idx["M2_RDI"]]), flush=True)
        else:
            print("  %d n=%d pos=%d ｜ RDI=%+.4f Innov=%+.4f"
                  % (ty, m + n, m, aucs[idx["M2_RDI"]] - aucs[idx["M1_Fin"]],
                     aucs[idx["M2_Innov"]] - aucs[idx["M1_Fin"]]), flush=True)
    return pd.DataFrame(rows)


def pool(tab):
    out = []
    for (sub, arm), g in tab.groupby(["sub", "arm"]):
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
        out.append({"sub": sub, "arm": arm, "年数": k, "正例合计": int(g["pos"].sum()),
                    "FE_dAUC": round(mu, 4), "FE_SE": round(se, 4),
                    "FE_CI95": "[%.4f, %.4f]" % (mu - Z1 * se, mu + Z1 * se),
                    "FE_MDE80": round((Z1 + Z08) * se, 4),
                    "RE_dAUC": round(mu_r, 4), "RE_SE": round(se_r, 4),
                    "RE_CI95": "[%.4f, %.4f]" % (mu_r - Z1 * se_r, mu_r + Z1 * se_r),
                    "RE_MDE80": round((Z1 + Z08) * se_r, 4),
                    "Q": round(Q, 2), "I2": round(max(0.0, (Q - (k - 1)) / Q) if Q > 0 else 0.0, 3)})
    return pd.DataFrame(out)


def main():
    h3, df = load_sem()

    # ---- 自检：全样本（不带 L2 列）逐位复现 b10_mde.csv ----
    full = arms(h3, df, l2_sub=False)
    ref = pd.read_csv(os.path.join(D, "b10_mde.csv"), encoding="utf-8-sig")
    bad = []
    for arm, tag in (("RDI_vs_Fin", "RD_INTENSITY_w"), ("Innov_vs_Fin", "Innov")):
        a = full[full["arm"] == arm].set_index("test_year")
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
    print("自检 PASS：全样本 RDI_vs_Fin / Innov_vs_Fin 逐年复现 b10_mde.csv", flush=True)

    # ---- L2 同帧子样本（所有臂同一批公司年）----
    l2 = arms(h3, df, l2_sub=True)
    tab = pd.concat([full, l2], ignore_index=True)
    pol = pool(tab)
    tab.to_csv(os.path.join(D, "l2_auc_sem.csv"), index=False, encoding="utf-8-sig")
    pol.to_csv(os.path.join(D, "l2_auc_sem_pooled.csv"), index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 260):
        print(tab[tab["sub"] == "L2"].to_string(index=False))
        print(pol.to_string(index=False))
    print("-> l2_auc_sem.csv / l2_auc_sem_pooled.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
