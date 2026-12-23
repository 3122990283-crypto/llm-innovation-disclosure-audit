# -*- coding: utf-8 -*-
"""计算 H2 Panel A 同组 3 变量并列与合成的 ΔR² 公司簇 bootstrap 95% CI（自检对齐发布件点估计）。"""
import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)

from horse_race3 import load as hr_load  # noqa: E402
import l2_frame_l0 as F  # noqa: E402

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
INV3 = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
BASE = ["Fin"] + CTRL + ["RDI"]


def prep_frame(d, yt):
    dd = d.copy()
    dd["yc"] = dd["year"].astype(str)
    Dm = pd.get_dummies(dd[["industry", "yc"]], drop_first=True, dtype=float)
    X0 = np.column_stack([dd[BASE].to_numpy(float), Dm.to_numpy(float), np.ones(len(dd))])
    Zpar = dd[INV3].to_numpy(float)
    Zcomp = dd["InnovC"].to_numpy(float)[:, None]
    yv = dd[yt].to_numpy(float)
    return X0, Zpar, Zcomp, yv


def fast_r2(A, y):
    # 先加权均值中心化（常数列中心化后全零自动被 pinv 吸收），法矩阵 Cholesky/pinv 秒级
    Ac = A - A.mean(axis=0)
    yc = y - y.mean()
    G = Ac.T @ Ac
    v = Ac.T @ yc
    b = np.linalg.pinv(G, rcond=1e-12) @ v
    res = yc - Ac @ b
    tss = float(yc @ yc)
    return 1.0 - float(res @ res) / tss


def one_y_boot(args):
    y, d, reps, seed = args
    yt = y + "_t1"
    X0, Zp, Zc, yv = prep_frame(d, yt)
    r0 = fast_r2(X0, yv)
    obs_par = fast_r2(np.column_stack([X0, Zp]), yv) - r0
    obs_cmp = fast_r2(np.column_stack([X0, Zc]), yv) - r0

    g = pd.Series(np.arange(len(d))).groupby(d["sec_code"].to_numpy()).indices
    glist = list(g.values())
    nf = len(glist)
    rng = np.random.default_rng(seed)
    bp = np.empty(reps)
    bc = np.empty(reps)
    for i in range(reps):
        pos = np.concatenate([glist[k] for k in rng.choice(nf, size=nf, replace=True)])
        Ai = X0[pos]
        yi = yv[pos]
        rb = fast_r2(Ai, yi)
        bp[i] = fast_r2(np.column_stack([Ai, Zp[pos]]), yi) - rb
        bc[i] = fast_r2(np.column_stack([Ai, Zc[pos]]), yi) - rb
    p_lo, p_hi = np.percentile(bp, [2.5, 97.5])
    c_lo, c_hi = np.percentile(bc, [2.5, 97.5])
    return {"Y": y, "N": len(d), "par_point": obs_par, "par_lo": p_lo, "par_hi": p_hi,
            "cmp_point": obs_cmp, "cmp_lo": c_lo, "cmp_hi": c_hi,
            "mech_3": 3.0 / len(d), "mech_1": 1.0 / len(d), "boot_reps": reps}


def main():
    pv = pd.read_csv(os.path.join(D, "parallel_vs_weighted.csv"), encoding="utf-8-sig")
    df = hr_load()
    df["sec_code"] = df["sec_code"].astype(str).str.zfill(6)
    df = df[df["year"] >= 2020].copy()
    jobs = []
    for i, y in enumerate(YS):
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "industry", "year", "sec_code"] + INV3 + BASE).copy()
        z = pd.DataFrame({c: (d[c] - d.groupby("year")[c].transform("mean")) / d.groupby("year")[c].transform("std")
                          for c in INV3})
        d["InnovC"] = z.mean(axis=1)
        ref = pv[pv.Y == y].iloc[0]
        assert len(d) == int(ref.N), (y, len(d), ref.N)
        jobs.append((y, d, 1000, 20261224 + i))
    rows = []
    with ProcessPoolExecutor(max_workers=8) as pool:
        for r in pool.map(one_y_boot, jobs):
            ref = pv[pv.Y == r["Y"]].iloc[0]
            assert abs(r["par_point"] - float(ref["dR2_parallel_3col"])) < 1e-6, ("并列点估计自检失败", r)
            assert abs(r["cmp_point"] - float(ref["dR2_weighted_1col"])) < 1e-6, ("合成点估计自检失败", r)
            rows.append(r)
            print("%s N=%d par=%.6f [%.6f, %.6f] cmp=%.6f [%.6f, %.6f]" % (
                r["Y"], r["N"], r["par_point"], r["par_lo"], r["par_hi"], r["cmp_point"], r["cmp_lo"], r["cmp_hi"]), flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(D, "h2_parallel_composite_ci.csv"), index=False, encoding="utf-8-sig")

    # 核实 11/12 年×结局格胜率
    oy = pd.read_csv(os.path.join(D, "oos_by_year.csv"), encoding="utf-8-sig")
    p = oy[oy.model == "Fin+RDI+full"].set_index(["Y", "year"])["R2_oos"]
    b = oy[oy.model == "Fin+RDI"].set_index(["Y", "year"])["R2_oos"]
    wins = (p > b)
    print("全维并列 vs Fin+RDI 分年胜出格数: %d / %d；未胜格:" % (int(wins.sum()), len(wins)),
          [k for k, v in wins.items() if not v])
    print("saved h2_parallel_composite_ci.csv")


if __name__ == "__main__":
    main()
