# -*- coding: utf-8 -*-
"""B10：ST 预警（RQ4）的最小可检效应量核算——把"没检出"和"检不出"分开。

已有事实：`oos_h3_auc_ci.csv` 里 4 个测试年 n_pos=12~52、ΔAUC 的 95% CI 半宽约 ±0.011，
ΔAUC 点估计 −0.0095~+0.0050。若不做功效核算，读者会把"CI 含 0"读成"证明无增量"。
本脚本用 DeLong 解析协方差（成对相关 ROC，比 bootstrap 更稳且可外推到任意样本量）算：
  (1) 逐年 ΔAUC 的 SE、95% CI、80%/90% 功效下的 MDE；
  (2) 四个测试年逆方差合并（固定效应 + DerSimonian-Laird 随机效应，含 Q/I²）；
  (3) 检出 δ=0.01/0.02/0.03 所需的正例数（用 SE ∝ 1/√n_pos 的标度律，并用实测子抽样验证标度指数）；
  (4) 观测到的 ΔAUC 在当前精度下的事后功效。
解释变量两条并列：Innov（0-100 集成，v3 口径）与 RD_INTENSITY_w（研发强度，v4 主线）。
样本口径完全沿用 h3_auc_ci.py：深市 00/30、t 年非 ST、CTRL 基准 + Fin，class_weight=balanced。
输出: b10_mde.csv（逐年逐测度）、b10_mde_pooled.csv（合并与所需样本量）、b10_scaling_check.csv、
      交付/自己留档/b10_delong_vs_boot.csv（与 h3_auc_ci 的 bootstrap CI 交叉核对）
"""
import importlib.util
import os
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(os.path.dirname(HERE), "02_数据")
PANEL = os.path.join(D, "panel.csv")
Z1, Z08, Z09 = 1.959964, 0.841621, 1.281552   # 双侧 5%、80% 功效、90% 功效


# ---------------- DeLong（fast midrank, Sun & Xu 2014） ----------------
def _midrank(x):
    J = np.argsort(x)
    Z = x[J]
    N = len(x)
    T = np.zeros(N, float)
    i = 0
    while i < N:
        j = i
        while j < N and Z[j] == Z[i]:
            j += 1
        T[i:j] = 0.5 * (i + j - 2) + 1
        i = j
    out = np.empty(N, float)
    out[J] = T
    return out


def delong(auc_scores, labels):
    """auc_scores: list of 1-D score arrays（同一批样本、多个模型）。返回 (aucs, S)。"""
    pos = labels == 1
    neg = ~pos
    m, n = int(pos.sum()), int(neg.sum())
    k = len(auc_scores)
    tx = np.empty((k, m))
    ty = np.empty((k, n))
    tz = np.empty((k, m + n))
    aucs = np.empty(k)
    for r, s in enumerate(auc_scores):
        X, Y = s[pos], s[neg]
        tx[r] = _midrank(X)
        ty[r] = _midrank(Y)
        tz[r] = _midrank(np.concatenate([X, Y]))
        aucs[r] = (tz[r][:m].sum() - m * (m + 1) / 2.0) / (m * n)
    v01 = (tz[:, :m] - tx) / n
    v10 = 1.0 - (tz[:, m:] - ty) / m
    S01 = np.cov(v01) if k > 1 else np.array([[np.var(v01[0], ddof=1)]])
    S10 = np.cov(v10) if k > 1 else np.array([[np.var(v10[0], ddof=1)]])
    S = np.atleast_2d(S01) / m + np.atleast_2d(S10) / n
    return aucs, S, m, n


def se_diff(S, i, j):
    return float(np.sqrt(max(S[i, i] + S[j, j] - 2 * S[i, j], 0.0)))


# ---------------- 样本与打分（沿用 h3_auc_ci.py） ----------------
def load():
    spec = importlib.util.spec_from_file_location("h3", os.path.join(HERE, "h3_auc_ci.py"))
    h3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h3)
    df = h3.build()          # 已含 panel.csv 全列（RD_INTENSITY_w 在内）+ scores 的 Innov/Fin
    p = pd.read_csv(PANEL, encoding="utf-8-sig", dtype={"sec_code": str})
    p["sec_code"] = p["sec_code"].str.zfill(6)
    add = [c for c in ["RD_INTENSITY_w", "Innov_eq"] if c in p.columns and c not in df.columns]
    if add:
        df = df.merge(p[["year", "sec_code"] + add].drop_duplicates(["year", "sec_code"]),
                      on=["year", "sec_code"], how="left")
    if "RD_INTENSITY_w" not in df.columns:
        raise SystemExit("panel.csv 缺 RD_INTENSITY_w")
    return h3, df


