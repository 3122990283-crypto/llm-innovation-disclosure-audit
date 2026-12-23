# -*- coding: utf-8 -*-
"""第三轮审稿补充实证 Part A v2（单线程 BLAS + FWL-QR 共享投影 + 发布件硬自检）。

所有任务返回自带 (group, Y, label) 的结构化记录，绝不靠行位置切片。
输出均为 rev3_v2_* 新文件，不覆盖任何已发布产物。
"""
import os
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_v] = "1"

import json
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as sps

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "02_数据")
sys.path.insert(0, HERE)

import l2_v2_reg as R  # noqa: E402
import l2_frame_l0 as F  # noqa: E402
import l2_ipw_axes as IPW  # noqa: E402
import score_rolling as SR  # noqa: E402
from l2_tost_dr2 import mde_80  # noqa: E402
from l2_len_sens import build_frame  # noqa: E402
from horse_race3 import load as hr_load  # noqa: E402
from oos_new import dm as dm_oos  # noqa: E402

CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
YS = ["YSTZ", "ROE", "XSMLL"]
Y_CN = {"YSTZ": "Revenue growth", "ROE": "ROE", "XSMLL": "Gross margin"}
DELTA_MAIN = 0.0016


def tri(ub, mde, delta):
    if ub < delta:
        return "T1 sufficient" if mde < delta else "T1 narrow"
    return "T2" if mde < delta else "T3"


def fwl_dr2(A0, Zmat, y, slices, w=None):
    """Cholesky 法矩阵投影一次算基准 R² 与多个嵌套块 ΔR²（纯 gemm，不生成 Q，与全模型 OLS/WLS R² 差恒等）。"""
    if w is None:
        Aw, yw, Zpw = A0, y, Zmat
        tss = float(((y - y.mean()) ** 2).sum())
    else:
        sw = np.sqrt(w)
        Aw, yw, Zpw = A0 * sw[:, None], y * sw, Zmat * sw[:, None]
        ybar = float(w @ y) / float(w.sum())
        tss = float((w * (y - ybar) ** 2).sum())
    k0 = Aw.shape[1]
    G = Aw.T @ Aw
    diag_scale = np.maximum(np.diag(G).copy(), 1.0)
    G.flat[::k0 + 1] += 1e-11 * diag_scale
    try:
        L = np.linalg.cholesky(G)
        Aty = Aw.T @ yw
        Aiz = np.linalg.solve(L, Aty)
        b0 = np.linalg.solve(L.T, Aiz)
        Aiz_mat = np.linalg.solve(L, Aw.T @ Zpw)
        Bz = np.linalg.solve(L.T, Aiz_mat)
    except np.linalg.LinAlgError:
        b0 = np.linalg.lstsq(Aw, yw, rcond=None)[0]
        Bz = np.linalg.lstsq(Aw, Zpw, rcond=None)[0]
    yr = yw - Aw @ b0
    rss0 = float(yr @ yr)
    Zr = Zpw - Aw @ Bz
    out = np.empty(len(slices))
    for j, (s, e) in enumerate(slices):
        Zj = Zr[:, s:e]
        Gj = Zj.T @ Zj
        v = Zj.T @ yr
        ssr_add = float(v @ np.linalg.pinv(Gj, rcond=1e-12) @ v)
        out[j] = (ssr_add / tss) if tss > 0 else np.nan
    r0 = 1.0 - rss0 / tss
    return r0, out


def run_boot_task(t):
    A0, Zmat, yv, w = t["A0"], t["Zmat"], t["yv"], t["w"]
    slices, labels = t["slices"], t["labels"]
    reps, seed = t["reps"], t["seed"]
    if t["mode"] == "exact_l2_tost_dr2":
        # 逐字复刻 l2_tost_dr2.py 的簇抽样序列
        g = pd.Series(np.arange(len(yv))).groupby(t["sec"]).indices
        firms = list(g)
        rng = np.random.default_rng(seed)
        blocks = [np.concatenate([g[f] for f in rng.choice(firms, size=len(firms), replace=True)])
                  for _ in range(reps)]
    else:
        g = pd.Series(np.arange(len(yv))).groupby(t["sec"]).indices
        glist = list(g.values())
        rng = np.random.default_rng(seed)
        nf = len(glist)
        blocks = None

    r0, obs = fwl_dr2(A0, Zmat, yv, slices, w)
    r0_svd = F.ols_r2(A0, yv, w)
    assert abs(r0 - r0_svd) < 1e-8, ("FWL 基准 R2 与 SVD 不一致", t["group"], r0, r0_svd)
    for j, (s, e) in enumerate(slices):
        r1_svd = F.ols_r2(np.column_stack([A0, Zmat[:, s:e]]), yv, w)
        assert abs((r1_svd - r0_svd) - obs[j]) < 1e-8, ("FWL ΔR2 与 SVD 不一致", t["group"], labels[j], obs[j], r1_svd - r0_svd)
    arr = np.empty((reps, len(labels)))
    for i in range(reps):
        if t["mode"] == "exact_l2_tost_dr2":
            pos = blocks[i]
        else:
            chosen = rng.choice(nf, size=nf, replace=True)
            pos = np.concatenate([glist[k] for k in chosen])
        wi = None if w is None else w[pos]
        _, dvals = fwl_dr2(A0[pos], Zmat[pos], yv[pos], slices, wi)
        arr[i] = dvals

    n, k_base = len(yv), A0.shape[1]
    ess = None if w is None else float(w.sum() ** 2 / float((w ** 2).sum()))
    wmax = None if w is None else float(w.max())
    rows = []
    for j, lab in enumerate(labels):
        k_add = slices[j][1] - slices[j][0]
        r_full = r0 + float(obs[j])
        lo95, hi95 = np.percentile(arr[:, j], [2.5, 97.5])
        lo90, hi90 = np.percentile(arr[:, j], [5, 95])
        rows.append({
            "group": t["group"], "Y": t["Y"], "Y中文": Y_CN[t["Y"]], "label": lab,
            "N": n, "k_base": k_base, "k_add": k_add,
            "R2_base": round(float(r0), 6), "R2_aug": round(float(r_full), 6),
            "dR2": round(float(obs[j]), 6), "CI90_lo": float(lo90), "CI90_hi": float(hi90),
            "CI_lo": float(lo95), "upper95": float(hi95),
            "CI95": "[%.6f,%.6f]" % (lo95, hi95),
            "MDE80": float(mde_80(n, k_base, k_add, r_full)),
            "P_gt_main": float((arr[:, j] > DELTA_MAIN).mean()),
            "ESS": ess, "最大权重": wmax,
        })
    return rows


