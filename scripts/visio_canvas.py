# -*- coding: utf-8 -*-
"""
Visio 学术图表绘图框架（基于 pywin32 COM 自动化，Visio 2013+ 可用）

用法示例：
    from visio_canvas import VisioCanvas, NAVY, BLUE, RED

    v = VisioCanvas(16, 11, font="Segoe UI")
    v.title("My Figure", 20)
    v.module(1.0, 8.0, 3.0, 9.0, "Module A", "details", icon="gear")
    v.arrow(3.0, 8.5, 4.0, 8.5)
    v.diamond(5.0, 8.5, 0.5, 0.6, RED)
    v.save(r"D:\\out.vsdx")

坐标单位统一为英寸，页面默认 16 x 11。
"""

import os
import urllib.request

import win32com.client as win32

# ---------------------------------------------------------------------------
# 颜色常量（学术风配色）
# ---------------------------------------------------------------------------
NAVY     = (31, 56, 100)
BLUE     = (46, 117, 182)
LBLUE    = (222, 235, 247)
ORANGE   = (237, 125, 49)
ORANGE_D = (197, 90, 17)
GRAY     = (127, 127, 127)
DGRAY    = (89, 89, 89)
RED      = (192, 0, 0)
RED_D    = (160, 32, 32)
GREEN    = (84, 130, 53)
GREEN_D  = (60, 100, 40)
PURPLE   = (112, 48, 160)
CREAM    = (255, 242, 229)
CBORD    = (230, 180, 130)
WHITE    = (255, 255, 255)

# icons8 图标映射（AI 生成图标的备选下载源）
I8 = "https://img.icons8.com/fluency/96/%s.png"
ICON_NAMES = {
    "gear": "settings", "slider": "horizontal-settings-mixer",
    "barchart": "bar-chart", "calendar": "calendar", "page": "document",
    "clipboard": "clipboard", "picture": "picture",
    "speech": "speech-bubble", "brain": "brain", "chartup": "graph",
    "search": "search", "cabinet": "filing-cabinet", "curl": "scroll",
    "shield": "shield", "check": "checkmark", "warning": "high-risk",
    "chartdown": "low-price", "server": "server", "database": "database",
}


