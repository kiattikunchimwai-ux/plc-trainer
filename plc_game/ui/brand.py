"""โลโก้ Logiq ในหน้าจอ (ภาพจาก tools/make_icon.py → assets/logo.png)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel

from .. import APP_TAGLINE, APP_TITLE, paths


def logo_label(height: int = 32, parent=None) -> QLabel:
    """ไอคอน + ชื่อ + CONTROL LAB สูง `height` px (ถ้าไม่มีไฟล์ภาพ ใช้ข้อความแทน)."""
    lbl = QLabel(parent)
    pm = QPixmap(str(paths.app_root() / "assets" / "logo.png"))
    if pm.isNull():
        lbl.setText(f"{APP_TITLE} · {APP_TAGLINE}")
        return lbl
    ratio = lbl.devicePixelRatioF() or 1.0
    pm = pm.scaledToHeight(int(height * ratio), Qt.SmoothTransformation)
    pm.setDevicePixelRatio(ratio)
    lbl.setPixmap(pm)
    lbl.setToolTip(f"{APP_TITLE} — {APP_TAGLINE}")
    lbl.setAccessibleName(APP_TITLE)
    return lbl
