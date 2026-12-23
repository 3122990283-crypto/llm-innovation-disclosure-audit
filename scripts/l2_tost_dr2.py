# -*- coding: utf-8 -*-
"""§5 判据③：把「未检出增量」升级成「排除多大以上的增量」——ΔR² 的公司簇 bootstrap CI + 等价性判定。

为什么必须做：主线改到测量层后，"文本层无稳定增量"要作为**结论**写进正文。只报 q>0.05 只能支撑
"未检出"；要写"排除"，必须给 ΔR² 的区间并和一个事先声明的界 δ 比。v4 §5.3b 对 H2（并列 vs 加权）
用的就是这套 TOST 纪律，文本层若不用同一标准，第 3 条方法贡献（给零结果立规矩）就自相矛盾。

δ 写死在此（2026-12-21 定，不看结果再挑）：
  δ_main = 0.0016  ＝ 标准测度（研发强度 RDI）在主结局 YSTZ 上增量 0.01600 的 10%，三个 Y 共用同一个数；
                     语义：文本层给不到主流判据一成水平的解释力，就判为可排除。
  δ_lit  = 0.00013 ＝ 本文 L1 机械文本层（MD&A 词典分）在同判据下的实测增量——更严的界。
两个界都报，不挑一个说。ΔR² 对嵌套模型恒 ≥0，故只取 95% 单侧上界（比 TOST 双侧 90% 更保守）。
另报 MDE₈₀（非中心 F）：这套样本量能检出多小的增量，即"可判性"的分母。

探针（--probes，逗号分隔）：
  L2_all  四轴等权合成（宽表 l2_axes.py 生成的那一列，与主表逐位同源）
  四轴    四条轴一起进（k=4 的块增量，合成分会掩盖的互补信息在这里）
  L2_digital 单轴——唯一活过全部稳健性的那一格，它需要自己的区间而不是主表的 q

估计口径与主表一致：池化 OLS + 行业/年份哑变量 + 常数（horse_race3.fit 用的正是它，只是 SE 按公司聚类），
R² 不依赖协方差类型，故用 numpy 正规方程求根提速；脚本自带 numpy vs PanelOLS 自检，不一致直接退出。

纯 CPU、只读。输出 `数据/l2_tost_dr2_<src>.csv`，不写 `l2_v2_reg_table_*`（跑模型看护链的产物）。
用法: python l2_tost_dr2.py [--src qwen] [--reps 1000] [--workers 4] [--probes L2_all,四轴,L2_digital] [--y YSTZ]
"""
import argparse
import os
import sys
import time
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
import l2_axes as A  # noqa: E402  OUT_WIDE 路径
import l2_v2_reg as R  # noqa: E402  复用 YS/CTRL/AX
from l2_len_sens import build_frame  # noqa: E402  建模帧口径唯一事实源

DELTA_MAIN, DELTA_LIT = 0.0016, 0.00013
FRAMES = {}


def r2(A0, y):
    """含常数设计的 OLS R²。"""
    AtA = A0.T @ A0
    try:
        L = np.linalg.cholesky(AtA + 1e-10 * np.eye(A0.shape[1]))
        b = np.linalg.solve(L.T, np.linalg.solve(L, A0.T @ y))
    except np.linalg.LinAlgError:
        b = np.linalg.lstsq(A0, y, rcond=None)[0]
    resid = y - A0 @ b
    yc = y - y.mean()
    return 1.0 - float(resid @ resid) / float(yc @ yc)


def init(frames):
    FRAMES.update(frames)


def worker(task):
    yt, probe, blocks = task
    f = FRAMES[yt]
    y, A0, Xp = f["y"], f["A0"], f["X"][probe]
    k0 = A0.shape[1]
    A1 = np.empty((A0.shape[0], k0 + Xp.shape[1]))
    A1[:, :k0] = A0
    A1[:, k0:] = Xp
    out = np.empty(len(blocks))
    for i, pos in enumerate(blocks):
        b0 = r2(A0[pos], y[pos])
        out[i] = r2(A1[pos], y[pos]) - b0
    return (yt, probe), out


def mde_80(n, k_base, k_add, r2_full):
    """增量 F 检验（α=0.05）在 80% 功效下可检出的最小 ΔR²。"""
    from scipy import stats
    df2 = n - k_base - k_add
    if df2 < 30:
        return float("nan")
    fc = float(stats.f.ppf(0.95, k_add, df2))
    lo, hi = 1e-8, 0.2
    for _ in range(70):
        mid = (lo + hi) / 2.0
        lam = (mid / k_add) * df2 / max(1e-9, 1.0 - r2_full)
        if float(stats.ncf.sf(fc, k_add, df2, lam)) < 0.8:
            lo = mid
        else:
            hi = mid
    return float((lo + hi) / 2.0)


