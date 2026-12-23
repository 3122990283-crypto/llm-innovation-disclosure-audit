# -*- coding: utf-8 -*-
"""把 .vsdx 导出为「紧边」矢量 PDF 与预览 PNG。

背景：Visio 的 ExportAsFixedFormat 按打印纸张输出；当绘图页小于纸张时，PDF 页会带
一圈空白边，页宽页高也不等于绘图尺寸。本脚本先按纸张导出，再按内容外接框裁回绘图尺寸。
"""
import os
import sys

import fitz  # PyMuPDF
import win32com.client as win32

MARGIN_PT = 3.0   # 内容外接框外留 3 pt 白边（约 0.04 in）


def export(vsdx, out_prefix=None, crop=True):
    vsdx = os.path.abspath(vsdx)
    prefix = out_prefix or os.path.splitext(vsdx)[0]
    pdf_raw = prefix + "._raw.pdf"
    pdf = prefix + ".pdf"
    png = prefix + "_预览.png"

    app = win32.DispatchEx("Visio.Application")
    app.Visible = True
    try:
        app.AlertResponse = 7
    except Exception:
        pass
    doc = None
    opened_here = False
    for i in range(1, app.Documents.Count + 1):
        d = app.Documents.Item(i)
        try:
            if os.path.normcase(d.FullName) == os.path.normcase(vsdx):
                doc = d
                break
        except Exception:
            pass
    if doc is None:
        doc = app.Documents.Open(vsdx)
        opened_here = True

    try:
        if os.path.exists(pdf_raw):
            os.remove(pdf_raw)
        doc.ExportAsFixedFormat(1, pdf_raw, 1, 0)
        ok = os.path.exists(pdf_raw)
    finally:
        if opened_here:
            try:
                doc.Saved = True
                doc.Close()
            except Exception:
                pass
        try:
            app.Quit()
        except Exception:
            pass
    if not ok:
        raise RuntimeError("PDF 导出失败")

    d = fitz.open(pdf_raw)
    page = d[0]
    if crop:
        xs0, ys0, xs1, ys1 = [], [], [], []
        for dr in page.get_drawings():
            r = dr["rect"]
            if r.is_empty or r.width == 0 and r.height == 0:
                continue
            xs0.append(r.x0); ys0.append(r.y0); xs1.append(r.x1); ys1.append(r.y1)
        for b in page.get_text("blocks"):
            xs0.append(b[0]); ys0.append(b[1]); xs1.append(b[2]); ys1.append(b[3])
        x0 = max(0, min(xs0) - MARGIN_PT)
        y0 = max(0, min(ys0) - MARGIN_PT)
        x1 = min(page.rect.x1, max(xs1) + MARGIN_PT)
        y1 = min(page.rect.y1, max(ys1) + MARGIN_PT)
        page.set_cropbox(fitz.Rect(x0, y0, x1, y1))
    d.save(pdf, garbage=4, deflate=True)
    d.close()
    os.remove(pdf_raw)

    d = fitz.open(pdf)
    pix = d[0].get_pixmap(matrix=fitz.Matrix(2.2, 2.2))
    pix.save(png)
    w_pt, h_pt = d[0].rect.width, d[0].rect.height
    d.close()
    print("cropped page (in): %.3f x %.3f  ratio=%.3f" % (w_pt / 72, h_pt / 72, (w_pt / h_pt)))
    print("saved:", pdf, png)
    return pdf, png


if __name__ == "__main__":
    export(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
