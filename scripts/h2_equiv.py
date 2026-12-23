# -*- coding: utf-8 -*-
"""H2 能不能写成"冗余/等价"：TOST 等价性检验 + 赛马/DM 网格的 BH 校正。

判据设计：
  等价界 δ 用"研发强度自身系数（或自身 ΔR²）的比例"定标，不凭手感给绝对值；
  H2 只有在 90% CI 完整落在 [-δ, +δ] 内时才能写成"等价/冗余"，否则只能写"未检出增量"。
  BH 校正范围：19 成分 × 3 因变量的 p_over_RDI 网格，以及 9 模型 × 3 因变量的 DM 网格。
输出: h2_equiv.csv, bh_race.csv, bh_dm.csv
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
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from horse_race3 import load, build_composites  # noqa: E402

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "02_数据")
CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
ADDS = ["Innov", "InnovB_eq", "InnovB_orth"]
NBOOT = int(os.environ.get("NBOOT", "200"))


def bh(p):
    p = np.asarray(p, float)
    ok = ~np.isnan(p)
    q = np.full(len(p), np.nan)
    if ok.sum():
        po = p[ok]
        order = np.argsort(po)
        ps = po[order]
        m = len(ps)
        cq = ps * m / np.arange(1, m + 1)
        cq = np.minimum.accumulate(cq[::-1])[::-1]      # step-up：从最大 p 往回取单调
        back = np.empty(m, dtype=int)
        back[order] = np.arange(m)
        q[ok] = np.clip(cq[back], 0, 1)
    return q


def ols_y(df, cols, yt):
    """行业 FE + 年份 FE（年份必须先转字符串：pandas 不对整数列展开哑变量，会退化成线性趋势）。"""
    import statsmodels.api as sm
    tmp = df.assign(_yr=df["year"].astype(str))
    dm = pd.get_dummies(tmp[["industry", "_yr"]], drop_first=True, dtype=float)
    assert sum(c.startswith("_yr_") for c in dm.columns) >= 2, "年份固定效应未展开"
    X = pd.concat([df[cols].reset_index(drop=True), dm.reset_index(drop=True)], axis=1)
    X = sm.add_constant(X)
    y = df[yt].reset_index(drop=True)
    return sm.OLS(y, X, missing="drop").fit(
        cov_type="cluster", cov_kwds={"groups": df["sec_code"].reset_index(drop=True)})


def r2_of(d, cols, yt):
    m = ols_y(d, cols, yt)
    return m.rsquared


def partial_r2(t, df_res, one_minus_r2):
    """嵌套 ΔR²（唯一的额外解释力）：t²(1-R²_full)/df_resid，不是 eta²=t²/(t²+df)。"""
    return t * t * one_minus_r2 / df_res


def main():
    # ---------- 1. 赛马网格 BH ----------
    hr = pd.read_csv(os.path.join(D, "horse_race_new.csv"), encoding="utf-8-sig")
    hr["q_BH"] = bh(hr["p_over_RDI"])
    hr["sig_q05"] = hr["q_BH"] < 0.05
    hr.sort_values(["Y", "dR2_over_RDI"], ascending=[True, False]).to_csv(
        os.path.join(D, "bh_race.csv"), index=False, encoding="utf-8-sig")
    print("--- 19 成分 x 3 因变量 = %d 个检验，BH 校正后 ---" % len(hr))
    for y in YS:
        s = hr[hr.Y == y].sort_values("q_BH")
        keep = s[s.sig_q05]
        print(f"  {y}: q<0.05 存活 {len(keep)}/{len(s)}  "
              + ", ".join(f"{r.cand}(q={r.q_BH:.1e},dR2={r.dR2_over_RDI:.5f})"
                          for r in keep.itertuples()))

    # ---------- 2. DM 网格 BH ----------
    oo = pd.read_csv(os.path.join(D, "oos_new.csv"), encoding="utf-8-sig")
    for c in ["DM_vs_ctrl", "DM_vs_Fin+RDI", "DM_vs_Fin+legacy_Innov"]:
        oo["p_" + c] = 2 * (1 - _norm_cdf(np.abs(oo[c].to_numpy(float))))
    pmat = oo[["p_DM_vs_ctrl", "p_DM_vs_Fin+RDI", "p_DM_vs_Fin+legacy_Innov"]].to_numpy(float).ravel()
    qmat = bh(pmat).reshape(len(oo), 3)
    for j, c in enumerate(["q_vs_ctrl", "q_vs_RDI", "q_vs_innov"]):
        oo[c] = qmat[:, j]
    oo.to_csv(os.path.join(D, "bh_dm.csv"), index=False, encoding="utf-8-sig")
    win = oo[oo.model == "Fin+RDI+full"]
    print("--- DM 网格 (%d 个检验) BH 后：全维并列 ---" % len(pmat))
    for _, r in win.iterrows():
        print(f"  {r['Y']}: vs RDI DM={r['DM_vs_Fin+RDI']:.2f} q={r['q_vs_RDI']:.4f} | "
              f"vs 旧集成 DM={r['DM_vs_Fin+legacy_Innov']:.2f} q={r['q_vs_innov']:.4f}")

    # ---------- 3. H2 等价性：TOST（公司聚类 SE）+ ΔR² bootstrap ----------
    df = build_composites(load())
    rows = []
    rng = np.random.default_rng(20261218)
    for y in YS:
        yt = f"{y}_t1"
        need = ["Fin"] + CTRL + ["RDI"] + ADDS + [yt, "industry", "year", "sec_code"]
        d = df.dropna(subset=[c for c in need if c in df.columns])
        d = d[d["year"] >= 2020].copy()
        # 量纲统一：等价界必须建在标准化系数上，否则 z 分指数与比率的系数不可比
        sd = {c: float(d[c].std()) for c in ["RDI"] + ADDS if d[c].notna().sum() >= 1000}
        sd["RDI"] = float(d["RDI"].std())
        d = d.assign(RDI_z=d["RDI"] / sd["RDI"])
        base_cols = ["Fin"] + CTRL + ["RDI_z"]
        m = ols_y(d, base_cols, yt)
        b_rdi = float(m.params["RDI_z"])
        se_rdi = float(m.bse["RDI_z"])
        r2_base = float(m.rsquared)
        for add in ADDS:
            if add not in sd or d[add].notna().sum() < 1000:
                continue
            dd = d.dropna(subset=[add]).copy()
            dd[add + "_z"] = dd[add] / sd[add]
            mm = ols_y(dd, base_cols + [add + "_z"], yt)
            b, se = float(mm.params[add + "_z"]), float(mm.bse[add + "_z"])
            dfres, om = float(mm.df_resid), 1 - float(mm.rsquared)
            t_lo, t_hi = (b - 1.645 * se) / se, (b + 1.645 * se) / se
            a_lo = 0.0 if t_lo <= 0 <= t_hi else min(abs(t_lo), abs(t_hi))
            a_hi = max(abs(t_lo), abs(t_hi))
            dr2_direct = float(mm.rsquared) - float(ols_y(dd, base_cols, yt).rsquared)
            for frac in (0.10, 0.20):
                delta = frac * abs(b_rdi)
                lo, hi = b - 1.645 * se, b + 1.645 * se
                rows.append({"Y": y, "add": add, "delta_pct_of_RDI": frac,
                             "delta_std_coef": round(delta, 4),
                             "coef_std": round(b, 4), "se": round(se, 4), "t": round(b / se, 2),
                             "ci90_lo": round(lo, 4), "ci90_hi": round(hi, 4),
                             "equivalent_TOST": bool((lo > -delta) and (hi < delta)),
                             "dR2_nested": round(dr2_direct, 6),
                             "dR2_ci": f"[{partial_r2(a_lo, dfres, om):.6f},{partial_r2(a_hi, dfres, om):.6f}]",
                             "RDI_coef_std": round(b_rdi, 4), "RDI_se_std": round(se_rdi, 4),
                             "N": int(mm.nobs)})
        print(f"--- {y}: RDI 标准化系数={b_rdi:.4f} (SE {se_rdi:.4f}) R2_base={r2_base:.4f} N={int(m.nobs)}",
              flush=True)

    # ---------- 4. 同一维度集合：并列 vs 加权（创新专用三件套）----------
    print("--- 并列 vs 加权（创新专用维度集，同样本同控制）---")
    rows4 = []
    INV = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]
    for y in YS:
        yt = f"{y}_t1"
        d = df.dropna(subset=["Fin"] + CTRL + ["RDI", yt, "industry", "year"] + INV)
        d = d[d["year"] >= 2020]
        base = ["Fin"] + CTRL + ["RDI"]
        r0 = r2_of(d, base, yt)
        r_par = r2_of(d, base + INV, yt)                       # 三列并列
        z = pd.DataFrame({c: (d[c] - d.groupby("year")[c].transform("mean"))
                          / d.groupby("year")[c].transform("std") for c in INV})
        d = d.assign(InnovC=z.mean(axis=1))
        r_wgt = r2_of(d, base + ["InnovC"], yt)                # 同三列加权成一个指数
        rows4.append({"Y": y, "N": int(len(d)), "R2_base": round(r0, 6),
                      "dR2_parallel_3col": round(r_par - r0, 6), "dR2_weighted_1col": round(r_wgt - r0, 6),
                      "retention_rate": round((r_wgt - r0) / (r_par - r0), 3) if r_par > r0 else np.nan})
        print(f"  {y}: 并列 ΔR²={r_par - r0:.6f}  加权 ΔR²={r_wgt - r0:.6f} "
              f"保留率={(r_wgt - r0) / (r_par - r0) * 100 if r_par > r0 else float('nan'):.1f}%", flush=True)
    pd.DataFrame(rows4).to_csv(os.path.join(D, "parallel_vs_weighted.csv"),
                                index=False, encoding="utf-8-sig")
    eq = pd.DataFrame(rows)
    eq.to_csv(os.path.join(D, "h2_equiv.csv"), index=False, encoding="utf-8-sig")
    print("--- TOST 等价性判定 ---")
    print(eq.to_string(index=False))


def _norm_cdf(x):
    from math import erf, sqrt
    x = np.asarray(x, float)
    return np.vectorize(lambda v: 0.5 * (1 + erf(v / sqrt(2))))(x)


if __name__ == "__main__":
    main()
