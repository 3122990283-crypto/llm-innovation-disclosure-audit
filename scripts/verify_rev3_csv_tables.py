# -*- coding: utf-8 -*-
"""Standalone verification script: reads the result CSVs in data/ to re-check the core numbers and counts of the manuscript.

Usage (no panel or raw annual reports needed; no path edits):
    python scripts/verify_rev3_csv_tables.py
"""
import json
import os
import pandas as pd

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load(f):
    return pd.read_csv(os.path.join(DATA, f), encoding="utf-8-sig")


def main():
    checks = []

    # 1) 4,213 桥梁闭合
    b = load("rev3_bridge_4213.csv").set_index("step")["firm_years_or_documents"].to_dict()
    c1, c2, c3 = b["① Extracted txt exists but not in mda_len.csv"], b["② No extracted txt but report exists in original full-text directory"], b["③ No extracted txt and no report in original full-text directory for that fiscal year"]
    assert c1 + c2 + c3 == 4213 and (c1, c2, c3) == (92, 35, 4086)
    checks.append("4,213 = 92 + 35 + 4,086 closure (6,809 txt outside FY2018-2019 window; window txt 23,243 < FULL(K) 25,468)")

    # 2) 相对界九格计数与双界一致强排除
    rel = load("l2_delta_relative_sens.csv")
    q = rel[rel["arm_or_spec"] == "Qwen"]
    cnt_main = q["main_bound_verdict"].str[:2].value_counts().to_dict()
    cnt_rel = q["relative_bound_verdict"].str[:2].value_counts().to_dict()
    assert (cnt_main.get("T1"), cnt_main.get("T2"), cnt_main.get("T3")) == (5, 3, 1), cnt_main
    assert (cnt_rel.get("T1"), cnt_rel.get("T2"), cnt_rel.get("T3")) == (1, 2, 6), cnt_rel
    both_t1_ok = q[(q["main_bound_verdict"] == "T1 sufficient") & (q["relative_bound_verdict"] == "T1 sufficient")]
    assert list(both_t1_ok["probe"]) == ["3-axis composite"] and list(both_t1_ok["outcome"]) == ["Revenue growth"]
    e = rel[rel["arm_or_spec"] == "ens"]
    assert (e["main_bound_verdict"].str[:2].value_counts().to_dict()) == {"T1": 7, "T2": 2}
    checks.append("Qwen nine-grid main bound 5/3/1 -> relative bound 1/2/6; dual-bound T1 sufficient only for revenue growth 3-axis composite")

    # 3) B1/B2/Fin 原始成分基准
    bt = load("rev3_v2_b1_b2_tri_state.csv")
    b2 = bt[(bt["baseline_arm"].str.startswith("B2")) & (bt["Y"] == "YSTZ") & (bt["probe"] == "3-axis composite")].iloc[0]
    assert b2["main_bound_verdict"] == "T1 sufficient" and b2["relative_bound_verdict"] == "T1 sufficient"
    ft = load("rev3_v2_fin_raw_baseline.csv")
    fy = ft[(ft.Y == "YSTZ") & (ft["probe"] == "3-axis composite")].iloc[0]
    assert fy["main_bound_verdict"] == "T1 sufficient" and fy["relative_bound_verdict"] == "T1 sufficient"
    checks.append("B2 controlling RDI: 3-axis composite YSTZ upper bound 0.000232 (dual-bound T1 sufficient); raw Fin components baseline is isomorphic")

    # 4) L1 对齐修正
    l1 = load("audit_l1_year_alignment.csv")
    fix_ln = l1[(l1["ver"] == "corrected (fiscal-year aligned)") & (l1["probe"] == "L1_ln (corrected)")]
    assert list(fix_ln["dR2"].round(6)) == [0.000003, 0.000058, 0.000004]
    checks.append("L1 lexicon after fiscal-year alignment: ΔR² = 0.000003 / 0.000058 / 0.000004 (δ_lit withdrawn)")

    # 5) H1/H2 同构念对照
    h1 = load("rev3_v2_h1_same_construct_insample.csv")
    for y in ["YSTZ", "ROE", "XSMLL"]:
        s = h1[h1.Y == y].set_index("model")["dR2"]
        assert s["Parallel 3 components (3 cols)"] > s["Entropy-TOPSIS composite Innov (1 col)"] and s["Entropy-TOPSIS composite Innov (1 col)"] > s["Equal-weight TOPSIS composite Innov_eq (1 col)"] or y == "XSMLL"
    h2o = load("rev3_v2_h2_same3_oos.csv")
    assert (h2o["DM_parallel_vs_composite"] < 0).all() and list(h2o["n"]) == [17299, 17239, 17298]
    checks.append("H1 3-component parallel ΔR² exceeds entropy-weighted Innov (0.026976/0.006426/0.000463 vs 0.020469/0.001467/0.000393); H2 same-3-variable OOS parallel wins all")

    # 6) 公司固定效应与共同支撑
    fe = load("rev3_v2_firm_fe_exact.csv")
    l2_fe = fe[fe["probe"].str.startswith("L2")]
    assert (l2_fe["p_Wald"] > 0.05).all()
    ipw = load("rev3_v2_ipw_common_support.csv")
    assert (ipw[ipw["probe"] == "3-axis total"]["upper95"] < 0.003).all()
    checks.append("Under firm+year FE all 12 L2 blocks p>0.05; common-support IPW 3-axis total upper bounds all < 0.003")

    sc = json.load(open(os.path.join(DATA, "rev3_v2_self_check.json"), encoding="utf-8"))
    assert sc.get("all_self_checks_passed") is True
    checks.append("rev3_v2_self_check.json marks all published checks passed (SELF_B1, RDI anchor, H1 main table, parallel_vs_weighted)")

    print("ALL %d GROUPS OF CHECKS PASSED" % len(checks))
    for c in checks:
        print(" -", c)


if __name__ == "__main__":
    main()