class VisioCanvas(object):
    """封装 Visio COM 自动化，提供学术图表常用绘图原语。"""

    # 颜色常量直接挂到实例，便于书写
    NAVY, BLUE, LBLUE = NAVY, BLUE, LBLUE
    ORANGE, ORANGE_D = ORANGE, ORANGE_D
    GRAY, DGRAY = GRAY, DGRAY
    RED, RED_D = RED, RED_D
    GREEN, GREEN_D = GREEN, GREEN_D
    PURPLE = PURPLE
    CREAM, CBORD = CREAM, CBORD
    WHITE = WHITE

    def __init__(self, page_w=16.0, page_h=11.0, font="Segoe UI",
                 visible=True, icon_dir=None):
        # DispatchEx 起独立实例：已有实例停在激活/恢复模态框时，Dispatch
        # 会附身上去并卡死对象模型（Documents 取不到）
        self.app = win32.DispatchEx("Visio.Application")
        try:
            self.app.Visible = bool(visible)
        except Exception:
            # 已有实例停在模态框（激活/恢复提示）时 Visible 不可写，忽略即可
            pass
        try:
            self.app.AlertResponse = 7  # 自动确认弹窗
        except Exception:
            pass
        # 关闭已打开的文档，避免 SaveAs 冲突
        for i in range(self.app.Documents.Count, 0, -1):
            try:
                d = self.app.Documents.Item(i)
                d.Saved = True
                d.Close()
            except Exception:
                pass
        self.doc = self.app.Documents.Add("")
        self.page = self.app.ActivePage
        ps = self.page.PageSheet
        ps.CellsU("PageWidth").FormulaU = "%g in" % page_w
        ps.CellsU("PageHeight").FormulaU = "%g in" % page_h
        self.page_w, self.page_h = page_w, page_h

        # 字体 ID
        self._font_id = 0
        try:
            self._font_id = self.doc.Fonts.Item(font).ID
        except Exception:
            self._font_id = 0

        # 图标目录：默认脚本同级 icons/，其次 assets/icons/
        self.icon_dir = icon_dir
        if not self.icon_dir:
            here = os.path.dirname(os.path.abspath(__file__))
            for cand in (os.path.join(here, "icons"),
                         os.path.join(here, "..", "assets", "icons")):
                if os.path.isdir(cand):
                    self.icon_dir = os.path.abspath(cand)
                    break
        if not self.icon_dir:
            self.icon_dir = os.path.join(here, "icons")
            os.makedirs(self.icon_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # 基础工具
    # ------------------------------------------------------------------
    @staticmethod
    def rgb(c):
        return "RGB(%d,%d,%d)" % c

    def _noshadow(self, s):
        try:
            s.CellsU("ShapeShdwType").FormulaU = "0"
        except Exception:
            pass

    def style_line(self, s, color=None, weight="1 pt", pattern=1,
                   arrow=False, rounding=None):
        if color is not None:
            s.CellsU("LineColor").FormulaU = self.rgb(color)
        if weight:
            s.CellsU("LineWeight").FormulaU = weight
        s.CellsU("LinePattern").FormulaU = str(pattern)
        if arrow:
            s.CellsU("EndArrow").FormulaU = "13"
        if rounding is not None:
            s.CellsU("Rounding").FormulaU = rounding
        self._noshadow(s)
        return s

    def style_fill(self, s, color=None):
        if color is None:
            s.CellsU("FillPattern").FormulaU = "0"
        else:
            s.CellsU("FillPattern").FormulaU = "1"
            s.CellsU("FillForegnd").FormulaU = self.rgb(color)
        return s

    def set_text(self, s, text, size=7, bold=False, color=(64, 64, 64), align=1):
        s.Text = text
        if self._font_id:
            s.CellsU("Char.Font").FormulaU = str(self._font_id)
            # Char.Font 只管拉丁字母；CJK 走 AsianFont，不设的话 PDF 导出会用
            # 宋体替换中文，且宋体无粗体会被阅读器重印成重影。
            s.CellsU("Char.AsianFont").FormulaU = str(self._font_id)
        s.CellsU("Char.Size").FormulaU = "%g pt" % size
        s.CellsU("Char.Color").FormulaU = self.rgb(color)
        s.CellsU("Char.Style").FormulaU = "1" if bold else "0"
        s.CellsU("Para.HorzAlign").FormulaU = str(align)
        for m in ("LeftMargin", "RightMargin", "TopMargin", "BottomMargin"):
            s.CellsU(m).FormulaU = "0.02 in"
        return s

    # ------------------------------------------------------------------
    # 绘图原语
    # ------------------------------------------------------------------
    def text(self, x1, y1, x2, y2, text, size=7, bold=False,
             color=(64, 64, 64), align=1):
        s = self.page.DrawRectangle(x1, y1, x2, y2)
        self.style_line(s, pattern=0)
        self.style_fill(s, None)
        self.set_text(s, text, size, bold, color, align)
        return s

    def title(self, text, size=20, x=0.5, w=None, y=None):
        # 默认值按当前页尺寸算：16x11 页面上等价于 old 的 w=15.0 / y=10.42
        if w is None:
            w = self.page_w - 2.0 * x
        if y is None:
            y = self.page_h - 0.58
        return self.text(x, y, x + w, y + 0.5, text, size, True, NAVY)

    def rect(self, x1, y1, x2, y2, fill=None, line=GRAY, weight="1 pt",
             dashed=False, rounding=None):
        s = self.page.DrawRectangle(x1, y1, x2, y2)
        self.style_fill(s, fill)
        self.style_line(s, line, weight, 2 if dashed else 1, rounding=rounding)
        return s

    def module(self, x1, y1, x2, y2, title, detail="", fill=WHITE, line=BLUE,
               dashed=False, rounded="0.06 in", tcolor=NAVY, dcolor=DGRAY,
               tsize=8.5, dsize=7, icon=None, icon_size=None, icon_side="top"):
        """圆角矩形模块。icon 可为名字/路径/列表；icon_side: top|left。
        detail 为空时图标+标题整体垂直居中。"""
        b = self.rect(x1, y1, x2, y2, fill, line, "1 pt", dashed, rounded)
        h = y2 - y1
        cy = (y1 + y2) / 2.0
        icons = [icon] if isinstance(icon, str) else (icon or [])

        if icons and icon_side == "left":
            ih = icon_size or min(0.42, h * 0.48)
            th = 0.30 if "\n" in title else 0.22
            tx = x1 + 0.12 + ih
            if len(icons) > 1:
                # 多个图标在左侧纵向均分
                n = len(icons)
                step = min(ih + 0.06, (h - 0.06) / n)
                y0 = cy + (n - 1) * step / 2.0
                for i, nm in enumerate(icons):
                    self.icon(nm, x1 + 0.10 + ih / 2.0, y0 - i * step, ih)
            elif detail:
                self.icon(icons[0], x1 + 0.10 + ih / 2.0, cy + 0.08, ih)
            else:
                self.icon(icons[0], x1 + 0.10 + ih / 2.0, cy, ih)
            if detail:
                self.text(tx, cy - 0.02, x2 - 0.03, cy + 0.02 + th,
                          title, tsize, True, tcolor, align=0)
                self.text(tx, y1 + 0.03, x2 - 0.03, cy - 0.06,
                          detail, dsize, False, dcolor, align=0)
            else:
                self.text(tx, cy - th / 2.0, x2 - 0.03, cy + th / 2.0,
                          title, tsize, True, tcolor, align=0)
            return b

        th = 0.38 if "\n" in title else 0.22
        if icons:
            ih = icon_size or min(0.3, h * 0.3)
            n = len(icons)
            gap = ih + 0.06
            total = gap * (n - 1) + ih
            cx0 = (x1 + x2) / 2.0 - total / 2.0 + ih / 2.0
            if detail:
                top = y2 - 0.03
                for i, nm in enumerate(icons):
                    self.icon(nm, cx0 + i * gap, top - ih / 2.0, ih)
                top -= ih + 0.02
                self.text(x1 + 0.03, top - th, x2 - 0.03, top,
                          title, tsize, True, tcolor)
                self.text(x1 + 0.04, y1 + 0.02, x2 - 0.04, top - th - 0.01,
                          detail, dsize, False, dcolor)
            else:
                gtop = cy + (ih + 0.04 + th) / 2.0
                for i, nm in enumerate(icons):
                    self.icon(nm, cx0 + i * gap, gtop - ih / 2.0, ih)
                ttop = gtop - ih - 0.04
                self.text(x1 + 0.03, ttop - th, x2 - 0.03, ttop,
                          title, tsize, True, tcolor)
        else:
            if detail:
                top = y2 - 0.03
                self.text(x1 + 0.03, top - th, x2 - 0.03, top,
                          title, tsize, True, tcolor)
                self.text(x1 + 0.04, y1 + 0.02, x2 - 0.04, top - th - 0.01,
                          detail, dsize, False, dcolor)
            else:
                self.text(x1 + 0.03, cy - th / 2.0, x2 - 0.03, cy + th / 2.0,
                          title, tsize, True, tcolor)
        return b

    def diamond(self, cx, cy, hw, hh, line=RED, fill=WHITE, weight="1.5 pt"):
        pts = [cx, cy + hh, cx + hw, cy, cx, cy - hh, cx - hw, cy, cx, cy + hh]
        s = self.page.DrawPolyline(pts, 0)
        self.style_fill(s, fill)
        self.style_line(s, line, weight)
        return s

    def hexagon(self, cx, cy, w, h, line=ORANGE, fill=WHITE, weight="1.5 pt"):
        pts = [cx - w / 2, cy, cx - w / 4, cy + h / 2, cx + w / 4, cy + h / 2,
               cx + w / 2, cy, cx + w / 4, cy - h / 2, cx - w / 4, cy - h / 2,
               cx - w / 2, cy]
        s = self.page.DrawPolyline(pts, 0)
        self.style_fill(s, fill)
        self.style_line(s, line, weight)
        return s

    def arrow(self, x1, y1, x2, y2, color=BLUE, weight="1.25 pt",
              pattern=1, head=True):
        s = self.page.DrawLine(x1, y1, x2, y2)
        self.style_line(s, color, weight, pattern, arrow=head)
        return s

    def elbow(self, pts, color=BLUE, weight="1.25 pt", pattern=1, head=True):
        """折线。pts 为 [(x,y), ...]"""
        arr = []
        for x, y in pts:
            arr.extend([float(x), float(y)])
        try:
            s = self.page.DrawPolyline(arr, 8)  # visPolyline1D
            self.style_line(s, color, weight, pattern, arrow=head)
            return s
        except Exception:
            for i in range(len(pts) - 1):
                self.arrow(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                           color, weight, pattern, head=(i == len(pts) - 2))

    def cylinder(self, cx, ybot, w, h, title="", detail="", tsize=8):
        """数据库圆柱体（多形状组合，标题写在内部）"""
        eh = 0.26
        b = self.page.DrawOval(cx - w / 2, ybot, cx + w / 2, ybot + eh)
        self.style_fill(b, WHITE); self.style_line(b, DGRAY, "1 pt")
        r = self.page.DrawRectangle(cx - w / 2, ybot + eh / 2, cx + w / 2, ybot + h - eh / 2)
        self.style_fill(r, WHITE); self.style_line(r, pattern=0)
        t = self.page.DrawOval(cx - w / 2, ybot + h - eh, cx + w / 2, ybot + h)
        self.style_fill(t, WHITE); self.style_line(t, DGRAY, "1 pt")
        l1 = self.page.DrawLine(cx - w / 2, ybot + eh / 2, cx - w / 2, ybot + h - eh / 2)
        self.style_line(l1, DGRAY, "1 pt")
        l2 = self.page.DrawLine(cx + w / 2, ybot + eh / 2, cx + w / 2, ybot + h - eh / 2)
        self.style_line(l2, DGRAY, "1 pt")
        try:
            win = self.app.ActiveWindow
            win.DeselectAll()
            for s in (b, r, t, l1, l2):
                win.Select(s, 2)
            g = win.Selection.Group()
            if title or detail:
                self.set_text(g, (title + "\n" + detail).strip(), tsize, True, NAVY)
            return g
        except Exception:
            self.text(cx - w / 2, ybot + 0.08, cx + w / 2, ybot + h - 0.28,
                      (title + "\n" + detail).strip(), tsize, True, NAVY)
            return None

    # ------------------------------------------------------------------
    # 图标
    # ------------------------------------------------------------------
    def icon(self, name_or_path, cx, cy, size):
        """按中心点 (cx, cy) 插入图标。name 查图标目录，也接受绝对路径。
        size 为长边尺寸，短边按原图宽高比缩放，避免非方形图标被压扁。"""
        p = self._resolve_icon(name_or_path)
        if not p:
            return None
        try:
            shp = self.page.Import(p)
        except Exception as e:
            raise RuntimeError("导入图标失败: %s (%s)" % (p, e))
        w_in = h_in = float(size)
        try:
            from PIL import Image
            with Image.open(p) as im:
                iw, ih = im.size
            if iw and ih and iw != ih:
                if iw > ih:
                    h_in = size * ih / float(iw)
                else:
                    w_in = size * iw / float(ih)
        except Exception:
            pass  # 没有 PIL 或读不出尺寸时退回方形
        shp.CellsU("Width").FormulaU = "%g in" % w_in
        shp.CellsU("Height").FormulaU = "%g in" % h_in
        shp.CellsU("PinX").FormulaU = "%g in" % cx
        shp.CellsU("PinY").FormulaU = "%g in" % cy
        return shp

    def _resolve_icon(self, name_or_path):
        if not name_or_path:
            return None
        p = str(name_or_path)
        # 绝对路径直接用；相对路径依次按 当前工作目录、icon_dir、
        # icon_dir 上级（assets/）、skill 根目录 解析
        if os.path.isabs(p):
            cands = [p]
        else:
            icon_parent = os.path.dirname(self.icon_dir)
            cands = [os.path.abspath(p),
                     os.path.join(self.icon_dir, p),
                     os.path.join(icon_parent, p),
                     os.path.join(os.path.dirname(icon_parent), p)]
        # 名字已带图片后缀时不再追加 .png
        has_ext = os.path.splitext(p)[1].lower() in (
            ".png", ".jpg", ".jpeg", ".webp", ".svg", ".emf", ".wmf", ".gif", ".bmp")
        if not has_ext:
            cands.append(os.path.join(self.icon_dir, p + ".png"))
        for c in cands:
            if os.path.exists(c):
                return c
        # 尝试从 icons8 下载（仅对不带后缀、不带路径的纯名字）
        base = os.path.basename(p)
        if not has_ext and "/" not in p and "\\" not in p and base in ICON_NAMES:
            target = os.path.join(self.icon_dir, base + ".png")
            try:
                req = urllib.request.Request(I8 % ICON_NAMES[base],
                                             headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r, open(target, "wb") as f:
                    f.write(r.read())
                if os.path.exists(target):
                    return target
            except Exception:
                pass
        return None

    # ------------------------------------------------------------------
    # 收尾
    # ------------------------------------------------------------------
    def save(self, path):
        path = os.path.abspath(path)
        parent = os.path.dirname(path)
        if parent and not os.path.isdir(parent):
            raise IOError("保存目录不存在: %s" % parent)
        try:
            self.doc.SaveAs(path)
        except Exception as e:
            raise RuntimeError(
                "保存失败: %s —— 若文件被 Visio 预览占用，"
                "请先关闭 scripts/export_preview.py 遗留的实例 (%s)" % (path, e))
        print("saved:", path, "shapes:", self.page.Shapes.Count)
        return path

    def close(self, quit_app=True):
        """关闭当前文档；quit_app=True 时同时退出 Visio 实例，避免进程泄漏。"""
        try:
            self.doc.Saved = True
            self.doc.Close()
        except Exception:
            pass
        if quit_app:
            try:
                self.app.Quit()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
