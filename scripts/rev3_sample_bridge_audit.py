# -*- coding: utf-8 -*-
"""第三轮审稿补充：4,213 无正文旁支来源桥梁与 L1 词典财年对齐审计（只读原始目录，不覆盖发布件）。

复现正文表 2 桥梁等式（4,213 = 92 + 35 + 4,086）与 §2.3 的 L1 财年对齐修正读数。
"""
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data") if os.path.exists(os.path.join(ROOT, "data", "mda_len.csv")) else os.path.join(os.path.dirname(ROOT), "02_数据")
sys.path.insert(0, HERE)
import l2_frame_l0 as F  # noqa: E402

# 原始语料根目录（项目内默认与 02_数据 同级定位；外部复现时设环境变量 REV3_CNINFO）
CNINFO = os.environ.get("REV3_CNINFO", os.path.join(os.path.dirname(DATA), "cninfo"))


def bridge():
    txt_map = {}
    total_txt = 0
    for d in range(2019, 2026):
        mdir = os.path.join(CNINFO, "mda", str(d))
        if not os.path.isdir(mdir):
            continue
        for f in os.listdir(mdir):
            if f.endswith(".txt") and not f.startswith("_"):
                txt_map[(d - 1, f.split("_")[0].zfill(6))] = f
                total_txt += 1
    df = F.build()
    KR = df[df["in_K"] == 1].dropna(subset=["YSTZ_t1", "RDI"]).copy()
    KR = KR[(KR["year"] >= 2020) & (KR["year"] <= 2024)]
    miss = KR[KR["has_doc"] == 0]
    text_keys = set()
    for d in range(2018, 2027):
        tdir = os.path.join(CNINFO, "text", str(d))
        if os.path.isdir(tdir):
            for f in os.listdir(tdir):
                if f.endswith(".txt") and not f.startswith("_"):
                    text_keys.add((d - 1, f.split("_")[0].zfill(6)))
    c1 = sum(1 for y, c in zip(miss["year"], miss["sec_code"]) if (int(y), c) in txt_map)
    c2 = sum(1 for y, c in zip(miss["year"], miss["sec_code"])
             if (int(y), c) not in txt_map and (int(y), c) in text_keys)
    c3 = len(miss) - c1 - c2
    assert len(miss) == 4213 and (c1, c2, c3) == (92, 35, 4086), (len(miss), c1, c2, c3)
    print("4,213 = %d (txt未入mda_len) + %d (全文在但未切出MDA) + %d (原始全文库无)" % (c1, c2, c3))


def l1_fiscal_check():
    dic = pd.read_csv(os.path.join(DATA, "innov_dict.csv"), encoding="utf-8-sig", dtype={"sec_code": str}) \
        if os.path.exists(os.path.join(DATA, "innov_dict.csv")) else None
    if dic is None:
        print("包内未含 innov_dict.csv（需项目 02_数据）；修正后汇总读数已存于 data/audit_l1_year_alignment.csv")
        return
    dic["sec_code"] = dic["sec_code"].str.zfill(6)
    dic["fy"] = dic["year"].astype(int) - 1
    df = F.build().drop(columns=["innov_dict_ln"]).merge(
        dic.drop_duplicates(["fy", "sec_code"])[["fy", "sec_code", "innov_dict_ln"]],
        left_on=["year", "sec_code"], right_on=["fy", "sec_code"], how="left")
    for y in ["YSTZ", "ROE", "XSMLL"]:
        d, X0, yv = F.prep(df, y, ["Fin"] + F.CTRL + ["ln_chars"])
        m = d["innov_dict_ln"].notna().to_numpy()
        r0 = F.ols_r2(X0[m], yv[m])
        r1 = F.ols_r2(np.column_stack([X0[m], d.loc[m, "innov_dict_ln"].to_numpy(float)]), yv[m])
        print("%s 修正后 L1_ln N=%d dR2=%.6f" % (y, int(m.sum()), r1 - r0))


if __name__ == "__main__":
    bridge()
    l1_fiscal_check()
