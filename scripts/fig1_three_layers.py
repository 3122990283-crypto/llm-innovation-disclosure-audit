# -*- coding: utf-8 -*-
"""图 1 · 三层测度 —— 整体左右结构：L0 ｜ L1 ｜ L2 三栏并列。

视觉语法沿用原《整体流程图》：蓝色阶段条、黑色虚线分组框、桃色字段框、左侧旋转竖标签、
紫色结果框。用户裁定（2026-12-22）：
  - 只画三层测度（不画语料漏斗，避免与表 2 重复）；
  - 不画 L2 轴条与 α 注记；
  - 整体左右结构：L0、L1、L2 三栏并排（不是三横带上下叠）。
画面比例约 1.45（参考图 1.38），各栏底部对齐。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from visio_canvas import VisioCanvas, NAVY, WHITE  # noqa: E402

OUT = os.environ.get("FIG1_OUT") or r"F:\期刊论文2\01_稿子\图表\图1_三层测度_vsdx_20261222.vsdx"

BLUE = (21, 122, 204)
PEACH = (249, 196, 153)
PURPLE = (112, 48, 160)
BLACK = (0, 0, 0)
DARK = (30, 36, 52)
GRAY = (105, 112, 124)
ARROW_C = (90, 100, 120)


def build():
    PW, PH = 7.90, 5.45
    v = VisioCanvas(PW, PH, font="微软雅黑")
    v.rect(0, 0, PW, PH, fill=WHITE, line=None, weight="0pt")

    X1, X2 = 0.12, PW - 0.12

    def bar(x1, x2, ytop, h, text, size=9.5):
        s = v.rect(x1, ytop - h, x2, ytop, fill=BLUE, line=None, weight="0.25 pt")
        v.set_text(s, text, size, True, WHITE, 1)
        return s

    def box(x1, y1, x2, y2, text, size=8.0, bold=False, fill=PEACH, color=BLACK, line=WHITE, lw="0.25 pt"):
        s = v.rect(x1, y1, x2, y2, fill=fill, line=line, weight=lw)
        v.set_text(s, text, size, bold, color, 1)
        return s

    def dframe(x1, y1, x2, y2):
        return v.rect(x1, y1, x2, y2, fill=None, line=BLACK, weight="1.2 pt", dashed=True)

    def vlabel(cx, cy, h, text, size=8.0, thick=0.18):
        size = min(size, (h - 0.05) * 72.0 / max(len(text), 1))
        sh = v.rect(cx - h / 2, cy - thick / 2, cx + h / 2, cy + thick / 2, fill=PEACH, line=WHITE, weight="0.25 pt")
        v.set_text(sh, text, size, False, BLACK, 1)
        sh.CellsU("Angle").FormulaU = "90 deg"
        return sh

    def label(x1, y1, x2, y2, text, size=8.5, bold=False, color=DARK, align=0):
        return v.text(x1, y1, x2, y2, text, size, bold, color, align)

    def varrow(x, ya, yb):
        a = v.arrow(x, ya, x, yb, color=ARROW_C, weight="1.3 pt")
        try:
            a.CellsU("EndArrowSize").FormulaU = "1"
        except Exception:
            pass
        return a

    # ---------------------------------------------------------------- 主标题
    bar(X1, X2, PH - 0.06, 0.32, "三层测度：同一批 MD&A，三种读法", size=11.0)

    # ================= 三栏 X 区间 =================
    LX0, LX1 = 0.12, 4.22          # L0 栏
    L1X0, L1X1 = 4.42, 6.06        # L1 栏
    L2X0, L2X1 = 6.26, 7.78        # L2 栏
    BAR_TOP = PH - 0.48            # 4.97
    CONTENT_TOP = BAR_TOP - 0.40   # 4.57
    CONTENT_BOT = 0.44
    H = CONTENT_TOP - CONTENT_BOT

    # ---------------- L0：2 子栏 + 底部紫色判据框 ----------------
    bar(LX0, LX1, BAR_TOP, 0.28, "L0 结构化层（19 个维度）", size=9.2)

    L0_PURP_H = 0.56
    HG = H - L0_PURP_H - 0.10      # 分组区高度

    sub1 = [("创新投入", ["R&D staff share", "研发人员数 ln", "人均研发支出 ln", "Capitalized R&D share"]),
            ("资本投入", ["CAPEX/total assets", "CAPEX/revenue"]),
            ("专利存量", ["发明专利存量 ln", "发明专利新增 ln", "专利总量存量 ln"])]
    sub2 = [("创新资产", ["无形资产*", "开发支出*", "商誉*", "在建工程*", "固定资产*"]),
            ("经营与治理", ["人均营收 ln", "ROIC", "Operating cash flow/fixed assets", "Years listed", "Control-rights ratio"])]

    def group_list(groups, x1, x2, ytop, Hg, gap=0.07, pad=0.04, rg=0.018):
        n_groups = len(groups)
        tot_rows = sum(len(f) for _, f in groups)
        avail = Hg - (n_groups - 1) * gap - n_groups * 2 * pad - (tot_rows - n_groups) * rg
        row_h = avail / tot_rows
        y = ytop
        for gt, fields in groups:
            h = len(fields) * row_h + (len(fields) - 1) * rg + 2 * pad
            dframe(x1, y - h, x2, y)
            vlabel(x1 + 0.13, y - h / 2, h, gt, size=7.6, thick=0.18)
            yy = y - pad
            for f in fields:
                box(x1 + 0.24, yy - row_h, x2 - 0.03, yy, f, size=7.6)
                yy -= row_h + rg
            y -= h + gap

    sub_w = (LX1 - LX0 - 0.08) / 2.0
    group_list(sub1, LX0, LX0 + sub_w, CONTENT_TOP, HG)
    group_list(sub2, LX0 + sub_w + 0.08, LX1, CONTENT_TOP, HG)
    box(LX0, CONTENT_BOT, LX1, CONTENT_BOT + L0_PURP_H,
        "以研发强度为基准：判 19 维之上的净增量 ΔR²", size=7.8, bold=True, fill=PURPLE, color=WHITE, line=WHITE)

    # ---------------- 通用竖向流程（权重分配高度，底部与全图对齐） ----------------
    def vflow(items, x1, x2, ytop, H, arrow_h=0.22):
        n_arr = len(items) - 1
        avail = H - n_arr * arrow_h
        wsum = sum(w for _, _, _, w in items)
        y = ytop
        cx = (x1 + x2) / 2.0
        for i, (text, fill, color, w) in enumerate(items):
            hh = avail * w / wsum
            fs = 8.0 if len(text) < 12 else 7.5
            box(x1, y - hh, x2, y, text, size=fs, bold=(fill in (BLUE, PURPLE)),
                fill=fill, color=color, line=WHITE)
            y -= hh
            if i < n_arr:
                varrow(cx, y - 0.04, y - arrow_h + 0.04)
                y -= arrow_h

    # ---------------- L1 ----------------
    bar(L1X0, L1X1, BAR_TOP, 0.28, "L1 mechanical text layer", size=9.2)
    l1_items = [
        ("MD&A 文本", BLUE, WHITE, 1.0),
        ("jieba 分词\n＋自建创新词词典", PEACH, BLACK, 1.3),
        ("词频计数\n（无监督）", PEACH, BLACK, 1.1),
        ("实测 ΔR² 0.000138\n≡ δ_lit（文献级尺寸）", PURPLE, WHITE, 1.3),
    ]
    vflow(l1_items, L1X0, L1X1, CONTENT_TOP, H, arrow_h=0.52)

    # ---------------- L2 ----------------
    bar(L2X0, L2X1, BAR_TOP, 0.28, "L2 语义层", size=9.2)
    FCH = [("F1", "研发强度"), ("F2", "具体性"), ("F3", "新颖性"), ("F4", "研发阶段"),
           ("F5", "商业化距离"), ("F6", "风险披露"), ("F7", "数字化转型")]
    l2_items = [("两个独立大模型\nv2「相对分档」提示词", BLUE, WHITE, 1.7)]
    l2_items += [(nm, PEACH, BLACK, 1.0) for _, nm in FCH]
    # 字段名里带上 F 编号
    l2_items = [l2_items[0]] + [("%s %s" % (code, nm), PEACH, BLACK, 1.0) for code, nm in FCH]
    vflow(l2_items, L2X0, L2X1, CONTENT_TOP, H, arrow_h=0.24)

    # ---------------- 底注
    label(X1, 0.06, X2, 0.32,
          "* 占总资产比重（非绝对金额）；ln 为对数；19 维来自财报、研发专项披露与年报正文专利抽取",
          size=7.2, color=GRAY)

    v.save(OUT)
    v.close()
    return OUT


if __name__ == "__main__":
    print("->", build())
