# -*- coding: utf-8 -*-
import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys
import json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)
import l2_frame_l0 as F
import l2_ipw_axes as IPW

K_full = F.build()
K = K_full[K_full["in_K"] == 1].copy()
lg, lo_t, hi_t, K2, diag = IPW.propensity(K, method="bfgs500")

# 目标总体 FULL(K)：K2 中特征完整行（与倾向模型估计样本 dd 完全同集：dropna Fin+CTRL）
target = K2.dropna(subset=["Fin"] + F.CTRL).copy()
p1 = target.loc[target["T"] == 1, "pscore"].to_numpy()
p0 = target.loc[target["T"] == 0, "pscore"].to_numpy()
cs_lo, cs_hi = float(max(p1.min(), p0.min())), float(min(p1.max(), p0.max()))
schemes = [("Common-support overlap", cs_lo, cs_hi), ("PS[0.1,0.9]", 0.10, 0.90), ("PS[0.2,0.8]", 0.20, 0.80)]

rows = []
for sname, lo_s, hi_s in schemes:
    for wtag in ["1/p", "Weight 95th-pct trimming"]:
        sub = target[(target["T"] == 1) & target["pscore"].between(lo_s, hi_s)].copy()
        w = 1.0 / sub["pscore"].to_numpy(float)
        if wtag != "1/p":
            w = np.minimum(w, np.percentile(w, 95))
        ess = float(w.sum() ** 2 / (w ** 2).sum())
        rec = {"截尾方案": sname, "权重": wtag, "PS下限": round(lo_s, 4), "PS上限": round(hi_s, 4),
               "目标总体_FULLK_N": len(target), "加权T1样本数": len(sub),
               "ESS": round(ess, 0), "ESS占加权T1比": round(ess / len(sub), 4), "最大权重": round(float(w.max()), 2)}
        ksub = target[target["pscore"].between(lo_s, hi_s)]
        for v in ["SIZE_w", "LEVERAGE_w", "Fin"]:
            x1 = sub[v].to_numpy(float)
            xt = ksub[v].to_numpy(float)
            mu1w = float(w @ x1 / w.sum())
            v1w = float(w @ ((x1 - mu1w) ** 2) / w.sum())
            mut = float(xt.mean())
            vt = float(((xt - mut) ** 2).mean())
            spt = np.sqrt((v1w + vt) / 2.0)
            rec["SMD后_" + v] = round(float((mu1w - mut) / spt), 3) if spt > 0 else np.nan
            allt1s = ksub[ksub["T"] == 1][v].to_numpy(float)
            mu1u = float(allt1s.mean())
            v1u = float(((allt1s - mu1u) ** 2).mean())
            rec["SMD前_" + v] = round(float((mu1u - mut) / np.sqrt((v1u + vt) / 2.0)), 3)
        rows.append(rec)

df = pd.DataFrame(rows)
df.to_csv(os.path.join(D, "rev3_v2_ipw_balance_vs_fullk.csv"), index=False, encoding="utf-8-sig")
print(df.to_string(index=False))