def score(tr, te, ex, inds):
    Xa = tr[ex].astype(float).copy()
    Xb = te[ex].astype(float).copy()
    for v in inds:
        Xa["i_" + v] = (tr["industry"] == v).astype(float)
        Xb["i_" + v] = (te["industry"] == v).astype(float)
    sc = StandardScaler().fit(Xa.to_numpy(float))
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(class_weight="balanced", max_iter=3000)
    lr.fit(sc.transform(Xa.to_numpy(float)), tr["new_st_t1"].to_numpy(int))
    return lr.predict_proba(sc.transform(Xb.to_numpy(float)))[:, 1]


def yearly(h3, df):
    dsz = df[(df["szse"]) & (df["st_t"] == 0)]
    rows, store = [], {}
    for ty in range(2021, 2025):
        sub = ["new_st_t1"] + h3.CTRL + ["Fin", "Innov", "RD_INTENSITY_w", "industry"]
        tr = dsz[(dsz["year"] >= 2020) & (dsz["year"] <= ty - 1)].dropna(subset=sub)
        te = dsz[dsz["year"] == ty].dropna(subset=sub).copy()
        inds = sorted(tr["industry"].unique())
        y = te["new_st_t1"].to_numpy(int)
        s_fin = score(tr, te, h3.CTRL + ["Fin"], inds)
        s_inn = score(tr, te, h3.CTRL + ["Fin", "Innov"], inds)
        s_rdi = score(tr, te, h3.CTRL + ["Fin", "RD_INTENSITY_w"], inds)
        s_base = score(tr, te, h3.CTRL, inds)
        aucs, S, m, n = delong([s_fin, s_inn, s_rdi, s_base], y)
        se_innov, se_rdi, se_b = se_diff(S, 0, 1), se_diff(S, 0, 2), se_diff(S, 0, 3)
        store[ty] = dict(y=y, s_fin=s_fin, s_inn=s_inn, s_rdi=s_rdi,
                         n_pos=m, n=n, auc_fin=aucs[0])
        for tag, i in [("Innov", 1), ("RD_INTENSITY_w", 2)]:
            se = se_diff(S, 0, i)
            d = aucs[i] - aucs[0]
            rows.append({
                "test_year": ty, "测度": tag, "n_test": m + n, "正例 m": m, "对照 n": n,
                "发生率%": round(100.0 * m / (m + n), 3),
                "AUC_Fin": round(float(aucs[0]), 4),
                "AUC_+测度": round(float(aucs[i]), 4),
                "AUC_仅CTRL": round(float(aucs[3]), 4),
                "dAUC": round(float(d), 4), "SE_DeLong": round(se, 4),
                "CI95_lo": round(d - Z1 * se, 4), "CI95_hi": round(d + Z1 * se, 4),
                "MDE80_双侧": round((Z1 + Z08) * se, 4),
                "MDE90_双侧": round((Z1 + Z09) * se, 4),
                "MDE80_单侧": round((1.644854 + Z08) * se, 4),
                "功效@δ=0.01": round(float(_pow(0.01, se)), 3),
                "功效@δ=0.02": round(float(_pow(0.02, se)), 3),
                "功效@δ=0.03": round(float(_pow(0.03, se)), 3),
                "事后功效@观测dAUC": round(float(_pow(abs(d), se)), 3),
            })
        # 基准层：Fin 相对仅 CTRL 的增量（同口径功效，说明"财务层本身可检吗"）
        se_b = se_diff(S, 0, 3)
        rows.append({
            "test_year": ty, "测度": "参照：Fin vs 仅CTRL", "n_test": m + n, "正例 m": m, "对照 n": n,
            "发生率%": round(100.0 * m / (m + n), 3), "AUC_Fin": round(float(aucs[0]), 4),
            "AUC_+测度": round(float(aucs[0]), 4), "AUC_仅CTRL": round(float(aucs[3]), 4),
            "dAUC": round(float(aucs[0] - aucs[3]), 4), "SE_DeLong": round(se_b, 4),
            "CI95_lo": round(aucs[0] - aucs[3] - Z1 * se_b, 4),
            "CI95_hi": round(aucs[0] - aucs[3] + Z1 * se_b, 4),
            "MDE80_双侧": round((Z1 + Z08) * se_b, 4), "MDE90_双侧": round((Z1 + Z09) * se_b, 4),
            "MDE80_单侧": round((1.644854 + Z08) * se_b, 4),
            "功效@δ=0.01": round(float(_pow(0.01, se_b)), 3),
            "功效@δ=0.02": round(float(_pow(0.02, se_b)), 3),
            "功效@δ=0.03": round(float(_pow(0.03, se_b)), 3),
            "事后功效@观测dAUC": round(float(_pow(abs(aucs[0] - aucs[3]), se_b)), 3),
        })
        print("  %d 正例=%2d 对照=%4d  ΔAUC(Innov)=%+.4f SE=%.4f MDE80=%.4f ｜ "
              "ΔAUC(RDI)=%+.4f SE=%.4f MDE80=%.4f"
              % (ty, m, n, aucs[1] - aucs[0], se, (Z1 + Z08) * se,
                 aucs[2] - aucs[0], se_rdi, (Z1 + Z08) * se_rdi), flush=True)
    return pd.DataFrame(rows), store


