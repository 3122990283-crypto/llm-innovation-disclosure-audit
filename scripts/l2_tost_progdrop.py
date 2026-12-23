# -*- coding: utf-8 -*-
"""prog(F4/F5) 是不是主结论的承重点——剔除弱轴后的三轴联合块读数。

为什么要单独一张表（三处材料自己打架，必须用数据回答而不是用措辞绕开）：
  · 标注手册的预注册判据分三档（`gs_books.py:410`）：α≥0.80 可用 ／ 0.67–0.80 只作稳健性、不进主判据 ／
    <0.67 该字段降为探索性**且不得参与 L2 合成总分的构造**。
  · 人工金标准实测（`04_交付/标注完成/qc_report.csv`）：F4 α=0.656、F5 α=0.536 **双双落在 <0.67 档**
    ⇒ `L2_prog` 的两个支撑字段都属探索性，而 `L2_all` 四轴等权里含 prog。
  · 另有一条 §5.7 硬口径："rd_stage（=F4）分布偏斜未解释 ⇒ 只进描述性统计，不进主表"，
    但 `l2_v2_reg.py:5,47` 的 AX 把 L2_prog 放进了四轴并列 ⇒ 规则与代码目前不一致。

本脚本不做裁定，只给三组读数：
  (1) **共同帧**（四轴齐全）上 四轴 ／ 三轴 ／ 三轴合成 ／ 三条单轴 —— ΔR² 之差只归因于是否含 prog；
  (2) **prog-free 帧**（只要求三轴）上 三轴 的读数 —— 若裁定把 prog 踢出主表，主表该用这一栏；
  (3) 每格三态判定，δ 用 l2_tost_dr2 里写死的那两个常数（import，不在这里重写）。

口径复用、不另立估计量：帧 = `l2_len_sens.build_frame`，R²／MDE／bootstrap worker = `l2_tost_dr2`。
**自检**：本脚本的"4-axis"必须逐位复现已发布的 `l2_tost_dr2_<src>.csv` 里的 ΔR² 与 N，
不一致直接退出——否则两张表不是同一个建模口径，后面所有对比都白做。
纯 CPU、只读。输出 `02_数据/l2_tost_progdrop_<src>.csv`。
用法: python l2_tost_progdrop.py [--src qwen] [--reps 1000] [--workers 3] [--y YSTZ,ROE,XSMLL]
"""
import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from l2_len_sens import build_frame  # noqa: E402
import l2_axes as A  # noqa: E402
import l2_v2_reg as R  # noqa: E402
import l2_tost_dr2 as T  # noqa: E402  复用 r2/mde_80/init/worker/DELTA_*，不重写估计量

DATA = T.DATA
PROG = "L2_prog"
TRIPLE = ["L2_info", "L2_risk", "L2_digital"]


def tri_state(lo95, hi95, mde, delta):
    """用户 2026-12-21 裁定的新命名（"detected-but-below-bound" 与 CI 含 δ 自相矛盾，作废）。"""
    if hi95 < delta:
        return "T1 excludes δ_main"
    if mde < delta:
        return "T2 sufficient power, indeterminate"
    return "T3 insufficient power, undecidable"


