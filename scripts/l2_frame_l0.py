# -*- coding: utf-8 -*-
"""B12s：同帧对照 + 选择差异 + IPW 重权（路线 A 硬口径欠的那一块）。

`技术路线_L2文本层_20261219.md` §9 写死：缺 MD&A 的 4,213 行 `YSTZ_t1` 均值 20.10 vs 有文本 8.99、
`SIZE_w` 20.77 vs 22.30 ⇒ 文本分析框是「偏大公司、偏平稳」的子样本，正文必须出
**选择差异表 + IPW + L0/L1 在同一帧重跑**。此前只有 RDI/Innov 在文本帧重跑过
（`l2_v2_reg_table_qwen.csv` 的 `ref_on_B1`，N=21,242），词典层与其余对照都没做，IPW 完全没做。

纯 CPU、只读，不改任何已产出的表。三块产出（都在 `数据/`）：

1. `l2_frame_select.csv`：K（可回归）框内按「有无 MD&A 文本」分组的均值差 + 标准化差 SMD + Welch t，
   以及分年/分行业的文本覆盖率（非随机性证据，直接进正文选择差异表）。
2. `l2_frame_ipw.csv`：Logit P(有文本 | Fin+CTRL+行业+年份) 系数、伪 R²、倾向分与权重分布（含截尾口径）。
3. `l2_frame_l0.csv`：同一批探针在 **FULL(K)** / **TEXT(K∩T)** / **TEXT+长度** / **TEXT+IPW** 四种口径下的 ΔR²，
   每格带 N——这就是「三层测度共用一个判据」的内部有效性依据：层与层比的是同一帧、同一控制、同一判据。

自检：TEXT+长度 口径的 `RDI` 与 `L2 合成` 必须复现 `l2_v2_reg_table_qwen.csv`（0.01600 / 0.000083），
不等就说明本脚本的帧或控制与主表不同源，全部读数作废。

口径边界（写正文时不能省）：加权 R² 优化的是加权平方和，与未加权 R² **不同尺度**，
`TEXT+IPW` 列只能与它自己比（看结论是否换位），不能与前三列比大小。
"""
import argparse
import os
import sys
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
from horse_race3 import load  # noqa: E402

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
PROBES = [("RDI", "RDI"), ("Innov", "Innov"), ("CAPEX/revenue", "CAPEX_REV_w"),
          ("Main-text new patents", "ln_inv_new"), ("L1 lexicon", "innov_dict_ln"), ("L2 composite", "L2_all__qwen")]
TRIM = 0.01
CHECK = {"RDI": 0.01600, "L2 composite": 0.000083}   # 主表 ref_on_B1 / axis_ctrl_len（YSTZ）


def ols_r2(X, y, w=None):
    """OLS/WLS 的（加权）R²。设计矩阵不含常数：按加权均值中心化后过原点，等价于带截距。

    用 lstsq（SVD）而不是法方程 solve：设计含 130+ 行业/年份哑变量，Gram 矩阵条件数 ~1e17，
    np.linalg.solve 会静默给出 nonsense（实测 R² 负到 1e5 量级）；常数列中心化后为 0，SVD 自然吸收。
    """
    if w is None:
        w = np.ones(len(y))
    sw = float(w.sum())
    Xc = (X - (w @ X) / sw) * np.sqrt(w)[:, None]
    yc = (y - float(w @ y) / sw) * np.sqrt(w)
    b = np.linalg.lstsq(Xc, yc, rcond=None)[0]
    res = yc - Xc @ b
    sst = float(yc @ yc)
    return 1.0 - float(res @ res) / sst if sst > 0 else np.nan