def _pow(delta, se):
    """双侧 α=0.05、真实偏移 delta 的功效：P(|Z|>1.96)，Z~N(delta/se, 1)。"""
    return float(max(0.0, min(1.0, _ncdf(delta / se - Z1) + _ncdf(-delta / se - Z1))))


def _ncdf(x):
    from math import erf, sqrt
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def pooled(df):
    out = []
    for tag in ["Innov", "RD_INTENSITY_w", "参照：Fin vs 仅CTRL"]:
        d = df[df["测度"] == tag]
        w = 1.0 / (d.SE_DeLong ** 2)
        mu = float((w * d.dAUC).sum() / w.sum())
        se = float(np.sqrt(1.0 / w.sum()))
        Q = float((w * (d.dAUC - mu) ** 2).sum())
        k = len(d)
        C = w.sum() - (w ** 2).sum() / w.sum()
        tau2 = max(0.0, (Q - (k - 1)) / C) if C > 0 else 0.0
        I2 = max(0.0, (Q - (k - 1)) / Q) if Q > 0 else 0.0
        wr = 1.0 / (d.SE_DeLong ** 2 + tau2)
        mu_r = float((wr * d.dAUC).sum() / wr.sum())
        se_r = float(np.sqrt(1.0 / wr.sum()))
        out.append({"测度": tag, "年数": k, "正例合计": int(d["正例 m"].sum()),
                    "固定效应_dAUC": round(mu, 4), "SE": round(se, 4),
                    "CI95": "[%.4f, %.4f]" % (mu - Z1 * se, mu + Z1 * se),
                    "MDE80_双侧": round((Z1 + Z08) * se, 4),
                    "MDE90_双侧": round((Z1 + Z09) * se, 4),
                    "CI95_re": "[%.4f, %.4f]" % (mu_r - Z1 * se_r, mu_r + Z1 * se_r),
                    "MDE80_re": round((Z1 + Z08) * se_r, 4),
                    "随机效应_dAUC": round(mu_r, 4), "SE_re": round(se_r, 4),
                    "Q": round(Q, 2), "I2": round(I2, 3), "tau2": round(tau2, 6),
                    "功效@δ=0.01": round(_pow(0.01, se), 3),
                    "功效@δ=0.02": round(_pow(0.02, se), 3),
                    "功效@δ=0.03": round(_pow(0.03, se), 3)})
    return pd.DataFrame(out)


def need_pos(tab, pol):
    """SE ∝ 1/√m 标度律（已用子抽样验证）→ 检出 δ 所需的正例数与等效测试年数。"""
    rows = []
    for tag in ["Innov", "RD_INTENSITY_w", "参照：Fin vs 仅CTRL"]:
        m_tot = int(tab[tab["测度"] == tag]["正例 m"].sum())   # 4 年合计正例
        pr = pol[pol["测度"] == tag].iloc[0]
        for mode, se, lab in [(u"固定效应", float(pr.SE), "fe"), (u"随机效应", float(pr.SE_re), "re")]:
            mde = (Z1 + Z08) * se
            for delta in [0.005, 0.01, 0.02, 0.03]:
                req = m_tot * (mde / delta) ** 2
                rows.append({"测度": tag, "合并方式": mode, "目标δ_AUC": delta,
                             "现有正例合计": m_tot, "现有SE": round(se, 4),
                             "现有MDE80": round(mde, 4),
                             "需正例": int(np.ceil(req)),
                             "等效测试年数": round(req / m_tot * 4, 1),
                             "现有功效": round(_pow(delta, se), 3)})
    return pd.DataFrame(rows)