def build_A0_l2tost(d, base_cols):
    """与 l2_tost_dr2.py 完全一致的哑变量展开和列集合（含常数）。"""
    dd = d.copy()
    dd["yc"] = dd["year"].astype(str)
    dd = pd.get_dummies(dd, columns=["industry", "yc"], drop_first=True, dtype=float)
    dum = [c for c in dd.columns if c.startswith("industry_") or c.startswith("yc_")]
    cols = list(dict.fromkeys(list(base_cols) + dum))
    dd["const"] = 1.0
    cols = cols + ["const"]
    return dd[cols].to_numpy(float), cols


def pack_task(group, Y, d, ycol, base_cols, zspec, reps, seed, w=None, mode="fast", extra_need=None):
    need = list(dict.fromkeys([ycol] + list(base_cols) + [c for _, cs in zspec for c in cs] + list(extra_need or [])))
    sub = d.dropna(subset=need).copy().reset_index(drop=True)
    A0, _ = build_A0_l2tost(sub, base_cols)
    mats, slices, labels, pos = [], [], [], 0
    for lab, cs in zspec:
        arr = sub[cs].to_numpy(float)
        mats.append(arr)
        slices.append((pos, pos + len(cs)))
        labels.append(lab)
        pos += len(cs)
    Zmat = np.hstack(mats)
    return ({"group": group, "Y": Y, "A0": A0, "Zmat": Zmat, "slices": slices, "labels": labels,
             "yv": sub[ycol].to_numpy(float), "w": w(sub) if callable(w) else w,
             "sec": sub["sec_code"].to_numpy(), "reps": reps, "seed": seed, "mode": mode}, sub)


def oos_dm_p(dm_stat):
    return float(2.0 * sps.norm.sf(abs(dm_stat))) if np.isfinite(dm_stat) else np.nan


def run_oos_models(d, yt, base, msets, train_win=4):
    """与 oos_new.py 同口径：测试年 yrs[1:]，训练窗 [ty-train_win, ty-1]，行业哑变量＋常数。"""
    yrs = sorted(int(x) for x in d["year"].unique())
    store = {k: {} for k in msets}
    for ty in yrs[1:]:
        tr = d[(d["year"] < ty) & (d["year"] >= ty - train_win)]
        te = d[d["year"] == ty]
        if len(tr) < 600 or len(te) < 50:
            continue
        dmy_tr = pd.get_dummies(tr["industry"], prefix="industry", drop_first=True, dtype=float)
        dmy_te = pd.get_dummies(te["industry"], prefix="industry", drop_first=True, dtype=float).reindex(
            columns=dmy_tr.columns, fill_value=0.0)
        X0tr = np.column_stack([tr[base].to_numpy(float), dmy_tr.to_numpy(float), np.ones(len(tr))])
        X0te = np.column_stack([te[base].to_numpy(float), dmy_te.to_numpy(float), np.ones(len(te))])
        ytr = tr[yt].to_numpy(float)
        for mname, spec in msets.items():
            if spec is None or (isinstance(spec, list) and not spec):
                Xtr, Xte = X0tr, X0te
            else:
                fn, ncol = spec
                tr_m, te_m = fn(tr), fn(te)
                Xtr = np.column_stack([X0tr, tr_m])
                Xte = np.column_stack([X0te, te_m])
            beta, *_ = np.linalg.lstsq(Xtr, ytr, rcond=None)
            pv = Xte @ beta
            for code, v in zip(te["sec_code"], pv):
                store[mname][(int(ty), str(code))] = float(v)
    act = {(int(r.year), str(r.sec_code)): float(getattr(r, yt)) for r in d.itertuples()}
    common = sorted(set.intersection(*[set(store[m].keys()) for m in msets]))
    act_v = np.array([act[k] for k in common])
    out = {}
    for m in msets:
        pv = np.array([store[m][k] for k in common])
        out[m] = (pv - act_v, pv, act_v, common)
    return out


