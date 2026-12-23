# -*- coding: utf-8 -*-
"""滚动权重打分：Innov / Fin 两个子分（熵权 + TOPSIS），权重只用 t 年及以前训练期。

口径（技术路线报告 v2 §3.2）：
  指标（用 panel 的 *_w 缩尾列）：
    Innov: RESEARCH_EXPENSE, RD_INTENSITY, RESEARCH_YOY        （正向）
    Fin  : ROE, XSMLL, DEBT_RATIO(负向), CFO_OVER_REV, CURRENT_RATIO, YSTZ
  步骤（每年 t 各算一次）：
    1. 训练集 = year <= t；对每个指标取 min/max（训练集完整行）
    2. 极差标准化到 [0,1]（负向指标反向），clip
    3. 熵权：p=x'/sum x'（全 0 列跳过），e=-k*sum p ln p，k=1/ln(n)，w ∝ 1-e
    4. TOPSIS 贴近度 = D-/(D++D-)
  另出等权版本（_eq）作稳健性对照。
输出: scores.csv（year, sec_code, Innov, Fin, Innov_eq, Fin_eq, 指标标准化列）
用法: python score_rolling.py
"""
import os
import csv
import math

import numpy as np
import pandas as pd

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "02_数据")
PANEL = os.path.join(D, "panel.csv")
OUT = os.path.join(D, "scores.csv")

INN = [("RESEARCH_EXPENSE_w", +1), ("RD_INTENSITY_w", +1), ("RESEARCH_YOY_w", +1)]
FIN = [("ROE_w", +1), ("XSMLL_w", +1), ("DEBT_RATIO_w", -1),
       ("CFO_OVER_REV_w", +1), ("CURRENT_RATIO_w", +1), ("YSTZ_w", +1)]
YEARS = [2020, 2021, 2022, 2023, 2024, 2025]


# 偏态重的指标先取 log1p 再极差标准化（CURRENT_RATIO 缩尾后 skew=2.9 且主导熵权）
LOG_COLS = ("CURRENT_RATIO_w", "RESEARCH_EXPENSE_w")


def normalize(train, cols):
    """按 train 的 min/max 标准化 cols（方向 +1/-1），返回 (train_n, cur_n, mins, maxs)."""
    out = {}
    for c, sign in cols:
        v = train[c].dropna()
        if c in LOG_COLS and v.min() >= 0:
            v = np.log1p(v)
        lo, hi = v.min(), v.max()
        rng = hi - lo
        out[c] = (lo, hi, rng, sign, c in LOG_COLS)
    return out


def apply_norm(df, params):
    z = {}
    for c, (lo, hi, rng, sign, lg) in params.items():
        x = df[c].astype(float)
        if lg and x.min() >= 0:
            x = np.log1p(x)
        if rng <= 0 or not np.isfinite(rng):
            z[c] = pd.Series(0.5, index=df.index)
        else:
            t = (x - lo) / rng if sign > 0 else (hi - x) / rng
            z[c] = t.clip(0, 1)
    Z = pd.DataFrame(z, index=df.index)
    return Z


def entropy_weights(Z):
    """Z: n×k in [0,1]. 返回值 w（长度 k）。"""
    n = len(Z)
    if n < 2:
        return np.ones(Z.shape[1]) / Z.shape[1]
    k = 1.0 / math.log(n)
    cols = []
    for j in range(Z.shape[1]):
        col = Z.iloc[:, j].to_numpy(dtype=float)
        s = col.sum()
        if s <= 0:
            cols.append(0.0)
            continue
        p = col / s
        with np.errstate(divide="ignore", invalid="ignore"):
            e = -k * np.nansum(np.where(p > 0, p * np.log(p), 0.0))
        cols.append(1.0 - e)
    d = np.array(cols)
    if d.sum() <= 0:
        return np.ones(Z.shape[1]) / Z.shape[1]
    return d / d.sum()


def topsis(Z, w):
    """Z 列已正向化。返回 closeness（Series）。"""
    V = Z.to_numpy(dtype=float) * w
    vp = V.max(axis=0)
    vm = V.min(axis=0)
    dp = np.sqrt(((V - vp) ** 2).sum(axis=1))
    dm = np.sqrt(((V - vm) ** 2).sum(axis=1))
    with np.errstate(divide="ignore", invalid="ignore"):
        c = np.where(dp + dm > 0, dm / (dp + dm), np.nan)
    return pd.Series(c, index=Z.index)


def main():
    df = pd.read_csv(PANEL, encoding="utf-8-sig")
    df["year"] = df["year"].astype(int)
    out = df[["year", "sec_code"]].copy()
    for name, cols in [("Innov", INN), ("Fin", FIN)]:
        out[name] = np.nan
        out[name + "_eq"] = np.nan
    for t in YEARS:
        tr = df[df["year"] <= t]
        cur = df[df["year"] == t]
        for name, cols in [("Innov", INN), ("Fin", FIN)]:
            cols_only = [c for c, _ in cols]
            # 只在该子分指标齐全的行上打分（缺值给 NaN，由回归时剔除）
            tr_ok = tr.dropna(subset=cols_only)
            cur_ok = cur.dropna(subset=cols_only)
            if len(tr_ok) < 50 or len(cur_ok) == 0:
                continue
            params = normalize(tr_ok, cols)
            Ztr = apply_norm(tr_ok, params)
            w = entropy_weights(Ztr)
            Zcur = apply_norm(cur_ok, params)
            out.loc[cur_ok.index, name] = topsis(Zcur, w).values
            out.loc[cur_ok.index, name + "_eq"] = topsis(
                Zcur, np.ones(len(cols)) / len(cols)).values
        print(t, "->" , int(out.loc[out['year'] == t, 'Innov'].notna().sum()), end=' ')
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"\nscores -> {OUT}  rows={len(out)}")
    print(out.groupby("year")[["Innov", "Fin"]].mean().round(3).to_dict("index"))
    print("describe:\n", out[["Innov", "Fin", "Innov_eq", "Fin_eq"]].describe().round(3).to_string())


if __name__ == "__main__":
    main()