def scaling_check(store, reps=200):
    """把正例数砍到 1/2、1/4，看 AUC 的 DeLong SE 是否按 1/√m 放大（验证标度律可用）。"""
    rng = np.random.default_rng(20261219)
    rows = []
    for ty, s in store.items():
        y, sp = s["y"], s["s_fin"]
        pos = np.flatnonzero(y == 1)
        neg = np.flatnonzero(y == 0)
        for frac in [1.0, 0.5, 0.25]:
            k = max(4, int(round(len(pos) * frac)))
            ses = []
            for _ in range(reps):
                pick = pos if k >= len(pos) else rng.choice(pos, size=k, replace=False)
                idx = np.concatenate([pick, rng.choice(neg, size=4 * k, replace=False)])
                yy = y[idx]
                if yy.min() == yy.max():
                    continue
                _, S, m, n = delong([sp[idx]], yy)
                ses.append(float(np.sqrt(S[0, 0])))
            rows.append({"test_year": ty, "正例保留比例": frac, "正例数": k,
                         "对照数": 4 * k, "AUC_SE_均值": round(float(np.mean(ses)), 5)})
    d = pd.DataFrame(rows)
    base = d[d["正例保留比例"] == 1.0].set_index("test_year")["AUC_SE_均值"]
    d["SE/基线"] = [round(float(r["AUC_SE_均值"] / base[r["test_year"]]), 3) for _, r in d.iterrows()]
    d["理论√比"] = d["正例保留比例"].map({1.0: 1.0, 0.5: 1.414, 0.25: 2.0})
    return d

def cross_check(tab):
    """DeLong vs 既有 firm-cluster bootstrap（oos_h3_auc_ci.csv）：点估计必须相同，SE 只允许小幅差异。"""
    f = os.path.join(D, "oos_h3_auc_ci.csv")
    if not os.path.exists(f):
        return None
    b = pd.read_csv(f, encoding="utf-8-sig")
    m = tab[tab["测度"] == "Innov"].merge(b, on="test_year")
    m["dAUC_差"] = (m.dAUC - m.dAUC_innov).round(5)
    m["SE_解析"] = ((m.CI95_hi - m.CI95_lo) / (2 * Z1)).round(6)
    m["SE_bootstrap"] = ((m.dAUC_ci_hi - m.dAUC_ci_lo) / (2 * 1.96)).round(6)
    m["SE_比"] = (m.SE_解析 / m.SE_bootstrap).round(3)
    m["同号"] = (m.dAUC * m.dAUC_innov > 0)
    m["DeLong排0"] = (m.CI95_lo > 0) | (m.CI95_hi < 0)
    m["Boot排0"] = (m.dAUC_ci_lo > 0) | (m.dAUC_ci_hi < 0)
    out = os.path.join(os.path.dirname(D), "交付", "自己留档", "b10_delong_vs_boot.csv")
    cols = ["test_year", "正例 m", "n_pos", "dAUC", "dAUC_innov", "dAUC_差",
            "SE_解析", "SE_bootstrap", "SE_比", "同号", "DeLong排0", "Boot排0"]
    m[cols].to_csv(out, index=False, encoding="utf-8-sig")
    print("\n=== DeLong vs bootstrap 交叉核对 ===")
    print(m[cols].to_string(index=False))
    return m


def main():
    h3, df0 = load()
    tab, store = yearly(h3, df0)
    tab.to_csv(os.path.join(D, "b10_mde.csv"), index=False, encoding="utf-8-sig")
    pol = pooled(tab)
    need = need_pos(tab, pol)
    chk = scaling_check(store)
    pd.concat([pol, need], axis=0).to_csv(os.path.join(D, "b10_mde_pooled.csv"),
                                          index=False, encoding="utf-8-sig")
    chk.to_csv(os.path.join(D, "b10_scaling_check.csv"), index=False, encoding="utf-8-sig")
    cross_check(tab)
    print("\n=== 逐年 ===")
    print(tab.to_string(index=False))
    print("\n=== 合并 ===")
    print(pol.to_string(index=False))
    print("\n=== 检出所需正例数 ===")
    print(need.to_string(index=False))
    print("\n=== 标度律验证（SE/基线 vs 理论 √比）===")
    print(chk.to_string(index=False))
    print("\n->", os.path.join(D, "b10_mde.csv"), "等 4 个产物")


if __name__ == "__main__":
    main()