def main():
    from concurrent.futures import ProcessPoolExecutor
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="qwen")
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--probes", default="L2_all,四轴,L2_digital")
    ap.add_argument("--y", default="")
    a = ap.parse_args()
    df, have = build_frame(a.src)
    # L2_all 直接取宽表那一列，别在这里重算合成规则（否则与主表不同源）
    suf = "_ens" if a.src == "ens" else "__" + a.src
    w = pd.read_csv(A.OUT_WIDE, encoding="utf-8-sig", dtype={"sec_code": str})
    w["sec_code"] = w["sec_code"].astype(str).str.zfill(6)
    col = "L2_all" + suf
    if col not in w.columns:
        raise SystemExit("宽表没有 %s（可用列样例 %s）" % (col, list(w.columns)[:12]))
    df = df.merge(w[["year", "sec_code", col]].rename(columns={col: "L2_all"}),
                  on=["year", "sec_code"], how="left")
    specs = {}
    for p in [x for x in a.probes.split(",") if x.strip()]:
        p = p.strip()
        specs[p] = have if p == "4-axis" else (["L2_all"] if p == "L2_all" else [p])
        bad = [c for c in specs[p] if c not in df.columns]
        if bad:
            raise SystemExit("探针 %s 缺列 %s（轴列=%s）" % (p, bad, have))
    ys = [y for y in R.YS if not a.y or y in a.y.split(",")]
    rows, frames, tasks = [], {}, []
    t_start = time.time()
    for y in ys:
        yt = y + "_t1"
        need = sorted({c for ps in specs.values() for c in ps})
        d = df.dropna(subset=[yt, "ln_chars"] + R.CTRL + ["industry"] + need).copy().reset_index(drop=True)
        if len(d) < 1000:
            continue
        d["yc"] = d["year"].astype(str)
        d = pd.get_dummies(d, columns=["industry", "yc"], drop_first=True, dtype=float)
        dum = [c for c in d.columns if c.startswith("industry_") or c.startswith("yc_")]
        cols = list(dict.fromkeys(["Fin", "ln_chars"] + R.CTRL + dum))
        d["const"] = 1.0
        cols = cols + ["const"]
        A0 = d[cols].to_numpy(float)
        yv = d[yt].to_numpy(float)
        # 自检：numpy 的 R² 必须等于主表用的 linearmodels R²，否则整张表的口径就不是一回事
        from linearmodels.panel import PanelOLS
        idx = pd.MultiIndex.from_arrays([d["sec_code"].astype(str), d["year"]], names=["firm", "year"])
        chk = float(PanelOLS(pd.Series(yv, index=idx),
                             pd.DataFrame(A0, index=idx, columns=cols),
                             drop_absorbed=True).fit(cov_type="unadjusted").rsquared)
        base_r2 = r2(A0, yv)
        if abs(chk - base_r2) > 1e-8:
            raise SystemExit("自检失败 %s: numpy %.10f ≠ PanelOLS %.10f" % (y, base_r2, chk))
        g = d.groupby("sec_code").indices
        firms = list(g)
        rng = np.random.default_rng(20261221)
        blocks = [np.concatenate([g[f] for f in rng.choice(firms, size=len(firms), replace=True)])
                  for _ in range(a.reps)]
        frames[yt] = {"y": yv, "A0": A0,
                      "X": {p: d[ps].to_numpy(float) for p, ps in specs.items()}}
        obs = {}
        for p, ps in specs.items():
            Ap = np.hstack([A0, d[ps].to_numpy(float)])
            fr = r2(Ap, yv)
            obs[p] = fr - base_r2
            rows.append({"Y": y, "probe": p, "k_增": len(ps), "N": len(d), "公司数": len(firms),
                         "k_基线": A0.shape[1], "R2_base": round(base_r2, 5), "R2_aug": round(fr, 5),
                         "ΔR²": round(obs[p], 6), "δ_main": DELTA_MAIN, "δ_lit": DELTA_LIT,
                         "MDE80_本探针": round(mde_80(len(d), A0.shape[1], len(ps), fr), 6)})
        for p in specs:
            tasks.append((yt, p, blocks))
        print("  %s: N=%d 公司=%d R²_base=%.8f(与 PanelOLS 一致) 观测ΔR²=%s"
              % (y, len(d), len(firms), base_r2,
                 " ".join("%s=%.6f" % (p, obs[p]) for p in specs)), flush=True)
    nchunk = max(1, a.workers)
    sub = [(yt, p, blk[i::nchunk]) for (yt, p, blk) in tasks for i in range(nchunk)]
    print("  抽样 %d reps × %d 探针 × %d Y ＝ %d 个分片，workers=%d"
          % (a.reps, len(specs), len(ys), len(sub), nchunk), flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=nchunk, initializer=init, initargs=(frames,)) as pool:
        acc = {}
        for key, v in pool.map(worker, sub):
            acc.setdefault(key, []).append(v)
    print("  抽样完成，用时 %.1f min" % ((time.time() - t0) / 60), flush=True)
    for r in rows:
        arr = np.concatenate(acc.get((r["Y"] + "_t1", r["probe"]), []))
        if arr.size == 0:
            r["boot_n"] = 0
            continue
        lo90, hi90 = np.percentile(arr, [5, 95])
        lo95, hi95 = np.percentile(arr, [2.5, 97.5])
        r.update({"boot_n": int(arr.size), "boot偏差": round(float(arr.mean() - r["ΔR²"]), 6),
                  "CI90": "[%+.6f,%+.6f]" % (lo90, hi90), "CI95": "[%+.6f,%+.6f]" % (lo95, hi95),
                  "upper95": round(float(hi95), 6),
                  "P(ΔR²>δ_main)": round(float((arr > DELTA_MAIN).mean()), 4),
                  "P(ΔR²>δ_lit)": round(float((arr > DELTA_LIT).mean()), 4),
                  "排除δ_main": "Yes" if hi95 < DELTA_MAIN else "No",
                  "排除δ_lit": "Yes" if hi95 < DELTA_LIT else "No"})
    out = pd.DataFrame(rows)
    op = os.path.join(DATA, "l2_tost_dr2_%s.csv" % a.src)
    out.to_csv(op, index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 340, "display.max_columns", 40):
        print(out.to_string(index=False))
    print("->", os.path.basename(op), "｜ 总用时 %.1f min" % ((time.time() - t_start) / 60))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
