# -*- coding: utf-8 -*-
"""图 1 方法总览（英文版 v2）——按用户 5 点最小修改清单 + L0/L1/L2 共一个大虚线框。

硬约束：
  - 同级字号严格一致（Visio 原生 Char.Size 逐个回读校验）：
      顶部蓝条 12.5 / 所有竖签 11.5 / 所有横卡与紫条 11.0 / 箭头关系标签 9.5 / 数学公式标签 11 pt mathtext
  - 所有横卡（含数学公式卡与外框内行）宽度统一为 1.73 in，保证同级同宽同字号。
  - L0/L1/L2 在同一个大黑虚线框内（无小虚线套框），Axes 卡在框下方，仅 L2 → Aggregate → Axes。
  - 下标公式用 Matplotlib mathtext 渲染成 1200 dpi 透明 PNG 嵌入。
"""
import os

from PIL import ImageFont
import win32com.client as w

OUT_DIR = r"F:\期刊论文2\01_稿子\图表"
STEM = os.path.join(OUT_DIR, "Fig1_Method_Overview_20261223")
PW, PH = 11.20, 7.60
BLUE = (21, 122, 204)
PURPLE = (112, 48, 160)
PEACH = (249, 196, 153)
WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
LINK = (95, 108, 122)

PT_BAR_TOP = 12.5
PT_TAB = 11.5
PT_ITEM = 11.0
PT_PURP = 11.0
PT_LABEL = 9.5

LW_DASH_BOX = 2.0
LW_V_ARROW = 2.0
LW_H_FLOW = 2.4

# 横卡统一槽位：左移窄化竖签占用，使所有横卡等宽 1.79 in（同宽同 11.0 pt 字号）
TAB_PAD = 0.06
TAB_TH = 0.24
PILL_X1_OFF = 0.36
PILL_X2_OFF = 0.07
PILL_W = 2.22 - PILL_X1_OFF - PILL_X2_OFF  # 1.79


def mk_sub(text, words):
    ranges = []
    for w in words:
        b = text.index(w)
        ranges.append((b, b + len(w)))
    return ("SUB", text, ranges)


MATH_MAIN_REL = mk_sub("δmain & δrel", ["main", "rel"])
MATH_MDE80 = mk_sub("MDE80 tri-state", ["80"])


def rgb(c):
    return "RGB(%d,%d,%d)" % c


_ARIAL = r"C:\Windows\Fonts\arial.ttf"
_ARIAL_B = r"C:\Windows\Fonts\arialbd.ttf"


def text_width_pt(text, pt, bold):
    f = ImageFont.truetype(_ARIAL_B if bold else _ARIAL, int(round(pt * 10)))
    return max(f.getlength(seg) / 10.0 for seg in text.split("\n"))


app = w.DispatchEx("Visio.Application")
app.Visible = False
app.AlertResponse = 7
doc = None
page = None
font_id = None
bboxes = []
text_checks = []
lbl_boxes = []
shape_handles = []


def add_box_top(x1, ytop1, x2, ytop2, fill, line=WHITE, lpat=0, lweight_pt=0.8):
    sh = page.DrawRectangle(x1, PH - ytop2, x2, PH - ytop1)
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


def _set_font_all(sh):
    for cell_name in ("Char.Font", "Char.AsianFont", "Char.ComplexScriptFont"):
        try:
            sh.CellsU(cell_name).ResultIU = font_id
        except Exception:
            pass
    try:
        sh.CellsU("Char.FontScale").FormulaU = "100%"
    except Exception:
        pass


