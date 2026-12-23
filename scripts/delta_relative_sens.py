# -*- coding: utf-8 -*-
"""结局专属相对界敏感性复算（直接读取本包 data/ 下已保存的三态 bootstrap 结果与 RDI 增量，无需重抽）。
运行：python delta_relative_sens.py → 在 data/ 同级输出目录或当前目录生成核对文件并通过主键对齐自检。
"""
import os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
DELTA_MAIN = 0.0016


def judge(ub, mde, delta):
    if ub < delta:
        return "T1 sufficient" if mde < delta else "T1 narrow"
    if mde < delta:
        return "T2"
    return "T3"


l0 = pd.read_csv(os.path.join(DATA, "l2_frame_l0.csv"), encoding="utf-8-sig")
rdi_map = {y: float(l0[(l0["arm_or_spec"] == "TEXT+length") & (l0["Y"] == y) & (l0["probe"] == "RDI")].iloc[0]["dR2"])
           for y in ["YSTZ", "ROE", "XSMLL"]}

YLAB = {"YSTZ": "Revenue growth", "ROE": "Earnings quality", "XSMLL": "Gross margin"}
rows = []
for y in ["YSTZ", "ROE", "XSMLL"]:
    drel = rdi_map[y] * 0.1
    for tag, fname in [("Qwen", "l2_tost_progdrop_qwen.csv"), ("ens", "l2_tost_progdrop_ens.csv")]:
        d = pd.read_csv(os.path.join(DATA, fname), encoding="utf-8-sig")
        for p, pl in [("3-axis composite", "3-axis composite"), ("3-axis", "3-axis parallel"), ("4-axis", "4-axis parallel")]:
            r = d[(d.Y == y) & (d["probe"] == p)].iloc[0]
            rows.append({"outcome": YLAB[y], "arm_or_spec": tag, "probe": pl, "δ_main": DELTA_MAIN,
                         "main_bound_verdict": judge(r["upper95"], r["MDE80"], DELTA_MAIN),
                         "δ_rel": drel, "relative_bound_verdict": judge(r["upper95"], r["MDE80"], drel),
                         "upper95": float(r["upper95"]), "MDE80": float(r["MDE80"])})
out = pd.DataFrame(rows)
ref = pd.read_csv(os.path.join(DATA, "l2_delta_relative_sens.csv"), encoding="utf-8-sig")
key_cols = ["outcome", "arm_or_spec", "probe"]
m = out.merge(ref, on=key_cols, suffixes=("_new", "_ref"), validate="one_to_one")
assert len(m) == len(ref) == 18
assert (m["relative_bound_verdict_new"] == m["relative_bound_verdict_ref"]).all(), "tri-state mismatch"
assert (m["main_bound_verdict_new"] == m["main_bound_verdict_ref"]).all(), "main-bound mismatch"
out.to_csv(os.path.join(os.getcwd(), "delta_relative_sens_check.csv"), index=False, encoding="utf-8-sig")
print("self-check PASS (18/18 matched)")
