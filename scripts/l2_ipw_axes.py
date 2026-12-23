# -*- coding: utf-8 -*-
"""B12af：L2 四轴并列 / 三轴在 **TEXT+IPW** 帧的 ΔR²（补规划 §10 第 5 件）。

现缺项的事实：`l2_frame_l0.py` 的 `PROBES` 是逐列探针（`:108` `for label, col in PROBES` ⇒ 每次
只加一列 `d[col]`），所以 TEXT+IPW 口径下只跑过 RDI／Innov／CAPEX／专利／L1／L2 合成 六个单列探针，
"四轴联合块"（4 列同时进）从未在加权帧上出过数。

为什么不直接改 `l2_frame_l0.py`：它已产出发布件 `l2_frame_l0.csv`／`_ipw.csv`／`_select.csv`
（12-21 02:20），改共享代码前先查依赖 ⇒ 本脚本 import 它的 `build`／`prep`／`ols_r2`，按 `:174-183`
原样复算倾向分与截尾权重，**再用已发布的 TEXT+IPW 行自检**（逐 Y 比对 L2 合成与 RDI 的 ΔR²），
对不上就非零退出、整批读数作废。

口径边界（正文引用时不能省，沿用 `l2_frame_l0.py` 文档头）：加权 R² 优化加权平方和，与未加权 R²
**不同尺度**（实测 IPW R²_base ≈ 0.1297 vs 未加权 0.1121），故本表只用作"结论不换位"检查，
不进 δ_main 的正式判定，也不与 §2 的未加权九格同列比较。

用法: python l2_ipw_axes.py [--reps 0]
    CPU 只读，不写 GPU，不覆盖任何已发布产物；输出 02_数据/l2_ipw_axes.csv
"""
import os
import sys
import time
import argparse
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
import l2_frame_l0 as F  # noqa: E402

YS = ["YSTZ", "ROE", "XSMLL"]
QWEN = ["L2_info__qwen", "L2_prog__qwen", "L2_risk__qwen", "L2_digital__qwen"]
ENS = ["L2_info_ens", "L2_prog_ens", "L2_risk_ens", "L2_digital_ens"]
TRIPLE = ["L2_info__qwen", "L2_risk__qwen", "L2_digital__qwen"]
TRIPLE_E = ["L2_info_ens", "L2_risk_ens", "L2_digital_ens"]
DELTA_MAIN = 0.0016   # 与 l2_tost_dr2.py:47 写死值同，不改
REF_L0 = "l2_frame_v2_l0.csv"   # 自检参照：与本次同一份三轴宽表同源（旧 l2_frame_l0.csv 属四轴合成）
TOL = 1e-6


def propensity(K, method="bfgs500"):
    """复现 l2_frame_l0.py:174-183 的倾向分与截尾 IPW 权重。

    method="bfgs500" 逐字照抄发布件（含 maxiter=500）；"newton" 为严格收敛对照。
    两版差异只在收敛精度：该 logit 近完全分离（p_min→0、p_max→0.9999、权重 max≈153），
    bfgs 在 maxiter=500 处截断，收敛点随 BLAS 线程数漂移，导致加权 ΔR² 有 ~1e-5 量级的
    数值不确定度（δ_main = 1.6e-3，大两个数量级）。
    """
    dd = K.dropna(subset=["Fin"] + F.CTRL).copy()
    dd["yc"] = dd["year"].astype(str)
    D = pd.get_dummies(dd[["industry", "yc"]], drop_first=True, dtype=float)
    Xd = sm.add_constant(pd.concat([dd[["Fin"] + F.CTRL], D], axis=1), prepend=True)
    if method == "newton":
        try:
            lg = sm.Logit(dd["T"].to_numpy(float), Xd).fit(disp=0, method="newton", maxiter=200, tol=1e-10)
        except Exception as e:            # 近完全分离时 statsmodels 会拒绝走 newton
            print("  newton 不可用（%s）⇒ 仅用 bfgs500" % type(e).__name__, flush=True)
            return None, None, None, None, {"converged": False, "iterations": -1, "gmax": np.nan,
                                            "Pseudo-R2": np.nan, "权重max": np.nan}
    else:
        lg = sm.Logit(dd["T"].to_numpy(float), Xd).fit(disp=0, method="bfgs", maxiter=500)
    rv = lg.mle_retvals
    p = np.clip(lg.predict(Xd).to_numpy(float), 1e-6, 1 - 1e-6)
    lo, hi = np.quantile(p, [F.TRIM, 1 - F.TRIM])
    K2 = K.copy()
    K2["pscore"] = np.nan
    K2.loc[dd.index, "pscore"] = p
    K2["w_ipw"] = np.where(K2["T"].to_numpy() == 1, 1.0 / np.clip(K2["pscore"].to_numpy(float), lo, hi), np.nan)
    diag = {"method": method, "converged": bool(rv.get("converged", False)),
            "iterations": int(rv.get("iterations", -1)), "gmax": float(rv.get("gmax", np.nan)),
            "Pseudo-R2": round(float(lg.prsquared), 4), "截尾": "%.4f/%.4f" % (lo, hi),
            "权重max": round(float(np.nanmax(K2["w_ipw"].to_numpy(float))), 1)}
    return lg, lo, hi, K2, diag


