# -*- coding: utf-8 -*-
import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)
from horse_race3 import load as hr_load
from l2_len_sens import build_frame

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]

hd = hr_load()
hd["sec_code"] = hd["sec_code"].astype(str).str.zfill(6)
hd = hd[hd["year"].between(2020, 2024)].copy()
dic = pd.read_csv(os.path.join(D, "innov_dict.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
dic["sec_code"] = dic["sec_code"].str.zfill(6)
dic["year_fy"] = dic["year"].astype(int) - 1
hd = hd.merge(dic.drop_duplicates(["year_fy", "sec_code"])[["year_fy", "sec_code", "innov_dict_ln", "innov_dict"]]
              .rename(columns={"year_fy": "year"}), on=["year", "sec_code"], how="left")

main_frame = hd.dropna(subset=["YSTZ_t1", "Fin", "RD_INTENSITY_w", "Innov", "industry"] + CTRL + ["innov_dict_ln"]).copy()
print("主表同帧（含修正对齐 L1 非缺）N =", len(main_frame), "（原主表 common 帧要求 Innov/RDI 非缺 N=25,245；检验两者是否一致）")
mf_orig = hd.dropna(subset=["YSTZ_t1", "Fin", "RD_INTENSITY_w", "Innov", "industry"] + CTRL)
print("mf_orig N =", len(mf_orig), "｜ mf_orig 内 L1 非缺 N =", int(mf_orig["innov_dict_ln"].notna().sum()))

dfq, _ = build_frame("qwen")
wq = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
wq["sec_code"] = wq["sec_code"].str.zfill(6)
dfq = dfq.merge(wq.drop_duplicates(["year", "sec_code"])[["year", "sec_code", "L2_all__qwen", "specificity__qwen"]],
                on=["year", "sec_code"], how="left")
l2_frame = dfq.dropna(subset=["YSTZ_t1", "Fin", "ln_chars", "RDI", "L2_all__qwen"] + CTRL).copy()
l2_frame = l2_frame.merge(dic[["year_fy", "sec_code", "innov_dict_ln"]].rename(columns={"year_fy": "year"}),
                          on=["year", "sec_code"], how="left")

SPECS = [
    ("Next-year revenue growth YSTZ(t+1)", "YSTZ_t1", "%", mf_orig, l2_frame, 2),
    ("Next-year ROE ROE(t+1)", "ROE_t1", "%", mf_orig, l2_frame, 2),
    ("Next-year gross margin XSMLL(t+1)", "XSMLL_t1", "%", mf_orig, l2_frame, 2),
    ("R&D intensity RDI (R&D expense/revenue)", "RDI", "ratio", mf_orig, l2_frame, 4),
    ("Entropy-weight TOPSIS composite innovation index Innov", "Innov", "0–1 closeness", mf_orig, l2_frame, 4),
    ("Financial composite benchmark Fin (entropy-weight TOPSIS)", "Fin", "0–1 closeness", mf_orig, l2_frame, 4),
    ("Firm size SIZE (ln total assets)", "SIZE_w", "log yuan", mf_orig, l2_frame, 4),
    ("Leverage LEVERAGE (t-year)", "LEVERAGE_w", "ratio", mf_orig, l2_frame, 4),
    ("Revenue growth YSTZ (t-year lagged control)", "YSTZ_w", "%", mf_orig, l2_frame, 2),
    ("ROE (t-year lagged control)", "ROE_w", "%", mf_orig, l2_frame, 2),
    ("Gross margin XSMLL (t-year lagged control)", "XSMLL_w", "%", mf_orig, l2_frame, 2),
    ("ln(segment characters)", "ln_chars", "log", mf_orig, l2_frame, 4),
    ("L1 lexicon hit-count ln(1+hits)", "innov_dict_ln", "ln words", mf_orig, l2_frame, 4),
    ("CAPEX/revenue (H2 var 1)", "CAPEX_REV_w", "ratio", mf_orig, l2_frame, 4),
    ("CIP/total assets (H2 var 2)", "CIP_TA_w", "ratio", mf_orig, l2_frame, 4),
    ("ln R&D personnel (H2 var 3)", "ln_RDPERSONNEL_w", "ln persons", mf_orig, l2_frame, 4),
    ("L2 3-axis composite (Qwen, within-year z)", "L2_all__qwen", "z composite", None, l2_frame, 4),
    ("Information axis info (Qwen)", "L2_info", "z score", None, l2_frame, 4),
    ("Risk axis risk (Qwen)", "L2_risk", "z score", None, l2_frame, 4),
    ("Digital axis digital (Qwen)", "L2_digital", "z score", None, l2_frame, 4),
    ("F2 specificity raw band (0–1, Qwen)", "specificity__qwen", "0–1 band", None, l2_frame, 4),
]

rows = []
for cn, col, unit, dm, dl, dec in SPECS:
    r = {"变量": cn, "单位": unit}
    if dm is not None and col in dm.columns:
        s = dm[col].dropna()
        r.update({"主表帧 N": len(s), "主表帧均值": round(float(s.mean()), dec), "主表帧标准差": round(float(s.std()), dec),
                  "主表帧 P25": round(float(s.quantile(.25)), dec), "主表帧中位数": round(float(s.median()), dec),
                  "主表帧 P75": round(float(s.quantile(.75)), dec)})
    else:
        r.update({"主表帧 N": "—", "主表帧均值": "—", "主表帧标准差": "—", "主表帧 P25": "—", "主表帧中位数": "—", "主表帧 P75": "—"})
    s2 = dl[col].dropna()
    r.update({"Qwen帧均值": round(float(s2.mean()), dec), "Qwen帧标准差": round(float(s2.std()), dec), "Qwen帧 P25–P75": f"{s2.quantile(.25):.{dec}f}–{s2.quantile(.75):.{dec}f}"})
    rows.append(r)

out = pd.DataFrame(rows)
out.to_csv(os.path.join(D, "rev3_v2_descriptive_clean.csv"), index=False, encoding="utf-8-sig")
print(out.to_string(index=False))
