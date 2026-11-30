"""PDF รายงาน: ตาราง (หัวกระดาษมีโลโก้ + ชื่อ) · timing diagram ของค่าตอนรัน · ภาพ ladder ทั้งโปรแกรม."""
from __future__ import annotations

import html
import time
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPoint, QPointF, QRect, QRectF, Qt, QUrl
from PySide6.QtGui import (QColor, QFont, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QRegion,
                           QTextDocument)

from .. import APP_TAGLINE, APP_TITLE, __version__, paths
from ..i18n import tr

LOGO = "logiq-logo"
INK, DIM, LINE = "#1d2430", "#5b6676", "#c4ccd6"


def _writer(path, landscape=False) -> QPdfWriter:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    w = QPdfWriter(str(path))
    w.setPageSize(QPageSize(QPageSize.A4))
    w.setPageOrientation(QPageLayout.Landscape if landscape else QPageLayout.Portrait)
    w.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Millimeter)
    w.setResolution(120)
    w.setTitle(APP_TITLE)
    w.setCreator(f"{APP_TITLE} {__version__}")
    return w


def _header_html(title: str, subtitle: str = "") -> str:
    when = time.strftime("%Y-%m-%d %H:%M")
    return (f'<table width="100%" style="border-bottom:2px solid #1F8FD6;"><tr>'
            f'<td><img src="{LOGO}" height="34"></td>'
            f'<td align="right" style="color:{DIM};font-size:8pt;">{html.escape(APP_TITLE)} · {APP_TAGLINE} {__version__}<br>{when}</td>'
            f'</tr></table><h2 style="color:#12324d;margin:6px 0 2px;">{html.escape(title)}</h2>'
            + (f'<p style="color:{DIM};margin:0 0 6px;">{html.escape(subtitle)}</p>' if subtitle else ""))


def table_html(head, rows, notes=()) -> str:
    th = "".join(f'<th style="background:#212830;color:#fff;padding:4px;">{html.escape(str(h))}</th>' for h in head)
    body = []
    for i, r in enumerate(rows):
        bg = "#f3f6fa" if i % 2 else "#ffffff"
        tds = "".join(f'<td style="padding:3px 5px;">{html.escape(str(v)).replace(chr(10), "<br>")}</td>' for v in r)
        body.append(f'<tr style="background:{bg};">{tds}</tr>')
    extra = "".join(f'<p style="margin:2px 0;">{html.escape(n)}</p>' for n in notes)
    return (extra + f'<table width="100%" border="1" cellspacing="0" style="border-color:{LINE};border-collapse:collapse;'
            f'font-size:8.5pt;color:{INK};"><tr>{th}</tr>{"".join(body)}</table>')


def html_pdf(path, title: str, body_html: str, subtitle: str = "", landscape=False) -> Path:
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Leelawadee UI", 9))
    logo = QImage(str(paths.app_root() / "assets" / "logo_light.png"))
    if not logo.isNull():
        doc.addResource(QTextDocument.ImageResource, QUrl(LOGO), logo)
    doc.setHtml(f'<div style="color:{INK};">{_header_html(title, subtitle)}{body_html}</div>')
    w = _writer(path, landscape)
    doc.setPageSize(w.pageLayout().paintRectPixels(w.resolution()).size().toSizeF())
    doc.print_(w)
    return Path(path)


def table_pdf(path, title: str, head, rows, notes=(), subtitle: str = "", landscape=False) -> Path:
    return html_pdf(path, title, table_html(head, rows, notes), subtitle, landscape)


