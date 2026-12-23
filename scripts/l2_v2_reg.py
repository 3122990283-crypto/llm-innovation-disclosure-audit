# -*- coding: utf-8 -*-
"""B12n：把 L2 v2 四轴 + chars_seg 长度控制接进 v4 回归主表。

口径（2026-12-20 裁定，全部由 l2_axes.py 唯一事实源给出）：
  轴    —— L2_info / L2_prog / L2_risk / L2_digital 四轴并列（F1F2F3 ρ=.89–.96、F4≡−F5 已合并）；
  集成  —— 主表用双模型 `_ens` 列（Qwen4 × Gemma），`--src qwen|gemma` 出单模型稳健性行；
  长度  —— 双报：主表把 ln(chars_seg) 放进控制变量（B1），敏感性另用「轴对 ln(chars)+年份 取残差」；
  样本  —— base 与 augmented 必须同一样本（ΔR² 可相减），另报「不控长度」的 B0 行说明长度值多少。

基准模型：B0 = Fin + CTRL；B1 = B0 + ln_chars；B2 = B1 + RDI（强度之外的增量）。
其余纪律沿用 b7a_main_table.py：行业+年份哑变量、实体&时间双向聚类 SE、β_sd、五分位经济显著性；
p 值再做 BH 校正，并给 Webb 六档 wild cluster bootstrap（年簇 / 行业簇，簇少时 Rademacher 有 2/2^G 下界）。
另接两块（2026-12-20 追加）：
  滚动样本外 + DM —— 复用 oos_new.py 口径：训练窗 4 年、只带行业哑变量（带训练年哑会让测试年截距归零）、
      预测按 (测试年, 公司) 对齐；R²_oos 相对 B0，DM 分别对 B1（超出长度）与 B2（超出既有强度判据），
      逐测试年稳定性另写 l2_v2_oos_by_year.csv；
  confidence 敏感性 —— 全部 / ≥阈值 / <阈值 三段各跑 B1+轴（v2 confidence 均值 .702、25% 分位 .62）。

输出: 数据/l2_v2_reg_table.csv（src=ens，双模型集成）；单模型稳健性另写 l2_v2_reg_table_<src>.csv。
用法: python l2_v2_reg.py [--src=ens|qwen|gemma] [--nboot=2000] [--noboot]
      [--no-oos] [--no-conf] [--conf-thr=0.6]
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
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
from horse_race3 import load, fit  # noqa: E402
import l2_axes as A  # noqa: E402

OUT = os.path.join(DATA, "l2_v2_reg_table.csv")
OOS_OUT = os.path.join(DATA, "l2_v2_oos_dm.csv")
OOS_YEAR = os.path.join(DATA, "l2_v2_oos_by_year.csv")
TRAIN_WIN = 4          # 与 oos_new.py 一致
YS = ["YSTZ", "ROE", "XSMLL"]
CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
AX = list(A.AXES)
WEBB = np.array([-1.979573, -1.192659, -0.527921, 0.122485, 0.657874, 2.330077])


def bh(p):
    """Benjamini–Hochberg q 值（保序，缺项返回 nan）。"""
    s = pd.Series(p, dtype=float)
    ok = s.notna()
    q = pd.Series(np.nan, index=s.index)
    v = s[ok].sort_values()
    n = len(v)
    if n == 0:
        return q
    cum = (v * n / np.arange(1, n + 1))[::-1].cummin()[::-1]
    q.loc[v.index] = np.minimum(cum, 1.0)
    return q


def dummies(d, extra=()):
    d2 = d.copy()
    d2["yc"] = d2["year"].astype(str)
    ind = pd.get_dummies(d2["industry"], prefix="ind", drop_first=True, dtype=float)
    yr = pd.get_dummies(d2["yc"], prefix="yr", drop_first=True, dtype=float)
    return pd.concat([d2[list(extra)], ind, yr], axis=1)


def wcb(d, yt, var, ex, cl_col, rng, nboot):
    """Webb 六档 wild cluster bootstrap：ex 为控制变量列名（不含 var）。返回 (t_obs, p, G, floor)。"""
    M = dummies(d, ex)
    X = M.assign(const=1.0).to_numpy(float)
    q, _ = np.linalg.qr(X)
    x = d[var].to_numpy(float)
    dr = x - q @ (q.T @ x)
    dd = float(dr @ dr)
    if dd <= 0:
        return np.nan, np.nan, 0, np.nan
    y = d[yt].to_numpy(float)
    cl = d["year"].to_numpy() if cl_col == "year" else d[cl_col].to_numpy()
    labs = np.unique(cl)
    masks = {lv: (cl == lv) for lv in labs}

    def tstat(yv):
        ry = yv - q @ (q.T @ yv)
        b = float(dr @ ry) / dd
        u = ry - dr * b
        s = np.array([float(dr[m] @ u[m]) for m in masks.values()])
        se = float(np.sqrt((s ** 2).sum()) / dd)
        return b, (b / se if se > 0 else np.nan)

    _, t_obs = tstat(y)
    b_r, *_ = np.linalg.lstsq(X, y, rcond=None)
    u_r = y - X @ b_r
    ts = []
    for _ in range(nboot):
        w = rng.choice(WEBB, size=len(labs))
        wv = np.empty(len(y))
        for k, lv in enumerate(labs):
            wv[masks[lv]] = w[k]
        _, t = tstat(X @ b_r + u_r * wv)
        ts.append(t)
    ts = np.array([t for t in ts if np.isfinite(t)])
    p = float(np.mean(np.abs(ts) >= abs(t_obs))) if len(ts) else np.nan
    return float(t_obs), p, len(labs), 2.0 / (2 ** len(labs))


def resid_chars(d, col):
    """轴对 ln(chars) + 年份哑变量回归取残差 = 剥掉披露长度成分后剩下的信息。"""
    y = d[col]
    X = pd.concat([A.z(d, "ln_chars").rename("lnz"),
                   pd.get_dummies(d["year"], drop_first=True, dtype=float)], axis=1)
    m = y.notna() & X.notna().all(axis=1)
    r = pd.Series(np.nan, index=d.index)
    if m.sum() < 100:
        return r
    beta, *_ = np.linalg.lstsq(X[m].to_numpy(float), y[m].to_numpy(float), rcond=None)
    r[m] = y[m] - X[m].to_numpy(float) @ beta
    return r


def norm_p(t):
    """双侧正态近似 p（DM 统计量用）。"""
    from math import erf, sqrt
    return float(2 * (1 - 0.5 * (1 + erf(abs(float(t)) / sqrt(2))))) if t == t else np.nan


def dm_stat(e1, e2):
    """Diebold-Mariano（ squared-error 差的 Newey-West 型方差），沿用 oos_new.dm 的口径。"""
    dif = e1 ** 2 - e2 ** 2
    n = len(dif)
    if n < 10:
        return np.nan
    g = np.cov(dif[1:], dif[:-1]) if n > 12 else np.cov(dif)
    v = (g[0, 0] + g[1, 1] + 2 * g[0, 1]) / n if np.ndim(g) == 2 else g / n
    return float(dif.mean() / np.sqrt(v)) if v and v > 0 else np.nan


def _oos_preds(d, dum, sets, yt, rng_yrs, win):
    """滚动窗（win 年）训练、逐年外推；只带行业哑变量（带训练年哑会让测试年截距归零）。"""
    preds = {k: {} for k in sets}
    for ty in rng_yrs[1:]:
        tr = d[(d["year"] < ty) & (d["year"] >= ty - win)]
        te = d[d["year"] == ty]
        if len(tr) < 600 or len(te) < 50:
            continue
        for k, ex in sets.items():
            cols = ex + dum
            b, *_ = np.linalg.lstsq(tr[cols].assign(const=1.0).to_numpy(float),
                                    tr[yt].to_numpy(float), rcond=None)
            for code, val, act in zip(te["sec_code"], te[cols].assign(const=1.0).to_numpy(float) @ b,
                                      te[yt]):
                preds[k][(int(ty), code)] = (float(val), float(act))
    return preds


def oos_block(df, have, B0, B1, B2):
    """滚动样本外 + DM：R²_oos 相对 Fin+控制，DM 分别对 Fin+长度 与 Fin+长度+RDI。

    判据沿用 oos_new：新信息必须同时优于「不含文本的基线」和「只含研发强度的既有判据」，
    否则 OOS 上不能声称文本层带来增量。DM 统计量 = 均方误差差的标准化，**正数代表误差更大（更差）**，
    因此「优于」一律取 DM<0；表里另给 优于长度 / 优于RDI 两个布尔列，方向不靠读者推符号。
    """
    sets = {"Fin": B0, "Fin+length": B1, "Fin+length+RDI": B2}
    for c in have:
        sets["Fin+长度+" + c] = B1 + [c]
    sets["Fin+length+4-axis"] = B1 + have
    need = sorted({c for ex in sets.values() for c in ex} | {"industry", "sec_code", "year"})
    rows, yearly = [], []
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt] + need).copy()
        d = d[d["year"] >= 2020]
        if d["year"].nunique() < 3:
            print("  %s：可用年份 %d < 3，滚动 OOS 跳过" % (y, d["year"].nunique()), flush=True)
            continue
        dmy = pd.get_dummies(d["industry"], prefix="ind", drop_first=True, dtype=float)
        d = pd.concat([d, dmy], axis=1)
        dum = list(dmy.columns)
        preds = _oos_preds(d, dum, sets, yt, sorted(d["year"].unique()), TRAIN_WIN)
        ref0, ref1, ref2 = preds["Fin"], preds["Fin+length"], preds["Fin+length+RDI"]
        common0 = sorted(set(ref0))

        def err(p, keys):
            return np.array([p[i][0] - p[i][1] for i in keys])

        for k in sets:
            keys = sorted(set(preds[k]) & set(common0))
            if len(keys) < 300:
                continue
            e, e0 = err(preds[k], keys), err(ref0, keys)
            mse = float((e ** 2).mean())
            r = {"block": "oos", "Y": y, "var": k, "n": len(keys),
                 "MSE": round(mse, 6),
                 "R2_oos": round(1 - mse / float((e0 ** 2).mean()), 4),
                 "DM_vs_Fin": round(dm_stat(e, err(ref0, keys)), 2),
                 "DM_vs_长度": round(dm_stat(e, err(ref1, keys)), 2) if k != "Fin+length" else np.nan,
                 "DM_vs_RDI": round(dm_stat(e, err(ref2, keys)), 2) if k != "Fin+length+RDI" else np.nan}
            r["p_vs_RDI"] = round(norm_p(r["DM_vs_RDI"]), 4) if r["DM_vs_RDI"] == r["DM_vs_RDI"] else np.nan
            # DM 为「均方误差差」的标准化：正 = 该模型误差更大 = 更差。用布尔列写死方向，避免误读符号
            r["优于长度"] = bool(r["DM_vs_长度"] == r["DM_vs_长度"] and r["DM_vs_长度"] < 0)
            r["优于RDI"] = bool(r["DM_vs_RDI"] == r["DM_vs_RDI"] and r["DM_vs_RDI"] < 0)
            rows.append(r)
        for ty in [t for t in sorted(d["year"].unique())[1:]]:
            ks = [i for i in common0 if i[0] == ty and all(i in preds[k] for k in sets)]
            if len(ks) < 50:
                continue
            e0 = err(preds["Fin"], ks)
            mse0 = float((e0 ** 2).mean())
            for k in sets:
                e = err(preds[k], ks)
                mse = float((e ** 2).mean())
                yearly.append({"Y": y, "test_year": ty, "var": k, "n": len(ks),
                               "MSE": round(mse, 6),
                               "R2_oos": round(1 - mse / mse0, 4) if mse0 > 0 else np.nan,
                               "beats_Fin": bool(mse < mse0),
                               "beats_长度": bool(mse < float((err(preds["Fin+length"], ks) ** 2).mean()))})
        g = [r for r in rows if r["Y"] == y]
        pq = bh([r["p_vs_RDI"] for r in g])
        for r, qv in zip(g, pq):
            r["q_vs_RDI"] = round(float(qv), 4) if qv == qv else np.nan
        print("  %s（测试年 %s）" % (y, sorted({i[0] for i in common0})))
        print(pd.DataFrame(g)[["var", "n", "MSE", "R2_oos", "DM_vs_Fin", "DM_vs_长度",
                               "DM_vs_RDI", "p_vs_RDI", "q_vs_RDI"]].to_string(index=False), flush=True)
    return rows, yearly


def conf_block(df, have, conf_col, thr):
    """按元数据 confidence 拆子样本：低置信度（<thr）本就不该进主口径，看剔除它结果怎么动。"""
    rows = []
    if conf_col not in df.columns:
        print("  缺 %s 列，confidence 敏感性跳过" % conf_col, flush=True)
        return rows
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "Fin", "ln_chars", conf_col] + CTRL + ["industry"])
        d = d[d["year"] >= 2020]
        if len(d) < 400:
            continue
        parts = [("All", d), ("高置信>=%.2f" % thr, d[d[conf_col] >= thr]),
                 ("低置信<%.2f" % thr, d[d[conf_col] < thr])]
        for axc in have:
            seg = []
            for tag, dd in parts:
                dd = dd.dropna(subset=[axc])
                if len(dd) < 200:
                    seg.append({"block": "conf_split", "Y": y, "var": axc, "样本": tag,
                                "N": int(len(dd)), "注": "样本不足"})
                    continue
                mm, cov, tvo = fit_set(dd, yt, [("B1", B1_), ("B1+ax", B1_ + [axc])], [axc], aug="B1+ax")
                b, m = mm["B1"], mm["B1+ax"]
                r = rec("conf_split", y, axc, m, b, dd, "B1", cov, tvo)
                r["样本"] = tag
                r["share"] = round(float(len(dd)) / max(len(d), 1), 3)
                r["conf均值"] = round(float(dd[conf_col].mean()), 3)
                seg.append(r)
            ps = [r.get("p") for r in seg]
            qs = bh([p for p in ps if p == p]) if any(p == p for p in ps) else []
            it = iter(qs)
            for r in seg:
                r["q_BH"] = (round(float(next(it)), 4) if r.get("p") == r.get("p") else np.nan)
            rows.extend(seg)
            print("  %-6s %-11s " % (y, axc) + " ｜ ".join(
                "%s N=%s dR2=%s t=%s q=%s" % (r["样本"], r.get("N"), r.get("dR2"), r.get("t"), r.get("q_BH"))
                for r in seg), flush=True)
    return rows


# 供 conf_block 复用的基准式（与 main 内同名，模块级避免闭包）
B1_ = ["Fin", "ln_chars"] + CTRL


def fit_set(d, yt, specs, probes, aug=None):
    """SE 主口径 = 实体聚类（行业+年份哑变量保留）。

    为什么不用 b7a 的双向聚类：T=5 时 linearmodels 的双向 meat 会退化——2026-12-20 实测
    YSTZ/L2_all 双向 se=0.055，而实体聚类 0.524、同方差 0.525、statsmodels 实体聚类 0.524，
    即双向把 se 压到 1/9；另一批拟合里它直接给 15 个系数 NaN se（含 SIZE_w）。
    时间相关不是忽略：块 3 的 wild bootstrap 另有按年簇（Webb 六档）那一套 p 值，
    行业簇 p_wcb_ind 也在。双向的数字仍随表报出（t_two / se_two / nan_se_two）供对照。
    """
    ms = {t: fit(d, yt, ex, cluster_time=False) for t, ex in specs}
    two = {}
    sp = dict(specs)
    if aug is not None and aug in sp:
        m2 = fit(d, yt, sp[aug])
        two["t"] = [float(m2.tstats[v]) for v in probes if v in m2.params.index]
        two["se"] = [float(m2.std_errors[v]) for v in probes if v in m2.params.index]
        two["nan"] = int(pd.Series(m2.std_errors).isna().sum())
    return ms, "entity-clustered", two


def rec(tag, y, var, res, res_b, d, base_tag, cov="entity-clustered", two=None, probe=None):
    sd_y = float(d[y + "_t1"].std())
    o = {"block": tag, "Y": y, "var": var, "base": base_tag, "N": int(res.nobs),
         "cov": cov, "k_params": len(res.params.index),
         "R2": round(float(res.rsquared), 5),
         "dR2": round(float(res.rsquared - res_b.rsquared), 5),
         "R2_base": round(float(res_b.rsquared), 5)}
    if var in res.params.index:
        b = float(res.params[var])
        o.update(coef=round(b, 4), se=round(float(res.std_errors[var]), 4),
                 t=round(float(res.tstats[var]), 2), p=round(float(res.pvalues[var]), 5),
                 beta_sd=round(b * float(d[var].std()) / sd_y, 4),
                 sd_x=round(float(d[var].std()), 4), sd_y=round(sd_y, 4))
    if two and two.get("t"):
        o["t_two"] = round(float(two["t"][0]), 2)
        o["se_two"] = round(float(two["se"][0]), 5)
        o["nan_se_two"] = two.get("nan")
    return o


def main():
    src = "ens"
    nboot, do_boot = int(os.environ.get("NBOOT", "2000")), True
    do_oos, do_conf, conf_thr = True, True, 0.6
    for a in sys.argv[1:]:
        if a.startswith("--src="):
            src = a.split("=", 1)[1]
        if a.startswith("--nboot="):
            nboot = int(a.split("=", 1)[1])
        if a == "--noboot":
            do_boot = False
        if a == "--no-oos":
            do_oos = False
        if a == "--no-conf":
            do_conf = False
        if a.startswith("--conf-thr="):
            conf_thr = float(a.split("=", 1)[1])
    suffix = "_ens" if src == "ens" else "__" + src
    if not os.path.exists(A.OUT_WIDE):
        raise SystemExit("先跑 python l2_axes.py 生成 l2_v2_wide.csv")
    w = pd.read_csv(A.OUT_WIDE, encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].str.zfill(6)
    have = [c for c in AX if c + suffix in w.columns]
    if not have:
        raise SystemExit("宽表里没有 src=%s 的轴列（%s）" % (src, [c + suffix for c in AX]))
    if src == "ens" and int(w["n_model"].max()) < 2:
        print("⚠ 宽表只有 1 个模型：本轮 `_ens` 等同单模型分，只能算接线验证，不能当双模型集成结论")

    df = load()
    cols = ["year", "sec_code", "ln_chars", "chars_seg", "n_model"] + [c + suffix for c in AX] \
        + ["L2_all" + suffix]
    ren = {c + suffix: c for c in AX}
    ren["L2_all" + suffix] = "L2_all"
    if "confidence" + suffix in w.columns:
        cols.append("confidence" + suffix)
        ren["confidence" + suffix] = "confidence"
    df = df.merge(w[cols].rename(columns=ren), on=["year", "sec_code"], how="left")
    df["RDI"] = df["RD_INTENSITY_w"]
    n_l2 = int(df["L2_info"].notna().sum())
    print("面板 %d 行，其中带 L2 打分 %d 行（到位模型数分布 %s）"
          % (len(df), n_l2, df.loc[df["L2_info"].notna(), "n_model"].value_counts().sort_index().to_dict()))

    B0, B1 = ["Fin"] + CTRL, ["Fin", "ln_chars"] + CTRL
    B2 = B1 + ["RDI"]
    print("SE 口径 = 实体聚类（行业+年份哑变量保留）。不用 b7a 的双向聚类：T=5 时双向 meat 退化，"
          "实测 YSTZ/L2_all 双向 se=0.055 vs 实体/同方差/statsmodels 0.52（压到 1/9），"
          "另一批拟合中双向给 15 个系数 NaN se。双向数值以 t_two/se_two/nan_se_two 列随表对照；"
          "时间相关另有块 3 的按年 Webb wild bootstrap。")
    rows = []
    rng = np.random.default_rng(20261220)

    # ---------- 0. 长度本身值多少 ----------
    print("--- 0) ln(chars_seg) 单独的增量（B0 → B1）---")
    for y in YS:
        d = df.dropna(subset=[y + "_t1", "Fin", "ln_chars", "RDI"] + CTRL + ["industry"])
        d = d[d["year"] >= 2020]
        ms, cov, tvo = fit_set(d, y + "_t1", [("B0", B0), ("B1", B1)], ["ln_chars"], aug="B1")
        r = rec("len_alone", y, "ln_chars", ms["B1"], ms["B0"], d, "B0", cov, tvo)
        rows.append(r)
        print("  %-6s N=%6d R2 %.5f→%.5f dR2=%+.5f t=%+.2f beta_sd=%+.4f ｜ cov=%s"
              % (y, r["N"], r["R2_base"], r["R2"], r["dR2"], r["t"], r["beta_sd"], cov), flush=True)
        for v in ["RDI", "Innov"]:
            dv = d.dropna(subset=[v])
            if len(dv) < 100:
                continue
            mv, cv, tvo = fit_set(dv, y + "_t1", [("B1", B1), ("B1+ref", B1 + [v])], [v], aug="B1+ref")
            rr = rec("ref_on_B1", y, v, mv["B1+ref"], mv["B1"], dv, "B1", cv, tvo)
            rows.append(rr)
            print("         参照 %-6s dR2=%+.5f t=%+.2f p=%.4f beta_sd=%+.4f"
                  % (v, rr["dR2"], rr["t"], rr["p"], rr["beta_sd"]), flush=True)

    # ---------- 1. 四轴并列：控长度 / 不控长度 / 残差化 ----------
    print("--- 1) 四轴并列（主口径 B1 = Fin + ln_chars + CTRL）---")
    main_rows = []
    for y in YS:
        base = df.dropna(subset=[y + "_t1", "Fin", "ln_chars", "RDI"] + CTRL + ["industry"])
        base = base[base["year"] >= 2020]
        for axc in have + ["L2_all"]:
            d = base.dropna(subset=[axc])
            if len(d) < 200:
                print("  %-6s %-11s 样本 %d 太少，跳过" % (y, axc, len(d)))
                continue
            d = d.copy()
            # 三个基准一律在同一 d 上重算，否则 ΔR² 不可相减（v3 踩过：样本差本身值 R²）
            specs = [("B1", B1), ("B0", B0), ("B2", B2), ("B1+ax", B1 + [axc]),
                     ("B0+ax", B0 + [axc]), ("B2+ax", B2 + [axc])]
            mm, cov, tvo = fit_set(d, y + "_t1", specs, [axc], aug="B1+ax")
            n1, n0, n2 = mm["B1"], mm["B0"], mm["B2"]
            m1, m2 = mm["B1+ax"], mm["B2+ax"]
            r1 = rec("axis_ctrl_len", y, axc, m1, n1, d, "B1", cov, tvo)
            r0 = rec("axis_no_chars", y, axc, mm["B0+ax"], n0, d, "B0", cov)
            r2 = rec("axis_over_RDI", y, axc, m2, n2, d, "B2", cov)
            for r in (r1, r0, r2):
                x = d[[axc, "RDI", "ln_chars", "chars_seg", "Fin"]].dropna()
                r.update(rho_RDI=round(float(x[axc].corr(x["RDI"], method="spearman")), 3),
                         rho_chars=round(float(x[axc].corr(x["chars_seg"], method="spearman")), 3),
                         rho_Fin=round(float(x[axc].corr(x["Fin"], method="spearman")), 3))
            rows += [r1, r0, r2]
            main_rows.append(r1)
            print("  %-6s %-11s N=%6d dR2(B1)=%+.5f t=%+.2f p=%.4f q_BH待算 | 不控长度 dR2=%+.5f "
                  "| 控+RDI dR2=%+.5f t=%+.2f | ρ(RDI)=%.2f ρ(字数)=%.2f ｜ cov=%s"
                  % (y, axc, r1["N"], r1["dR2"], r1["t"], r1["p"], r0["dR2"], r2["dR2"], r2["t"],
                     r1["rho_RDI"], r1["rho_chars"], cov), flush=True)
            # 残差版（剥长度）
            d["__re"] = resid_chars(d, axc)
            mrr, covr, tvor = fit_set(d, y + "_t1", [("B1", B1), ("B1+re", B1 + ["__re"])],
                                      ["__re"], aug="B1+re")
            mr = mrr["B1+re"]
            rr = rec("axis_resid_chars", y, "__re", mr, mrr["B1"], d, "B1", covr, tvor)
            rr["var"] = axc + "（对 ln字数 取残差）"
            rr["coef_raw"] = rr["coef"]
            # 换算回原轴单位，方便和 axis_ctrl_len 行的系数直接比（β_sd 仍按残差自身尺度）
            rr["coef"] = round(float(d[axc].std() / d["__re"].std()) * float(mr.params["__re"]), 4)
            rows.append(rr)

    # ---------- 2. 四轴同进 + VIF ----------
    print("--- 2) 四轴同进（共线诊断 VIF）---")
    for y in YS:
        d = df.dropna(subset=[y + "_t1", "Fin", "ln_chars"] + CTRL + ["industry"] + have)
        d = d[d["year"] >= 2020]
        if len(d) < 200:
            continue
        mm, cov, _two = fit_set(d, y + "_t1", [("B1", B1), ("B1+4ax", B1 + have)], have, aug="B1+4ax")
        b1, m = mm["B1"], mm["B1+4ax"]
        vif = {}
        Z = d[have].to_numpy(float)
        cc = np.corrcoef(Z, rowvar=False)
        for i, c in enumerate(have):
            try:
                vif[c] = round(float(np.linalg.inv(cc)[i, i]), 2)
            except np.linalg.LinAlgError:
                vif[c] = np.nan
        for c in have:
            r = rec("axis4_joint", y, c, m, b1, d, "B1", cov)
            r["VIF"] = vif.get(c)
            rows.append(r)
        print("  %-6s N=%6d dR2(四轴)=%+.5f VIF=%s ｜ cov=%s"
              % (y, int(m.nobs), float(m.rsquared - b1.rsquared), vif, cov), flush=True)

    # ---------- 3. BH 校正 + Webb bootstrap（仅主口径）----------
    md = pd.DataFrame(main_rows)
    if len(md):
        md["q_BH"] = bh(md["p"].tolist()).round(4)
        q = {(r["Y"], r["var"]): r["q_BH"] for _, r in md.iterrows()}
        for r in main_rows:
            r["q_BH"] = q.get((r["Y"], r["var"]))
    if do_boot:
        print("--- 3) Webb 六档 wild cluster bootstrap（主口径，NBOOT=%d）---" % nboot)
        for r in main_rows:
            y, axc = r["Y"], r["var"]
            d = df.dropna(subset=[y + "_t1", "Fin", "ln_chars", axc] + CTRL + ["industry"])
            d = d[d["year"] >= 2020]
            for cl_col, tag in [("year", "p_wcb_year"), ("industry", "p_wcb_ind")]:
                try:
                    _, p, G, floor = wcb(d, y + "_t1", axc, B1, cl_col, rng, nboot)
                except Exception as e:            # 聚类退化不让整表挂掉
                    p, G, floor = np.nan, 0, np.nan
                    print("  bootstrap 失败 %s/%s/%s: %s" % (y, axc, cl_col, e))
                r[tag] = round(float(p), 4) if p == p else np.nan
                if cl_col == "year":
                    r["G_year"], r["floor_year"] = G, round(float(floor), 5) if floor == floor else np.nan
                else:
                    r["G_ind"] = G
            print("  %-6s %-11s p_wcb_year=%.4f (G=%d 下界 %.4f) ｜ p_wcb_ind=%.4f (G=%d)"
                  % (y, axc, r.get("p_wcb_year", float("nan")), r.get("G_year", 0),
                     r.get("floor_year", float("nan")), r.get("p_wcb_ind", float("nan")),
                     r.get("G_ind", 0)), flush=True)

    # ---------- 4. 五分位经济显著性 ----------
    print("--- 4) 五分位（年内分组）→ t+1 均值 ---")
    for y in YS:
        for axc in have:
            d = df.dropna(subset=[y + "_t1", axc]).copy()
            d = d[d["year"] >= 2020]
            if len(d) < 200:
                continue
            d["q"] = d.groupby("year")[axc].transform(
                lambda x: pd.qcut(x, 5, labels=False, duplicates="drop"))
            means = d.groupby("q")[y + "_t1"].mean()
            spread = float(means.iloc[-1] - means.iloc[0])
            rows.append({"block": "quintile", "Y": y, "var": axc, "N": int(len(d)),
                         "Q5_minus_Q1": round(spread, 3),
                         "monotonic": bool((np.diff(means.values) > 0).all()),
                         "q_means": [round(float(v), 3) for v in means.tolist()]})
            print("  %-6s %-11s Q1..Q5=%s Q5-Q1=%+.2f 单调=%s"
                  % (y, axc, [round(float(v), 2) for v in means.tolist()], spread,
                     bool((np.diff(means.values) > 0).all())), flush=True)

    # ---------- 自检：ΔR² 与 t 必须满足 F=t²（同一协方差口径下恒等），偏离 >2 倍即报警 ----------
    chk = []
    for r in main_rows:
        if r.get("t") != r.get("t") or not r.get("dR2"):
            continue
        dfr = r["N"] - r["k_params"]
        imp = (r["dR2"] / max(1e-12, 1 - r["R2"]) * dfr) ** 0.5
        chk.append({"Y": r["Y"], "var": r["var"], "t": r["t"], "t_恒等式": round(imp, 2),
                    "倍差": round(abs(r["t"]) / imp, 2) if imp else np.nan})
    ck = pd.DataFrame(chk)
    if len(ck):
        bad = ck[ck["倍差"] > 2]
        print("--- 自检：F=t² 恒等式（主口径 %d 行，偏离>2 倍 %d 行）---" % (len(ck), len(bad)))
        print(ck.to_string(index=False))
        if len(bad):
            print("⚠ 上述行 ΔR² 与 t 不自洽，多半是协方差口径退化，勿直接入表")
        rows += [dict(r, block="selfcheck_F_eq_t2") for r in ck.to_dict("records")]

    # ---------- 5. 滚动样本外 + DM ----------
    if do_oos:
        print("--- 5) 滚动样本外（训练窗 %d 年，只带行业哑变量）+ DM ---" % TRAIN_WIN)
        o_rows, y_rows = oos_block(df, have, B0, B1, B2)
        rows.extend(o_rows)
        oo, oy = (OOS_OUT, OOS_YEAR) if src == "ens" else (
            OOS_OUT.replace(".csv", "_%s.csv" % src), OOS_YEAR.replace(".csv", "_%s.csv" % src))
        pd.DataFrame(o_rows).to_csv(oo, index=False, encoding="utf-8-sig")
        pd.DataFrame(y_rows).to_csv(oy, index=False, encoding="utf-8-sig")
        print("    -> %s ｜ %s" % (os.path.basename(oo), os.path.basename(oy)))
        for y in YS:
            g = pd.DataFrame([r for r in o_rows if r["Y"] == y])
            if not len(g):
                continue
            win = g[(g["R2_oos"] > 0) & (g["优于长度"]) & (g["优于RDI"])]
            print("  %s：R2_oos>0 且 DM<0（误差更小）同时成立 = %s"
                  % (y, list(win["var"]) or "无"), flush=True)

    # ---------- 6. confidence 子样本敏感性 ----------
    if do_conf:
        print("--- 6) 元数据 confidence 拆样本（阈值 %.2f，v2 实测均值 .702 / 25%% 分位 .62）---" % conf_thr)
        print("    注意：本块 q_BH 是「同一根轴的三个子样本」内部 3 项 BH，与主表跨 15 项的 q_BH 不同口径，不可互换引用")
        rows.extend(conf_block(df, have, "confidence", conf_thr))

    out = pd.DataFrame(rows)
    out_path = OUT if src == "ens" else OUT.replace(".csv", "_%s.csv" % src)
    out.to_csv(out_path, index=False, encoding="utf-8-sig")
    print("\n-> %s（%d 行，src=%s）" % (out_path, len(out), src))

    # ---------- 7. §5 判据判定 ----------
    if len(md):
        md["判据①q<0.05"] = md["q_BH"] < 0.05
        md["判据②ρ(RDI)<0.6"] = md["rho_RDI"].abs() < 0.6
        md["判定"] = np.where(md["判据①q<0.05"] & md["判据②ρ(RDI)<0.6"], "可称新增维度",
                          np.where(md["判据①q<0.05"], "显著但与既有维度重叠", "增量不显著"))
        print("\n### §5 判据判定（主口径 B1）")
        print(md[["Y", "var", "N", "dR2", "t", "p", "q_BH", "rho_RDI", "rho_chars",
                  "判据①q<0.05", "判据②ρ(RDI)<0.6", "判定"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
