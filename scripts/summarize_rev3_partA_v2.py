# -*- coding: utf-8 -*-
"""Part A v2 后处理：在精确 N=21,242 同帧补算 RDI 锚 + 从 rev3_v2_boot_all.csv 汇总全部表。

不依赖行位置切片，全部按 (group, Y, label) 精确过滤。
"""
from run_rev3_partA_v2 import (  # noqa: F401  顶部已设置单线程 BLAS
    os, sys, json, time, warnings, np, pd, sm, sps,
    D, YS, Y_CN, CTRL, DELTA_MAIN, tri, fwl_dr2, pack_task, run_boot_task, run_oos_models, oos_dm_p,
)
from concurrent.futures import ProcessPoolExecutor

warnings.filterwarnings("ignore")
import l2_frame_l0 as F  # noqa: E402
from l2_len_sens import build_frame  # noqa: E402
from horse_race3 import load as hr_load  # noqa: E402
from oos_new import dm as dm_oos  # noqa: E402

B1 = ["Fin", "ln_chars"] + CTRL
TRI_Q = ["L2_info", "L2_risk", "L2_digital"]


def main():
    t0 = time.time()
    res = pd.read_csv(os.path.join(D, "rev3_v2_boot_all.csv"), encoding="utf-8-sig")
    print("已读取 rev3_v2_boot_all.csv: %d 行" % len(res), flush=True)

    # 精确 N=21,242 B1 L2 帧的 RDI 锚（extra_need 含 L2_all）
    dfq, _ = build_frame("qwen")
    wq = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    wq["sec_code"] = wq["sec_code"].str.zfill(6)
    dfq = dfq.merge(wq.drop_duplicates(["year", "sec_code"])[["year", "sec_code", "L2_all__qwen"]]
                    .rename(columns={"L2_all__qwen": "L2_all"}), on=["year", "sec_code"], how="left")
    anc_path = os.path.join(D, "rev3_v2_rdi_anchor_exactN.csv")
    if os.path.exists(anc_path):
        adf = pd.read_csv(anc_path, encoding="utf-8-sig")
    else:
        anchor_tasks = []
        for y in YS:
            t, _ = pack_task("B1_RDI_anchor_exactN", y, dfq, y + "_t1", B1, [("RDI", ["RDI"])],
                             reps=1000, seed=20261221, extra_need=["ln_chars", "industry", "L2_all"])
            anchor_tasks.append(t)
        arows = []
        with ProcessPoolExecutor(max_workers=3) as pool:
            for rr in pool.map(run_boot_task, anchor_tasks):
                arows.extend(rr)
        adf = pd.DataFrame(arows)
        adf.to_csv(anc_path, index=False, encoding="utf-8-sig")
    for _, ar in adf.iterrows():
        print("RDI 锚: %s N=%d ΔR²=%.6f 上界95=%.6f" % (ar.Y, ar.N, ar["dR2"], ar["upper95"]), flush=True)

    # 自检
    ref_q = pd.read_csv(os.path.join(D, "l2_tost_dr2_qwen.csv"), encoding="utf-8-sig")
    ref_pg = pd.read_csv(os.path.join(D, "l2_tost_progdrop_qwen.csv"), encoding="utf-8-sig")
    chk_report = {}
    for y in YS:
        r = res[(res.group == "SELF_B1_exact") & (res.Y == y)].iloc[0]
        rr = ref_q[(ref_q.Y == y) & (ref_q["probe"] == "L2_all")].iloc[0]
        assert int(r.N) == int(rr.N) and abs(r["dR2"] - float(rr["ΔR²"])) < 2e-6 and abs(r["upper95"] - float(rr["upper95"])) < 2e-6, ("SELF 自检失败", y)
        a = adf[adf.Y == y].iloc[0]
        assert int(a.N) == int(rr.N), ("锚 N 不等于 B1 L2 帧 N", y, a.N, rr.N)
        print("B1_main %s 对照发布件:" % y)
        for lab, plab in [("3-axis composite", "3-axis composite"), ("3-axis parallel", "3-axis")]:
            mb = res[(res.group == "B1_main") & (res.Y == y) & (res.label == lab)].iloc[0]
            pr = ref_pg[(ref_pg.Y == y) & (ref_pg["probe"] == plab)].iloc[0]
            print("   %s: mine ΔR²=%.6f ub=%.6f mde=%.6f | pub ΔR²=%s ub=%s mde=%s" % (
                lab, mb["dR2"], mb["upper95"], mb["MDE80"], pr["ΔR²"], pr["upper95"],
                pr["MDE80"] if "MDE80" in pr else pr["MDE80_本探针"]))

    rdi_b1 = {y: float(adf[adf.Y == y].iloc[0]["dR2"]) for y in YS}
    chk_report["B1_RDI_deltaR2_N21242"] = rdi_b1
    for y, expect in [("YSTZ", 0.016001), ("ROE", 0.002728), ("XSMLL", 0.000279)]:
        assert abs(rdi_b1[y] - expect) < 2e-6, ("B1 RDI 锚与主文标定值不符", y, rdi_b1[y], expect)
    chk_report["SELF_B1_exact_通过"] = True

    # 1) B1 vs B2 三态与相对界
    out_b = []
    for y in YS:
        drel = 0.1 * rdi_b1[y]
        for mode, gname, labs in [
            ("B1 same start (baseline excl. RDI)", "B1_main", [("3-axis composite", "3-axis composite"), ("3-axis parallel", "3-axis parallel")]),
            ("B2 controlling RDI (baseline incl. RDI)", "B2_with_RDI", [("3-axis composite", "三轴合成(控RDI后)"), ("3-axis parallel", "三轴并列(控RDI后)")]),
        ]:
            for lab_out, lab_in in labs:
                r = res[(res.group == gname) & (res.Y == y) & (res.label == lab_in)].iloc[0]
                out_b.append({"口径基准": mode, "outcome": Y_CN[y], "Y": y, "probe": lab_out, "N": int(r.N),
                              "R2_base": r["R2_base"], "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"],
                              "upper95": round(r["upper95"], 6), "MDE80": round(r["MDE80"], 6),
                              "δ_main": DELTA_MAIN, "δ_rel": round(drel, 7),
                              "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                              "相对界判定": tri(r["upper95"], r["MDE80"], drel)})
        r_rdi = adf[adf.Y == y].iloc[0]
        out_b.append({"口径基准": "B1 same start (baseline excl. RDI)", "outcome": Y_CN[y], "Y": y, "probe": "RDI (reference anchor)",
                      "N": int(r_rdi.N), "R2_base": r_rdi["R2_base"], "ΔR²": round(r_rdi["dR2"], 6),
                      "CI95": r_rdi["CI95"], "upper95": round(r_rdi["upper95"], 6), "MDE80": round(r_rdi["MDE80"], 6),
                      "δ_main": DELTA_MAIN, "δ_rel": round(drel, 7),
                      "主界判定": tri(r_rdi["upper95"], r_rdi["MDE80"], DELTA_MAIN),
                      "相对界判定": tri(r_rdi["upper95"], r_rdi["MDE80"], drel)})
    df_b = pd.DataFrame(out_b)
    df_b.to_csv(os.path.join(D, "rev3_v2_b1_b2_tri_state.csv"), index=False, encoding="utf-8-sig")
    print("=== B1 vs B2 三态 ===\n" + df_b.to_string(index=False), flush=True)

    # 2) Fin 原始成分基准
    out_f = []
    for y in YS:
        sub = res[(res.group == "Fin_RAW_baseline") & (res.Y == y)]
        rdi_r = float(sub[sub.label == "RDI"].iloc[0]["dR2"])
        drel = 0.1 * rdi_r
        for lab in ["3-axis composite", "3-axis parallel", "RDI"]:
            r = sub[sub.label == lab].iloc[0]
            out_f.append({"outcome": Y_CN[y], "Y": y, "probe": lab if lab != "RDI" else "RDI (same baseline)", "N": int(r.N),
                          "R2_base": r["R2_base"], "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"],
                          "upper95": round(r["upper95"], 6), "MDE80": round(r["MDE80"], 6),
                          "同基准RDI_ΔR²": round(rdi_r, 6), "δ_rel": round(drel, 7),
                          "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                          "相对界判定": tri(r["upper95"], r["MDE80"], drel)})
    df_f = pd.DataFrame(out_f)
    df_f.to_csv(os.path.join(D, "rev3_v2_fin_raw_baseline.csv"), index=False, encoding="utf-8-sig")
    print("=== Fin 原始成分基准 ===\n" + df_f.to_string(index=False), flush=True)

    # 3) IPW 共同支撑截尾
    bal_df = pd.read_csv(os.path.join(D, "rev3_v2_ipw_balance.csv"), encoding="utf-8-sig")
    ipw_rows = []
    for sname in ["Common-support overlap", "PS[0.1,0.9]", "PS[0.2,0.8]"]:
        for wtag in ["1/p", "Weight 95th-pct trimming"]:
            binfo = bal_df[(bal_df["截尾方案"] == sname) & (bal_df["权重"] == wtag)].iloc[0]
            for y in YS:
                seg = res[(res.group == "IPW|%s|%s" % (sname, wtag)) & (res.Y == y)]
                rdi_d = float(seg[seg.label == "RDI"].iloc[0]["dR2"])
                for lab in ["3-axis total", "3-axis parallel"]:
                    r = seg[seg.label == lab].iloc[0]
                    ipw_rows.append({"截尾方案": sname, "权重": wtag, "outcome": Y_CN[y], "Y": y, "probe": lab,
                                     "N": int(r.N), "ESS": int(round(r.ESS)), "ESS占N比": round(r.ESS / r.N, 4),
                                     "最大权重": round(r["最大权重"], 2),
                                     "加权R2_base": r["R2_base"], "加权ΔR²": round(r["dR2"], 6),
                                     "加权95%CI": r["CI95"], "upper95": round(r["upper95"], 6),
                                     "同帧加权RDI_ΔR²": round(rdi_d, 6),
                                     "平衡后SMD_SIZE": binfo["平衡后SMD_SIZE"], "平衡后SMD_Fin": binfo["平衡后SMD_Fin"]})
    df_i = pd.DataFrame(ipw_rows)
    df_i.to_csv(os.path.join(D, "rev3_v2_ipw_common_support.csv"), index=False, encoding="utf-8-sig")
    print("=== IPW 共同支撑（三轴总分）===\n" + df_i[df_i["probe"] == "3-axis total"].to_string(index=False), flush=True)

    # 4) 规模分层
    st_rows = []
    for lab in ["tertile_small", "tertile_mid", "tertile_large", "quintile_Q1_smallest", "quintile_Q5_largest"]:
        for y in YS:
            seg = res[(res.group == "STRAT|" + lab) & (res.Y == y)]
            rdi_d = float(seg[seg.label == "同层RDI"].iloc[0]["dR2"])
            drel = 0.1 * rdi_d
            for lab_p in ["3-axis total", "3-axis parallel"]:
                r = seg[seg.label == lab_p].iloc[0]
                st_rows.append({"分层": lab, "outcome": Y_CN[y], "Y": y, "probe": lab_p, "N": int(r.N),
                                "R2_base": r["R2_base"], "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"],
                                "upper95": round(r["upper95"], 6), "MDE80": round(r["MDE80"], 6),
                                "同层RDI_ΔR²": round(rdi_d, 6),
                                "相对同层RDI比例": round(r["dR2"] / rdi_d, 4) if rdi_d > 0 else np.nan,
                                "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                                "同层相对界δ": round(drel, 7),
                                "同层相对界判定": tri(r["upper95"], r["MDE80"], drel)})
    df_s = pd.DataFrame(st_rows)
    df_s.to_csv(os.path.join(D, "rev3_v2_size_stratified.csv"), index=False, encoding="utf-8-sig")
    print("=== 规模分层（三轴总分）===\n" + df_s[df_s["probe"] == "3-axis total"].to_string(index=False), flush=True)

    # 5) H1 同构念
    df = hr_load()
    df["sec_code"] = df["sec_code"].astype(str).str.zfill(6)
    df["ln_REXP"] = np.log1p(df["RESEARCH_EXPENSE_w"].clip(lower=0))
    H1C = ["ln_REXP", "RD_INTENSITY_w", "RESEARCH_YOY_w"]
    base_h1 = ["Fin"] + CTRL
    mt = pd.read_csv(os.path.join(D, "main_table_v4.csv"), encoding="utf-8-sig")
    mt_h1 = mt[mt.block == "common+RDI"]

    h1_in, h1_oos = [], []
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "industry", "year", "sec_code", "Innov", "Innov_eq", "RDI"] + H1C + base_h1).copy()
        mrow_rdi = mt_h1[(mt_h1.Y == y) & (mt_h1["var"] == "RDI")].iloc[0]
        assert len(d) == int(mrow_rdi.N), ("H1 样本量与主表 common+RDI 不一致", y, len(d), mrow_rdi.N)

        def r2_cl(cols):
            tmp = d.assign(_yr=d["year"].astype(str))
            dm = pd.get_dummies(tmp[["industry", "_yr"]], drop_first=True, dtype=float)
            X = sm.add_constant(pd.concat([d[cols].reset_index(drop=True), dm.reset_index(drop=True)], axis=1))
            return float(sm.OLS(d[yt].to_numpy(float), X).fit().rsquared)

        r0 = r2_cl(base_h1)
        r_rdi = r2_cl(base_h1 + ["RDI"]) - r0
        r_inv = r2_cl(base_h1 + ["Innov"]) - r0
        mrow_inv = mt[(mt.block == "common+Innov") & (mt.Y == y) & (mt["var"] == "Innov")].iloc[0]
        assert int(mrow_inv.N) == len(d)
        assert abs(r_rdi - float(mrow_rdi.dR2_vs_base)) < 2e-5 and abs(r_inv - float(mrow_inv.dR2_vs_base)) < 2e-5, ("H1 主表自检失败", y)
        corr_mat = d[H1C].corr()
        corr_inv_rdi = float(d["Innov"].corr(d["RDI"]))
        for mname, cols in [("Parallel 3 components (3 cols)", H1C), ("Entropy-TOPSIS composite Innov (1 col)", ["Innov"]),
                            ("Equal-weight TOPSIS composite Innov_eq (1 col)", ["Innov_eq"]), ("RDI single column (1 col)", ["RDI"])]:
            h1_in.append({"outcome": Y_CN[y], "Y": y, "N": len(d), "模型": mname, "k增": len(cols),
                          "R2_base": round(r0, 6), "dR2": round(r2_cl(base_h1 + cols) - r0, 6),
                          "Innov_RDI_Pearson_r": round(corr_inv_rdi, 4), "Innov_RDI_R2": round(corr_inv_rdi ** 2, 4),
                          "ln_REXP_RDI_corr": round(float(corr_mat.loc["ln_REXP", "RD_INTENSITY_w"]), 4),
                          "RESEARCH_YOY_RDI_corr": round(float(corr_mat.loc["RESEARCH_YOY_w", "RD_INTENSITY_w"]), 4)})

        msets = {
            "Fin+CTRL基准": None,
            "Parallel 3 components": lambda sub: sub[H1C].to_numpy(float),
            "Innov entropy-weighted composite": lambda sub: sub[["Innov"]].to_numpy(float),
            "Innov_eq equal-weight TOPSIS": lambda sub: sub[["Innov_eq"]].to_numpy(float),
            "RDI single column": lambda sub: sub[["RDI"]].to_numpy(float),
        }
        msets_wrapped = {k: (None if v is None else (v, None)) for k, v in msets.items()}
        oos_out = run_oos_models(d, yt, base_h1, msets_wrapped, train_win=4)
        n_oos = len(oos_out["Fin+CTRL基准"][3])
        e_base = oos_out["Fin+CTRL基准"][0]
        mse_base = float((e_base ** 2).mean())
        for mname in ["Parallel 3 components", "Innov entropy-weighted composite", "Innov_eq equal-weight TOPSIS", "RDI single column"]:
            e_m = oos_out[mname][0]
            dm_p_inv = dm_oos(e_m, oos_out["Innov entropy-weighted composite"][0]) if mname != "Innov entropy-weighted composite" else np.nan
            h1_oos.append({"outcome": Y_CN[y], "Y": y, "模型": mname, "n": n_oos, "测试年": "2021-2024 (training cap 4 years)",
                           "MSE": round(float((e_m ** 2).mean()), 4), "基准MSE": round(mse_base, 4),
                           "R2_oos相对FinCTRL": round(1 - float((e_m ** 2).mean()) / mse_base, 5),
                           "DM_vs_FinCTRL(负优)": round(dm_oos(e_m, e_base), 2),
                           "DM_vs_Innov(负优于Innov)": round(dm_p_inv, 2) if mname != "Innov entropy-weighted composite" else np.nan,
                           "p_vs_Innov": oos_dm_p(dm_p_inv)})
    df_h1i, df_h1o = pd.DataFrame(h1_in), pd.DataFrame(h1_oos)
    df_h1i.to_csv(os.path.join(D, "rev3_v2_h1_same_construct_insample.csv"), index=False, encoding="utf-8-sig")
    df_h1o.to_csv(os.path.join(D, "rev3_v2_h1_same_construct_oos.csv"), index=False, encoding="utf-8-sig")
    print("=== H1 同构念样本内 ===\n" + df_h1i.to_string(index=False), flush=True)
    print("=== H1 同构念 OOS ===\n" + df_h1o.to_string(index=False), flush=True)

    # 6) H2 同 3 变量
    INV3 = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]
    pv_chk = pd.read_csv(os.path.join(D, "parallel_vs_weighted.csv"), encoding="utf-8-sig")
    base_h2 = ["Fin"] + CTRL + ["RDI"]
    pv_in, pv_oos = [], []
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "industry", "year", "sec_code"] + INV3 + base_h2).copy()
        ref = pv_chk[pv_chk.Y == y].iloc[0]
        assert len(d) == int(ref.N), ("H2 样本量不符", y, len(d), ref.N)
        z = pd.DataFrame({c: (d[c] - d.groupby("year")[c].transform("mean")) / d.groupby("year")[c].transform("std")
                          for c in INV3})
        d["InnovC_z"] = z.mean(axis=1)

        def r2_cl2(cols):
            tmp = d.assign(_yr=d["year"].astype(str))
            dm = pd.get_dummies(tmp[["industry", "_yr"]], drop_first=True, dtype=float)
            X = sm.add_constant(pd.concat([d[cols].reset_index(drop=True), dm.reset_index(drop=True)], axis=1))
            return float(sm.OLS(d[yt].to_numpy(float), X).fit().rsquared)

        r0 = r2_cl2(base_h2)
        dr_par = r2_cl2(base_h2 + INV3) - r0
        dr_eq = r2_cl2(base_h2 + ["InnovC_z"]) - r0
        assert abs(dr_par - float(ref.dR2_并列3列)) < 2e-6 and abs(dr_eq - float(ref.dR2_加权1列)) < 2e-6, ("H2 自检失败", y)
        pv_in.append({"outcome": Y_CN[y], "Y": y, "N": len(d), "R2_base(含RDI)": round(r0, 6),
                      "并列3列_ΔR²": round(dr_par, 6), "年内z等权合成1列_ΔR²": round(dr_eq, 6),
                      "retention_rate": round(dr_eq / dr_par, 4) if dr_par > 0 else np.nan})

        yrs = sorted(int(x) for x in d["year"].unique())
        store = {"并列3变量": {}, "等权z合成(训练窗z)": {}, "基准Fin+CTRL+RDI": {}}
        for ty in yrs[1:]:
            tr = d[(d["year"] < ty) & (d["year"] >= ty - 4)]
            te = d[d["year"] == ty]
            mu, sd = tr[INV3].mean(), tr[INV3].std(ddof=0)
            ctr_c = ((tr[INV3] - mu) / sd).mean(axis=1).to_numpy(float)
            cte_c = ((te[INV3] - mu) / sd).mean(axis=1).to_numpy(float)
            dmy_tr = pd.get_dummies(tr["industry"], prefix="industry", drop_first=True, dtype=float)
            dmy_te = pd.get_dummies(te["industry"], prefix="industry", drop_first=True, dtype=float).reindex(
                columns=dmy_tr.columns, fill_value=0.0)
            B_tr = np.column_stack([tr[base_h2].to_numpy(float), dmy_tr.to_numpy(float), np.ones(len(tr))])
            B_te = np.column_stack([te[base_h2].to_numpy(float), dmy_te.to_numpy(float), np.ones(len(te))])
            ytr = tr[yt].to_numpy(float)
            pp = np.column_stack([B_te, te[INV3].to_numpy(float)]) @ np.linalg.lstsq(np.column_stack([B_tr, tr[INV3].to_numpy(float)]), ytr, rcond=None)[0]
            pc = np.column_stack([B_te, cte_c]) @ np.linalg.lstsq(np.column_stack([B_tr, ctr_c]), ytr, rcond=None)[0]
            p0 = B_te @ np.linalg.lstsq(B_tr, ytr, rcond=None)[0]
            for code, v1, v2, v0 in zip(te["sec_code"], pp, pc, p0):
                key = (int(ty), str(code))
                store["并列3变量"][key] = float(v1)
                store["等权z合成(训练窗z)"][key] = float(v2)
                store["基准Fin+CTRL+RDI"][key] = float(v0)
        common = sorted(set.intersection(*[set(s.keys()) for s in store.values()]))
        act_map = {(int(r.year), str(r.sec_code)): float(getattr(r, yt)) for r in d.itertuples()}
        e_p = np.array([store["并列3变量"][k] - act_map[k] for k in common])
        e_c = np.array([store["等权z合成(训练窗z)"][k] - act_map[k] for k in common])
        e_0 = np.array([store["基准Fin+CTRL+RDI"][k] - act_map[k] for k in common])
        mse0 = float((e_0 ** 2).mean())
        wins = 0
        for ty in yrs[1:]:
            idx = [i for i, k in enumerate(common) if k[0] == ty]
            if idx and float((e_p[idx] ** 2).mean()) < float((e_c[idx] ** 2).mean()):
                wins += 1
        dm_pc = dm_oos(e_p, e_c)
        pv_oos.append({"outcome": Y_CN[y], "Y": y, "n": len(common), "测试年": "2021-2024 (training cap 4 years)",
                       "并列MSE": round(float((e_p ** 2).mean()), 4), "等权合成MSE": round(float((e_c ** 2).mean()), 4),
                       "基准MSE": round(mse0, 4),
                       "并列R2_oos相对基准": round(1 - float((e_p ** 2).mean()) / mse0, 5),
                       "合成R2_oos相对基准": round(1 - float((e_c ** 2).mean()) / mse0, 5),
                       "DM_并列vs合成": round(dm_pc, 2), "p_并列vs合成": oos_dm_p(dm_pc),
                       "DM_并列vs基准": round(dm_oos(e_p, e_0), 2), "DM_合成vs基准": round(dm_oos(e_c, e_0), 2),
                       "并列分年MSE胜合成": "%d/4" % wins})
    df_h2i, df_h2o = pd.DataFrame(pv_in), pd.DataFrame(pv_oos)
    df_h2i.to_csv(os.path.join(D, "rev3_v2_h2_same3_insample.csv"), index=False, encoding="utf-8-sig")
    df_h2o.to_csv(os.path.join(D, "rev3_v2_h2_same3_oos.csv"), index=False, encoding="utf-8-sig")
    print("=== H2 同 3 变量样本内 ===\n" + df_h2i.to_string(index=False), flush=True)
    print("=== H2 同 3 变量 OOS ===\n" + df_h2o.to_string(index=False), flush=True)

    chk_report["全部自检通过"] = True
    chk_report["后处理用时秒"] = round(time.time() - t0, 1)
    json.dump(chk_report, open(os.path.join(D, "rev3_v2_self_check.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("SUMMARIZE v2 DONE 全部自检通过，用时 %.1f s" % (time.time() - t0), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