# ---------- timing diagram ----------
def timing_pdf(path, samples, names: list[str], title: str, is_bit=lambda n: True, per_page: int = 10) -> Path:
    """samples = [(t, snap)] → กราฟขั้นบันได 1 แถวต่อสัญญาณ (บิต 0/1, word สเกลตามค่าต่ำสุด–สูงสุด)."""
    w = _writer(path, landscape=True)
    p = QPainter(w)
    page = QRectF(w.pageLayout().paintRectPixels(w.resolution()))
    t_end = max((t for t, _ in samples), default=1.0) or 1.0
    groups = [names[i:i + per_page] for i in range(0, len(names), per_page)] or [[]]
    for gi, group in enumerate(groups):
        if gi:
            w.newPage()
        _page_header(p, page, title, tr("หน้า {0}/{1} · ยาว {2:.1f} s · {3} จุดข้อมูล", gi + 1, len(groups), t_end, len(samples)))
        area = QRectF(page.left() + 110, page.top() + 70, page.width() - 120, page.height() - 100)
        _time_axis(p, area, t_end)
        row_h = area.height() / max(len(group), 1)
        for ri, n in enumerate(group):
            band = QRectF(area.left(), area.top() + ri * row_h + 6, area.width(), row_h - 12)
            pts = _series(samples, n)
            p.setPen(QColor(INK))
            p.setFont(QFont("Consolas", 9, QFont.Bold))
            p.drawText(QRectF(page.left(), band.top(), 104, band.height()), Qt.AlignRight | Qt.AlignVCenter, n)
            p.setPen(QPen(QColor(LINE), 0.6))
            p.drawLine(QPointF(area.left(), band.bottom() + 6), QPointF(area.right(), band.bottom() + 6))
            if not pts:
                continue
            bit = is_bit(n)
            lo, hi = (0, 1) if bit else (min(v for _, v in pts), max(v for _, v in pts))
            span = (hi - lo) or 1

            def y(v):
                return band.bottom() - (v - lo) / span * band.height()

            def x(t):
                return area.left() + t / t_end * area.width()

            p.setPen(QPen(QColor("#1F8FD6" if bit else "#E8590C"), 1.6))
            prev = None
            for t, v in pts + [(t_end, pts[-1][1])]:
                if prev is not None:
                    p.drawLine(QPointF(x(prev[0]), y(prev[1])), QPointF(x(t), y(prev[1])))
                    p.drawLine(QPointF(x(t), y(prev[1])), QPointF(x(t), y(v)))
                prev = (t, v)
            if not bit:
                p.setPen(QColor(DIM))
                p.setFont(QFont("Segoe UI", 7))
                p.drawText(QRectF(page.left(), band.bottom() - 12, 104, 12), Qt.AlignRight, f"{lo}–{hi}")
    p.end()
    return Path(path)


def _series(samples, name):
    out, last = [], None
    for t, s in samples:
        if name in s and s[name] != last:
            last = s[name]
            out.append((t, int(last)))
    return out


def _page_header(p, page: QRectF, title: str, sub: str):
    logo = QImage(str(paths.app_root() / "assets" / "logo_light.png"))
    if not logo.isNull():
        logo = logo.scaledToHeight(36, Qt.SmoothTransformation)
        p.drawImage(QPointF(page.left(), page.top()), logo)
    p.setPen(QColor("#12324d"))
    p.setFont(QFont("Leelawadee UI", 13, QFont.Bold))
    p.drawText(QRectF(page.left() + 160, page.top(), page.width() - 160, 26), Qt.AlignLeft | Qt.AlignVCenter, title)
    p.setPen(QColor(DIM))
    p.setFont(QFont("Leelawadee UI", 8))
    p.drawText(QRectF(page.left() + 160, page.top() + 24, page.width() - 160, 18), Qt.AlignLeft | Qt.AlignVCenter,
               f"{sub} · {APP_TITLE} {__version__} · {time.strftime('%Y-%m-%d %H:%M')}")
    p.setPen(QPen(QColor("#1F8FD6"), 2))
    p.drawLine(QPointF(page.left(), page.top() + 48), QPointF(page.right(), page.top() + 48))


def _time_axis(p, area: QRectF, t_end: float):
    step = next((s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300, 600) if t_end / s <= 12), 1200)
    p.setFont(QFont("Segoe UI", 7))
    t = 0.0
    while t <= t_end + 1e-9:
        x = area.left() + t / t_end * area.width()
        p.setPen(QPen(QColor("#e3e8ef"), 0.6))
        p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        p.setPen(QColor(DIM))
        p.drawText(QRectF(x - 30, area.bottom() + 2, 60, 14), Qt.AlignCenter, f"{t:g} s")
        t += step


# ---------- ladder ----------
def widget_pdf(path, widget, title: str, subtitle: str = "") -> Path:
    """วาด widget ทั้งตัว (เช่น LadderCanvas) ลง PDF เต็มความกว้างหน้า แบ่งหน้าตามความสูง."""
    w = _writer(path)
    p = QPainter(w)
    page = QRectF(w.pageLayout().paintRectPixels(w.resolution()))
    size = widget.size()
    top_pad = 56
    scale = min(1.0, page.width() / max(size.width(), 1))
    slice_h = int((page.height() - top_pad) / scale)
    n = max(1, -(-size.height() // slice_h))
    for i in range(n):
        if i:
            w.newPage()
        _page_header(p, page, title, (subtitle + " · " if subtitle else "") + tr("หน้า {0}/{1}", i + 1, n))
        p.save()
        p.translate(page.left(), page.top() + top_pad)
        p.scale(scale, scale)
        src = QRect(0, i * slice_h, size.width(), min(slice_h, size.height() - i * slice_h))
        widget.render(p, QPoint(0, 0), QRegion(src))
        p.restore()
    p.end()
    return Path(path)


__all__ = ["html_pdf", "table_pdf", "table_html", "timing_pdf", "widget_pdf"]
