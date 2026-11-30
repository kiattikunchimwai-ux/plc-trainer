"""IoT บนผัง: เซนเซอร์ไร้สาย (อุณหภูมิ/ความชื้น) และโหนด ESP32 (รีเลย์สั่งผ่าน Wi-Fi).

ทำงานจาก I/O อย่างเดียว · มีเรื่องที่ IoT จริงต่างจากสายไฟ: ค่ามาเป็นรอบ (ไม่ต่อเนื่อง), สั่งแล้วมีหน่วงเวลา,
สัญญาณหลุดได้ — ladder ที่ดีต้องดูบิต "เชื่อมต่อ" และตรวจสถานะตอบกลับ
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen

from ...i18n import tr
from ...panel import physics
from . import paintkit as pk
from .items import DeviceItem, OutputItem
from .items_ext import _emit_word

GREEN, RED, AMBER, CYAN = "#5EE36A", "#FF5A5A", "#FFA94D", "#22D3EE"
SMALL = QFont("Segoe UI", 6, QFont.Bold)
LCD = QFont("Consolas", 8, QFont.Bold)


def _wifi(p, x, y, bars: int, color=CYAN):
    """ไอคอน Wi-Fi 3 ขีด (bars = 0..3)."""
    for i in range(3):
        r = 3 + i * 3
        p.setPen(QPen(QColor(color if i < bars else "#3A4556"), 1.6))
        p.drawArc(QRectF(x - r, y - r, 2 * r, 2 * r), 45 * 16, 90 * 16)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color if bars else "#3A4556"))
    p.drawEllipse(QPointF(x, y), 1.4, 1.4)


class IoTSensorItem(DeviceItem):
    """เซนเซอร์ไร้สาย: ส่งอุณหภูมิ (×10 °C) เข้า D ทุก interval วินาที + ความชื้น + บิตเชื่อมต่อ."""
    W, H = 104, 96
    FAULTS = {"offline": tr("สัญญาณหลุด (ค่าค้าง, บิตเชื่อมต่อ = 0)"),
              "drift": tr("เซนเซอร์เพี้ยน (+8 °C)")}

    def __init__(self, spec):
        super().__init__(spec)
        self.t = 0.0
        self.temp10 = int(self.fnum("base_c", 28) * 10)
        self.hum = int(self.fnum("hum_pct", 65))
        self.link = True
        self.heat = 0.0                  # คลิก = เอามือกุม → ร้อนขึ้นชั่วคราว
        self._next = 0.0
        self._flash = 0.0
        self.forced: int | None = None   # ตัวตรวจด่านกำหนดค่า (×10 °C) — ค่าจริงจากสูตรถูกแทนจนกว่าจะคลิก

    def set_value(self, value: int):
        """ตัวตรวจด่าน/ผู้ใช้ตั้งอุณหภูมิ (×10 °C) — ส่งทันทีถ้ายังเชื่อมต่ออยู่."""
        self.forced = int(value)
        self.heat = 0.0
        if self.link and self.forced != self.temp10:
            self.temp10 = self.forced
            _emit_word(self, "address", self.temp10)
            self.update()

    def input_signals(self):
        out = []
        for prop, val, word in (("address", self.temp10, True), ("addr_hum", self.hum, True),
                                ("addr_link", int(self.link), False)):
            a = self.addr_of(prop)
            if a:
                out.append((a, val, word))
        return out

    def state_text(self):
        if not self.link:
            return tr("ขาดการเชื่อมต่อ — ค่าค้างที่ {0:.1f} °C", self.temp10 / 10)
        return tr("{0:.1f} °C · {1} %RH · ส่งทุก {2:g} s (คลิก = อุ่นด้วยมือ)", self.temp10 / 10, self.hum,
                  self.fnum("interval_s", 2))

    def on_press(self, pos):
        self.forced = None
        self.heat = min(self.heat + 4.0, 12.0)
        self.update()

    def tick(self, dt):
        self.t += dt
        self.heat = max(0.0, self.heat - dt * 0.4)
        self._flash = max(0.0, self._flash - dt)
        link = self.fault != "offline"
        if link != self.link:
            self.link = link
            self.emit_bit("addr_link", int(link))
            self.update()
        self._next -= dt
        if self._next > 0 or not link:
            return
        self._next = max(0.2, self.fnum("interval_s", 2))
        c = physics.iot_temp(self.t, self.fnum("base_c", 28), self.fnum("swing_c", 4), self.fnum("period_s", 60))
        if self.forced is not None:
            c = self.forced / 10
        c += self.heat + (8.0 if self.fault == "drift" else 0.0)
        t10 = int(round(c * 10))
        h = int(round(physics.iot_humidity(self.fnum("hum_pct", 65), c - self.fnum("base_c", 28))))
        self._flash = 0.25
        if t10 != self.temp10:
            self.temp10 = t10
            _emit_word(self, "address", t10)
        if h != self.hum:
            self.hum = h
            _emit_word(self, "addr_hum", h)
        self.update()

    def paint_body(self, p):
        r = self.body_rect()
        p.setPen(QPen(QColor("#9AA4B2"), 1.5))
        p.setBrush(QColor("#E9EDF2"))
        p.drawRoundedRect(r.adjusted(4, 2, -4, -2), 10, 10)
        # ช่องระบายอากาศ
        p.setPen(QPen(QColor("#B8C0CB"), 1.2))
        for i in range(4):
            y = r.top() + 10 + i * 5
            p.drawLine(QPointF(r.left() + 14, y), QPointF(r.left() + 34, y))
        _wifi(p, r.right() - 18, r.top() + 22, 3 if self.link else 0, CYAN if self.link else RED)
        if self._flash > 0:
            pk.led(p, r.right() - 12, r.top() + 10, True, CYAN, 2.4)
        lcd = QRectF(r.left() + 12, r.top() + 34, r.width() - 24, 34)
        p.setPen(QPen(QColor("#2B323C"), 1))
        p.setBrush(QColor("#1C2733"))
        p.drawRoundedRect(lcd, 4, 4)
        p.setFont(LCD)
        p.setPen(QColor(CYAN if self.link else "#6B7686"))
        p.drawText(lcd.adjusted(0, 2, 0, -16), Qt.AlignCenter, f"{self.temp10 / 10:.1f} °C")
        p.drawText(lcd.adjusted(0, 16, 0, 0), Qt.AlignCenter, f"{self.hum} %RH")
        if self.heat > 0.5:
            p.setPen(QPen(QColor(AMBER), 1.2))
            for i in range(3):
                x = r.left() + 20 + i * 8
                p.drawLine(QPointF(x, r.bottom() - 4), QPointF(x + 2 * math.sin(self.t * 6 + i), r.bottom() - 14))


class IoTNodeItem(OutputItem):
    """โหนด ESP32 + รีเลย์: Y สั่งผ่าน Wi-Fi (หน่วง latency_ms) · addr_fb = รีเลย์ทำงานจริง · addr_btn = ปุ่มบนบอร์ด."""
    W, H = 112, 92
    FAULTS = {"wifi_drop": tr("Wi-Fi หลุด (สั่งไม่ได้ รีเลย์ค้างสถานะเดิม)"),
              "relay_weld": tr("หน้าสัมผัสรีเลย์ละลายติด (ตอบกลับ ON ค้าง)")}

    def __init__(self, spec):
        super().__init__(spec)
        self.relay = False
        self.btn = False
        self.link = True
        self._pending = None          # (เวลาที่เหลือ, ค่า) ของคำสั่งที่กำลังเดินทาง
        self.t = 0.0

    def input_signals(self):
        out = []
        for prop, val in (("addr_fb", int(self.contact())), ("addr_btn", int(self.btn)), ("addr_link", int(self.link))):
            a = self.addr_of(prop)
            if a:
                out.append((a, val, False))
        return out

    def contact(self) -> bool:
        return True if self.fault == "relay_weld" else self.relay

    def state_text(self):
        if not self.link:
            return tr("Wi-Fi หลุด — รีเลย์ค้าง {0}", "ON" if self.relay else "OFF")
        return tr("สั่ง {0} → รีเลย์ {1} (หน่วง {2:g} ms) · คลิก = ปุ่มบนบอร์ด", "ON" if self.on else "OFF",
                  "ON" if self.contact() else "OFF", self.fnum("latency_ms", 200))

    def on_press(self, pos):
        self.btn = True
        self.emit_bit("addr_btn", 1)
        self.update()

    def on_release(self, pos):
        self.btn = False
        self.emit_bit("addr_btn", 0)
        self.update()

    def tick(self, dt):
        self.t += dt
        link = self.fault != "wifi_drop"
        if link != self.link:
            self.link = link
            self.emit_bit("addr_link", int(link))
            self._pending = None
            self.update()
        if not link:
            return
        want = self.on
        if want != self.relay and (self._pending is None or self._pending[1] != want):
            self._pending = (self.fnum("latency_ms", 200) / 1000.0, want)
        if self._pending is not None:
            left = self._pending[0] - dt
            if left <= 0:
                before = self.contact()
                self.relay = self._pending[1]
                self._pending = None
                if self.contact() != before:
                    self.emit_bit("addr_fb", int(self.contact()))
                self.update()
            else:
                self._pending = (left, self._pending[1])

    def paint_body(self, p):
        r = self.body_rect()
        board = r.adjusted(4, 4, -4, -4)
        p.setPen(QPen(QColor("#0E3B2E"), 1.5))
        p.setBrush(QColor("#145A44"))
        p.drawRoundedRect(board, 5, 5)
        # โมดูล ESP32 (ฝาโลหะ + เสาอากาศ)
        chip = QRectF(board.left() + 8, board.top() + 8, 40, 30)
        p.setPen(QPen(QColor("#7D8794"), 1))
        p.setBrush(QColor("#C9D1DA"))
        p.drawRect(chip)
        p.setFont(SMALL)
        p.setPen(QColor("#2B323C"))
        p.drawText(chip, Qt.AlignCenter, "ESP32")
        p.setPen(QPen(QColor("#D9B44A"), 1.2))
        for i in range(4):
            x = chip.left() + 4 + i * 9
            p.drawLine(QPointF(x, chip.top() - 5), QPointF(x + 5, chip.top() - 5))
        _wifi(p, chip.right() + 12, board.bottom() - 10, 3 if self.link else 0, CYAN if self.link else RED)
        # รีเลย์ (กล่องฟ้า) + LED
        rel = QRectF(board.right() - 40, board.top() + 8, 32, 26)
        p.setPen(QPen(QColor("#1D4E89"), 1))
        p.setBrush(QColor("#2F6FB8"))
        p.drawRect(rel)
        p.setPen(QColor("white"))
        p.drawText(rel, Qt.AlignCenter, "RELAY")
        pk.led(p, rel.center().x(), rel.bottom() + 9, self.contact(), RED, 3.6)
        pk.led(p, chip.left() + 6, board.bottom() - 10, self.link, CYAN, 2.4)
        # ปุ่มบนบอร์ด
        bc = QPointF(chip.center().x() + 8, board.bottom() - 12)
        p.setPen(QPen(QColor("#1C2229"), 1))
        p.setBrush(QColor("#E9EDF2"))
        p.drawRect(QRectF(bc.x() - 7, bc.y() - 7, 14, 14))
        p.setBrush(QColor("#3A4556" if self.btn else "#1C2229"))
        p.drawEllipse(bc, 4 if not self.btn else 3, 4 if not self.btn else 3)
        if self._pending is not None:              # คำสั่งกำลังเดินทาง
            k = 1 - self._pending[0] / max(self.fnum("latency_ms", 200) / 1000.0, 1e-3)
            p.setPen(QPen(QColor(AMBER), 1.6, Qt.DotLine))
            x0, x1 = chip.right() + 24, rel.left() - 2
            p.drawLine(QPointF(x0, rel.center().y()), QPointF(x0 + (x1 - x0) * k, rel.center().y()))


CLASSES = {"iot_sensor": IoTSensorItem, "iot_node": IoTNodeItem}
