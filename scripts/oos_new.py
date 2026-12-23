# -*- coding: utf-8 -*-
"""B6：新集成的滚动样本外验证（路线 B 的成败判据）。

训练窗 4 年，只用行业哑变量（训练年哑会让测试年截距归零）。
比较 6 套模型在 YSTZ_t1 / ROE_t1 / XSMLL_t1 上的 MSE、相对基线 R²_oos 与 DM 统计量。
判据：Fin+RDI+InnovB 必须同时优于 Fin+RDI 和 Fin+旧Innov，否则路线 B 不成立。
输出: oos_new.csv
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
BASE = ["Fin"] + CTRL
TRAIN_WIN = 4


def dm(e1, e2):
    dif = e1 ** 2 - e2 ** 2
    n = len(dif)
    if n < 10:
        return np.nan
    m = dif.mean()
    g = np.cov(dif[1:], dif[:-1]) if n > 12 else np.cov(dif)
    v = (g[0, 0] + g[1, 1] + 2 * g[0, 1]) / n if np.ndim(g) == 2 else g / n
    return float(m / np.sqrt(v)) if v > 0 else np.nan


def run_y(df, y):
    yt = f"{y}_t1"
    sets = {
        "Fin+ctrl": BASE,
        "Fin+RDI": BASE + ["RDI"],
        "Fin+legacy Innov": BASE + ["Innov"],
        "Fin+RDI+InnovB_eq": BASE + ["RDI", "InnovB_eq"],
        "Fin+RDI+InnovB_orth": BASE + ["RDI", "InnovB_orth"],
        # 赛马里活下来的三个非研发强度维度：资本开支强度、人均营收、上市年限
        "Fin+RDI+input-structure": BASE + ["RDI", "CAPEX_REV_w", "ln_avg_toi_w", "age_list_w"],
        # 只保留「创新投入」语义的维度，剔掉人均营收/上市年限这类生产率与生命周期变量
        "Fin+RDI+innovation-specific": BASE + ["RDI", "CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"],
        "Fin+RDI+full": BASE + ["RDI", "CAPEX_REV_w", "ln_avg_toi_w", "age_list_w",
                                "ln_RDPERSONNEL_w", "INTANG_TA_w"],
        "Fin+RDI+RYOY": BASE + ["RDI", "RESEARCH_YOY_w"],
    }
    d = df.dropna(subset=[yt] + BASE + ["RDI", "Innov", "InnovB_eq", "InnovB_orth",
                                        "RESEARCH_YOY_w", "CAPEX_REV_w", "ln_avg_toi_w",
                                        "age_list_w", "CIP_TA_w", "ln_RDPERSONNEL_w",
                                        "INTANG_TA_w", "industry"])
    d = d[d["year"] >= 2020].copy()
    dmy = pd.get_dummies(d["industry"], prefix="industry", drop_first=True, dtype=float)
    d = pd.concat([d, dmy], axis=1)
    dum = list(dmy.columns)
    preds = {k: {} for k in sets}
    yrs = sorted(d["year"].unique())
    for k, ex in sets.items():
        cols = ex + dum
        for ty in yrs[1:]:
            tr = d[(d["year"] < ty) & (d["year"] >= ty - TRAIN_WIN)]
            te = d[d["year"] == ty]
            if len(tr) < 600 or len(te) < 50:
                continue
            Xtr = tr[cols].assign(const=1.0).to_numpy(float)
            beta, *_ = np.linalg.lstsq(Xtr, tr[yt].to_numpy(float), rcond=None)
            Xte = te[cols].assign(const=1.0).to_numpy(float)
            for code, val, act in zip(te["sec_code"], Xte @ beta, te[yt]):
                preds[k][(int(ty), code)] = (float(val), float(act))
    rows = []
    ref = preds["Fin+ctrl"]

    def err(k, keys):
        return np.array([preds[k][i][0] - preds[k][i][1] for i in keys])

    for k in sets:
        common = sorted(set(preds[k]) & set(ref))
        if len(common) < 500:
            continue
        e, e0 = err(k, common), err("Fin+ctrl", common)
        pair = {}
        for other in ("Fin+RDI", "Fin+legacy Innov"):
            if other == k:
                continue
            ks = sorted(set(common) & set(preds[other]))
            pair[f"DM_vs_{other}"] = round(dm(err(k, ks), err(other, ks)), 2)
        rows.append({"Y": y, "model": k, "n": len(common),
                     "MSE": round(float((e ** 2).mean()), 5),
                     "R2_oos": round(float(1 - (e ** 2).mean() / (e0 ** 2).mean()), 4),
                     "DM_vs_ctrl": round(dm(e, e0), 2), **pair})
    return pd.DataFrame(rows), preds, sets, yrs


def YT(d, yt):
    return d[yt]


def per_year(preds, sets, yrs):
    """分测试年稳定性：同年所有模型取同一批公司，R²_oos 相对当年的 Fin+ctrl。"""
    models = list(sets)
    rows = []
    for ty in yrs[1:]:
        ks = [k for k in preds[models[0]]
              if k[0] == ty and all(k in preds[m] for m in models)]
        if len(ks) < 50:
            continue
        e0 = np.array([preds["Fin+ctrl"][i][0] - preds["Fin+ctrl"][i][1] for i in ks])
        mse0 = float((e0 ** 2).mean())
        for m in models:
            e = np.array([preds[m][i][0] - preds[m][i][1] for i in ks])
            mse = float((e ** 2).mean())
            rows.append({"year": int(ty), "model": m, "n": len(ks),
                         "MSE": round(mse, 5),
                         "R2_oos": round(1 - mse / mse0, 4) if mse0 > 0 else np.nan,
                         "beats_ctrl": bool(mse < mse0)})
    return pd.DataFrame(rows)


def main():
    df = build_composites(load())
    out, out_y = [], []
    for y in ["YSTZ", "ROE", "XSMLL"]:
        r, preds, sets, yrs = run_y(df, y)
        out.append(r)
        print(f"--- {y} ---")
        print(r.to_string(index=False), flush=True)
        py = per_year(preds, sets, yrs)
        py.insert(0, "Y", y)
        out_y.append(py)
        for m in ["Fin+ctrl", "Fin+RDI", "Fin+legacy Innov", "Fin+RDI+full"]:
            g = py[py.model == m]
            if len(g):
                print(f"  {y:6} {m:14} 分年 R2_oos={[round(v, 4) for v in g.R2_oos.tolist()]}"
                      f" 优于基线年数={int(g.beats_ctrl.sum())}/{len(g)}", flush=True)
    res = pd.concat(out)
    res.to_csv(os.path.join(D, "oos_new.csv"), index=False, encoding="utf-8-sig")
    pd.concat(out_y).to_csv(os.path.join(D, "oos_by_year.csv"), index=False, encoding="utf-8-sig")
    print("->", os.path.join(D, "oos_new.csv"), "oos_by_year.csv")


if __name__ == "__main__":
    main()