def style_text(sh, text, pt, bold, color, kind, ref_w, ref_h, rot=False, margin_lr_pt=1.0):
    sh.Text = text
    _set_font_all(sh)
    if rot:
        sh.CellsU("Angle").FormulaU = "90 deg"
    sh.CellsU("Char.Size").FormulaU = "%g pt" % pt
    sh.CellsU("Char.Color").FormulaU = rgb(color)
    sh.CellsU("Char.Style").ResultIU = 1 if bold else 0
    sh.CellsU("Para.HorzAlign").ResultIU = 1
    sh.CellsU("VerticalAlign").ResultIU = 1
    sh.CellsU("LeftMargin").FormulaU = "%g pt" % margin_lr_pt
    sh.CellsU("RightMargin").FormulaU = "%g pt" % margin_lr_pt
    sh.CellsU("TopMargin").FormulaU = "0.5 pt"
    sh.CellsU("BottomMargin").FormulaU = "0.5 pt"
    nlines = text.count("\n") + 1
    max_w_pt = text_width_pt(text, pt, bold)
    slot_len_pt = ref_w * 72.0 - 2.0 * margin_lr_pt
    text_checks.append((kind, text, nlines, pt, slot_len_pt, ref_h, max_w_pt))
    shape_handles.append((sh, pt, font_id))


def bar_top(x1, ytop1, x2, ytop2, text, fill):
    sh = add_box_top(x1, ytop1, x2, ytop2, fill, line=WHITE, lpat=0, lweight_pt=0.8)
    pt = PT_BAR_TOP if fill == BLUE else PT_PURP
    style_text(sh, text, pt, True, WHITE, "bar", x2 - x1, ytop2 - ytop1)
    bboxes.append((x1, PH - ytop2, x2, PH - ytop1, "bar"))


def vtab_top(x_center, ytop1, ytop2, thickness, text):
    inner_len = ytop2 - ytop1
    yc_top = (ytop1 + ytop2) / 2.0
    sh = add_box_top(x_center - inner_len / 2.0, yc_top - thickness / 2.0,
                     x_center + inner_len / 2.0, yc_top + thickness / 2.0, PEACH, line=WHITE, lweight_pt=0.8)
    style_text(sh, text, PT_TAB, True, BLACK, "tab", inner_len, thickness, rot=True, margin_lr_pt=1.5)
    bboxes.append((x_center - thickness / 2.0, PH - ytop2, x_center + thickness / 2.0, PH - ytop1, "tab"))


def _apply_subscripts(sh, ranges):
    ch = sh.Characters
    for b, e in ranges:
        ch.Begin = b
        ch.End = e
        ch.CharProps(4, 2)  # Char.Pos = 2（下标），Visio 原生矢量字自动按比例缩小并下沉


def _pill(x1, x2, ytop1, ytop2, text=None):
    sh = add_box_top(x1, ytop1, x2, ytop2, PEACH, line=WHITE, lpat=0, lweight_pt=0.8)
    bboxes.append((x1, PH - ytop2, x2, PH - ytop1, "item"))
    if isinstance(text, tuple) and text[0] == "SUB":
        _str = text[1]
        # 直接用 _str 测量单行宽（子标后实际更窄，按全字宽估仍极宽松），但 text_checks 记基字文本
        style_text(sh, _str, PT_ITEM, False, BLACK, "item", x2 - x1, ytop2 - ytop1, margin_lr_pt=1.0)
        _apply_subscripts(sh, text[2])
    elif text is not None:
        style_text(sh, text, PT_ITEM, False, BLACK, "item", x2 - x1, ytop2 - ytop1, margin_lr_pt=1.0)


def group_with_pills(x1, x2, ytop1, ytop2, tab_text, pills):
    add_box_top(x1, ytop1, x2, ytop2, None, line=BLACK, lpat=2, lweight_pt=LW_DASH_BOX)
    pad = 0.12
    inner_top = ytop1 + pad
    inner_bot = ytop2 - pad
    vtab_top(x1 + TAB_PAD + TAB_TH / 2.0, inner_top, inner_bot, TAB_TH, tab_text)
    ix1, ix2 = x1 + PILL_X1_OFF, x2 - PILL_X2_OFF
    n = len(pills)
    inner_gap = 0.14
    ih = (inner_bot - inner_top - (n - 1) * inner_gap) / n
    for i, item in enumerate(pills):
        py1 = inner_top + i * (ih + inner_gap)
        _pill(ix1, ix2, py1, py1 + ih, text=item)