def build(df, yt, probes, reps):
    """建模帧：行业/年份哑变量 + Fin + ln_chars + CTRL + 常数；返回设计矩阵与本帧的探针读数。"""
    d = df.dropna(subset=[yt, "ln_chars"] + R.CTRL + ["industry"]).copy().reset_index(drop=True)
    if len(d) < 800:
        return None
    d["yc"] = d["year"].astype(str)
    d = pd.get_dummies(d, columns=["industry", "yc"], drop_first=True, dtype=float)
    dum = [c for c in d.columns if c.startswith("industry_") or c.startswith("yc_")]
    d["const"] = 1.0
    cols = ["Fin", "ln_chars"] + R.CTRL + dum + ["const"]
    A0, yv = d[cols].to_numpy(float), d[yt].to_numpy(float)
    base = T.r2(A0, yv)
    g = d.groupby("sec_code").indices
    firms = list(g)
    rng = np.random.default_rng(20261221)
    blocks = [np.concatenate([g[f] for f in rng.choice(firms, size=len(firms), replace=True)])
              for _ in range(reps)]
    fr = {"y": yv, "A0": A0, "X": {}, "blocks": blocks, "N": len(d), "公司数": len(firms),
          "k_基线": A0.shape[1], "R2_base": base, "obs": {}, "mde": {}, "k": {}}
    for p, ps in probes.items():
        full = T.r2(np.hstack([A0, d[ps].to_numpy(float)]), yv)
        fr["obs"][p] = full - base
        fr["mde"][p] = T.mde_80(len(d), A0.shape[1], len(ps), full)
        fr["k"][p] = len(ps)
        fr["X"][p] = d[ps].to_numpy(float)
    return fr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="qwen")
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--y", default="")
    a = ap.parse_args()
    df, have = build_frame(a.src)
    if PROG not in have or not all(ax in have for ax in TRIPLE):
        raise SystemExit("宽表缺轴：have=%s" % have)

    # 三轴合成：与宽表 L2_all 同一条规则（年内 z 后等权），只是把 prog 拿掉
    raw3 = pd.DataFrame({ax: df[ax] for ax in TRIPLE})
    df["3-axis composite"] = pd.DataFrame({ax: A.z(df, ax) for ax in TRIPLE}).mean(axis=1).where(raw3.notna().all(axis=1))

    specs_c = {"4-axis": have, "3-axis": TRIPLE, "3-axis composite": ["3-axis composite"]}
    specs_c.update({ax: [ax] for ax in TRIPLE})
    specs_f = {"3-axis": TRIPLE, "3-axis composite": ["3-axis composite"]}

    ref = os.path.join(DATA, "l2_tost_dr2_%s.csv" % a.src)
    refdf = pd.read_csv(ref, encoding="utf-8-sig") if os.path.exists(ref) else None
    if refdf is None:
        print("  ！没有 %s，跳过四轴复现自检" % os.path.basename(ref), flush=True)

    ys = [y for y in R.YS if not a.y or y in a.y.split(",")]
    frames, rows, t_start = {}, [], time.time()
    for y in ys:
        yt = y + "_t1"
        f_c = build(df.dropna(subset=[yt] + sorted(set(have) | {"3-axis composite"})), yt, specs_c, a.reps)
        f_f = build(df.dropna(subset=[yt] + sorted(set(TRIPLE) | {"3-axis composite"})), yt, specs_f, a.reps)
        if f_c is None:
            continue
        if refdf is not None:
            r = refdf[(refdf["Y"] == y) & (refdf["probe"] == "4-axis")]
            if len(r) and (abs(float(r["ΔR²"].iloc[0]) - f_c["obs"]["4-axis"]) > 1e-6
                           or int(r["N"].iloc[0]) != f_c["N"]):
                raise SystemExit("自检失败 %s 四轴：本脚本 ΔR²=%.6f N=%d ≠ 已发布 %.6f N=%d"
                                 % (y, f_c["obs"]["4-axis"], f_c["N"],
                                    float(r["ΔR²"].iloc[0]), int(r["N"].iloc[0])))
        frames[yt] = f_c
        if f_f is not None and f_f["N"] == f_c["N"]:
            print("  %s：prog-free 帧与共同帧行数相同（prog 的非缺失与另三轴完全重合）⇒ 不重复跑"
                  % y, flush=True)
            f_f = None
        if f_f is not None:
            frames[yt + "#F"] = f_f
        print("  %s 共同帧 N=%d 公司=%d ｜ prog-free 帧 N=%s（+%s）｜ 四轴ΔR²=%.6f 三轴ΔR²=%.6f 合成ΔR²=%.6f"
              % (y, f_c["N"], f_c["公司数"], f_f["N"] if f_f else "n/a",
                 f_f["N"] - f_c["N"] if f_f else "n/a",
                 f_c["obs"]["4-axis"], f_c["obs"]["3-axis"], f_c["obs"]["3-axis composite"]), flush=True)
        for tag, fr, sp in (("", f_c, specs_c), ("#F", f_f, specs_f)):
            if fr is None:
                continue
            for p in sp:
                rows.append({"Y": y, "帧": "Common (all 4 axes)" if not tag else "prog-free",
                             "probe": p, "k_增": fr["k"][p], "N": fr["N"], "公司数": fr["公司数"],
                             "R2_base": round(fr["R2_base"], 5), "ΔR²": round(fr["obs"][p], 6),
                             "δ_main": T.DELTA_MAIN, "δ_lit": T.DELTA_LIT,
                             "MDE80": round(fr["mde"][p], 6), "_key": yt + tag})

    sub = [(r["_key"], r["probe"], frames[r["_key"]]["blocks"][i::max(1, a.workers)])
           for r in rows for i in range(max(1, a.workers))]
    print("  抽样 %d reps × %d 格 ＝ %d 个分片，workers=%d"
          % (a.reps, len(rows), len(sub), a.workers), flush=True)
    from concurrent.futures import ProcessPoolExecutor
    child = {k: {"y": v["y"], "A0": v["A0"], "X": v["X"]} for k, v in frames.items()}
    t0 = time.time()
    acc = {}
    with ProcessPoolExecutor(max_workers=max(1, a.workers), initializer=T.init, initargs=(child,)) as pool:
        for key, v in pool.map(T.worker, sub):
            acc.setdefault(key, []).append(v)
    print("  抽样完成，用时 %.1f min" % ((time.time() - t0) / 60), flush=True)

    for r in rows:
        arr = np.concatenate(acc.get((r["_key"], r["probe"]), []))
        if arr.size == 0:
            continue
        lo90, hi90 = np.percentile(arr, [5, 95])
        lo95, hi95 = np.percentile(arr, [2.5, 97.5])
        r.update({"boot_n": int(arr.size), "CI90": "[%+.6f,%+.6f]" % (lo90, hi90),
                  "CI95": "[%+.6f,%+.6f]" % (lo95, hi95), "upper95": round(float(hi95), 6),
                  "lower95": round(float(lo95), 6), "CI含0": "Yes" if lo95 <= 0 <= hi95 else "No",
                  "P(Δ>δ_main)": round(float((arr > T.DELTA_MAIN).mean()), 4),
                  "P(Δ>δ_lit)": round(float((arr > T.DELTA_LIT).mean()), 4),
                  "三态": tri_state(lo95, hi95, r["MDE80"], T.DELTA_MAIN),
                  "排除δ_lit": "Yes" if hi95 < T.DELTA_LIT else "No"})
    out = pd.DataFrame([r for r in rows if r.get("boot_n")])
    op = os.path.join(DATA, "l2_tost_progdrop_%s.csv" % a.src)
    out.to_csv(op, index=False, encoding="utf-8-sig")
    with pd.option_context("display.width", 360, "display.max_columns", 40):
        print(out[["Y", "帧", "probe", "N", "ΔR²", "CI95", "upper95", "MDE80", "CI含0", "排除δ_lit", "三态"]]
              .to_string(index=False))
    print("->", os.path.basename(op), "｜ 总用时 %.1f min" % ((time.time() - t_start) / 60))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