def main():
    t_start = time.time()
    print("单线程 BLAS 环境已设置；CPU=%d，进程池 workers=14" % os.cpu_count(), flush=True)

    # ---------- 0. 熵权与 H1 描述口径核对 ----------
    panel = pd.read_csv(os.path.join(D, "panel.csv"), encoding="utf-8-sig")
    panel["year"] = panel["year"].astype(int)
    INN_COLS = [c for c, _ in SR.INN]
    wrows = []
    for t in range(2020, 2025):
        tr = panel[panel["year"] <= t].dropna(subset=INN_COLS)
        params = SR.normalize(tr, SR.INN)
        w = SR.entropy_weights(SR.apply_norm(tr, params))
        for (c, _), wj in zip(SR.INN, w):
            wrows.append({"年份": t, "指标": c, "熵权": float(wj)})
    wdf = pd.DataFrame(wrows)
    wdf.to_csv(os.path.join(D, "rev3_v2_innov_entropy_weights.csv"), index=False, encoding="utf-8-sig")
    w_rdi = wdf[wdf["指标"] == "RD_INTENSITY_w"]["熵权"]
    print("Innov 熵权 RDI 2020-2024: mean=%.4f%% range=[%.2f%%, %.2f%%]" % (
        100 * w_rdi.mean(), 100 * w_rdi.min(), 100 * w_rdi.max()), flush=True)

    # ---------- 1. 建模帧与宽表合并 ----------
    dfq, have_q = build_frame("qwen")
    wq = pd.read_csv(os.path.join(D, "l2_v2_wide.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    wq["sec_code"] = wq["sec_code"].str.zfill(6)
    wq = wq.drop_duplicates(["year", "sec_code"])
    add_w = ["year", "sec_code", "L2_all__qwen", "specificity__qwen", "L2_all_ens",
             "L2_info_ens", "L2_risk_ens", "L2_digital_ens"]
    dfq = dfq.merge(wq[add_w], on=["year", "sec_code"], how="left")
    dfq = dfq.rename(columns={"L2_all__qwen": "L2_all"})
    TRI_Q = ["L2_info", "L2_risk", "L2_digital"]
    B1 = ["Fin", "ln_chars"] + CTRL
    B2 = B1 + ["RDI"]
    for c in ["L2_all", "L2_info", "L2_risk", "L2_digital", "RDI", "Fin"] + CTRL:
        assert c in dfq.columns, ("缺列", c)

    tasks = []
    self_refs = {}

    # SELF_B1_exact：与 l2_tost_dr2_qwen.csv 同帧、同列、同抽样序列
    ref_q = pd.read_csv(os.path.join(D, "l2_tost_dr2_qwen.csv"), encoding="utf-8-sig")
    for y in YS:
        t, sub = pack_task("SELF_B1_exact", y, dfq, y + "_t1", B1, [("3-axis composite", ["L2_all"])],
                           reps=1000, seed=20261221, mode="exact_l2_tost_dr2",
                           extra_need=["ln_chars", "industry"])
        # l2_tost_dr2.py dropna 不额外含 Fin/RDI，但 Fin 在该子集无缺失（R2_base 非 NaN 佐证）
        tasks.append(t)
        self_refs[("SELF_B1_exact", y)] = sub

    # B1 同起点：三轴合成 + 三轴并列（同一批重抽块）
    for y in YS:
        t, _ = pack_task("B1_main", y, dfq, y + "_t1", B1,
                         [("3-axis composite", ["L2_all"]), ("3-axis parallel", TRI_Q)], reps=1000, seed=20261221,
                         extra_need=["ln_chars", "industry"])
        tasks.append(t)
        # 同帧 B1 上 RDI 增量（δ_rel 定标锚）
        t2, _ = pack_task("B1_RDI_anchor", y, dfq, y + "_t1", B1, [("RDI", ["RDI"])],
                          reps=1000, seed=20261221, extra_need=["ln_chars", "industry"])
        tasks.append(t2)

    # B2 = B1 + RDI：真正控制研发强度后的 L2 增量
    for y in YS:
        t, _ = pack_task("B2_with_RDI", y, dfq, y + "_t1", B2,
                         [("三轴合成(控RDI后)", ["L2_all"]), ("三轴并列(控RDI后)", TRI_Q)],
                         reps=1000, seed=20261222, extra_need=["ln_chars", "industry"])
        tasks.append(t)

    # Fin 原始成分并列基准（替代熵权 TOPSIS 合成 Fin）
    BF = ["DEBT_RATIO_w", "CFO_OVER_REV_w", "CURRENT_RATIO_w", "ln_chars"] + CTRL
    for y in YS:
        t, _ = pack_task("Fin_RAW_baseline", y, dfq, y + "_t1", BF,
                         [("3-axis composite", ["L2_all"]), ("3-axis parallel", TRI_Q), ("RDI", ["RDI"])],
                         reps=1000, seed=20261223, extra_need=["ln_chars", "industry"])
        tasks.append(t)

    # ---------- 2. IPW 共同支撑截尾（与发布件同源倾向模型）----------
    K_full = F.build()
    K = K_full[K_full["in_K"] == 1].copy()
    lg, lo_t, hi_t, K2, diag = IPW.propensity(K, method="bfgs500")
    print("IPW 倾向模型诊断（应与发布件 伪R²=0.635、maxw≈152.68 一致）:", diag, flush=True)
    pub_ipw = pd.read_csv(os.path.join(D, "l2_frame_v2_ipw.csv"), encoding="utf-8-sig")
    pub_r2 = float(pub_ipw.loc[pub_ipw["项"] == "Pseudo-R2", "系数"].iloc[0])
    assert abs(float(diag["Pseudo-R2"]) - pub_r2) <= 0.002, ("倾向模型伪R2与发布件不符", diag, pub_r2)

    p1 = K2.loc[K2["T"] == 1, "pscore"].dropna().to_numpy()
    p0 = K2.loc[K2["T"] == 0, "pscore"].dropna().to_numpy()
    ps_summary = {"发布件自检_伪R2": diag["Pseudo-R2"], "倾向模型权重max_发布口径": diag["权重max"],
                  "截尾分位点": [lo_t, hi_t],
                  "T1_pscore分位_0_1_5_50_95_99_100": np.percentile(p1, [0, 1, 5, 50, 95, 99, 100]).round(4).tolist(),
                  "T0_pscore分位_0_1_5_50_95_99_100": np.percentile(p0, [0, 1, 5, 50, 95, 99, 100]).round(4).tolist()}
    json.dump(ps_summary, open(os.path.join(D, "rev3_v2_ps_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    ps_map = K2.set_index(["year", "sec_code"])["pscore"].to_dict()
    t_map = K2.set_index(["year", "sec_code"])["T"].to_dict()
    dfq_ipw = dfq.copy()
    keys = list(zip(dfq_ipw["year"], dfq_ipw["sec_code"]))
    dfq_ipw["ps"] = [ps_map.get(k, np.nan) for k in keys]
    dfq_ipw["T_pub"] = [t_map.get(k, np.nan) for k in keys]
    dfq_ipw = dfq_ipw.dropna(subset=["ps"]).copy()
    dfq_ipw = dfq_ipw[dfq_ipw["T_pub"] == 1].copy()

    cs_lo = float(max(p1.min(), p0.min()))
    cs_hi = float(min(p1.max(), p0.max()))
    schemes = [("Common-support overlap", cs_lo, cs_hi), ("PS[0.1,0.9]", 0.10, 0.90), ("PS[0.2,0.8]", 0.20, 0.80)]
    bal_rows = []
    K_aug = K2.copy()
    for sname, lo_s, hi_s in schemes:
        Ks = K_aug[K_aug["pscore"].between(lo_s, hi_s)].copy()
        sub_T1 = Ks[Ks["T"] == 1]
        n_t1_k = len(sub_T1)
        for wtag in ["1/p", "Weight 95th-pct trimming"]:
            w_full_t1 = 1.0 / sub_T1["pscore"].to_numpy(float)
            if wtag != "1/p":
                w_full_t1 = np.minimum(w_full_t1, np.percentile(w_full_t1, 95))
            # 平衡：截尾后 T=1 加权 vs 截尾支撑内 T=0 未加权（在 K 特征完整样本上）
            Ks_f = Ks.dropna(subset=["Fin"] + CTRL + ["pscore"]).copy()
            w_map_idx = pd.Series(w_full_t1, index=sub_T1.index)
            wts = Ks_f.index.map(lambda ix: float(w_map_idx.get(ix, np.nan)) if Ks_f.loc[ix, "T"] == 1 else 0.0).to_numpy(float)
            smds = {}
            for v in ["SIZE_w", "LEVERAGE_w", "Fin"]:
                vals = Ks_f[v].to_numpy(float)
                t_arr = Ks_f["T"].to_numpy()
                m1 = t_arr == 1
                wv = wts[m1]
                x1 = vals[m1]
                x0 = vals[~m1]
                mu1 = float(wv @ x1 / wv.sum())
                mu0 = float(x0.mean())
                v1 = float(wv @ ((x1 - mu1) ** 2) / wv.sum())
                v0 = float(((x0 - mu0) ** 2).mean())
                sp = np.sqrt((v1 + v0) / 2.0)
                smds[v] = round(float((mu1 - mu0) / sp), 3) if sp > 0 else np.nan
            bal_rows.append({"截尾方案": sname, "权重": wtag, "PS下限": round(lo_s, 4), "PS上限": round(hi_s, 4),
                             "支撑内T1公司年_K": n_t1_k, "ESS_T1_K": round(float(w_full_t1.sum() ** 2 / (w_full_t1 ** 2).sum()), 0),
                             "最大权重_T1_K": round(float(w_full_t1.max()), 2),
                             "平衡后SMD_SIZE": smds["SIZE_w"], "平衡后SMD_LEVERAGE": smds["LEVERAGE_w"],
                             "平衡后SMD_Fin": smds["Fin"]})
            w_fn = (lambda sub: 1.0 / sub["ps"].to_numpy(float)) if wtag == "1/p" else (
                lambda sub: np.minimum(1.0 / sub["ps"].to_numpy(float),
                                       np.percentile(1.0 / sub["ps"].to_numpy(float), 95)))
            for y in YS:
                d_s = dfq_ipw[dfq_ipw["ps"].between(lo_s, hi_s)].copy()
                t, _ = pack_task("IPW|%s|%s" % (sname, wtag), y, d_s, y + "_t1", B1,
                                 [("3-axis total", ["L2_all"]), ("3-axis parallel", TRI_Q), ("RDI", ["RDI"])],
                                 reps=500, seed=20261300, w=w_fn, extra_need=["industry", "ps"])
                tasks.append(t)
    pd.DataFrame(bal_rows).to_csv(os.path.join(D, "rev3_v2_ipw_balance.csv"), index=False, encoding="utf-8-sig")

    # ---------- 3. 规模分层（未加权）----------
    dfq_s = dfq.copy()
    dfq_s["sq3"] = dfq_s.groupby("year")["SIZE_w"].transform(lambda s: pd.qcut(s, 3, labels=["小", "中", "大"]))
    dfq_s["sq5"] = dfq_s.groupby("year")["SIZE_w"].transform(lambda s: pd.qcut(s, 5, labels=False))
    strata = [("tertile_small", dfq_s[dfq_s.sq3 == "小"]), ("tertile_mid", dfq_s[dfq_s.sq3 == "中"]),
              ("tertile_large", dfq_s[dfq_s.sq3 == "大"]), ("quintile_Q1_smallest", dfq_s[dfq_s.sq5 == 0]),
              ("quintile_Q5_largest", dfq_s[dfq_s.sq5 == 4])]
    for lab, sub0 in strata:
        for y in YS:
            t, _ = pack_task("STRAT|" + lab, y, sub0, y + "_t1", B1,
                             [("3-axis total", ["L2_all"]), ("3-axis parallel", TRI_Q), ("同层RDI", ["RDI"])],
                             reps=500, seed=20261400, extra_need=["ln_chars", "industry"])
            tasks.append(t)

    # 任务名唯一性检查：同一 group 同一 Y 不重复
    seen = set()
    for t in tasks:
        k = (t["group"], t["Y"])
        assert k not in seen, ("重复任务键", k)
        seen.add(k)
    print("共提交 bootstrap 任务数: %d，开始单线程进程池并行..." % len(tasks), flush=True)

    all_rows = []
    with ProcessPoolExecutor(max_workers=14) as pool:
        for rows in pool.map(run_boot_task, tasks):
            all_rows.extend(rows)
            r0_ = rows[0]
            print("完成 %s | %s N=%d (%s) ΔR²=%.6f 上界95=%.6f MDE80=%.6f ｜ %.0fs" % (
                r0_["group"], r0_["Y"], r0_["N"], r0_["label"], r0_["dR2"], r0_["upper95"], r0_["MDE80"],
                time.time() - t_start), flush=True)

    res = pd.DataFrame(all_rows)
    res.to_csv(os.path.join(D, "rev3_v2_boot_all.csv"), index=False, encoding="utf-8-sig")

    # ---------- 硬自检（不通过即抛错）----------
    chk_report = {"Innov_RDI熵权均值2020_2024": float(w_rdi.mean()),
                  "Innov_RDI熵权区间2020_2024": [float(w_rdi.min()), float(w_rdi.max())],
                  "IPW倾向模型": diag}
    for y in YS:
        r = res[(res.group == "SELF_B1_exact") & (res.Y == y)].iloc[0]
        rr = ref_q[(ref_q.Y == y) & (ref_q["probe"] == "L2_all")].iloc[0]
        chk_report["SELF_%s" % y] = {"N_mine": int(r.N), "N_pub": int(rr.N), "dR2_mine": r["dR2"],
                                     "dR2_pub": float(rr["ΔR²"]), "ub_mine": r["upper95"], "ub_pub": float(rr["upper95"]),
                                     "mde_mine": r["MDE80"], "mde_pub": float(rr["MDE80_本探针"])}
        assert int(r.N) == int(rr.N), ("SELF N 不符", y, r.N, rr.N)
        assert abs(r["dR2"] - float(rr["ΔR²"])) < 2e-6, ("SELF dR2 不符", y, r["dR2"], rr["ΔR²"])
        assert abs(r["upper95"] - float(rr["upper95"])) < 2e-6, ("SELF 上界95 不符", y, r["upper95"], rr["upper95"])
        assert abs(r["MDE80"] - float(rr["MDE80_本探针"])) < 2e-6, ("SELF MDE 不符", y)

    rdi_b1 = {y: float(res[(res.group == "B1_RDI_anchor") & (res.Y == y)].iloc[0]["dR2"]) for y in YS}
    chk_report["B1_RDI_deltaR2_同帧"] = rdi_b1
    for y, expect in [("YSTZ", 0.016001), ("ROE", 0.002728), ("XSMLL", 0.000279)]:
        assert abs(rdi_b1[y] - expect) < 3e-6, ("B1 RDI 锚与发布值不符", y, rdi_b1[y], expect)

    # B1 主表三态对照发布件 l2_tost_progdrop_qwen.csv（三轴）
    ref_pg = pd.read_csv(os.path.join(D, "l2_tost_progdrop_qwen.csv"), encoding="utf-8-sig")
    print("B1_main 自检对照（三轴合成 / 三轴并列）:", flush=True)
    for y in YS:
        for lab, plab in [("3-axis composite", "3-axis composite"), ("3-axis parallel", "3-axis")]:
            r = res[(res.group == "B1_main") & (res.Y == y) & (res.label == lab)].iloc[0]
            pr = ref_pg[(ref_pg.Y == y) & (ref_pg["probe"] == plab)].iloc[0]
            print("  %s %s: mine dR2=%.6f ub=%.6f | pub dR2=%s ub=%s" % (
                y, lab, r["dR2"], r["upper95"], pr["ΔR²"], pr["upper95"]), flush=True)
            assert abs(r["dR2"] - float(pr["ΔR²"])) < 2e-6 and abs(r["upper95"] - float(pr["upper95"])) < 2e-6, ("B1_main 与发布件不符", y, lab)

    # ---------- 汇总 1：B1 vs B2 三态与相对界 ----------
    out_b = []
    for y in YS:
        drel = 0.1 * rdi_b1[y]
        for mode, gname, labs in [
            ("B1 same start (baseline excl. RDI)", "B1_main", [("3-axis composite", "3-axis composite"), ("3-axis parallel", "3-axis parallel")]),
            ("B2 controlling RDI (baseline incl. RDI)", "B2_with_RDI", [("3-axis composite", "三轴合成(控RDI后)"), ("3-axis parallel", "三轴并列(控RDI后)")]),
        ]:
            for lab_out, lab_in in labs:
                r = res[(res.group == gname) & (res.Y == y) & (res.label == lab_in)].iloc[0]
                out_b.append({"口径基准": mode, "outcome": Y_CN[y], "Y": y, "probe": lab_out, "N": int(r.N),
                              "R2_base": r["R2_base"], "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"],
                              "upper95": round(r["upper95"], 6), "MDE80": round(r["MDE80"], 6),
                              "δ_main": DELTA_MAIN, "δ_rel": round(drel, 7),
                              "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                              "相对界判定": tri(r["upper95"], r["MDE80"], drel)})
        r_rdi = res[(res.group == "B1_RDI_anchor") & (res.Y == y)].iloc[0]
        out_b.append({"口径基准": "B1 same start (baseline excl. RDI)", "outcome": Y_CN[y], "Y": y, "probe": "RDI (reference anchor)",
                      "N": int(r_rdi.N), "R2_base": r_rdi["R2_base"], "ΔR²": round(r_rdi["dR2"], 6),
                      "CI95": r_rdi["CI95"], "upper95": round(r_rdi["upper95"], 6), "MDE80": round(r_rdi["MDE80"], 6),
                      "δ_main": DELTA_MAIN, "δ_rel": round(drel, 7),
                      "主界判定": tri(r_rdi["upper95"], r_rdi["MDE80"], DELTA_MAIN),
                      "相对界判定": tri(r_rdi["upper95"], r_rdi["MDE80"], drel)})
    df_b = pd.DataFrame(out_b)
    df_b.to_csv(os.path.join(D, "rev3_v2_b1_b2_tri_state.csv"), index=False, encoding="utf-8-sig")
    print("=== B1 vs B2 三态 ===\n" + df_b.to_string(index=False), flush=True)

    # ---------- 汇总 2：Fin 原始成分基准 ----------
    out_f = []
    for y in YS:
        sub = res[(res.group == "Fin_RAW_baseline") & (res.Y == y)]
        rdi_r = float(sub[sub.label == "RDI"].iloc[0]["dR2"])
        drel = 0.1 * rdi_r
        for lab in ["3-axis composite", "3-axis parallel"]:
            r = sub[sub.label == lab].iloc[0]
            out_f.append({"outcome": Y_CN[y], "Y": y, "probe": lab, "N": int(r.N), "R2_base": r["R2_base"],
                          "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"], "upper95": round(r["upper95"], 6),
                          "MDE80": round(r["MDE80"], 6), "同基准RDI_ΔR²": round(rdi_r, 6),
                          "δ_rel": round(drel, 7), "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                          "相对界判定": tri(r["upper95"], r["MDE80"], drel)})
        rr = sub[sub.label == "RDI"].iloc[0]
        out_f.append({"outcome": Y_CN[y], "Y": y, "probe": "RDI (same baseline)", "N": int(rr.N), "R2_base": rr["R2_base"],
                      "ΔR²": round(rr["dR2"], 6), "CI95": rr["CI95"], "upper95": round(rr["upper95"], 6),
                      "MDE80": round(rr["MDE80"], 6), "同基准RDI_ΔR²": round(rdi_r, 6), "δ_rel": round(drel, 7),
                      "主界判定": tri(rr["upper95"], rr["MDE80"], DELTA_MAIN),
                      "相对界判定": tri(rr["upper95"], rr["MDE80"], drel)})
    df_f = pd.DataFrame(out_f)
    df_f.to_csv(os.path.join(D, "rev3_v2_fin_raw_baseline.csv"), index=False, encoding="utf-8-sig")
    print("=== Fin 原始成分基准 ===\n" + df_f.to_string(index=False), flush=True)

    # ---------- 汇总 3：IPW 共同支撑截尾 ----------
    bal_df = pd.DataFrame(bal_rows)
    ipw_rows = []
    for sname, _, _ in schemes:
        for wtag in ["1/p", "Weight 95th-pct trimming"]:
            binfo = bal_df[(bal_df["截尾方案"] == sname) & (bal_df["权重"] == wtag)].iloc[0]
            for y in YS:
                seg = res[(res.group == "IPW|%s|%s" % (sname, wtag)) & (res.Y == y)]
                rdi_d = float(seg[seg.label == "RDI"].iloc[0]["dR2"])
                for lab in ["3-axis total", "3-axis parallel"]:
                    r = seg[seg.label == lab].iloc[0]
                    ipw_rows.append({"截尾方案": sname, "权重": wtag, "outcome": Y_CN[y], "Y": y, "probe": lab,
                                     "N": int(r.N), "ESS": int(round(r.ESS)), "ESS占N比": round(r.ESS / r.N, 4),
                                     "最大权重": round(r["最大权重"], 2),
                                     "加权R2_base": r["R2_base"], "加权ΔR²": round(r["dR2"], 6),
                                     "加权95%CI": r["CI95"], "upper95": round(r["upper95"], 6),
                                     "同帧加权RDI_ΔR²": round(rdi_d, 6),
                                     "平衡后SMD_SIZE": binfo["平衡后SMD_SIZE"], "平衡后SMD_Fin": binfo["平衡后SMD_Fin"]})
    df_i = pd.DataFrame(ipw_rows)
    df_i.to_csv(os.path.join(D, "rev3_v2_ipw_common_support.csv"), index=False, encoding="utf-8-sig")
    print("=== IPW 共同支撑（节选三轴总分）===\n" + df_i[df_i["probe"] == "3-axis total"].to_string(index=False), flush=True)

    # ---------- 汇总 4：规模分层 ----------
    st_rows = []
    for lab, _ in strata:
        for y in YS:
            seg = res[(res.group == "STRAT|" + lab) & (res.Y == y)]
            rdi_d = float(seg[seg.label == "同层RDI"].iloc[0]["dR2"])
            drel = 0.1 * rdi_d
            for lab_p in ["3-axis total", "3-axis parallel"]:
                r = seg[seg.label == lab_p].iloc[0]
                st_rows.append({"分层": lab, "outcome": Y_CN[y], "Y": y, "probe": lab_p, "N": int(r.N),
                                "R2_base": r["R2_base"], "ΔR²": round(r["dR2"], 6), "CI95": r["CI95"],
                                "upper95": round(r["upper95"], 6), "MDE80": round(r["MDE80"], 6),
                                "同层RDI_ΔR²": round(rdi_d, 6), "相对同层RDI比例": round(r["dR2"] / rdi_d, 4) if rdi_d > 0 else np.nan,
                                "主界判定": tri(r["upper95"], r["MDE80"], DELTA_MAIN),
                                "同层相对界δ": round(drel, 7), "同层相对界判定": tri(r["upper95"], r["MDE80"], drel)})
    df_s = pd.DataFrame(st_rows)
    df_s.to_csv(os.path.join(D, "rev3_v2_size_stratified.csv"), index=False, encoding="utf-8-sig")
    print("=== 规模分层（三轴总分）===\n" + df_s[df_s["probe"] == "3-axis total"].to_string(index=False), flush=True)

    # ---------- 5. H1 同构念：三成分并列 vs 熵权 Innov vs 等权 Innov_eq vs RDI ----------
    df = hr_load()
    df["sec_code"] = df["sec_code"].astype(str).str.zfill(6)
    df["ln_REXP"] = np.log1p(df["RESEARCH_EXPENSE_w"].clip(lower=0))
    H1C = ["ln_REXP", "RD_INTENSITY_w", "RESEARCH_YOY_w"]
    assert "Innov_eq" in df.columns
    base_h1 = ["Fin"] + CTRL
    mt = pd.read_csv(os.path.join(D, "main_table_v4.csv"), encoding="utf-8-sig")
    mt_h1 = mt[mt.block == "common+RDI"]

    h1_in, h1_oos = [], []
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "industry", "year", "sec_code", "Innov", "Innov_eq", "RDI"] + H1C + base_h1).copy()
        mrow_rdi = mt_h1[(mt_h1.Y == y) & (mt_h1["var"] == "RDI")].iloc[0]
        assert len(d) == int(mrow_rdi.N), ("H1 样本量与主表 common+RDI 不一致", y, len(d), mrow_rdi.N)

        def r2_cl(cols):
            tmp = d.assign(_yr=d["year"].astype(str))
            dm = pd.get_dummies(tmp[["industry", "_yr"]], drop_first=True, dtype=float)
            X = sm.add_constant(pd.concat([d[cols].reset_index(drop=True), dm.reset_index(drop=True)], axis=1))
            return float(sm.OLS(d[yt].to_numpy(float), X).fit().rsquared)

        r0 = r2_cl(base_h1)
        r_rdi = r2_cl(base_h1 + ["RDI"]) - r0
        r_inv = r2_cl(base_h1 + ["Innov"]) - r0
        assert abs(r_rdi - float(mrow_rdi.dR2_vs_base)) < 2e-5 and abs(r_inv - float(mt_h1[(mt_h1.Y == y) & (mt_h1["var"] == "Innov")].iloc[0].dR2_vs_base)) < 2e-5, ("H1 主表自检失败", y)

        # 成分间相关矩阵（同年份帧）
        corr_mat = d[H1C].corr().round(4)
        corr_inv_rdi = float(d["Innov"].corr(d["RDI"]))
        r2_inv_rdi = corr_inv_rdi ** 2
        models_h1 = [("Parallel 3 components (3 cols)", H1C), ("Entropy-TOPSIS composite Innov (1 col)", ["Innov"]),
                     ("Equal-weight TOPSIS composite Innov_eq (1 col)", ["Innov_eq"]), ("RDI single column (1 col)", ["RDI"])]
        for mname, cols in models_h1:
            h1_in.append({"outcome": Y_CN[y], "Y": y, "N": len(d), "模型": mname, "k增": len(cols),
                          "R2_base": round(r0, 6), "dR2": round(r2_cl(base_h1 + cols) - r0, 6),
                          "Innov_RDI_Pearson_r": round(corr_inv_rdi, 4), "Innov_RDI_R2": round(r2_inv_rdi, 4),
                          "ln_REXP_RDI_corr": float(corr_mat.loc["ln_REXP", "RD_INTENSITY_w"]),
                          "RESEARCH_YOY_RDI_corr": float(corr_mat.loc["RESEARCH_YOY_w", "RD_INTENSITY_w"])})

        # OOS：与 oos_new.py 同训练窗口上限 4 年、行业 FE
        msets = {
            "Fin+CTRL基准": None,
            "Parallel 3 components": lambda tr: tr[H1C].to_numpy(float),
            "Innov entropy-weighted composite": lambda tr: tr[["Innov"]].to_numpy(float),
            "Innov_eq equal-weight TOPSIS": lambda tr: tr[["Innov_eq"]].to_numpy(float),
            "RDI single column": lambda tr: tr[["RDI"]].to_numpy(float),
        }
        # run_oos_models 的 msets 值统一为 None 或 (fn, ncol) 形式：包装
        msets_wrapped = {k: (None if v is None else (v, None)) for k, v in msets.items()}
        oos_out = run_oos_models(d, yt, base_h1, msets_wrapped, train_win=4)
        n_oos = len(oos_out["Fin+CTRL基准"][3])
        e_base = oos_out["Fin+CTRL基准"][0]
        mse_base = float((e_base ** 2).mean())
        for mname in ["Parallel 3 components", "Innov entropy-weighted composite", "Innov_eq equal-weight TOPSIS", "RDI single column"]:
            e_m = oos_out[mname][0]
            h1_oos.append({"outcome": Y_CN[y], "Y": y, "模型": mname, "n": n_oos, "测试年": "2021–2024",
                           "MSE": round(float((e_m ** 2).mean()), 4), "基准MSE": round(mse_base, 4),
                           "R2_oos相对FinCTRL": round(1 - float((e_m ** 2).mean()) / mse_base, 5),
                           "DM相对FinCTRL": round(dm_oos(e_m, e_base), 2),
                           "DM_并列vsInnov": round(dm_oos(e_m, oos_out["Innov entropy-weighted composite"][0]), 2) if mname != "Innov entropy-weighted composite" else np.nan,
                           "p_并列vsInnov": oos_dm_p(dm_oos(e_m, oos_out["Innov entropy-weighted composite"][0])) if mname != "Innov entropy-weighted composite" else np.nan})
    df_h1i = pd.DataFrame(h1_in)
    df_h1o = pd.DataFrame(h1_oos)
    df_h1i.to_csv(os.path.join(D, "rev3_v2_h1_same_construct_insample.csv"), index=False, encoding="utf-8-sig")
    df_h1o.to_csv(os.path.join(D, "rev3_v2_h1_same_construct_oos.csv"), index=False, encoding="utf-8-sig")
    print("=== H1 同构念样本内 ===\n" + df_h1i.to_string(index=False), flush=True)
    print("=== H1 同构念 OOS ===\n" + df_h1o.to_string(index=False), flush=True)

    # ---------- 6. H2 同 3 变量：并列 vs 等权 z 合成（自检 parallel_vs_weighted.csv）----------
    INV3 = ["CAPEX_REV_w", "CIP_TA_w", "ln_RDPERSONNEL_w"]
    pv_chk = pd.read_csv(os.path.join(D, "parallel_vs_weighted.csv"), encoding="utf-8-sig")
    base_h2 = ["Fin"] + CTRL + ["RDI"]
    pv_in, pv_oos = [], []
    for y in YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt, "industry", "year", "sec_code"] + INV3 + base_h2).copy()
        ref = pv_chk[pv_chk.Y == y].iloc[0]
        assert len(d) == int(ref.N), ("H2 样本量不符", y, len(d), ref.N)
        z = pd.DataFrame({c: (d[c] - d.groupby("year")[c].transform("mean")) / d.groupby("year")[c].transform("std")
                          for c in INV3})
        d["InnovC_z"] = z.mean(axis=1)

        def r2_cl2(cols):
            tmp = d.assign(_yr=d["year"].astype(str))
            dm = pd.get_dummies(tmp[["industry", "_yr"]], drop_first=True, dtype=float)
            X = sm.add_constant(pd.concat([d[cols].reset_index(drop=True), dm.reset_index(drop=True)], axis=1))
            return float(sm.OLS(d[yt].to_numpy(float), X).fit().rsquared)

        r0 = r2_cl2(base_h2)
        dr_par = r2_cl2(base_h2 + INV3) - r0
        dr_eq = r2_cl2(base_h2 + ["InnovC_z"]) - r0
        assert abs(dr_par - float(ref.dR2_并列3列)) < 2e-6 and abs(dr_eq - float(ref.dR2_加权1列)) < 2e-6, ("H2 parallel_vs_weighted 自检失败", y)
        pv_in.append({"outcome": Y_CN[y], "Y": y, "N": len(d), "R2_base(含RDI)": round(r0, 6),
                      "并列3列_ΔR²": round(dr_par, 6), "年内z等权合成1列_ΔR²": round(dr_eq, 6),
                      "retention_rate": round(dr_eq / dr_par, 4) if dr_par > 0 else np.nan})

        # 训练窗内 z 标准化后的等权合成（避免全样本标准化泄露）：自定义循环按训练窗统计量标准化
        yrs = sorted(int(x) for x in d["year"].unique())
        store = {"并列3变量": {}, "等权z合成(训练窗z)": {}, "基准Fin+CTRL+RDI": {}}
        for ty in yrs[1:]:
            tr = d[(d["year"] < ty) & (d["year"] >= ty - 4)]
            te = d[d["year"] == ty]
            mu, sd = tr[INV3].mean(), tr[INV3].std(ddof=0)
            ctr_c = ((tr[INV3] - mu) / sd).mean(axis=1).to_numpy(float)
            cte_c = ((te[INV3] - mu) / sd).mean(axis=1).to_numpy(float)
            dmy_tr = pd.get_dummies(tr["industry"], prefix="industry", drop_first=True, dtype=float)
            dmy_te = pd.get_dummies(te["industry"], prefix="industry", drop_first=True, dtype=float).reindex(
                columns=dmy_tr.columns, fill_value=0.0)
            B_tr = np.column_stack([tr[base_h2].to_numpy(float), dmy_tr.to_numpy(float), np.ones(len(tr))])
            B_te = np.column_stack([te[base_h2].to_numpy(float), dmy_te.to_numpy(float), np.ones(len(te))])
            ytr = tr[yt].to_numpy(float)
            pp = B_te @ np.linalg.lstsq(np.column_stack([B_tr, tr[INV3].to_numpy(float)]), ytr, rcond=None)[0]
            pc = np.column_stack([B_te, cte_c]) @ np.linalg.lstsq(np.column_stack([B_tr, ctr_c]), ytr, rcond=None)[0]
            p0 = B_te @ np.linalg.lstsq(B_tr, ytr, rcond=None)[0]
            for code, v1, v2, v0 in zip(te["sec_code"], pp, pc, p0):
                key = (int(ty), str(code))
                store["并列3变量"][key] = float(v1)
                store["等权z合成(训练窗z)"][key] = float(v2)
                store["基准Fin+CTRL+RDI"][key] = float(v0)
        common = sorted(set.intersection(*[set(s.keys()) for s in store.values()]))
        act_map = {(int(r.year), str(r.sec_code)): float(r[yt]) for r in d.itertuples()}
        e_p = np.array([store["并列3变量"][k] - act_map[k] for k in common])
        e_c = np.array([store["等权z合成(训练窗z)"][k] - act_map[k] for k in common])
        e_0 = np.array([store["基准Fin+CTRL+RDI"][k] - act_map[k] for k in common])
        mse0 = float((e_0 ** 2).mean())
        wins = 0
        for ty in yrs[1:]:
            idx = [i for i, k in enumerate(common) if k[0] == ty]
            if idx and float((e_p[idx] ** 2).mean()) < float((e_c[idx] ** 2).mean()):
                wins += 1
        dm_pc = dm_oos(e_p, e_c)
        pv_oos.append({"outcome": Y_CN[y], "Y": y, "n": len(common), "测试年": "2021-2024 (training cap 4 years)",
                       "并列MSE": round(float((e_p ** 2).mean()), 4), "等权合成MSE": round(float((e_c ** 2).mean()), 4),
                       "基准MSE": round(mse0, 4),
                       "并列R2_oos相对基准": round(1 - float((e_p ** 2).mean()) / mse0, 5),
                       "合成R2_oos相对基准": round(1 - float((e_c ** 2).mean()) / mse0, 5),
                       "DM_并列vs合成": round(dm_pc, 2), "p_并列vs合成": oos_dm_p(dm_pc),
                       "DM_并列vs基准": round(dm_oos(e_p, e_0), 2), "DM_合成vs基准": round(dm_oos(e_c, e_0), 2),
                       "并列分年MSE胜合成": "%d/4" % wins})

    df_h2i = pd.DataFrame(pv_in)
    df_h2o = pd.DataFrame(pv_oos)
    df_h2i.to_csv(os.path.join(D, "rev3_v2_h2_same3_insample.csv"), index=False, encoding="utf-8-sig")
    df_h2o.to_csv(os.path.join(D, "rev3_v2_h2_same3_oos.csv"), index=False, encoding="utf-8-sig")
    print("=== H2 同 3 变量样本内 ===\n" + df_h2i.to_string(index=False), flush=True)
    print("=== H2 同 3 变量 OOS ===\n" + df_h2o.to_string(index=False), flush=True)

    chk_report["全部自检通过"] = True
    chk_report["总用时秒"] = round(time.time() - t_start, 1)
    json.dump(chk_report, open(os.path.join(D, "rev3_v2_self_check.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=float)
    print("PART A v2 ALL DONE 全部自检通过，用时 %.1f min" % ((time.time() - t_start) / 60), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
