# -*- coding: utf-8 -*-
"""精确公司+年份双向固定效应：PanelOLS 直接估计（协方差由 PanelOLS 原生给出），pyhdfe 精确算双向 TSS。"""
import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys
import warnings
import numpy as np
import pandas as pd
import pyhdfe
from linearmodels.panel import PanelOLS

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)
from l2_len_sens import build_frame

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
Y_CN = {"YSTZ": "Revenue growth", "ROE": "ROE", "XSMLL": "Gross margin"}
INV3 = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]


def fe_block(d, yt, bcols, probes):
    ent = d["sec_code"].to_numpy()
    tim = d["year"].to_numpy()
    alg = pyhdfe.create(np.column_stack([pd.factorize(ent)[0], pd.factorize(tim)[0]]), drop_singletons=False)
    yw_exact = alg.residualize(d[[yt]].to_numpy(float)).ravel()
    tss_tw = float(yw_exact @ yw_exact)
    assert pd.Series(yw_exact).groupby(ent).mean().abs().max() < 1e-8, "pyhdfe 残差公司均值非零"
    assert pd.Series(yw_exact).groupby(tim).mean().abs().max() < 1e-8, "pyhdfe 残差年份均值非零"

    di = d.set_index(["sec_code", "year"])
    yv = di[yt].astype(float)
    m0 = PanelOLS(yv, di[bcols].astype(float), entity_effects=True, time_effects=True,
                  drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
    s0 = float((m0.resids ** 2).sum())
    out = []
    for lab, ex in probes:
        ex = [c for c in ex if c not in bcols]
        if not ex:
            continue
        mf = PanelOLS(yv, di[bcols + ex].astype(float), entity_effects=True, time_effects=True,
                      drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
        s1 = float((mf.resids ** 2).sum())
        names = list(mf.params.index)
        idxs = [names.index(c) for c in ex]
        b = mf.params.values[idxs]
        V = mf.cov.values[np.ix_(idxs, idxs)]
        W = float(b @ np.linalg.pinv(V) @ b)
        from scipy import stats
        pv = float(stats.chi2.sf(W, len(ex)))
        out.append({"probe": lab, "N": int(mf.nobs), "公司数": int(d["sec_code"].nunique()),
                    "组内R2_基准": round(1.0 - s0 / tss_tw, 6),
                    "组内ΔR²(占双向TSS)": round((s0 - s1) / tss_tw, 6),
                    "偏R²(基准残差SSR降幅)": round((s0 - s1) / s0, 6),
                    "Wald_chi2": round(W, 2), "Wald_df": len(ex), "p_Wald": round(pv, 6)})
    return out


def main():
    dfq, _ = build_frame("qwen")
    w = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].str.zfill(6)
    dfq = dfq.merge(w[["year", "sec_code", "L2_all__qwen"]].drop_duplicates(["year", "sec_code"]),
                    on=["year", "sec_code"], how="left")

    rows = []
    need_l2 = ["Fin", "ln_chars", "L2_all__qwen", "L2_info", "L2_risk", "L2_digital", "RDI"] + CTRL
    for y in YS:
        yt = y + "_t1"
        d = dfq.dropna(subset=[yt] + need_l2).copy().reset_index(drop=True)
        mu = d.groupby("year")[["RDI"]].transform("mean")
        sd = d.groupby("year")[["RDI"]].transform("std")
        for btag, bcols in [("Baseline excl. RDI (Fin+length+controls)", ["Fin", "ln_chars"] + CTRL),
                            ("Baseline incl. RDI (Fin+RDI+length+controls)", ["Fin", "RDI", "ln_chars"] + CTRL)]:
            res = fe_block(d, yt, bcols, [("L2 3-axis composite (total)", ["L2_all__qwen"]),
                                          ("L2 3-axis parallel", ["L2_info", "L2_risk", "L2_digital"]),
                                          ("RDI single column", ["RDI"])])
            for r in res:
                r.update({"Y": y, "outcome": Y_CN[y], "基准设定": btag})
                rows.append(r)
                print("%s | %s | %s: N=%d 组内ΔR²=%.6f Wald=%.2f p=%.5f" % (
                    y, btag, r["probe"], r["N"], r["组内ΔR²(占双向TSS)"], r["Wald_chi2"], r["p_Wald"]), flush=True)

    for btag, base in [("Baseline excl. RDI (Fin+controls)", ["Fin"] + CTRL), ("Baseline incl. RDI (Fin+RDI+controls)", ["Fin", "RDI"] + CTRL)]:
        need0 = base + INV3
        for y in YS:
            yt = y + "_t1"
            d = dfq.dropna(subset=[yt] + need0).copy().reset_index(drop=True)
            mu = d.groupby("year")[INV3].transform("mean")
            sd = d.groupby("year")[INV3].transform("std")
            d["eq_z"] = ((d[INV3] - mu) / sd).mean(axis=1)
            res = fe_block(d, yt, base, [("L0 3-variable parallel", INV3), ("L0 equal-weight z composite (1 col)", ["eq_z"]), ("RDI single column", ["RDI"])])
            for r in res:
                r.update({"Y": y, "outcome": Y_CN[y], "基准设定": btag})
                rows.append(r)
                print("%s | %s | %s: N=%d 组内ΔR²=%.6f p=%.5f" % (
                    y, btag, r["probe"], r["N"], r["组内ΔR²(占双向TSS)"], r["p_Wald"]), flush=True)

    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(D, "rev3_v2_firm_fe_exact.csv"), index=False, encoding="utf-8-sig")
    print("saved rev3_v2_firm_fe_exact.csv rows=%d" % len(out), flush=True)


if __name__ == "__main__":
    main()
