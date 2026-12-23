# -*- coding: utf-8 -*-
"""图 1 方法总览（疏朗非对称版）——沿用《整体流程图.vsdx》的视觉骨架与节奏。
骨架要点（读自原文件）：
  - 编号蓝条 #157ACC（白字粗体）
  - 黑虚线分组框（无填充、黑色虚线），内左 90° 桃色竖签，右侧桃色卡 #F9C499（白边）
  - 中列四联独立小虚线卡，每卡「实词 / …… / 实词」三明治节奏
  - ①列顶部矢量文件图标；底部紫色产出条 #7030A0
顺序：顶部 ①→②→③→④ 水平箭头；列内同位块在留白处用细实线箭头衔接（平行卡不画竖箭头）。
"""
import os

import win32com.client as w

OUT_DIR = r"F:\期刊论文2\01_稿子\图表"
STEM = os.path.join(OUT_DIR, "图1_方法总览_20261223")

PW, PH = 11.20, 7.60
BLUE = (21, 122, 204)
PURPLE = (112, 48, 160)
PEACH = (249, 196, 153)
WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
LINK = (110, 125, 145)


def rgb(c):
    return "RGB(%d,%d,%d)" % c


def uw(s):
    u = 0.0
    for ch in s:
        if ord(ch) > 0x2E80:
            u += 1.0
        elif ch == " ":
            u += 0.28
        else:
            u += 0.53
    return u


app = w.DispatchEx("Visio.Application")
app.Visible = False
app.AlertResponse = 7
doc = None
page = None
font_id = None
bboxes = []
text_checks = []
lbl_boxes = []


def rect(x1, y1, x2, y2, fill=None, line=WHITE, lpat=0, lweight_pt=0.6):
    sh = page.DrawRectangle(x1, y1, x2, y2)
    sh.CellsU("LineColor").FormulaU = rgb(line)
    sh.CellsU("LinePattern").ResultIU = lpat
    sh.CellsU("LineWeight").FormulaU = "%g pt" % lweight_pt
    if fill is None:
        sh.CellsU("FillPattern").ResultIU = 0
    else:
        sh.CellsU("FillPattern").ResultIU = 1
        sh.CellsU("FillForegnd").FormulaU = rgb(fill)
    sh.CellsU("Rounding").ResultIU = 0.0
    return sh


def style_text(sh, text, pt, bold, color, kind, ref_w, ref_h, rot=False):
    sh.Text = text
    sh.CellsU("Char.Size").FormulaU = "%g pt" % pt
    sh.CellsU("Char.Font").ResultIU = font_id
    sh.CellsU("Char.Color").FormulaU = rgb(color)
    sh.CellsU("Char.Style").ResultIU = 1 if bold else 0
    sh.CellsU("Para.HorzAlign").ResultIU = 1
    sh.CellsU("VerticalAlign").ResultIU = 1
    sh.CellsU("LeftMargin").FormulaU = "1.5 pt"
    sh.CellsU("RightMargin").FormulaU = "1.5 pt"
    sh.CellsU("TopMargin").FormulaU = "1 pt"
    sh.CellsU("BottomMargin").FormulaU = "1 pt"
    if rot:
        sh.CellsU("Angle").FormulaU = "90 deg"
    nlines = text.count("\n") + 1
    max_u = max(uw(s) for s in text.split("\n"))
    text_checks.append((kind, text[:18], nlines, pt, ref_w, ref_h, max_u))


def add_box_top(x1, ytop1, x2, ytop2, fill, line=WHITE, lpat=0, lweight_pt=0.6):
    return rect(x1, PH - ytop2, x2, PH - ytop1, fill=fill, line=line, lpat=lpat, lweight_pt=lweight_pt)


def bar_top(x1, ytop1, x2, ytop2, text, pt, fill, color=WHITE):
    sh = add_box_top(x1, ytop1, x2, ytop2, fill, line=WHITE, lpat=0, lweight_pt=0.5)
    style_text(sh, text, pt, True, color, "bar", x2 - x1, ytop2 - ytop1)
    bboxes.append((x1, PH - ytop2, x2, PH - ytop1, "bar"))
    return sh


