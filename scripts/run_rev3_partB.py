# -*- coding: utf-8 -*-
"""第三轮审稿补充实证 Part B（快速，不跑大 bootstrap）：
B1 公司+年份固定效应（PanelOLS entity+time FE）：L0 并列/合成、L2 三轴/三轴并列 within ΔR²
B2 交互与非线性：RDI×F2 具体性、RDI×三轴总分、RDI²（公司聚类 SE）
B3 描述性统计（主表共同帧与 Qwen 主估计帧）
B4 L0 19 维、Fin 6 成分、5 控制、L1 词典词表清单整理为机器可读 CSV
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.panel import PanelOLS

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)

from horse_race3 import load as hr_load, NEW as L0_NEW  # noqa: E402
from l2_len_sens import build_frame  # noqa: E402

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
INV3 = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]


def cl_m(d, yt, cols):
    tmp = d.copy()
    tmp["yc"] = tmp["year"].astype(str)
    Dm = pd.get_dummies(tmp[["industry", "yc"]], drop_first=True, dtype=float)
    X = sm.add_constant(pd.concat([tmp[cols].reset_index(drop=True), Dm.reset_index(drop=True)], axis=1))
    return sm.OLS(tmp[yt].to_numpy(float), X).fit(cov_type="cluster", cov_kwds={"groups": tmp["sec_code"].to_numpy()})


def main():
    dfq, have = build_frame("qwen")
    w = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].str.zfill(6)
    wcols = ["year", "sec_code", "L2_all__qwen", "specificity__qwen"]
    dfq = dfq.merge(w[wcols].drop_duplicates(["year", "sec_code"]), on=["year", "sec_code"], how="left")

    # ---------------- B1 公司固定效应（entity + time FE） ----------------
    print("=== B1 公司+年份固定效应 ===", flush=True)
    fe_rows = []
    # L2 在公司 FE 下：Z 已年内 z 化，加 ln_chars + Fin + CTRL + RDI
    for y in YS:
        yt = y + "_t1"
        d = dfq.dropna(subset=[yt, "Fin", "ln_chars", "RDI", "L2_all__qwen", "L2_info", "L2_risk", "L2_digital"] + CTRL).copy()
        d = d.set_index(["sec_code", "year"])
        yv = d[yt].astype(float)
        bcols = ["Fin", "ln_chars", "RDI"] + CTRL
        m0 = PanelOLS(yv, d[bcols].astype(float), entity_effects=True, time_effects=True, drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
        ssr0 = float((m0.resids ** 2).sum())
        tss_w = float(((yv - yv.groupby(level=0).transform("mean") - (yv.groupby(level=1).transform("mean") - yv.mean())) ** 2).sum())
        for tag, ex in [("L2三轴总分", ["L2_all__qwen"]), ("L2 3-axis parallel", ["L2_info", "L2_risk", "L2_digital"]), ("RDI强度对照", ["RDI"])]:
            # RDI 已在 bcols → 对 RDI 单列做对照时基准不能含 RDI
            bb = bcols if tag != "RDI强度对照" else [c for c in bcols if c != "RDI"]
            b0 = PanelOLS(yv, d[bb].astype(float), entity_effects=True, time_effects=True, drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
            s0 = float((b0.resids ** 2).sum())
            mf = PanelOLS(yv, d[bb + ex].astype(float), entity_effects=True, time_effects=True, drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
            s1 = float((mf.resids ** 2).sum())
            dr2_w = (s0 - s1) / tss_w if tss_w > 0 else np.nan
            # Wald chi2 for ex
            names = list(mf.params.index)
            idxs = [names.index(c) for c in ex]
            bvec = mf.params.values[idxs]
            V = mf.cov.values[np.ix_(idxs, idxs)]
            W = float(bvec @ np.linalg.pinv(V) @ bvec)
            from scipy import stats
            pv = float(stats.chi2.sf(W, len(ex)))
            fe_rows.append({"设定": "公司+年份FE(within)", "Y": y, "块": tag, "N": int(mf.nobs),
                            "R2_within_base": round(float(b0.rsquared_within), 6),
                            "ΔR²_within": round(dr2_w, 6), "Wald_chi2": round(W, 2), "p_Wald": round(pv, 5),
                            "基准SSR": round(s0, 2), "TSS_within": round(tss_w, 2)})
    # L0 三变量并列 vs 等权合成在公司 FE 下
    d0 = dfq.dropna(subset=["Fin", "RDI"] + CTRL + INV3).copy()
    for y in YS:
        yt = y + "_t1"
        dy = d0.dropna(subset=[yt]).copy()
        z = pd.DataFrame({c: (dy[c] - dy.groupby("year")[c].transform("mean")) / dy.groupby("year")[c].transform("std") for c in INV3})
        dy["InnovC_fe"] = z.mean(axis=1)
        base = ["Fin", "RDI"] + CTRL
        idx_cols = ["sec_code", "year"]
        dyi = dy.set_index(idx_cols)
        yv = dyi[yt].astype(float)
        b0 = PanelOLS(yv, dyi[base].astype(float), entity_effects=True, time_effects=True, drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
        s0 = float((b0.resids ** 2).sum())
        tss_w = float(((yv - yv.groupby(level=0).transform("mean") - (yv.groupby(level=1).transform("mean") - yv.mean())) ** 2).sum())
        for tag, ex in [("L0 3-variable parallel", INV3), ("L0等权合成1列", ["InnovC_fe"])]:
            mf = PanelOLS(yv, dyi[base + ex].astype(float), entity_effects=True, time_effects=True, drop_absorbed=True, check_rank=False).fit(cov_type="clustered", cluster_entity=True)
            s1 = float((mf.resids ** 2).sum())
            fe_rows.append({"设定": "公司+年份FE(within)", "Y": y, "块": tag, "N": int(mf.nobs),
                            "R2_within_base": round(float(b0.rsquared_within), 6),
                            "ΔR²_within": round((s0 - s1) / tss_w, 6), "Wald_chi2": np.nan, "p_Wald": np.nan,
                            "基准SSR": round(s0, 2), "TSS_within": round(tss_w, 2)})
    fe_df = pd.DataFrame(fe_rows)
    fe_df.to_csv(os.path.join(D, "rev3_firm_fe.csv"), index=False, encoding="utf-8-sig")
    print(fe_df.to_string(index=False), flush=True)

    # ---------------- B2 交互与非线性（池化 OLS 公司聚类 SE） ----------------
    print("=== B2 交互与非线性 ===", flush=True)
    dfq["z_RDI"] = dfq.groupby("year")["RDI"].transform(lambda s: (s - s.mean()) / s.std(ddof=0))
    dfq["z_F2"] = dfq.groupby("year")["specificity__qwen"].transform(lambda s: (s - s.mean()) / s.std(ddof=0))
    dfq["z_L2all"] = dfq.groupby("year")["L2_all__qwen"].transform(lambda s: (s - s.mean()) / s.std(ddof=0))
    dfq["z_RDI_sq"] = dfq["z_RDI"] ** 2
    dfq["int_RDI_F2"] = dfq["z_RDI"] * dfq["z_F2"]
    dfq["int_RDI_L2"] = dfq["z_RDI"] * dfq["z_L2all"]
    inter_rows = []
    for y in YS:
        yt = y + "_t1"
        for tag, base_extra, ex in [
            ("Synergy: RDI×F2 specificity", ["z_RDI", "z_F2"], ["int_RDI_F2"]),
            ("Synergy: RDI×3-axis total", ["z_RDI", "z_L2all"], ["int_RDI_L2"]),
            ("Nonlinearity: RDI squared", ["z_RDI"], ["z_RDI_sq"]),
        ]:
            need = [yt, "Fin", "ln_chars", "industry"] + CTRL + base_extra + ex
            d = dfq.dropna(subset=need).copy()
            m = cl_m(d, yt, ["Fin", "ln_chars"] + CTRL + base_extra + ex)
            # 同帧基准 ΔR²
            m0 = cl_m(d, yt, ["Fin", "ln_chars"] + CTRL + base_extra)
            r2b = float(m.rsquared - m0.rsquared)
            for c in ex:
                b = float(m.params[c]); se = float(m.bse[c]); t = float(m.tvalues[c]); p = float(m.pvalues[c])
                inter_rows.append({"Y": y, "检验": tag, "项": c, "N": int(m.nobs), "coef": round(b, 4),
                                   "SE_聚类": round(se, 4), "t": round(t, 2), "p": round(p, 5), "增量ΔR²": round(r2b, 6)})
    idf = pd.DataFrame(inter_rows)
    idf.to_csv(os.path.join(D, "rev3_interactions.csv"), index=False, encoding="utf-8-sig")
    print(idf.to_string(index=False), flush=True)

    # ---------------- B3 描述性统计 ----------------
    print("=== B3 描述性统计 ===", flush=True)
    hd = hr_load()
    hd["sec_code"] = hd["sec_code"].astype(str).str.zfill(6)
    hd = hd[hd["year"].between(2020, 2024)]
    # 主表共同帧 N=25,245：YSTZ_t1 非缺 + Fin + CTRL + RDI + Innov + industry
    main_frame = hd.dropna(subset=["YSTZ_t1", "Fin", "RD_INTENSITY_w", "Innov", "industry"] + CTRL)
    df_desc_main = main_frame.merge(dfq[["year", "sec_code"]].drop_duplicates().assign(in_q=1), on=["year", "sec_code"], how="left")
    # L2 描述在 Qwen 主估计帧（N=21,242）
    l2_frame = dfq.dropna(subset=["YSTZ_t1", "Fin", "ln_chars", "RDI", "L2_all__qwen"] + CTRL)
    print("描述帧 N: 主表帧=", len(main_frame), "L2主估计帧=", len(l2_frame), flush=True)
    VAR_CN = {
        "RD_INTENSITY_w": "R&D intensity RDI (R&D expense/revenue)",
        "Innov": "旧熵权TOPSIS合成创新指数 Innov",
        "Fin": "财务合成基准分 Fin（熵权TOPSIS）",
        "SIZE_w": "Firm size SIZE (ln total assets)",
        "LEVERAGE_w": "资产负债率 LEVERAGE",
        "YSTZ_w": "t 年营业收入增长率 YSTZ（滞后控制）",
        "ROE_w": "t 年净资产收益率 ROE（滞后控制）",
        "XSMLL_w": "t 年销售毛利率 XSMLL（滞后控制）",
        "CAPEX_REV_w": "资本开支/营业收入",
        "CIP_TA_w": "CIP/total assets",
        "ln_RDPERSONNEL_w": "研发人员数（ln）",
        "YSTZ_t1": "次年营业收入增长率（YSTZ t+1）",
        "ROE_t1": "次年净资产收益率（ROE t+1）",
        "XSMLL_t1": "次年销售毛利率（XSMLL t+1）",
    }
    desc_rows = []
    for col, cn in VAR_CN.items():
        s = main_frame[col].dropna()
        desc_rows.append({"帧": "同样本主表帧(N=%d)" % len(main_frame), "变量": cn, "列名": col, "N": len(s),
                          "均值": round(float(s.mean()), 4), "标准差": round(float(s.std()), 4),
                          "P25": round(float(s.quantile(.25)), 4), "中位数": round(float(s.median()), 4),
                          "P75": round(float(s.quantile(.75)), 4), "最小": round(float(s.min()), 4), "最大": round(float(s.max()), 4)})
    L2_CN = {"L2_all__qwen": "L2 三轴合成总分（Qwen）", "L2_info": "信息轴 info（Qwen z）",
             "L2_risk": "风险轴 risk（Qwen z）", "L2_digital": "数字化轴 digital（Qwen z）",
             "specificity__qwen": "F2 具体性原始分（0–1）", "ln_chars": "ln(segment characters)"}
    for col, cn in L2_CN.items():
        s = l2_frame[col].dropna()
        desc_rows.append({"帧": "Qwen主估计帧(N=%d)" % len(l2_frame), "变量": cn, "列名": col, "N": len(s),
                          "均值": round(float(s.mean()), 4), "标准差": round(float(s.std()), 4),
                          "P25": round(float(s.quantile(.25)), 4), "中位数": round(float(s.median()), 4),
                          "P75": round(float(s.quantile(.75)), 4), "最小": round(float(s.min()), 4), "最大": round(float(s.max()), 4)})
    pd.DataFrame(desc_rows).to_csv(os.path.join(D, "rev3_descriptive_stats.csv"), index=False, encoding="utf-8-sig")
    print(pd.DataFrame(desc_rows).to_string(index=False), flush=True)

    # ---------------- B4 变量字典与清单 ----------------
    l0_dict_rows = []
    for cn, col in L0_NEW:
        l0_dict_rows.append({"体系": "L0 19 dims", "中文名": cn, "代码列": col})
    pd.DataFrame(l0_dict_rows).to_csv(os.path.join(D, "rev3_L0_19_dict.csv"), index=False, encoding="utf-8-sig")
    import build_innov_dict as BID
    seeds = list(dict.fromkeys(BID.SEED))
    json_words = {"原始列表项数": len(BID.SEED), "去重后词条数": len(seeds), "词条": seeds}
    import json
    json.dump(json_words, open(os.path.join(D, "rev3_dict_words.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("L0 维度数:", len(L0_NEW), "词典去重词数:", len(seeds), flush=True)
    print("Part B DONE", flush=True)


if __name__ == "__main__":
    main()
