"""ศูนย์กลางข้อมูล IoT: เก็บ snapshot ล่าสุด (thread-safe) + ส่งคำสั่งเขียนกลับไปยัง PLC ผ่านคิวของ poller.

บริการทุกตัว (เว็บ/Modbus/MQTT) วิ่งใน thread ของตัวเอง อ่านค่าจาก hub และเขียนผ่าน hub.command() เท่านั้น
เขียนได้เฉพาะ X (อินพุตจำลอง), M และ D — Y/T/C เป็นผลของ ladder อ่านอย่างเดียว
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

from ..plc.device import parse_device

WRITABLE = {"X", "M", "D"}
MAX_WANTED = 512


@dataclass
class IoRow:
    address: str
    io: str          # in / out / word / wordin
    label: str
    kind: str        # ชนิดอุปกรณ์บนผัง (push_button, lamp, …)
    control: bool = True   # False = สัญญาณที่อุปกรณ์สร้างเอง (ตอบกลับ/เชื่อมต่อ) → แสดงอย่างเดียว ไม่ให้กดทับ

    @property
    def momentary(self) -> bool:
        """ปุ่มกดค้าง (ปล่อยแล้วดับ) ตามข้อมูลใน catalog — สวิตช์/ซีเลกเตอร์เป็นแบบสลับ."""
        from ..panel.catalog import CATALOG
        info = CATALOG.get(self.kind)
        return bool(info and info.momentary)


class IoTHub:
    def __init__(self, write=None, xy_base: int = 8):
        self._lock = threading.Lock()
        self._snap: dict[str, int] = {}
        self.version = 0
        self.write = write                 # write(address, value, is_word) — ต้อง thread-safe (poller ใช้คิว)
        self.xy_base = xy_base
        self.rows: list[IoRow] = []
        self.title = ""
        self.listeners: list = []          # fn(changed: dict) เรียกจาก thread ที่ update
        self.wanted: set[str] = set()      # address ที่บริการขออ่านแต่ยังไม่อยู่ใน snapshot
        self.wanted_changed = False
        self.locked = False                # โหมดสอบ: ปิดการเขียน
        self.log: list[str] = []

    # ---------- ข้อมูลเข้า (thread หลัก) ----------
    def update(self, snap: dict) -> None:
        with self._lock:
            changed = {k: v for k, v in snap.items() if self._snap.get(k) != v}
            self._snap.update(snap)
            if changed:
                self.version += 1
        if changed:
            for fn in list(self.listeners):
                try:
                    fn(changed)
                except Exception:          # บริการหนึ่งพังต้องไม่ล้มทั้งโปรแกรม
                    pass

    def set_rows(self, rows, title: str = "") -> None:
        with self._lock:
            self.rows = list(rows)
            self.title = title

    # ---------- อ่าน/เขียน (thread ใดก็ได้) ----------
    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._snap)

    def get(self, address: str) -> int:
        with self._lock:
            if address in self._snap:
                return int(self._snap[address])
            if len(self.wanted) < MAX_WANTED and address not in self.wanted:
                self.wanted.add(address)
                self.wanted_changed = True
            return 0

    def can_write(self, address: str) -> bool:
        try:
            d = parse_device(address, self.xy_base)
        except ValueError:
            return False
        return not self.locked and d.kind in WRITABLE

    def command(self, address: str, value: int, source: str = "") -> bool:
        """เขียนค่าจากภายนอก — คืน False ถ้าไม่อนุญาต."""
        if self.write is None or not self.can_write(address):
            return False
        d = parse_device(address, self.xy_base)
        self.write(d.name, int(value), not d.is_bit)
        with self._lock:
            self._snap[d.name] = int(value) if not d.is_bit else (1 if value else 0)
            self.log = (self.log + [f"{source} {d.name}={value}"])[-50:]
        return True

    def take_wanted(self) -> list[str]:
        with self._lock:
            self.wanted_changed = False
            return sorted(self.wanted)
