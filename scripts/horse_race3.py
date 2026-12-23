# -*- coding: utf-8 -*-
"""B5/B6：新成分赛马 + 防坍缩集成。

第一轮教训：熵权把 71% 权重给了 RD_INTENSITY，集成=强度本身。
本轮两条硬规矩：
  (1) 每个新成分的判定口径 = 在 Fin+CTRL+RD_INTENSITY 之上还有没有增量（不是「单独有没有用」）；
  (2) 集成不再用熵权：a) 等权 z 分；b) 先对 RDI 正交化再等权（只保留强度之外的信息）。
输出: horse_race_new.csv, innov_b_compare.csv
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "02_数据")
EXT = os.path.join(D, "panel_ext.csv")
PANEL = os.path.join(D, "panel.csv")
SCORES = os.path.join(D, "scores.csv")
OUT1 = os.path.join(D, "horse_race_new.csv")
OUT2 = os.path.join(D, "innov_b_compare.csv")
Y_LIST = ["YSTZ", "ROE", "XSMLL"]
CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]

NEW = [
    ("R&D staff share", "rd_staff_share_w"),
    ("R&D personnel (ln)", "ln_RDPERSONNEL_w"),
    ("R&D spending per capita (ln)", "rd_per_capita_ln_w"),
    ("Capitalized R&D share", "cap_ratio_w"),
    ("Intangibles/total assets", "INTANG_TA_w"),
    ("Development expenditure/total assets", "DEV_TA_w"),
    ("Goodwill/total assets", "GOODWILL_TA_w"),
    ("CIP/total assets", "CIP_TA_w"),
    ("CAPEX/total assets", "CAPEX_TA_w"),
    ("CAPEX/revenue", "CAPEX_REV_w"),
    ("Fixed assets/total assets", "FIXED_TA_w"),
    ("Revenue per capita (ln)", "ln_avg_toi_w"),
    ("ROIC", "ROIC_w"),
    ("Operating cash flow/fixed assets", "NCO_FIXED_w"),
    ("Years listed", "age_list_w"),
    ("Control-rights ratio", "control_direct_ratio_w"),
    ("Invention-patent stock (ln)", "ln_inv_cum"),
    ("New invention patents (ln)", "ln_inv_new"),
    ("Total patent stock (ln)", "ln_pat_cum"),
]


def load():
    df = pd.read_csv(EXT, encoding="utf-8-sig", dtype={"sec_code": str})
    df["sec_code"] = df["sec_code"].str.zfill(6)
    df = df.rename(columns={"mf_ROIC": "ROIC", "mf_NCO_FIXED": "NCO_FIXED"})
    df = df.sort_values(["sec_code", "year"]).reset_index(drop=True)
    df["nyear"] = df.groupby("sec_code")["year"].shift(-1)
    ok = df["nyear"] == df["year"] + 1
    for y in Y_LIST:
        df[f"{y}_t1"] = np.where(ok, df.groupby("sec_code")[f"{y}_w"].shift(-1), np.nan)
    df["RDI"] = df["RD_INTENSITY_w"]
    df["RYOY"] = df["RESEARCH_YOY_w"]
    sc = pd.read_csv(SCORES, encoding="utf-8-sig", dtype={"sec_code": str})
    sc["sec_code"] = sc["sec_code"].str.zfill(6)
    sc["year"] = sc["year"].astype(int)
    keep = [c for c in ["year", "sec_code", "Innov", "Innov_eq", "Fin", "Fin_eq"] if c in sc.columns]
    df = df.merge(sc[keep], on=["year", "sec_code"], how="left")
    df["rd_per_capita_ln"] = np.log(df["rd_per_capita"].where(df["rd_per_capita"] > 0))
    for c in ["INTANG_TA", "DEV_TA", "GOODWILL_TA", "CIP_TA", "CAPEX_TA", "CAPEX_REV",
              "FIXED_TA", "ln_avg_toi", "ROIC", "NCO_FIXED", "age_list",
              "control_direct_ratio", "rd_per_capita_ln", "rd_staff_share",
              "ln_RDPERSONNEL", "cap_ratio"]:
        if c not in df.columns:
            continue
        df[c + "_w"] = df.groupby("year")[c].transform(lambda x: x.clip(x.quantile(0.01), x.quantile(0.99)))
    return df


def fit(d, yt, ex, cluster_time=True):
    d = d.copy()
    d["yc"] = d["year"].astype(str)
    d = pd.get_dummies(d, columns=["industry", "yc"], drop_first=True, dtype=float)
    dum = [c for c in d.columns if c.startswith("industry_") or c.startswith("yc_")]
    X = d[ex + dum].assign(const=1.0)
    idx = pd.MultiIndex.from_arrays([d["sec_code"].astype(str), d["year"]], names=["firm", "year"])
    X.index = idx
    y = pd.Series(d[yt].to_numpy(float), index=idx)
    kw = dict(cov_type="clustered", cluster_entity=True)
    if cluster_time:
        kw["cluster_time"] = True
    return PanelOLS(y, X, drop_absorbed=True).fit(**kw)


def zscore(d, c):
    return d.groupby("year")[c].transform(lambda x: (x - x.mean()) / x.std(ddof=0))


def orth(d, c):
    """成分对 RDI（含年份均值）回归取残差 = 强度之外的信息。"""
    y = d[c]
    X = pd.concat([zscore(d, "RDI"), pd.get_dummies(d["year"], drop_first=True, dtype=float)], axis=1)
    m = y.notna() & X.notna().all(axis=1)
    if m.sum() < 100:
        return pd.Series(np.nan, index=d.index)
    beta, *_ = np.linalg.lstsq(X[m].to_numpy(float), y[m].to_numpy(float), rcond=None)
    r = y.copy()
    r[m] = y[m] - X[m].to_numpy(float) @ beta
    return r


EQ_DIMS = ["RDI", "rd_staff_share_w", "ln_inv_cum", "INTANG_TA_w", "DEV_TA_w", "CAPEX_TA_w",
           "ln_avg_toi_w", "ROIC_w", "GOODWILL_TA_w"]
ORTH_DIMS = ["ln_inv_cum", "rd_staff_share_w", "INTANG_TA_w", "DEV_TA_w", "CAPEX_TA_w",
             "ln_avg_toi_w", "ROIC_w", "GOODWILL_TA_w", "cap_ratio_w", "rd_per_capita_ln_w"]


def build_composites(df):
    """防坍缩集成。

    等权版：年内 z 分等权，缺 3 个以上成分不出分（不用熵权，避免把权重堆到方差最大的那一项）。
    正交版：每个非强度成分先对 RDI+年份回归取残差，只保留强度之外的信息再等权。
    """
    eq = [c for c in EQ_DIMS if c in df.columns]
    Z = pd.DataFrame({c: zscore(df, c) for c in eq})
    df["InnovB_eq"] = Z.mean(axis=1).where(Z.notna().sum(axis=1) >= 3)
    parts = {c: orth(df, c) for c in ORTH_DIMS if c in df.columns}
    P = pd.DataFrame(parts)
    df["InnovB_orth"] = P.mean(axis=1).where(P.notna().sum(axis=1) >= 2)
    print("等权成分:", eq, flush=True)
    print("正交成分(强度之外):", list(parts), flush=True)
    print("InnovB_eq 有效 %d 行 / InnovB_orth 有效 %d 行 / 全样本 %d"
          % (df["InnovB_eq"].notna().sum(), df["InnovB_orth"].notna().sum(), len(df)), flush=True)
    return df


def main():
    df = build_composites(load())
    rows = []
    for y in Y_LIST:
        yt = f"{y}_t1"
        for name, col in NEW + [("InnovB 等权", "InnovB_eq"), ("InnovB 正交集成", "InnovB_orth")]:
            if col not in df.columns:
                continue
            d = df.dropna(subset=[yt, "Fin", "RDI", col] + CTRL + ["industry"])
            d = d[d["year"] >= 2020]
            if len(d) < 800:
                print(f"  skip {y} {name} n={len(d)}")
                continue
            base = fit(d, yt, ["Fin", "RDI"] + CTRL)          # 含强度的基准
            b0 = fit(d, yt, ["Fin"] + CTRL)                   # 不含强度
            m_alone = fit(d, yt, ["Fin", col] + CTRL)
            m_pair = fit(d, yt, ["Fin", "RDI", col] + CTRL)
            x = d[[col, "RDI"]].dropna()
            rho = float(x.corr(method="spearman").iloc[0, 1]) if len(x) > 100 else np.nan
            r = {"Y": y, "cand": name, "col": col, "N": int(m_pair.nobs),
                 "rho_vs_RDI": round(rho, 3),
                 "t_alone": round(float(m_alone.tstats[col]), 2),
                 "dR2_alone": round(float(m_alone.rsquared - b0.rsquared), 5),
                 "coef_over": round(float(m_pair.params[col]), 3),
                 "t_over_RDI": round(float(m_pair.tstats[col]), 2),
                 "p_over_RDI": round(float(m_pair.pvalues[col]), 4),
                 "dR2_over_RDI": round(float(m_pair.rsquared - base.rsquared), 5),
                 "t_RDI_kept": round(float(m_pair.tstats["RDI"]), 2),
                 "R2_base_withRDI": round(float(base.rsquared), 5)}
            rows.append(r)
            print(f"  [{y:5}] {name:16} N={r['N']:6} rho(RDI)={r['rho_vs_RDI']:+.3f} "
                  f"alone t={r['t_alone']:+6.2f} dR2={r['dR2_alone']:+.5f} | "
                  f"overRDI t={r['t_over_RDI']:+6.2f} p={r['p_over_RDI']:.4f} "
                  f"dR2={r['dR2_over_RDI']:+.5f}", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(OUT1, index=False, encoding="utf-8-sig")

    # 集成的判定：在强度之上是否更好，以及是否强于旧的熵权 Innov
    cmp_rows = []
    for y in Y_LIST:
        yt = f"{y}_t1"
        d = df.dropna(subset=[yt, "Fin", "RDI", "InnovB_eq", "InnovB_orth", "Innov"] + CTRL + ["industry"])
        d = d[d["year"] >= 2020]
        if len(d) < 800:
            print(f"  skip CMP {y} 共同样本 n={len(d)}", flush=True)
            continue
        base = fit(d, yt, ["Fin"] + CTRL)
        for tag, ex in [("RDI", ["RDI"]), ("旧Innov(熵权)", ["Innov"]),
                        ("InnovB 等权", ["InnovB_eq"]), ("InnovB 正交", ["InnovB_orth"]),
                        ("RDI+InnovB正交", ["RDI", "InnovB_orth"]),
                        ("RDI+旧Innov", ["RDI", "Innov"])]:
            m = fit(d, yt, ["Fin"] + ex + CTRL)
            cmp_rows.append({"Y": y, "model": tag, "N": int(m.nobs),
                             "R2": round(float(m.rsquared), 5),
                             "dR2_vs_base": round(float(m.rsquared - base.rsquared), 5),
                             "max_abs_t": round(float(max(abs(m.tstats[v]) for v in ex)), 2)})
            print(f"  CMP [{y:5}] {tag:14} N={int(m.nobs):6} R2={m.rsquared:.5f} "
                  f"dR2={m.rsquared-base.rsquared:+.5f}", flush=True)
    pd.DataFrame(cmp_rows).to_csv(OUT2, index=False, encoding="utf-8-sig")
    print("->", OUT1, OUT2)


if __name__ == "__main__":
    main()