def line_top(x1, yt1, x2, yt2, arrow_end=True, color=LINK, pt=LW_V_ARROW, arrow_size=2):
    ln = page.DrawLine(x1, PH - yt1, x2, PH - yt2)
    ln.CellsU("LineColor").FormulaU = rgb(color)
    ln.CellsU("LineWeight").FormulaU = "%g pt" % pt
    ln.CellsU("LinePattern").ResultIU = 1
    if arrow_end:
        ln.CellsU("EndArrow").ResultIU = 4
        ln.CellsU("EndArrowSize").ResultIU = arrow_size
    return ln


GRAY_ARROW_LEN = 0.27  # 所有栏内灰色竖箭头统一长度（英寸）


def gray_v_arrow(cx, box1_bot_top, box2_top_top):
    """在两个上下框之间的净空带正中画等长灰色竖箭头。"""
    ym = (box1_bot_top + box2_top_top) / 2.0
    return line_top(cx, ym - GRAY_ARROW_LEN / 2.0, cx, ym + GRAY_ARROW_LEN / 2.0,
                    arrow_end=True, color=LINK, pt=LW_V_ARROW, arrow_size=2)


def ortho_flow_top(pts, color=BLUE, pt=LW_H_FLOW, arrow_size=3):
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        line_top(x1, y1, x2, y2, arrow_end=(i == len(pts) - 2), color=color, pt=pt, arrow_size=arrow_size)


def flow_label(x_left, yc_top, w, text):
    h = 0.22
    sh = add_box_top(x_left, yc_top - h / 2.0, x_left + w, yc_top + h / 2.0, None, line=WHITE, lpat=0, lweight_pt=0.5)
    style_text(sh, text, PT_LABEL, True, (45, 60, 80), "flabel", w, h, margin_lr_pt=0.5)
    lbl_boxes.append((x_left, PH - (yc_top + h / 2.0), x_left + w, PH - (yc_top - h / 2.0), text))