def build():
    """面板 + 文本可用性 + L1 词典分 + L2 分数（只贴列，不删行）。"""
    df = load()
    df["sec_code"] = df["sec_code"].astype(str).str.zfill(6)
    md = pd.read_csv(os.path.join(DATA, "mda_len.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    md["sec_code"] = md["sec_code"].astype(str).str.zfill(6)
    md = md.drop_duplicates(["year", "sec_code"])[["year", "sec_code"]]
    dic = pd.read_csv(os.path.join(DATA, "innov_dict.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    dic["sec_code"] = dic["sec_code"].astype(str).str.zfill(6)
    dic = dic.drop_duplicates(["year", "sec_code"])[["year", "sec_code", "innov_dict_ln"]]
    wide = pd.read_csv(os.path.join(DATA, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    wide["sec_code"] = wide["sec_code"].astype(str).str.zfill(6)
    wide = wide.drop_duplicates(["year", "sec_code"])[["year", "sec_code", "ln_chars", "L2_all__qwen"]]
    df = df.merge(md.assign(has_doc=1), on=["year", "sec_code"], how="left")
    df = df.merge(dic, on=["year", "sec_code"], how="left")
    df = df.merge(wide, on=["year", "sec_code"], how="left")
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype(int)
    df["has_doc"] = df["has_doc"].fillna(0).astype(int)
    df["in_K"] = df[["Fin", "industry"] + CTRL].notna().all(axis=1).astype(int)
    df["T"] = ((df["in_K"] == 1) & (df["has_doc"] == 1)).astype(int)
    return df


def prep(d, tag, base):
    """解析样本 + 行业/年份哑变量 + 基准设计矩阵（无常数，靠中心化）。

    与 `horse_race3.fit` 同法：年份先转字符串再做哑变量。pandas 的 get_dummies 对 int 列
    原样返回（不展开），直接把 int `year` 塞进去会得到一个数值年份列而不是年份固定效应。
    """
    yt = tag + "_t1"
    d = d.dropna(subset=[yt] + base + ["industry", "RDI"]).copy()
    d["yc"] = d["year"].astype(str)
    D = pd.get_dummies(d[["industry", "yc"]], drop_first=True, dtype=float)
    d = pd.concat([d, D], axis=1)
    X0 = d[base + list(D.columns)].to_numpy(float)
    return d, X0, d[yt].to_numpy(float)


def probe_rows(d, X0, y, w, out_tag, tag):
    rows = []
    for label, col in PROBES:
        m = d[col].notna().to_numpy() if col in d.columns else np.zeros(len(d), bool)
        if w is not None:
            ww = w[m] if m.any() else None
        else:
            ww = None
        n = int(m.sum())
        if n < 800 or n < 0.5 * len(d):
            rows.append({"口径": out_tag, "Y": tag, "probe": label, "N": n,
                         "dR2": np.nan, "R2_base": np.nan, "备注": "Too many missing in this spec (<50% coverage); not reported"})
            continue
        Xm, ym = X0[m], y[m]
        r0 = ols_r2(Xm, ym, None if ww is None else ww)
        r1 = ols_r2(np.column_stack([Xm, d.loc[m, col].to_numpy(float)]), ym,
                    None if ww is None else ww)
        rows.append({"口径": out_tag, "Y": tag, "probe": label, "N": n,
                     "dR2": round(float(r1 - r0), 6), "R2_base": round(float(r0), 5), "备注": ""})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-prefix", default="l2_frame")
    a = ap.parse_args()
    df = build()
    K = df[df["in_K"] == 1].copy()
    print("面板 %d 行 ｜ 可回归框 K=%d ｜ 含文本 %d（%.2f%%）｜ 缺文本 %d"
          % (len(df), len(K), int(K["T"].sum()), 100 * float(K["T"].mean()),
             len(K) - int(K["T"].sum())), flush=True)

    # ---------- 1) 选择差异表 ----------
    # 三个框都算：K=可回归框全体；K_YSTZ=主结局可回归框；主表框=再要求 RDI 非缺失（=25,468，
    # 与报告 §"25,468 ∩ 22,533 = 21,255，旁支 4,213"同一口径，正文引用选择差异表时以这一行为准）
    KY = K.dropna(subset=["YSTZ_t1"]).copy()
    KR = K.dropna(subset=["YSTZ_t1", "RDI"]).copy()
    print("其中主结局框 K_YSTZ=%d ｜ 含文本 %d ｜ 缺文本 %d；主表框=%d ｜ 含文本 %d ｜ 缺文本 %d"
          % (len(KY), int(KY["T"].sum()), len(KY) - int(KY["T"].sum()),
             len(KR), int(KR["T"].sum()), len(KR) - int(KR["T"].sum())), flush=True)
    rows = []
    for fk, F in [("K", K), ("K_YSTZ", KY), ("Main frame", KR)]:
        for v in ["YSTZ_t1", "ROE_t1", "XSMLL_t1", "Fin", "SIZE_w", "LEVERAGE_w", "RDI",
                  "CAPEX_REV_w", "ln_inv_new", "innov_dict_ln"]:
            g1, g0 = F.loc[F["T"] == 1, v].dropna(), F.loc[F["T"] == 0, v].dropna()
            if len(g1) < 30 or len(g0) < 30:
                continue
            sp = np.sqrt((g1.var(ddof=1) + g0.var(ddof=1)) / 2.0)
            t, p, _ = sm.stats.ttest_ind(g1, g0, usevar="unequal")
            rows.append({"框": fk, "变量": v, "有文本N": len(g1), "无文本N": len(g0),
                         "有文本均值": round(float(g1.mean()), 4), "无文本均值": round(float(g0.mean()), 4),
                         "差": round(float(g1.mean() - g0.mean()), 4),
                         "SMD": round(float((g1.mean() - g0.mean()) / sp), 3) if sp > 0 else np.nan,
                         "Welch_t": round(float(t), 2), "p": round(float(p), 6)})
        cov = F.groupby("year")["T"].agg(["size", "mean"]).reset_index()
        for r in cov.itertuples():
            rows.append({"框": fk, "变量": "年份 %d 文本覆盖率" % r.year, "有文本N": int(round(r.mean * r.size)),
                         "无文本N": int(r.size - round(r.mean * r.size)), "有文本均值": round(float(r.mean), 4),
                         "无文本均值": np.nan, "差": np.nan, "SMD": np.nan, "Welch_t": np.nan, "p": np.nan})
        ci = F.groupby("industry")["T"].agg(["size", "mean"]).reset_index().sort_values("mean", ascending=False)
        for r in ci.itertuples():
            rows.append({"框": fk, "变量": "行业 %s 文本覆盖率" % r.industry, "有文本N": int(round(r.mean * r.size)),
                         "无文本N": int(r.size - round(r.mean * r.size)), "有文本均值": round(float(r.mean), 4),
                         "无文本均值": np.nan, "差": np.nan, "SMD": np.nan, "Welch_t": np.nan, "p": np.nan})
    sel = pd.DataFrame(rows)
    sel.to_csv(os.path.join(DATA, a.out_prefix + "_select.csv"), index=False, encoding="utf-8-sig")

    # ---------- 2) IPW ----------
    dd = K.dropna(subset=["Fin"] + CTRL).copy()
    dd["yc"] = dd["year"].astype(str)
    D = pd.get_dummies(dd[["industry", "yc"]], drop_first=True, dtype=float)
    Xd = sm.add_constant(pd.concat([dd[["Fin"] + CTRL], D], axis=1), prepend=True)
    lg = sm.Logit(dd["T"].to_numpy(float), Xd).fit(disp=0, method="bfgs", maxiter=500)
    p = np.clip(lg.predict(Xd).to_numpy(float), 1e-6, 1 - 1e-6)
    lo, hi = np.quantile(p, [TRIM, 1 - TRIM])
    K["pscore"] = np.nan
    K.loc[dd.index, "pscore"] = p
    K["w_ipw"] = np.where(K["T"].to_numpy() == 1, 1.0 / np.clip(K["pscore"].to_numpy(float), lo, hi), np.nan)
    ipw = pd.DataFrame({"项": list(Xd.columns), "系数": lg.params.values,
                        "z": lg.tvalues.values, "p": lg.pvalues.values})
    for k, v in [("Pseudo-R2", round(float(lg.prsquared), 4)), ("N", len(dd)),
                 ("p_min/median/max", "%.4f/%.4f/%.4f" % (p.min(), np.median(p), p.max())),
                 ("trimmed 1%/99%", "%.4f/%.4f" % (lo, hi)),
                 ("Max weight (after trimming)", round(float(np.nanmax(K["w_ipw"].to_numpy(float))), 2)),
                 ("Effective sample size ESS", round(float(K["w_ipw"].sum() ** 2 / (K["w_ipw"] ** 2).sum()), 0))]:
        ipw.loc[len(ipw)] = [k, v, np.nan, np.nan]
    ipw.to_csv(os.path.join(DATA, a.out_prefix + "_ipw.csv"), index=False, encoding="utf-8-sig")

    # ---------- 3) 四口径同帧 ΔR² ----------
    out, chk = [], []
    for tag in YS:
        base = ["Fin"] + CTRL
        dF, XF, yF = prep(K, tag, base)
        out += probe_rows(dF, XF, yF, None, "FULL(K)", tag)

        dT, XT, yT = prep(K[K["T"] == 1], tag, base)
        out += probe_rows(dT, XT, yT, None, "TEXT(K∩T)", tag)

        dL, XL, yL = prep(K[K["T"] == 1], tag, base + ["ln_chars"])
        rL = probe_rows(dL, XL, yL, None, "TEXT+length", tag)
        out += rL
        if tag == "YSTZ":
            chk = {r["probe"]: r["dR2"] for r in rL}
        out += probe_rows(dL, XL, yL, dL["w_ipw"].to_numpy(float), "TEXT+IPW", tag)

    bad = []
    for k, v in CHECK.items():
        got = chk.get(k)
        if got is None or abs(got - v) > max(0.0002, 0.02 * v):
            bad.append("%s 本脚本 %s vs 主表 %s" % (k, got, v))
    print("自检（TEXT+长度 vs l2_v2_reg_table_qwen）：%s" % ("PASS" if not bad else "FAIL → " + "；".join(bad)),
          flush=True)
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(DATA, a.out_prefix + "_l0.csv"), index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 220):
        print(res.pivot_table(index=["口径", "probe"], columns="Y", values="dR2").to_string(), flush=True)
        print(res.groupby("口径")["N"].agg(["min", "max"]).to_string(), flush=True)
    print("-> %s_select.csv / %s_ipw.csv / %s_l0.csv"
          % (a.out_prefix, a.out_prefix, a.out_prefix))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
