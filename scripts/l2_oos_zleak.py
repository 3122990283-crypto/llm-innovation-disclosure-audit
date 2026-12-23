# -*- coding: utf-8 -*-
"""审稿修订②：语义层样本外的「训练窗 z」敏感性（回应 Major 3：年 z 的前视信息）。

问题：`l2_axes.py:70` 的 z() 是 `d.groupby("year")[col].transform(...)` —— 按**全样本财年**做 z 化
（用 Qwen 的 21,242 条打分全量）。语义层滚动样本外（`l2_v2_oos_dm_qwen.csv`，N=17,680）里，
每个测试年 t 的 z 用到了**该年全部公司**的均值/标准差（测试期分布参与特征变换）——这属于前视信息。

本脚本只做敏感性、不改任何已发布产物：
  full  = 已发布口径（全样本年内 z，即宽表里的 L2_* 列）——用于自检复现；
  train = 训练窗 z：对每个测试年 t，用训练窗 [t-4, t-1] 内打分帧的均值/标准差，对成员字段做 z 化再成轴
          （同一组统计量同时作用于训练行与测试行，测试年的分布完全不用）。
逐字复用 `l2_v2_reg` 的回归口径（CTRL / YS / TRAIN_WIN / dm_stat / norm_p / bh / _oos_preds 的设定），
两个口径逐格并排，看「优于RDI」的判定、DM 与 q 会不会翻转。

自检闸门：full 支必须逐格复现已发布 `l2_v2_oos_dm_qwen.csv`（n 相同；R2 ±0.0005；DM ±0.02；q ±0.0005），
对不上就非零退出，本批读数作废。

用法: python l2_oos_zleak.py
输出: 02_数据/l2_oos_zleak_qwen.csv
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

from horse_race3 import load  # noqa: E402
import l2_axes as A  # noqa: E402
import l2_v2_reg as R  # noqa: E402

SRC = "qwen"
HAVE = ["L2_info", "L2_prog", "L2_risk", "L2_digital"]
MEMBERS = {"L2_info": ["rd_semantic_intensity", "specificity", "novelty"],
           "L2_prog": ["_prog_a", "_prog_b"],
           "L2_risk": ["risk_tone"],
           "L2_digital": ["digital_transform"]}
TOL_DM, TOL_R2, TOL_Q = 0.02, 0.0005, 0.0005
REF = os.path.join(DATA, "l2_v2_oos_dm_qwen.csv")


def scored_frame():
    """已发布打分帧（与 l2_axes.load_one 完全同源）：原始 01 字段 + _prog_a/_prog_b + 已发布四轴。"""
    fn = A.MODELS[SRC][0]
    return A.load_one(SRC, os.path.join(DATA, fn))


def frame_to_z(frame, ty, win):
    """训练窗 z：stats 取自 frame 中 [ty-win, ty-1] 的行；把 scale 施加到 frame 全部行后按 AXES 成员等权重合成四轴。
    缺失规则与 l2_axes.load_one 一致：成员齐全才出轴。"""
    w = frame[(frame["year"] >= ty - win) & (frame["year"] <= ty - 1)]
    out = frame[["year", "sec_code"]].copy()
    Z = {}
    for m in {m for ms in MEMBERS.values() for m in ms}:
        x = pd.to_numeric(frame[m], errors="coerce")
        mu = pd.to_numeric(w[m], errors="coerce").mean()
        sd = pd.to_numeric(w[m], errors="coerce").std(ddof=0)
        Z[m] = (x - mu) / sd if sd and sd > 0 else np.nan
    Z = pd.DataFrame(Z)
    for a, ms in MEMBERS.items():
        sub = Z[ms]
        out[a] = sub.mean(axis=1).where(sub.notna().all(axis=1))
    return out


def merge_frame(df, tabs):
    """把 (year, sec_code) → 四轴 的表并进主面板（左连，不覆盖已有列）。"""
    d = df.drop(columns=[c for c in HAVE if c in df.columns]).copy()
    return d.merge(tabs, on=["year", "sec_code"], how="left")


def oos_rows(d, sets, yt, yrs, win, frame, mode, y):
    """滚动样本外 + DM，镜像 l2_v2_reg.oos_block 的逐步逻辑。
    mode='full' → 直接调 R._oos_preds（与主脚本同一函数）；mode='train' → 逐测试年替换四轴后再预测。"""
    dum = [c for c in d.columns if c.startswith("ind_")]
    if mode == "full":
        preds = R._oos_preds(d, dum, sets, yt, yrs, win)
    else:
        preds = {k: {} for k in sets}
        for ty in yrs[1:]:
            trm = (d["year"] < ty) & (d["year"] >= ty - win)
            tem = d["year"] == ty
            if trm.sum() < 600 or tem.sum() < 50:
                continue
            z = frame_to_z(frame, ty, win)
            dd = merge_frame(d, z)
            trm2 = ((dd["year"] < ty) & (dd["year"] >= ty - win)).to_numpy()
            tem2 = (dd["year"] == ty).to_numpy()
            tr, te = dd[trm2], dd[tem2]
            for k, ex in sets.items():
                cols = ex + dum
                b, *_ = np.linalg.lstsq(tr[cols].assign(const=1.0).to_numpy(float),
                                        tr[yt].to_numpy(float), rcond=None)
                for code, val, act in zip(te["sec_code"],
                                          te[cols].assign(const=1.0).to_numpy(float) @ b, te[yt]):
                    preds[k][(int(ty), code)] = (float(val), float(act))

    ref0 = preds["Fin"]
    common0 = sorted(set(ref0))

    def err(p, keys):
        return np.array([p[i][0] - p[i][1] for i in keys])

    rows = []
    for k in sets:
        keys = sorted(set(preds[k]) & set(common0))
        if len(keys) < 300:
            continue
        e, e0 = err(preds[k], keys), err(ref0, keys)
        mse = float((e ** 2).mean())
        r = {"mode": mode, "Y": y, "var": k, "n": len(keys), "MSE": round(mse, 6),
             "R2_oos": round(1 - mse / float((e0 ** 2).mean()), 4),
             "DM_vs_Fin": round(R.dm_stat(e, err(ref0, keys)), 2),
             "DM_vs_长度": round(R.dm_stat(e, err(preds["Fin+length"], keys)), 2)
             if k != "Fin+length" else np.nan,
             "DM_vs_RDI": round(R.dm_stat(e, err(preds["Fin+length+RDI"], keys)), 2)
             if k != "Fin+length+RDI" else np.nan}
        r["p_vs_RDI"] = round(R.norm_p(r["DM_vs_RDI"]), 4) if r["DM_vs_RDI"] == r["DM_vs_RDI"] else np.nan
        r["优于RDI"] = bool(r["DM_vs_RDI"] == r["DM_vs_RDI"] and r["DM_vs_RDI"] < 0)
        rows.append(r)
    pq = R.bh([r["p_vs_RDI"] for r in rows])
    for r, qv in zip(rows, pq):
        r["q_vs_RDI"] = round(float(qv), 4) if qv == qv else np.nan
    return rows


def main():
    frame = scored_frame()
    df0 = load()
    df0["sec_code"] = df0["sec_code"].astype(str).str.zfill(6)
    B0, B1 = ["Fin"] + R.CTRL, ["Fin", "ln_chars"] + R.CTRL
    B2 = B1 + ["RDI"]
    sets = {"Fin": B0, "Fin+length": B1, "Fin+length+RDI": B2}
    for c in HAVE:
        sets["Fin+长度+" + c] = B1 + [c]
    sets["Fin+length+4-axis"] = B1 + HAVE
    need = sorted({c for ex in sets.values() for c in ex} | {"industry", "sec_code", "year"})

    full_tab = frame[["year", "sec_code"] + HAVE].copy()
    df = merge_frame(df0, full_tab)
    # l2_v2_reg 里 ln_chars/chars_seg 来自宽表（同一 OUT_FULL），在这里直接从 frame 带上
    fr = frame[["year", "sec_code", "ln_chars"]]
    df = df.drop(columns=["ln_chars"], errors="ignore").merge(fr, on=["year", "sec_code"], how="left")

    rows = []
    for y in R.YS:
        yt = y + "_t1"
        d = df.dropna(subset=[yt] + need).copy()
        d = d[d["year"] >= 2020]
        if d["year"].nunique() < 3:
            continue
        dmy = pd.get_dummies(d["industry"], prefix="ind", drop_first=True, dtype=float)
        d = pd.concat([d, dmy], axis=1)
        yrs = sorted(d["year"].unique())
        for mode in ("full", "train"):
            rows += oos_rows(d, sets, yt, yrs, R.TRAIN_WIN, frame, mode, y)

    out = pd.DataFrame(rows)
    out = out[["mode", "Y", "var", "n", "MSE", "R2_oos", "DM_vs_Fin", "DM_vs_长度",
               "DM_vs_RDI", "p_vs_RDI", "优于RDI", "q_vs_RDI"]]
    ref = pd.read_csv(REF, encoding="utf-8-sig")

    # ---- 自检：full 支复现已发布 ----
    bad = []
    f = out[out["mode"] == "full"].set_index(["Y", "var"])
    r0 = ref.set_index(["Y", "var"])
    if set(f.index) != set(r0.index):
        bad.append("格子集合不一致：%s" % (set(f.index) ^ set(r0.index)))
    for ix in f.index.intersection(r0.index):
        a, b = f.loc[ix], r0.loc[ix]
        if int(a["n"]) != int(b["n"]):
            bad.append("%s n %d≠%d" % (ix, a["n"], b["n"]))
        if abs(float(a["R2_oos"]) - float(b["R2_oos"])) > TOL_R2:
            bad.append("%s R2 %.4f≠%.4f" % (ix, a["R2_oos"], b["R2_oos"]))
        for c in ("DM_vs_Fin", "DM_vs_RDI", "DM_vs_长度"):
            if c in b.index and not (pd.isna(a[c]) and pd.isna(b[c])):
                if pd.isna(a[c]) != pd.isna(b[c]) or abs(float(a[c]) - float(b[c])) > TOL_DM:
                    bad.append("%s %s %.2f≠%.2f" % (ix, c, a[c], b[c]))
        q1, q2 = a.get("q_vs_RDI"), b.get("q_vs_RDI")
        if not (pd.isna(q1) and pd.isna(q2)) and abs(float(q1) - float(q2)) > TOL_Q:
            bad.append("%s q %.4f≠%.4f" % (ix, q1, q2))
    if bad:
        raise SystemExit("自检 FAIL（full 支未复现已发布）：\n  " + "\n  ".join(str(x) for x in bad[:20]))
    print("自检 PASS：full 支逐格复现 l2_v2_oos_dm_qwen.csv（%d 格）" % len(ref), flush=True)

    op = os.path.join(DATA, "l2_oos_zleak_qwen.csv")
    out.to_csv(op, index=False, encoding="utf-8-sig")

    piv = out.pivot_table(index=["Y", "var"], columns="mode", values=["R2_oos", "DM_vs_RDI", "q_vs_RDI", "优于RDI"])
    with pd.option_context("display.width", 250):
        print(piv.to_string())
    tr = out[out["mode"] == "train"]
    fu = out[out["mode"] == "full"]
    m = fu.merge(tr, on=["Y", "var"], suffixes=("_full", "_train"))
    print("\n训练窗 z 支：优于RDI=True %d/%d ｜ 与 full 支判定同向 %d/%d"
          % (int(tr["优于RDI"].sum()), int(tr["优于RDI"].notna().sum()),
             int((m["优于RDI_full"] == m["优于RDI_train"]).sum()), len(m)))
    print("DM_vs_RDI 最大绝对差 %.2f ｜ q 最大绝对差 %.4f"
          % (float((m["DM_vs_RDI_full"] - m["DM_vs_RDI_train"]).abs().max()),
             float((m["q_vs_RDI_full"] - m["q_vs_RDI_train"]).abs().max())))
    print("-> %s" % os.path.basename(op))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