def blk_dR2(d, X0, y, w, cols):
    """联合块（多列同时进）的加权 ΔR²。列缺失行按交集剔除，与 l2_axes 的回归帧口径一致。"""
    m = d[cols].notna().all(axis=1).to_numpy()
    if m.sum() < 800 or m.sum() < 0.5 * len(d):
        return np.nan, int(m.sum()), np.nan
    Xm, ym, wm = X0[m], y[m], w[m]
    r0 = F.ols_r2(Xm, ym, wm)
    r1 = F.ols_r2(np.column_stack([Xm, d.loc[m, cols].to_numpy(float)]), ym, wm)
    ess = float(wm.sum() ** 2 / (wm ** 2).sum())
    return r1 - r0, int(m.sum()), r0, ess


def main():
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    t_start = time.time()

    K = F.build()
    # build() 只贴 ln_chars 与 L2_all__qwen（l2_frame_l0.py:80），轴列要自己补
    wide = pd.read_csv(os.path.join(DATA, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    wide["sec_code"] = wide["sec_code"].astype(str).str.zfill(6)
    keep = ["year", "sec_code", "L2_all_ens", "n_model"] + QWEN + ENS
    wide = wide.drop_duplicates(["year", "sec_code"])[[c for c in keep if c in wide.columns]]
    K = K.merge(wide, on=["year", "sec_code"], how="left")

    rp = os.path.join(DATA, REF_L0)
    if not os.path.exists(rp):
        raise SystemExit("缺参照件 %s：先跑 python l2_frame_l0.py --out-prefix l2_frame_v2" % REF_L0)
    ref = pd.read_csv(rp, encoding="utf-8-sig")
    ref = ref[ref["口径"] == "TEXT+IPW"].set_index(["Y", "probe"])
    base = ["Fin"] + F.CTRL + ["ln_chars"]

    # ---------- 1) 两种收敛下的权重各自复现已发布 TEXT+IPW 行 ----------
    # 参照件用 l2_frame_v2_l0.csv（与本次同一份三轴宽表同源）；旧的 l2_frame_l0.csv 是四轴合成，
    # 拿它自检会把口径差误读成权重差（参照件见模块常量 REF_L0）。
    chk_names = [("RDI", "RDI"), ("L2 composite", "L2_all__qwen"), ("L1 lexicon", "innov_dict_ln")]
    fits = {}
    for m in ["bfgs500", "newton"]:
        lg, lo, hi, K2, diag = propensity(K, m)
        if K2 is None:
            continue
        devs = {}
        for tag in YS:
            dL, XL, yL = F.prep(K2[K2["T"] == 1], tag, base)
            w = dL["w_ipw"].to_numpy(float)
            for label, col in chk_names:
                msk = dL[col].notna().to_numpy() if col in dL.columns else np.zeros(len(dL), bool)
                got = np.nan
                if msk.sum() >= 800:
                    xm, ym, wm = XL[msk], yL[msk], w[msk]
                    got = F.ols_r2(np.column_stack([xm, dL.loc[msk, col].to_numpy(float)]), ym, wm) \
                        - F.ols_r2(xm, ym, wm)
                want = float(ref.loc[(tag, label), "dR2"])
                devs[(tag, label)] = (got, want, abs(got - want))
        mx = max(v[2] for v in devs.values())
        print("  %-8s converged=%s iter=%d gmax=%.2e 伪R2=%.4f 权重max=%.1f ｜ 对发布件 max|Δ|=%.6f"
              % (m, diag["converged"], diag["iterations"], diag["gmax"], diag["Pseudo-R2"], diag["权重max"], mx), flush=True)
        for k, v in sorted(devs.items(), key=lambda x: -x[1][2])[:3]:
            print("      %s/%s got=%.6f ref=%.6f Δ=%.1e" % (k[0], k[1], v[0], v[1], v[2]), flush=True)
        fits[m] = (K2, mx)

    # ---------- 2) 选收敛更严的一版出数，另一版给数值不确定度 ----------
    if "newton" not in fits:
        pick, alt = "bfgs500", None
    else:
        pick = "newton" if fits["newton"][1] <= fits["bfgs500"][1] else "bfgs500"
        alt = "bfgs500" if pick == "newton" else "newton"
    if fits[pick][1] > 5e-5:
        raise SystemExit("自检 FAIL：%s 对发布件 max|Δ|=%.6f > 5e-5，帧或权重确有差异，本批读数作废"
                         % (pick, fits[pick][1]))
    print("采用 %s 出数（max|Δ|=%.1e，属收敛精度噪声；对照 %s 给不确定度）"
          % (pick, fits[pick][1], alt), flush=True)

    specs = [("4-axis", QWEN), ("3-axis", TRIPLE)] + [("%s 单轴" % k, [c]) for k, c in
             [("info", "L2_info__qwen"), ("prog", "L2_prog__qwen"),
              ("risk", "L2_risk__qwen"), ("digital", "L2_digital__qwen")]]
    specs_e = [("4-axis_ens", ENS), ("3-axis_ens", TRIPLE_E)]
    rows = []
    for tag in YS:
        dP, XP, yP = F.prep(fits[pick][0][fits[pick][0]["T"] == 1], tag, base)
        # 对照版取同一批行（index 标签同源），只换权重，用于给数值带宽
        dA = dP if alt is None else fits[alt][0].loc[dP.index]
        wP, wA = dP["w_ipw"].to_numpy(float), dA["w_ipw"].to_numpy(float)
        for label, cols in specs + specs_e:
            cols = [c for c in cols if c in dP.columns]
            if not cols:
                continue
            r = blk_dR2(dP, XP, yP, wP, cols)
            if len(r) == 3:
                r = r + (np.nan,)
            d, n, r0, ess = r
            ra = blk_dR2(dA, XP, yP, wA, cols)
            rows.append({"Y": tag, "probe": label, "k_增": len(cols), "N": n,
                         "ESS": round(ess, 0) if ess == ess else np.nan,
                         "R2_base_w": round(r0, 5) if r0 == r0 else np.nan,
                         "dR2_IPW": round(d, 6) if d == d else np.nan,
                         "dR2_对照拟合": round(ra[0], 6) if ra[0] == ra[0] else np.nan,
                         "数值带宽": ("%.1e" % abs(d - ra[0])) if (d == d and ra[0] == ra[0]) else "n/a",
                         "δ_main": DELTA_MAIN,
                         "在δ下": "Yes" if (d == d and d < DELTA_MAIN) else ("No" if d == d else "n/a")})
            print("  %-5s %-10s k=%d N=%6d ESS=%6.0f R²_base_w=%.5f ΔR²=%s（对照 %s，带 %s）δ下=%s"
                  % (tag, label, len(cols), n, ess, r0,
                     "%.6f" % d if d == d else "n/a",
                     "%.6f" % ra[0] if ra[0] == ra[0] else "n/a",
                     "%.1e" % abs(d - ra[0]) if (d == d and ra[0] == ra[0]) else "n/a",
                     "Yes" if (d == d and d < DELTA_MAIN) else ("No" if d == d else "n/a")), flush=True)

    out = pd.DataFrame(rows)
    op = os.path.join(DATA, "l2_ipw_axes.csv")
    out.to_csv(op, index=False, encoding="utf-8-sig")
    print("-> %s ｜ 总用时 %.1f min" % (os.path.basename(op), (time.time() - t_start) / 60), flush=True)
    with pd.option_context("display.width", 200):
        print(out.pivot_table(index="probe", columns="Y", values="dR2_IPW").to_string(), flush=True)


if __name__ == "__main__":
    main()
