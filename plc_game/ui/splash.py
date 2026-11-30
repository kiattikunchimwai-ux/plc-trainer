"""หน้าจอตอนเปิดโปรแกรม: โลโก้ + ข้อความ + แถบโหลด (วาดเอง ไม่ใช้ไฟล์ภาพแยก)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

from .. import APP_TAGLINE, APP_TITLE, __version__, paths
from ..i18n import tr
from . import theme

W, H = 560, 320


def splash_pixmap(text: str = "", pct: float = 0.0) -> QPixmap:
    pm = QPixmap(W, H)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    bg = QLinearGradient(0, 0, W, H)
    bg.setColorAt(0, QColor(theme.BG_PANEL))
    bg.setColorAt(1, QColor(theme.BG_APP))
    p.setPen(QPen(QColor(theme.BORDER), 1))
    p.setBrush(bg)
    p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), 18, 18)
    logo = QPixmap(str(paths.app_root() / "assets" / "logo.png"))
    if not logo.isNull():
        logo = logo.scaledToHeight(96, Qt.SmoothTransformation)
        p.drawPixmap(int((W - logo.width()) / 2), 58, logo)
    else:
        p.setPen(QColor(theme.TEXT))
        p.setFont(QFont("Bahnschrift", 34, QFont.Bold))
        p.drawText(QRectF(0, 60, W, 80), Qt.AlignCenter, APP_TITLE)
    p.setPen(QColor(theme.TEXT_DIM))
    p.setFont(QFont("Segoe UI", 10))
    p.drawText(QRectF(0, 172, W, 24), Qt.AlignCenter, tr("ฝึกเขียน Ladder กับอุปกรณ์จำลอง") + f"  ·  {APP_TAGLINE}")
    bar = QRectF(60, 236, W - 120, 6)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.BG_INPUT))
    p.drawRoundedRect(bar, 3, 3)
    fill = QLinearGradient(bar.left(), 0, bar.right(), 0)
    fill.setColorAt(0, QColor(theme.ACCENT))
    fill.setColorAt(1, QColor(theme.ACCENT2))
    p.setBrush(fill)
    p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * max(0.0, min(pct, 1.0)), bar.height()), 3, 3)
    p.setPen(QColor(theme.TEXT_DIM))
    p.setFont(QFont("Segoe UI", 9))
    p.drawText(QRectF(60, 250, W - 120, 22), Qt.AlignLeft | Qt.AlignVCenter, text)
    p.drawText(QRectF(60, 250, W - 120, 22), Qt.AlignRight | Qt.AlignVCenter, f"v{__version__}")
    p.end()
    return pm


class Splash(QSplashScreen):
    """splash.step("กำลังโหลด…", 0.4) อัปเดตข้อความ + แถบ แล้ววาดทันที."""

    def __init__(self):
        super().__init__(splash_pixmap(tr("กำลังเริ่มโปรแกรม…"), 0.05), Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.text, self.pct = "", 0.05

    def step(self, text: str, pct: float):
        self.text, self.pct = text, pct
        self.setPixmap(splash_pixmap(text, pct))
        QApplication.processEvents()
