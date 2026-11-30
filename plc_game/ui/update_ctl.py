"""เช็กเวอร์ชันใหม่เงียบ ๆ ตอนเปิดโปรแกรม (วันละครั้ง) และติดตั้งไฟล์ที่โหลดมา."""
from __future__ import annotations

import datetime as dt
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import update
from . import state


def should_auto_check(cfg: dict, today: str | None = None, last: str | None = None) -> bool:
    """เช็กเมื่อ: ตั้ง update_url แล้ว, ไม่ได้ปิด auto_update_check, และวันนี้ยังไม่ได้เช็ก."""
    if not cfg.get("update_url") or cfg.get("auto_update_check", True) is False:
        return False
    today = today or dt.date.today().isoformat()
    last = state.load().get("update_checked", "") if last is None else last
    return last != today


class UpdateChecker(QObject):
    """found(UpdateInfo) เมื่อมีเวอร์ชันใหม่ — เน็ตไม่มี/ผิดพลาด = เงียบ (ไม่รบกวนห้องเรียน)."""
    found = Signal(object)

    def __init__(self, url: str, parent=None, fetch=None):
        super().__init__(parent)
        self.url = url
        self._fetch = fetch or update.fetch

    def start(self, background: bool = True):
        state.update(update_checked=dt.date.today().isoformat())

        def work():
            try:
                info = self._fetch(self.url)
            except ValueError:
                return
            if info.newer:
                self.found.emit(info)
        if background:
            threading.Thread(target=work, daemon=True).start()
        else:
            work()


def launch_installer(path: str, kind: str, apply_installer=None, apply_portable=None) -> bool:
    """เริ่มตัวติดตั้ง/ตัวสลับไฟล์ — ผู้เรียกปิดโปรแกรมต่อทันที · คืน False ถ้าชนิดนี้อัปเดตเองไม่ได้."""
    p = Path(path)
    if kind == "installer":
        (apply_installer or update.apply_installer)(p)
        return True
    if kind == "portable":
        (apply_portable or update.apply_portable)(p)
        return True
    return False