def vtab_top(x_center, ytop1, ytop2, thickness, text, pt=12.0):
    inner_len = ytop2 - ytop1
    yc_top = (ytop1 + ytop2) / 2.0
    sh = add_box_top(x_center - inner_len / 2.0, yc_top - thickness / 2.0,
                     x_center + inner_len / 2.0, yc_top + thickness / 2.0, PEACH, line=WHITE, lweight_pt=0.5)
    style_text(sh, text, pt, True, BLACK, "tab", inner_len, thickness, rot=True)
    bboxes.append((x_center - thickness / 2.0, PH - ytop2, x_center + thickness / 2.0, PH - ytop1, "tab"))


def item_pill(x1, x2, ytop1, ytop2, text, pt=12.5):
    sh = add_box_top(x1, ytop1, x2, ytop2, PEACH, line=WHITE, lpat=0, lweight_pt=0.6)
    style_text(sh, text, pt, False, BLACK, "item", x2 - x1, ytop2 - ytop1)
    bboxes.append((x1, PH - ytop2, x2, PH - ytop1, "item"))


def group_with_pills(x1, x2, ytop1, ytop2, tab_text, pills, item_pt=12.5, tab_pt=12.0, inner_gap=0.16):
    add_box_top(x1, ytop1, x2, ytop2, None, line=BLACK, lpat=2, lweight_pt=1.4)
    pad = 0.14
    th = 0.28
    ix_tab = x1 + pad + th / 2.0
    inner_top = ytop1 + pad
    inner_bot = ytop2 - pad
    vtab_top(ix_tab, inner_top, inner_bot, th, tab_text, pt=tab_pt)
    ix1 = x1 + pad + th + 0.10
    ix2 = x2 - pad
    n = len(pills)
    ih = (inner_bot - inner_top - (n - 1) * inner_gap) / n
    for i, t in enumerate(pills):
        py1 = inner_top + i * (ih + inner_gap)
        item_pill(ix1, ix2, py1, py1 + ih, t, pt=item_pt)


def line_top(x1, yt1, x2, yt2, arrow_end=True, color=LINK, pt=1.6):
    ln = page.DrawLine(x1, PH - yt1, x2, PH - yt2)
    ln.CellsU("LineColor").FormulaU = rgb(color)
    ln.CellsU("LineWeight").FormulaU = "%g pt" % pt
    ln.CellsU("LinePattern").ResultIU = 1
    if arrow_end:
        ln.CellsU("EndArrow").ResultIU = 4
        ln.CellsU("EndArrowSize").ResultIU = 2
    return ln


def ortho_flow_top(pts, color=BLUE, pt=1.7):
    """按折点序列画正交折线箭头，箭头只在最后一段末端。"""
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        line_top(x1, y1, x2, y2, arrow_end=(i == len(pts) - 2), color=color, pt=pt)


def flow_label(cx, yc_top, text, pt=9.5):
    w, h = 0.40, 0.24
    sh = page.DrawRectangle(cx - w / 2.0, PH - (yc_top + h / 2.0), cx + w / 2.0, PH - (yc_top - h / 2.0))
    sh.CellsU("FillPattern").ResultIU = 0
    sh.CellsU("LinePattern").ResultIU = 0
    style_text(sh, text, pt, True, (55, 70, 90), "flow_label", w, h)
    lbl_boxes.append((cx - w / 2.0, PH - (yc_top + h / 2.0), cx + w / 2.0, PH - (yc_top - h / 2.0), text))


def file_icon(cx, ytop1, w, h, label, accent):
    x1, x2 = cx - w / 2.0, cx + w / 2.0
    yb = ytop1 + h
    add_box_top(x1, ytop1, x2, yb, WHITE, line=(105, 115, 130), lpat=0, lweight_pt=1.2)
    fold = 0.09
    line_top(x2 - fold, ytop1 + 0.01, x2 - fold, ytop1 + fold, arrow_end=False, color=(105, 115, 130), pt=1.0)
    line_top(x2 - fold, ytop1 + 0.01, x2 - fold, ytop1 + fold, arrow_end=False, color=(105, 115, 130), pt=1.0)
    line_top(x2 - fold, ytop1 + fold, x2 - 0.01, ytop1 + fold, arrow_end=False, color=(105, 115, 130), pt=1.0)
    line_top(x2 - fold, ytop1 + 0.01, x2 - 0.01, ytop1 + fold, arrow_end=False, color=(105, 115, 130), pt=1.0)
    for k in range(2):
        yy = ytop1 + 0.20 + k * 0.08
        line_top(x1 + 0.06, yy, x2 - 0.06, yy, arrow_end=False, color=(175, 185, 195), pt=1.2)
    band_h = 0.20
    bsh = add_box_top(x1 + 0.01, yb - band_h - 0.01, x2 - 0.01, yb - 0.01, accent, line=accent, lweight_pt=0.3)
    style_text(bsh, label, 7.5, True, WHITE, "icon_label", w - 0.02, band_h)
    bboxes.append((x1, PH - yb, x2, PH - ytop1, "icon"))


