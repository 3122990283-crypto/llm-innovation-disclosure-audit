# -*- coding: utf-8 -*-
"""L2 v2 轴口径的唯一事实源：模型输出文件、四轴构造、跨模型分歧度、双模型集成（Qwen4 × Gemma）。

2026-12-20 裁定「四轴并列」。实测 v2 七字段内部 Spearman（n=2,719 早段切片）：
  F1~F2=.96 F1~F3=.89 F2~F3=.91  ⇒ 信息三元组近共线；
  F4 阶段序数 ~ F5 商业化距离 = −.99 ⇒ 模型把 F5 直接按 rd_stage 反推，是一条轴；
  F6、F7 与其余字段 .08–.42，相对独立。
七字段同时进回归必撞 VIF 爆炸，故压成四条轴，轴内等权（不做熵权，避免 v3 踩过的权重坍缩）：
  L2_info   = 年内 z(F1)、z(F2)、z(F3) 等权      —— 研发信息的强度·具体·新颖
  L2_prog   = 年内 z(阶段序数/5)、z(1−F5) 等权   —— 落地推进（F4≡−F5 合成一条）
  L2_risk   = 年内 z(F6)                          —— 风险披露
  L2_digital= 年内 z(F7)                          —— 数字化转型
z 一律在「单模型 · 单财年」内做，与 horse_race3.zscore 同尺（ddof=0）；跨模型再等权平均。

产物：`数据/l2_v2_wide.csv`（(year, sec_code) 宽表：每模型分列 `列__模型` + 等权集成列 `列_ens` + `n_model`）
与 `数据/l2_v2_divergence.csv`（分歧度，≥2 模型才写）。本模块只读各模型结果 CSV 与 l2_full_sample.csv。
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
import l2_common as C  # noqa: E402

STAGE_ORD = {"none": 1, "基础研究": 2, "应用开发": 3, "中试": 4, "商业化": 5}
CN = {"rd_semantic_intensity": "F1 R&D intensity", "specificity": "F2 specificity", "novelty": "F3 novelty",
      "commercialization_distance": "F5 commercialization distance", "risk_tone": "F6 risk disclosure",
      "digital_transform": "F7 digital transformation", "stage_ord": "F4 stage"}
NUM = ["rd_semantic_intensity", "specificity", "novelty", "commercialization_distance",
       "risk_tone", "digital_transform"]
AXES = {"L2_info": ["rd_semantic_intensity", "specificity", "novelty"],
        "L2_prog": ["_prog_a", "_prog_b"],
        "L2_risk": ["risk_tone"],
        "L2_digital": ["digital_transform"]}
AXIS_CN = {"L2_info": "Information intensity axis F1F2F3", "L2_prog": "落地推进轴 F4F5（探索性，不入合成）",
           "L2_risk": "Risk disclosure axis F6", "L2_digital": "Digital axis F7",
           "L2_all": "三轴等权 L2_all", "confidence": "Confidence"}
# 预注册门②（gs_books.py:410）：人工双人信度 α<0.67 的字段"降为探索性，且不得参与 L2 合成总分的构造"。
# F4 阶段序数 α=0.656 [0.590,0.707]、F5 商业化距离 α=0.536 [0.460,0.614] 双双落在该档（qc_report.csv），
# 而这两条正是 L2_prog 的唯一支撑字段 ⇒ 合成总分只用 info/risk/digital 三轴。
# L2_prog 轴列本身照旧产出（单轴仍进回归作探索性证据），只是不再进 L2_all。裁定记录见正文规划 §10 第 7 件。
COMPOSITE = ["L2_info", "L2_risk", "L2_digital"]
OUT_WIDE = os.path.join(DATA, "l2_v2_wide.csv")
OUT_DIV = os.path.join(DATA, "l2_v2_divergence.csv")
# 一个模型一个文件（不在一个程序里混两个模型的调用），这里只读已落盘的产物
# 2026-12-21 用户裁定：L2 只留双模型（Qwen4 × Gemma）；Inkling 停在第 503 份、不进聚合。
# Inkling 文件仍在盘上 ⇒ 必须把它从默认集合里拿掉，否则 l2_axes.py 无参重跑会把 510 行算进 _ens（三模型复活）。
MODELS = {"qwen": ("l2_local_scores_v2.csv", "Qwen4-35B-A3B"),
          "gemma": ("l2_local_scores_gemma_v2.csv", "Gemma-4-26B-A4B")}
EXCLUDED = {"inkling": ("l2_local_scores_inkling_v2.csv", "Inkling-2-Mini", "503 ok / 510 行，用户 12-21 裁定停，不进聚合")}


def available(only=None):
    """返回 [(key, path, 显示名)]；only 逗号分隔的 key 白名单。缺文件就跳过并如实报。"""
    want = [k.strip() for k in only.split(",")] if only else list(MODELS)
    out, missing = [], []
    for k in want:
        if k not in MODELS:
            raise SystemExit("未知模型 key：%s（可选 %s）" % (k, "/".join(MODELS)))
        fn, disp = MODELS[k]
        p = os.path.join(DATA, fn)
        (out if os.path.exists(p) else missing).append((k, p, disp))
    return out, [m[1] for m in missing]


def z(d, col):
    return d.groupby("year")[col].transform(lambda x: (x - x.mean()) / x.std(ddof=0))


def load_one(key, path):
    """单个模型的 v2 结果 → 每行一份文档，带 0–1 字段、阶段序数、四条轴、字数。"""
    fn, disp = MODELS[key]
    s = pd.read_csv(path, encoding="utf-8-sig", dtype={"row_id": str, "sec_code": str})
    s = s[s["row_id"].astype(str).str.startswith("L2_")]              # P0 的 P%03d 不算
    s = s[pd.to_numeric(s["ok"], errors="coerce").fillna(0) == 1]
    s = s.drop_duplicates(subset=["row_id"], keep="last")
    for c in NUM + ["confidence"]:
        if c in s.columns:
            s[c] = pd.to_numeric(s[c], errors="coerce")
    s["year"] = pd.to_numeric(s["year"], errors="coerce").astype("Int64")
    s["stage_ord"] = s["rd_stage"].astype(str).str.strip().str.lower().map(STAGE_ORD)
    s["_prog_a"] = s["stage_ord"] / 5.0
    s["_prog_b"] = 1.0 - s["commercialization_distance"]
    for a, mem in AXES.items():
        Z = pd.DataFrame({m: z(s, m) for m in mem})
        s[a] = Z.mean(axis=1).where(Z.notna().all(axis=1))
    s["L2_all"] = pd.DataFrame({a: z(s, a) for a in COMPOSITE}).mean(axis=1).where(
        pd.DataFrame({a: s[a] for a in COMPOSITE}).notna().all(axis=1))
    chars = pd.read_csv(C.OUT_FULL, encoding="utf-8-sig", dtype={"row_id": str, "sec_code": str})
    chars = chars[["row_id", "industry", "chars_seg"]].copy()
    chars["chars_seg"] = pd.to_numeric(chars["chars_seg"], errors="coerce")
    s = s.merge(chars, on="row_id", how="left")
    s["ln_chars"] = np.log(s["chars_seg"].where(s["chars_seg"] > 0))
    s["model"] = disp
    keep = (["row_id", "year", "sec_code", "industry", "model", "chars_seg", "ln_chars",
             "stage_ord", "_prog_a", "_prog_b", "confidence"] + NUM + list(AXES) + ["L2_all"])
    return s[[c for c in keep if c in s.columns]].copy()


def icc21(mat):
    """ICC(2,1)：双因素随机效应、绝对一致、单次测量（n 份文档 × k 个模型）。"""
    x = np.asarray(mat, dtype="float64")
    x = x[~np.isnan(x).any(axis=1)]
    n, k = x.shape
    if n < 30 or k < 2:
        return np.nan, int(n)
    g = x.mean()
    ssr = k * float(((x.mean(1) - g) ** 2).sum())
    ssc = n * float(((x.mean(0) - g) ** 2).sum())
    sse = float(((x - g) ** 2).sum()) - ssr - ssc
    msr, msc = ssr / (n - 1), ssc / (k - 1)
    mse = sse / ((n - 1) * (k - 1)) if n > 1 and k > 1 else np.nan
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return (float((msr - mse) / den) if den else np.nan), n


def _pair(dfs, col, span):
    """两两分歧：Spearman ρ、平均绝对差、一致率（0–1 字段 |差|≤0.10，轴 |差|≤0.5z）。"""
    ks = list(dfs)
    eps = 0.10 if span == "01" else 0.5
    rows = []
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            a = dfs[ks[i]].set_index("row_id")[col]
            b = dfs[ks[j]].set_index("row_id")[col]
            m = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
            if len(m) < 30:
                rows.append({"pair": "%s~%s" % (ks[i], ks[j]), "n": int(len(m)),
                             "rho": np.nan, "极差": np.nan, "一致率": np.nan})
                continue
            rho = float(m["a"].corr(m["b"], method="spearman"))
            d = (m["a"] - m["b"])
            rows.append({"pair": "%s~%s" % (ks[i], ks[j]), "n": int(len(m)),
                         "rho": round(rho, 3),
                         "极差": round(float(d.abs().mean()), 3),
                         "一致率": round(float((d.abs() <= eps).mean()), 3)})
    return rows, ks


def divergence(dfs, items):
    """逐字段/逐轴的跨模型分歧度：两两 ρ、平均绝对差、ICC(2,1)、紧密一致子样本量。"""
    rows = []
    for col in items:
        span = "z" if col in list(AXES) + ["L2_all"] else "01"
        pr, ks = _pair(dfs, col, span)
        mat = pd.concat([d.set_index("row_id")[col].rename(k) for k, d in dfs.items()], axis=1)
        thr = 0.5 if span == "z" else 0.10
        if len(ks) >= 2:
            spread = mat[ks].max(axis=1) - mat[ks].min(axis=1)
            tight = float((spread.dropna() <= thr).mean())
            n_tight = int((spread.dropna() <= thr).sum())
            ic, n_ic = icc21(mat[ks].to_numpy(float))
        else:
            tight, n_tight, ic, n_ic = np.nan, 0, np.nan, 0
        lab = CN.get(col, AXIS_CN.get(col, col))
        means = {k: round(float(mat[k].mean()), 3) for k in ks if mat[k].notna().any()}
        for p in pr:
            p.update({"项目": lab, "列": col})
            rows.append(p)
        rows.append({"项目": lab, "列": col, "pair": "ICC(2,1)/齐全", "n": int(n_ic),
                     "rho": round(ic, 3) if ic == ic else np.nan,
                     "极差": round(float(spread.mean()), 3) if len(ks) >= 2 else np.nan,
                     "一致率": round(tight, 3) if tight == tight else np.nan,
                     "齐全n": int(mat[ks].notna().all(axis=1).sum()) if len(ks) >= 2 else len(mat),
                     "各模型均值": means})
    return pd.DataFrame(rows).set_index(["项目", "pair"])


def wide(dfs):
    """一张宽表（year, sec_code）：每模型分列 + 等权集成列 + 到位模型数。

    单模型也能出表（此时 `_ens` 等于该模型自己），但 main() 会拒绝把单模型称作集成，
    分歧度也需要 ≥2 个模型才有定义。
    """
    cols = NUM + ["stage_ord", "confidence"] + list(AXES) + ["L2_all"]
    meta = ["industry", "chars_seg", "ln_chars"]
    fr = []
    for k, d in dfs.items():
        dup = int(d.duplicated(["year", "sec_code"]).sum())
        if dup:
            print("警告：%s 有 %d 个 (year, sec_code) 重复，按 row_id 字典序取第一条"
                  % (MODELS[k][1], dup))
            d = d.sort_values("row_id").drop_duplicates(["year", "sec_code"], keep="first")
        use = [c for c in cols + meta if c in d.columns]
        fr.append(d.assign(key=k)[["year", "sec_code", "key"] + use])
    long = pd.concat(fr, ignore_index=True)
    long["year"] = long["year"].astype(int)
    val = [c for c in cols if c in long.columns]        # meta 不进 pivot，后面按 (year,sec_code) 补一次
    piv = long.pivot_table(index=["year", "sec_code"], columns="key", values=val, aggfunc="first")
    piv.columns = ["%s__%s" % (c, k) for c, k in piv.columns]
    out = piv.reset_index()
    out = out.merge(long.drop_duplicates(["year", "sec_code"])[["year", "sec_code"] +
                [c for c in meta if c in long.columns]], on=["year", "sec_code"], how="left")
    for c in cols:
        src = [x for x in out.columns if x.startswith(c + "__")]
        if src:
            out[c + "_ens"] = out[src].mean(axis=1)
    ks = sorted({x.split("__")[1] for x in out.columns if "__" in x})
    cnt = ["L2_all__" + k for k in ks if "L2_all__" + k in out.columns]
    out["n_model"] = out[cnt].notna().sum(axis=1) if cnt else 0
    out["sec_code"] = out["sec_code"].astype(str).str.zfill(6)
    return out, ks


def main():
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--models="):
            only = a.split("=", 1)[1]
    ready, missing = available(only)
    if not ready:
        raise SystemExit("没有任何 v2 结果文件可聚合：%s" % [MODELS[k][0] for k in MODELS])
    if missing:
        print("提示：以下模型结果缺失，本次按已到位模型出表 %s" % [os.path.basename(p) for p in missing])
    dfs, names = {}, {}
    for k, p, disp in ready:
        dfs[k] = load_one(k, p)
        names[k] = disp
        print("  %-8s %-18s 行 %6d ｜ 轴覆盖 %s" % (
            k, disp, len(dfs[k]),
            {a: "%.1f%%" % (100 * dfs[k][a].notna().mean()) for a in AXES}))
    items = NUM + ["stage_ord"] + list(AXES) + ["L2_all"]
    w, ks = wide(dfs)
    w.to_csv(OUT_WIDE, index=False, encoding="utf-8-sig")
    print("\n### 宽表（每模型分列 + _ens 集成列）→ %s：%d 行 (year, sec_code)｜到位模型 %s"
          % (os.path.basename(OUT_WIDE), len(w), ",".join(ks)))
    print("    模型数分布：%s" % w["n_model"].value_counts().sort_index().to_dict())
    if len(dfs) < 2:
        print("\n单模型：%s 无定义（需 ≥2 个模型），宽表里的 _ens 就是 %s 自己，不能当集成用"
              % ("分歧度", MODELS[ks[0]][1]))
        return 0
    div = divergence(dfs, items)
    div.insert(0, "模型数", len(dfs))
    div.to_csv(OUT_DIV, encoding="utf-8-sig")
    print("\n### 跨模型分歧度（两两 Spearman / 平均绝对差 / ICC(2,1) / 一致率）→ %s"
          % os.path.basename(OUT_DIV))
    print(div.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
