# -*- coding: utf-8 -*-
"""审稿修订①：三轴并列的联合 Wald χ²（不沿用四轴值）＋ 四轴值自检复现。

背景：正文 §4.4 引"四轴联合块 Wald χ²(4)=15.7、p=0.0035"（`l2_len_sens_full.csv`），但主口径
在 #48-A 之后是**三轴合成/三轴并列**，三轴的联合 χ² 盘上没有。审稿意见正确指出不能沿用四轴值。

设计：逐字复用 `l2_len_sens.py` 的 `build_frame`／`fit`／`wald_p`（同一实体聚类协方差口径），
只把探针集合从四轴换成三轴，两口径同帧并列算，保证 χ² 之差只归因于变量集合。

自检闸门：四轴 YSTZ 必须复现已发布的 W=15.69／df=4／p=0.00346（容差 W±0.02、p±0.0002），
对不上就非零退出，本批读数作废。

用法: python l2_wald_axes.py
输出: 02_数据/l2_wald_axes.csv
"""
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
import l2_common as C  # noqa: E402
import l2_v2_reg as R  # noqa: E402
import l2_len_sens as L  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TRIPLE = ["L2_info", "L2_risk", "L2_digital"]
ANCHOR = {("YSTZ", "4-axis"): (15.69, 4, 0.00346)}   # l2_len_sens_full.csv 已发布值
TOL_W, TOL_P = 0.02, 0.0002


def main():
    rows, bad = [], []
    for src in ("qwen", "ens"):
        df, have = L.build_frame(src)          # have = 带后缀的轴列名（如 L2_info__qwen）
        trip = [c for c in have if any(c.startswith(t) for t in TRIPLE)]
        for y in R.YS:
            yt = y + "_t1"
            base = df.dropna(subset=[yt, "ln_chars", "ln_chars12"] + R.CTRL + ["industry"])
            for label, ex in [("4-axis", have), ("3-axis", trip)]:
                if not ex:
                    continue
                d = base.dropna(subset=ex)
                if len(d) < 800:
                    continue
                m0 = L.fit(d, yt, ["Fin"] + R.CTRL + ["ln_chars"], cluster_time=False)
                m1 = L.fit(d, yt, ["Fin"] + R.CTRL + ["ln_chars"] + ex, cluster_time=False)
                p, W, k = L.wald_p(m1, ex)
                dR2 = float(m1.rsquared - m0.rsquared)
                ts = " ".join("%s=%.2f" % (e, float(m1.tstats[e])) for e in ex if e in m1.params.index)
                if src == "qwen" and (y, label) in ANCHOR:
                    w0, df0, p0 = ANCHOR[(y, label)]
                    if abs(W - w0) > TOL_W or abs(p - p0) > TOL_P or k != df0:
                        bad.append("%s/%s 本脚本 W=%.2f p=%.5f k=%d ≠ 已发布 %.2f/%.5f/%d"
                                   % (src, y, W, p, k, w0, p0, df0))
                rows.append({"src": src, "Y": y, "块": label, "k": k, "N": int(m1.nobs),
                             "R2_base": round(float(m0.rsquared), 5), "R2_aug": round(float(m1.rsquared), 5),
                             "dR2": round(dR2, 6), "Wald_W": round(W, 2), "Wald_df": k,
                             "p_wald": round(p, 5),
                             "各轴_t": ts})
                print("  %-4s %-5s %s k=%d N=%d W=%.2f df=%d p=%.5f ΔR²=%.6f ｜ %s"
                      % (src, y, label, k, m1.nobs, W, k, p, dR2, ts), flush=True)
    if bad:
        raise SystemExit("自检 FAIL（四轴未复现已发布值）：\n  " + "\n  ".join(bad))
    out = pd.DataFrame(rows)
    op = os.path.join(DATA, "l2_wald_axes.csv")
    out.to_csv(op, index=False, encoding="utf-8-sig")
    print("自检 PASS（四轴 YSTZ 复现 W=15.69／p=0.00346）｜ -> %s（%d 行）"
          % (os.path.basename(op), len(out)), flush=True)


if __name__ == "__main__":
    main()