try:
    doc = app.Documents.Add("")
    page = doc.Pages.Item(1)
    ps = page.PageSheet
    ps.CellsU("PageWidth").ResultIU = PW
    ps.CellsU("PageHeight").ResultIU = PH
    font_id = doc.Fonts.Item("微软雅黑").ID

    margin = 0.32
    gutter = 0.56
    cw = (PW - 2 * margin - 3 * gutter) / 4.0  # 2.22
    xs = [margin + i * (cw + gutter) for i in range(4)]

    # 顶部 ①–④ 蓝条与水平顺序箭头
    h_names = ["① 语料与样本帧", "② 三层测度构造", "③ 增量估计与定界", "④ 验证与可审计"]
    for i, t in enumerate(h_names):
        x1 = xs[i]
        bar_top(x1, 0.26, x1 + cw, 0.86, t, 14.0, BLUE)
        if i < 3:
            nx1 = xs[i + 1]
            line_top(x1 + cw + 0.08, 0.56, nx1 - 0.08, 0.56, arrow_end=True, pt=2.0)

    PURP_T, PURP_B = 6.66, 7.30

    # ① 列：图标来源虚线框 + 大虚线框（5 张宽桃卡，大留白）+ 紫条
    x1, x2 = xs[0], xs[0] + cw
    add_box_top(x1, 1.22, x2, 2.24, None, line=BLACK, lpat=2, lweight_pt=1.4)
    icons = [("PDF", (225, 88, 68)), ("TXT", (58, 145, 218)), ("XLS", (52, 162, 95)), ("DB", (122, 96, 188))]
    iw, ih = 0.36, 0.64
    inner_w = (x2 - x1) - 2 * 0.16
    gap_i = (inner_w - 4 * iw) / 3.0
    for k, (lab, acc) in enumerate(icons):
        cx = x1 + 0.16 + iw / 2.0 + k * (iw + gap_i)
        file_icon(cx, 1.40, iw, ih, lab, acc)
    line_top((x1 + x2) / 2.0, 2.24 + 0.03, (x1 + x2) / 2.0, 2.68 - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 2.46, "处理")

    group_with_pills(x1, x2, 2.68, 6.18, "清洗与对齐",
                     ["MD&A 切分", "分段 ≤9,000 字", "证据句抽取", "解析完整性", "5 控制＋ln 长度"],
                     item_pt=12.5, tab_pt=12.5, inner_gap=0.14)
    line_top((x1 + x2) / 2.0, 6.18 + 0.03, (x1 + x2) / 2.0, PURP_T - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 6.42, "产出")
    bar_top(x1, PURP_T, x2, PURP_B, "同帧样本与控制集", 12.5, PURPLE)

    # ② 列：L0/L1/L2 外分组框 + 下方聚合卡 + 紫条（仅 L2 → 聚合，L0/L1 不入三轴合成）
    x1_2, x2_2 = xs[1], xs[1] + cw
    x1, x2 = x1_2, x2_2
    add_box_top(x1 - 0.10, 1.12, x2 + 0.10, 4.89, None, line=(110, 135, 160), lpat=0, lweight_pt=1.2)
    m_cards = [
        ("L0", ["19 个结构化维度", "……", "研发强度基准"], 1.22, 2.25),
        ("L1", ["jieba 分词", "……", "词频计数"], 2.49, 3.52),
        ("L2", ["Qwen ＋ Gemma", "……", "F1–F7 与证据句"], 3.76, 4.79),
        ("聚合", ["年内 z 化", "……", "3-axis total"], 5.25, 6.28),
    ]
    for k, (tab, pills, ty1, ty2) in enumerate(m_cards):
        add_box_top(x1, ty1, x2, ty2, None, line=BLACK, lpat=2, lweight_pt=1.4)
        pad_v = 0.10
        th = 0.28
        ix_tab = x1 + 0.11 + th / 2.0
        vtab_top(ix_tab, ty1 + pad_v, ty2 - pad_v, th, tab, pt=12.5)
        ix1, ix2 = x1 + 0.11 + th + 0.10, x2 - 0.11
        igap = 0.075
        ih_p = (ty2 - ty1 - 2 * pad_v - 2 * igap) / 3.0
        for j, ptxt in enumerate(pills):
            py1 = ty1 + pad_v + j * (ih_p + igap)
            item_pill(ix1, ix2, py1, py1 + ih_p, ptxt, pt=12.0)
    mb4 = 6.28
    line_top((x1 + x2) / 2.0, 4.79 + 0.02, (x1 + x2) / 2.0, 5.25 - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 5.07, "聚合")
    line_top((x1 + x2) / 2.0, mb4 + 0.03, (x1 + x2) / 2.0, PURP_T - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 6.47, "产出")
    bar_top(x1, PURP_T, x2, PURP_B, "info／risk／digital 三轴", 12.5, PURPLE)

    # ③ 列：同帧与定界两组 + 紫条
    x1, x2 = xs[2], xs[2] + cw
    group_with_pills(x1, x2, 1.22, 3.56, "同帧", ["池化 OLS", "……", "并列 vs 合成"], item_pt=12.5, inner_gap=0.16)
    line_top((x1 + x2) / 2.0, 3.56 + 0.03, (x1 + x2) / 2.0, 3.96 - 0.03, arrow_end=True, pt=1.4)
    group_with_pills(x1, x2, 3.96, 6.18, "定界", ["外生 δ_main", "……", "MDE₈₀ 三态"], item_pt=12.5, inner_gap=0.16)
    line_top((x1 + x2) / 2.0, 6.18 + 0.03, (x1 + x2) / 2.0, PURP_T - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 6.42, "产出")
    bar_top(x1, PURP_T, x2, PURP_B, "三态与增量上界", 12.5, PURPLE)

    # ④ 列：样本外与审计两组 + 两张薄紫条
    x1, x2 = xs[3], xs[3] + cw
    group_with_pills(x1, x2, 1.22, 3.42, "样本外", ["滚动 t→t+1", "……", "DM 与 BH"], item_pt=12.5, inner_gap=0.16)
    line_top((x1 + x2) / 2.0, 3.42 + 0.03, (x1 + x2) / 2.0, 3.80 - 0.03, arrow_end=True, pt=1.4)
    flow_label((x1 + x2) / 2.0 + 0.25, 3.61, "验证")
    group_with_pills(x1, x2, 3.80, 5.94, "审计", ["双人 α 门控", "……", "A1–A6 协议"], item_pt=12.5, inner_gap=0.16)
    line_top((x1 + x2) / 2.0, 5.94 + 0.03, (x1 + x2) / 2.0, 6.26 - 0.03, arrow_end=True, pt=1.2)
    flow_label((x1 + x2) / 2.0 + 0.25, 6.10, "产出")
    bar_top(x1, 6.26, x2, 6.78, "信用 ΔAUC 边界", 12.5, PURPLE)
    bar_top(x1, 6.86, x2, 7.30, "治理与审计定位", 12.5, PURPLE)

    # 跨栏衔接线（用户手绘拓扑的正交规整版）：紫条产出右端绕行至下一栏上部
    cx_1 = xs[0] + cw  # 2.54
    cx_2r, cx_2l = xs[1] + cw, xs[1]  # 5.32, 3.10（外框左缘 xs[1]-0.10=3.00）
    cx_3r = xs[2] + cw  # 8.10
    cx_4l = xs[3]  # 8.66
    purp_mid = (PURP_T + PURP_B) / 2.0  # 6.98

    # A：① 图标来源右端 → ② 三层组（标 输入）
    ortho_flow_top([(cx_1, 1.735), (x1_2 - 0.10 - 0.01, 1.735)], color=BLUE, pt=1.6)
    flow_label((cx_1 + x1_2 - 0.10) / 2.0, 1.53, "输入")
    # B：① 紫条 同帧样本与控制集 → ② 三层外框左缘中点（ytop 中点 = 3.005）
    b_mid = (1.12 + 4.89) / 2.0
    ortho_flow_top([(cx_1, purp_mid), (2.66, purp_mid), (2.66, b_mid), (x1_2 - 0.10 - 0.01, b_mid)], color=BLUE, pt=1.7)
    # C：② 紫条 info/risk/digital 三轴 → ③ 同帧组左缘中点（1.22–3.56 中点 = 2.39）
    ortho_flow_top([(cx_2r, purp_mid), (5.50, purp_mid), (5.50, 2.39), (xs[2] - 0.01, 2.39)], color=BLUE, pt=1.7)
    # D：③ 紫条 三态与增量上界 → ④ 样本外组左缘中点（1.22–3.42 中点 = 2.32，标 验证）
    ortho_flow_top([(cx_3r, purp_mid), (8.22, purp_mid), (8.22, 2.32), (cx_4l - 0.01, 2.32)], color=BLUE, pt=1.7)
    flow_label(8.22 + (cx_4l - 8.22) / 2.0, 2.09, "验证")

    # 几何碰撞自检
    overlaps = []
    for i in range(len(bboxes)):
        for j in range(i + 1, len(bboxes)):
            a, b = bboxes[i], bboxes[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 0.015 and oy > 0.015:
                overlaps.append((a[4], b[4], round(ox, 3), round(oy, 3)))
    # 标签框与卡片/紫条/图标的碰撞自检（标签框与标签框也不许重叠）
    all_chk = bboxes + lbl_boxes
    for i in range(len(bboxes), len(all_chk)):
        a = all_chk[i]
        for j in range(len(all_chk)):
            if i == j:
                continue
            b = all_chk[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 0.01 and oy > 0.01:
                overlaps.append(("label", a[4], b[4], round(ox, 3), round(oy, 3)))
    print("overlap count:", len(overlaps), overlaps[:8])
    assert not overlaps

    over_txt = []
    for kind, txt, nlines, pt, rw, rh, max_u in text_checks:
        if kind in ("item", "bar"):
            max_w_units = (rw - 0.05) * 72.0 / pt * 0.98
            if max_u > max_w_units:
                over_txt.append((txt, round(max_u, 2), round(max_w_units, 2)))
            need_h = nlines * pt * 1.15 / 72.0
            if need_h > rh - 0.02:
                over_txt.append((txt, "height", round(need_h, 3), round(rh, 3)))
        elif kind == "tab":
            max_u_tab = (rw - 0.08) * 72.0 / pt * 0.95
            if max_u > max_u_tab:
                over_txt.append((txt, "tab_len", round(max_u, 1), round(max_u_tab, 1)))
    print("text overflow count:", len(over_txt), over_txt)
    assert not over_txt

    doc.SaveAs(STEM + ".vsdx")
    ps.CellsU("PrintPageOrientation").ResultIU = 2
    pdf_raw = STEM + "_raw.pdf"
    doc.ExportAsFixedFormat(1, pdf_raw, 1, 0)
    doc.Close()
    doc = None
finally:
    try:
        if doc is not None:
            doc.Close()
    except Exception:
        pass
    app.Quit()

import pymupdf, pymupdf as pm
d = pymupdf.open(pdf_raw)
p0 = d[0]
xs0, ys0, xs1, ys1 = 1e9, 1e9, -1e9, -1e9
for it in p0.get_drawings():
    r = it["rect"]
    xs0, ys0, xs1, ys1 = min(xs0, r.x0), min(ys0, r.y0), max(xs1, r.x1), max(ys1, r.y1)
for b in p0.get_text("blocks"):
    xs0, ys0, xs1, ys1 = min(xs0, b[0]), min(ys0, b[1]), max(xs1, b[2]), max(ys1, b[3])
r = pm.Rect(max(0, xs0 - 5), max(0, ys0 - 5), min(p0.rect.x1, xs1 + 5), min(p0.rect.y1, ys1 + 5))
p0.set_cropbox(r)
out_pdf = STEM + ".pdf"
d.save(out_pdf)
d.close()
os.remove(pdf_raw)

d2 = pymupdf.open(out_pdf)
pg = d2[0]
pg.get_pixmap(dpi=600).save(os.path.join(OUT_DIR, "图1_方法总览_600dpi_20261223.png"))
pg.get_pixmap(dpi=160).save(os.path.join(OUT_DIR, "图1_方法总览_预览_20261223.png"))
print("saved PDF & PNG; inches:", round(pg.rect.width / 72, 2), "x", round(pg.rect.height / 72, 2))
