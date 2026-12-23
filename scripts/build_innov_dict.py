# -*- coding: utf-8 -*-
"""Innov_dict：MD&A 文本的创新披露强度词典法（周泽将等 2022 → 张悦等 体系）。

做法（对齐文献）：
  种子词集（中国上市公司年报语境，借鉴周泽将 2022 的 401 词思路的「核心种子」）：
     研发、研究开发、技术创新、自主创新、原始创新、新产品、新技术、新工艺、
     发明专利、实用新型、外观设计、专利、知识产权、研发团队、研发人员、
     研发投入、研发费用、科研、技术中心、技术研发、技术升级、技术进步、
     核心技术、关键技术、科技、人工智能、数字化、数字化转型、机器换人、智能制造
  指标 = (词集在 MD&A 中出现的总词频 / MD&A 总词数) × 100  （张悦等 2020 口径）
  ——即每 100 词里创新词数。
备选：log1p(词频)、词频/总词数（比例）、词频/1000。
分词：jieba（精确模式）。
输出: innov_dict.csv  (year, sec_code, n_tokens, n_hits, innov_dict, innov_dict_ln, ...)
用法: python build_innov_dict.py [year...]
"""
import os
import re
import sys
import csv
import glob
import collections

import jieba

D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "02_数据")
MDA = os.path.join(D, "cninfo", "mda")
OUT = os.path.join(D, "innov_dict.csv")

# 种子词集（创新披露核心词）
SEED = [
    "研发", "研究开发", "技术创新", "自主创新", "原始创新", "新产品", "新技术", "新工艺",
    "发明专利", "实用新型", "外观设计", "专利", "知识产权", "研发团队", "研发人员",
    "研发投入", "研发费用", "科研", "技术中心", "技术研发", "技术升级", "技术进步",
    "核心技术", "关键技术", "科技", "人工智能", "数字化", "数字化转型", "机器换人",
    "智能制造", "自主可控", "技术壁垒", "自主研发", "技术攻关", "创新驱动",
    "新业态", "新模式", "产学研", "专精特新", "工业互联网", "数字化转型",
]


def main():
    years = sys.argv[1:] or [str(y) for y in range(2019, 2026)]
    out_rows = []
    for y in years:
        files = sorted(glob.glob(os.path.join(MDA, y, "*.txt")))
        for f in files:
            base = os.path.basename(f)[:-4]
            if base.startswith("_"):
                continue
            code = base.split("_")[0]
            t = open(f, encoding="utf-8", errors="ignore").read()
            words = jieba.lcut(t)
            n_tok = len(words)
            hits = sum(1 for w in words if w in SEED)
            if n_tok == 0:
                continue
            rate = 100.0 * hits / n_tok
            out_rows.append({
                "year": y, "sec_code": code, "file": base,
                "n_tokens": n_tok, "n_hits": hits,
                "innov_dict": round(rate, 4),
                "innov_dict_ln": round(__import__("math").log1p(hits), 4),
                "innov_dict_share": round(hits / n_tok, 6),
            })
        print(y, "done", len(out_rows))
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    print("->", OUT, len(out_rows))


if __name__ == "__main__":
    main()