try:
    doc = app.Documents.Add("")
    page = doc.Pages.Item(1)
    ps = page.PageSheet
    ps.CellsU("PageWidth").ResultIU = PW
    ps.CellsU("PageHeight").ResultIU = PH
    font_id = doc.Fonts.Item("Arial").ID

    margin = 0.32
    gutter = 0.56
    cw = (PW - 2 * margin - 3 * gutter) / 4.0  # 2.22
    xs = [margin + i * (cw + gutter) for i in range(4)]

    h_names = ["1. Corpus & Samples", "2. Three-Layer Metrics", "3. Increments & Bounds", "4. Validation & Audit"]
    for i, t in enumerate(h_names):
        x1 = xs[i]
        bar_top(x1, 0.26, x1 + cw, 0.86, t, BLUE)
        if i < 3:
            nx1 = xs[i + 1]
            line_top(x1 + cw + 0.08, 0.56, nx1 - 0.08, 0.56, arrow_end=True,
                     color=(90, 105, 125), pt=LW_H_FLOW, arrow_size=3)

    PURP_T, PURP_B = 6.66, 7.30
    purp_mid = (PURP_T + PURP_B) / 2.0  # 6.98

    # ① 列：删掉四个小图标，换成简洁来源文本框
    x1, x2 = xs[0], xs[0] + cw
    add_box_top(x1, 1.22, x2, 2.24, None, line=BLACK, lpat=2, lweight_pt=LW_DASH_BOX)
    src_w = PILL_W  # 1.73 in，与其他横卡同宽
    src_x1 = (x1 + x2) / 2.0 - src_w / 2.0
    _pill(src_x1, src_x1 + src_w, 1.41, 2.05, text="A-share PDFs +\nFinancial DB")
    gray_v_arrow((x1 + x2) / 2.0, 2.24, 2.68)
    flow_label((x1 + x2) / 2.0 + 0.10, 2.46, 0.80, "Process")

    group_with_pills(x1, x2, 2.68, 6.18, "Cleaning",
                     ["MD&A extraction", "≤9,000 chars/seg", "Evidence sentences", "Parse integrity", "5 controls + ln len"])
    gray_v_arrow((x1 + x2) / 2.0, 6.18, PURP_T)
    flow_label((x1 + x2) / 2.0 + 0.10, 6.42, 0.80, "Output")
    bar_top(x1, PURP_T, x2, PURP_B, "Matched sample & controls", PURPLE)

    # ② 列：L0/L1/L2 共一个大黑虚线框（不套小虚线框），下方 Axes 卡
    x1_2, x2_2 = xs[1], xs[1] + cw
    add_box_top(x1_2, 1.22, x2_2, 4.89, None, line=BLACK, lpat=2, lweight_pt=LW_DASH_BOX)
    l_rows = [
        ("L0", ["19 candidate dims", "Entropy composite", "RDI benchmark"], 1.32, 2.37),
        ("L1", ["jieba segment", "Innovation lexicon", "Term frequency"], 2.53, 3.58),
        ("L2", ["Qwen + Gemma", "v2 prompt (T = 0)", "F1–F7 & evidence"], 3.74, 4.79),
    ]
    for tab, pills, ry1, ry2 in l_rows:
        vtab_top(x1_2 + TAB_PAD + TAB_TH / 2.0, ry1 + 0.04, ry2 - 0.04, TAB_TH, tab)
        ix1, ix2 = x1_2 + PILL_X1_OFF, x2_2 - PILL_X2_OFF
        p_top, p_bot = ry1 + 0.04, ry2 - 0.04
        igap = 0.05
        ih_p = (p_bot - p_top - 2 * igap) / 3.0
        for j, ptxt in enumerate(pills):
            py1 = p_top + j * (ih_p + igap)
            _pill(ix1, ix2, py1, py1 + ih_p, text=ptxt)

    # Axes 卡（带自身竖签与黑虚线框）
    ax_y1, ax_y2 = 5.25, 6.28
    add_box_top(x1_2, ax_y1, x2_2, ax_y2, None, line=BLACK, lpat=2, lweight_pt=LW_DASH_BOX)
    vtab_top(x1_2 + TAB_PAD + TAB_TH / 2.0, ax_y1 + 0.10, ax_y2 - 0.10, TAB_TH, "Axes")
    ax_pills = ["Within-year z", "Equal-weight axes", "Composite score"]
    ih_ax = (ax_y2 - ax_y1 - 0.20 - 2 * 0.075) / 3.0
    for j, ptxt in enumerate(ax_pills):
        py1 = ax_y1 + 0.10 + j * (ih_ax + 0.075)
        _pill(x1_2 + PILL_X1_OFF, x2_2 - PILL_X2_OFF, py1, py1 + ih_ax, text=ptxt)

    # 大虚线框底边与 Axes 卡顶边之间的净空带内画短箭头（不碰、不穿两条虚线）
    gray_v_arrow((x1_2 + x2_2) / 2.0, 4.89, ax_y1)
    flow_label((x1_2 + x2_2) / 2.0 + 0.10, 5.07, 0.80, "Aggregate")
    gray_v_arrow((x1_2 + x2_2) / 2.0, ax_y2, PURP_T)
    flow_label((x1_2 + x2_2) / 2.0 + 0.10, 6.47, 0.80, "Output")
    bar_top(x1_2, PURP_T, x2_2, PURP_B, "info/risk/digital axes", PURPLE)

    # ③ 列
    x1, x2 = xs[2], xs[2] + cw
    group_with_pills(x1, x2, 1.22, 3.56, "Frame",
                     ["Pooled OLS", "Firm-clustered Wald", "Parallel vs. composite"])
    gray_v_arrow((x1 + x2) / 2.0, 3.56, 3.96)
    group_with_pills(x1, x2, 3.96, 6.18, "Bounds",
                     [MATH_MAIN_REL, "1,000× cluster bootstrap", MATH_MDE80])
    gray_v_arrow((x1 + x2) / 2.0, 6.18, PURP_T)
    flow_label((x1 + x2) / 2.0 + 0.10, 6.42, 0.80, "Output")
    bar_top(x1, PURP_T, x2, PURP_B, "Tri-state & ΔR² upper bound", PURPLE)

    # ④ 列（OOS & Credit ΔAUC 与 Governance & audit role 两张等高紫条）
    x1, x2 = xs[3], xs[3] + cw
    group_with_pills(x1, x2, 1.22, 3.42, "OOS", ["Rolling t→t+1", "Train-window z check", "DM & BH"])
    gray_v_arrow((x1 + x2) / 2.0, 3.42, 3.80)
    flow_label((x1 + x2) / 2.0 + 0.10, 3.61, 0.80, "Verify")
    group_with_pills(x1, x2, 3.80, 5.94, "Audit", ["Human α gates", "Cross-model & human ρ", "A1–A6 protocol"])
    gray_v_arrow((x1 + x2) / 2.0, 5.94, 6.26)
    flow_label((x1 + x2) / 2.0 + 0.10, 6.10, 0.80, "Output")
    bar_top(x1, 6.26, x2, 6.73, "OOS & Credit ΔAUC", PURPLE)
    bar_top(x1, 6.83, x2, 7.30, "Governance & audit role", PURPLE)

    # ---- 跨栏与汇总数据流向（恢复完整蓝线；无焊点圆球）----
    l0_mid = (1.32 + 2.37) / 2.0      # 1.845
    l1_mid = (2.53 + 3.58) / 2.0      # 3.055
    l2_mid = (3.74 + 4.79) / 2.0      # 4.265
    ax_mid = (ax_y1 + ax_y2) / 2.0    # 5.765

    # 左上 Input 短蓝箭头
    line_top(xs[0] + cw, 1.73, x1_2 - 0.01, 1.73, arrow_end=True, color=BLUE, pt=LW_H_FLOW, arrow_size=3)
    flow_label((xs[0] + cw + x1_2) / 2.0 - 0.25, 1.50, 0.50, "Input")

    # 左缝：① 紫条 → 竖干线 → L1、L2 支箭头
    tx1 = (xs[0] + cw + x1_2) / 2.0
    line_top(xs[0] + cw, purp_mid, tx1, purp_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(tx1, purp_mid, tx1, l1_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(tx1, l1_mid, x1_2 - 0.01, l1_mid, arrow_end=True, color=BLUE, pt=LW_H_FLOW, arrow_size=3)
    line_top(tx1, l2_mid, x1_2 - 0.01, l2_mid, arrow_end=True, color=BLUE, pt=LW_H_FLOW, arrow_size=3)

    # 右缝：L0、L1、Axes 三条横向支线共同汇入连续竖向汇总线，再由单一箭头进入 Frame
    coll_x = (x2_2 + xs[2]) / 2.0
    line_top(x2_2, l0_mid, coll_x, l0_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(x2_2, l1_mid, coll_x, l1_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(x2_2, ax_mid, coll_x, ax_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(coll_x, l0_mid, coll_x, ax_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(coll_x, 2.39, xs[2] - 0.01, 2.39, arrow_end=True, color=BLUE, pt=LW_H_FLOW, arrow_size=3)

    # 4) ③ 底部紫条 → 缝隙正中竖线（左右距均 0.28 in，Verify 标签居中嵌于竖线断口）→ ④ OOS
    vx3 = (xs[2] + cw + xs[3]) / 2.0  # (8.10+8.66)/2 = 8.38
    assert abs((vx3 - (xs[2] + cw)) - (xs[3] - vx3)) < 1e-9
    lbl_yc = 2.78
    line_top(xs[2] + cw, purp_mid, vx3, purp_mid, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(vx3, purp_mid, vx3, lbl_yc + 0.12, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(vx3, lbl_yc - 0.12, vx3, 2.32, arrow_end=False, color=BLUE, pt=LW_H_FLOW)
    line_top(vx3, 2.32, xs[3] - 0.01, 2.32, arrow_end=True, color=BLUE, pt=LW_H_FLOW, arrow_size=3)
    flow_label(vx3 - 0.25, lbl_yc, 0.50, "Verify")

    # ---- 几何与字号自检 ----
    overlaps = []
    for i in range(len(bboxes)):
        for j in range(i + 1, len(bboxes)):
            a, b = bboxes[i], bboxes[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 0.015 and oy > 0.015:
                overlaps.append((a[4], b[4], round(ox, 3), round(oy, 3)))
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
    for kind, txt, nlines, pt, slot_len_pt, rh, max_w_pt in text_checks:
        slack = slot_len_pt - max_w_pt
        if slack < 3.5:
            over_txt.append((txt, "width_slack_pt", round(slack, 2)))
        if kind != "tab":
            need_h = nlines * pt * 1.15 / 72.0
            if need_h > rh - 0.015:
                over_txt.append((txt, "height", round(need_h, 3), round(rh, 3)))
    print("text overflow count:", len(over_txt), over_txt)
    assert not over_txt


    by_pt_got = {}
    for sh, pt_exp, fid in shape_handles:
        got_pt = sh.CellsU("Char.Size").ResultIU * 72.0
        assert abs(got_pt - pt_exp) < 1e-3, ("Visio 字号与设定不符", got_pt, pt_exp)
        assert sh.CellsU("Char.Font").ResultIU == fid
        by_pt_got.setdefault(pt_exp, []).append(round(got_pt, 4))
    print("Visio native Char.Size check PASSED (pt -> count):",
          {k: len(v) for k, v in sorted(by_pt_got.items())})

    doc.SaveAs(STEM + ".vsdx")
    ps.CellsU("PrintPageOrientation").ResultIU = 2
    pdf_raw = STEM + "_raw.pdf"
    if os.path.exists(pdf_raw):
        os.remove(pdf_raw)
    doc.ExportAsFixedFormat(1, pdf_raw, 1, 0)
    assert os.path.exists(pdf_raw) and os.path.getsize(pdf_raw) > 1000, "PDF 导出失败"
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
if os.path.exists(out_pdf):
    os.remove(out_pdf)
d.save(out_pdf)
d.close()
os.remove(pdf_raw)

d2 = pymupdf.open(out_pdf)
pg = d2[0]
spans = []
for b in pg.get_text("dict")["blocks"]:
    if b.get("type") != 0:
        continue
    for l in b["lines"]:
        for s in l["spans"]:
            if s["text"].strip():
                spans.append(s)
exp_spans = sum(c[2] for c in text_checks)
n_lines = 0
for b in pg.get_text("dict")["blocks"]:
    if b.get("type") != 0:
        continue
    for l in b["lines"]:
        if any(s["text"].strip() for s in l["spans"]):
            n_lines += 1
print("PDF non-empty text lines:", n_lines, "expected line count:", exp_spans)
assert n_lines == exp_spans, ("有非预期换行", n_lines, exp_spans)
fonts_used = sorted(set(s["font"] for s in spans))
print("PDF fonts used:", fonts_used)
assert set(fonts_used) <= {"Arial", "Arial,Bold"}, ("出现非 Arial 回退字体", fonts_used)
n_img = len(pg.get_image_info())
print("PDF embedded raster images (expect 0 = pure vector):", n_img)
assert n_img == 0, "不应有栅格位图，全部为矢量"

# 灰色竖箭头长度一致性硬自检（颜色 LINK = (95,108,122) -> RGB 比例 0.3725,0.4235,0.4784）
gray_lens = []
spt_scale = pg.mediabox.height / 7.60 if False else (72.0 * (770.32 / 72.0)) / 7.60
# 直接用 PDF mediabox 与原图英寸换算：横向 mediabox.width 对应 PW=11.20 in
in_per_pt = 11.20 / pg.mediabox.width
for it in pg.get_drawings():
    c = it.get("color")
    if c and abs(c[0] - 95 / 255.0) < 0.01 and abs(c[1] - 108 / 255.0) < 0.01 and abs(c[2] - 122 / 255.0) < 0.01:
        r = it["rect"]
        if r.height > 5 and r.width < 2.0:  # 竖线
            gray_lens.append(round(r.height * in_per_pt, 4))
print("gray vertical segments count:", len(gray_lens), "lengths(in):", sorted(set(gray_lens)))
assert len(gray_lens) == 8, ("灰色竖线应为 8 根", gray_lens)
assert max(gray_lens) - min(gray_lens) < 0.003, ("灰色竖线长度不一致", gray_lens)

pg.get_pixmap(dpi=600).save(os.path.join(OUT_DIR, "Fig1_Method_Overview_600dpi_20261223.png"))
pg.get_pixmap(dpi=170).save(os.path.join(OUT_DIR, "Fig1_Method_Overview_preview_20261223.png"))
print("saved EN v2 PDF & PNG; inches:", round(pg.rect.width / 72, 2), "x", round(pg.rect.height / 72, 2))
