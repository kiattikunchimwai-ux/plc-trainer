"""เฟส 3: วาล์วนิวแมติกแยกตัว (สั่งด้วยไฟฟ้า/มือ/ลูกกลิ้ง/ลม) + วาล์วตรรกะ/หน่วงเวลา/FRL/ปรับความเร็ว
+ ปุ่มกดมีไฟ + พาวเวอร์ซัพพลาย 24 V.

ทางลมต่อด้วยช่องผูก (link): ปั๊มลม → FRL → วาล์ว → กระบอกสูบ · วาล์ว → วาล์ว (ลมสั่ง pilot / AND / OR / หน่วง)
ตรรกะล้วนอยู่ที่ panel/pneumatic.py (เทสต์ได้โดยไม่ใช้ Qt)
"""
from __future__ import annotations

from ...i18n import tr

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QPolygonF

from ...panel import physics
from ...panel import pneumatic as pn
from .. import theme
from . import paintkit as pk
from .items import TEXT, TEXT_DIM, DeviceItem, PushButtonItem, _bit, _color

AIR = QColor("#4FA3FF")
LINE = QColor("#C7CED8")
DIM = QColor("#5A6472")
SMALL = QFont("Segoe UI", 7, QFont.Bold)
TINY = QFont("Segoe UI", 6)


def _txt(p, rect, text, color=TEXT_DIM, font=SMALL, align=Qt.AlignCenter):
    p.setFont(font)
    p.setPen(QColor(color) if not isinstance(color, QColor) else color)
    p.drawText(rect, align, text)


def air_of(item) -> bool:
    """แหล่งลมสั่ง (วาล์ว/วาล์วตรรกะ/วาล์วหน่วง) จ่ายลมอยู่ไหม — ไม่ผูก = ไม่มีลม."""
    return bool(item is not None and getattr(item, "air_out", lambda: False)())


class _AirSource:
    """ใช้ร่วม: ความดันจากปั๊มลม/FRL ที่ผูกใน link_air (ไม่ผูก = 6 bar)."""

    def supply_bar(self) -> float:
        src = self.linked("link_air")
        if src is not None and hasattr(src, "bar"):
            return float(src.bar)
        return 6.0

    def supply_ok(self) -> bool:
        return self.supply_bar() >= physics.MIN_BAR


# ======================= วาล์วแยกตัว =======================
class PValveItem(_AirSource, DeviceItem):
    W, H = 120, 64
    FAULTS = {"sol_burn": tr("คอยล์โซลินอยด์ขาด (สั่งแล้ววาล์วไม่เลื่อน)"),
              "stuck": tr("แกนวาล์วติด (ค้างตำแหน่งเดิม)"), "leak": tr("ลมรั่วในวาล์ว (ไม่มีลมออก)")}

    def __init__(self, spec):
        super().__init__(spec)
        self.sol_a = self.sol_b = False
        self.pressing = False        # ปุ่มกด/เหยียบ: กดค้างเมาส์
        self.lever = False           # คันโยก: ค้างตำแหน่ง
        self.spool = "b"
        self.conflict = False

    # ---------- สเปก ----------
    @property
    def ways(self) -> str:
        return str(self.sprop("ways"))

    @property
    def act_a(self) -> str:
        return str(self.sprop("act_a"))

    @property
    def ret(self) -> str:
        """วิธีคืน/สั่งฝั่ง 12 (5/3: สปริงดันกลับกลางเสมอ แต่ฝั่ง 12 ยังสั่งด้วยโซลินอยด์/ลมได้)."""
        return str(self.sprop("ret"))

    @property
    def manual(self) -> bool:
        return self.act_a in pn.MANUAL

    def air_bar(self) -> float:
        return self.supply_bar()

    # ---------- สัญญาณสั่ง ----------
    def a_on(self) -> bool:
        a = self.act_a
        if a == "sol":
            return self.sol_a and self.fault != "sol_burn"
        if a in ("push", "pedal"):
            return self.pressing
        if a == "lever":
            return self.lever
        if a == "roller":
            cyl = self.linked("link_roller")
            if cyl is None or not hasattr(cyl, "pos_k"):
                return False
            return cyl.pos_k >= 0.98 if str(self.sprop("roller_end")) == "ext" else cyl.pos_k <= 0.02
        return air_of(self.linked("link_pilot_a"))

    def b_on(self) -> bool:
        r = self.ret
        if r == "sol":
            return self.sol_b and self.fault != "sol_burn"
        if r == "pilot":
            return air_of(self.linked("link_pilot_b"))
        if r == "detent" and self.act_a == "lever":
            return not self.lever                    # คันโยกสองตำแหน่ง: โยกกลับ = ฝั่ง 12
        return False

    def air_out(self) -> bool:
        return self.fault != "leak" and pn.output_pressure(self.ways, self.spool, self.supply_ok())

    def cyl_spool(self) -> str:
        return pn.cylinder_spool(self.ways, self.spool)

    def cyl_valve_kind(self) -> str:
        return pn.cylinder_valve_kind(self.ways, self.ret)

    # ---------- I/O ----------
    def apply_snapshot(self, snap):
        v = (_bit(snap, self.addr_of("addr_sol_a")), _bit(snap, self.addr_of("addr_sol_b")))
        if v != (self.sol_a, self.sol_b):
            self.sol_a, self.sol_b = v
            self.update()

    def on_press(self, pos):
        if self.act_a in ("push", "pedal"):
            self.pressing = True
        elif self.act_a == "lever":
            self.lever = not self.lever
        else:
            return
        self.update()

    def on_release(self, pos):
        if self.pressing:
            self.pressing = False
            self.update()

    def tick(self, dt):
        if self.fault == "stuck":
            return
        new = pn.spool_step(self.ways, self.ret, self.spool, self.a_on(), self.b_on())
        if new != (self.spool, self.conflict):
            self.spool, self.conflict = new
            self.update()

    def state_text(self):
        pos = {"a": tr("ตำแหน่ง 14 (จ่ายลมไปด้านยื่น)"), "b": tr("ตำแหน่ง 12 (จ่ายลมไปด้านหด)"),
               "mid": tr("ตำแหน่งกลาง")}[self.spool]
        if self.ways == "3_2":
            pos = tr("จ่ายลมออก") if self.spool == "a" else tr("ปิด / ระบาย")
        s = pos
        if self.conflict:
            s += tr(" · ⚠ สั่งสองฝั่งพร้อมกัน (ค้างกลาง)")
        if not self.supply_ok():
            s += tr(" · ⚠ ไม่มีลมเข้า ({0:.1f} bar)", self.supply_bar())
        if self.manual:
            s += tr(" · คลิก = กดค้าง") if self.act_a in ("push", "pedal") else tr(" · คลิก = โยกคันโยก")
        return s

    # ---------- painting (สัญลักษณ์ ISO 1219 แบบย่อ) ----------
    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 6, fill="#262D37")
        n = 3 if pn.three_pos(self.ways) else 2
        bw, bh = 26.0, 26.0
        x0 = -bw * n / 2
        y0 = r.top() + 10
        cur = {"a": 0, "mid": 1, "b": n - 1}[self.spool if (n == 3 or self.spool != "mid") else "b"]
        for i in range(n):
            box = QRectF(x0 + i * bw, y0, bw, bh)
            p.setPen(QPen(LINE, 1.3))
            p.setBrush(QColor("#22384D") if i == cur else QColor("#2B323C"))
            p.drawRect(box)
            p.setPen(QPen(AIR if (i == cur and self.supply_ok()) else LINE, 1.2))
            self._ways_glyph(p, box, i, n)
        # ฝั่ง 14 (ซ้าย) และฝั่ง 12 (ขวา)
        self._actuator(p, QRectF(x0 - 18, y0 + 5, 16, bh - 10), self.act_a, self.a_on())
        self._actuator(p, QRectF(x0 + n * bw + 2, y0 + 5, 16, bh - 10), self.ret, self.b_on(), right=True)
        names = {"3_2": "3/2", "5_2": "5/2", "5_3c": "5/3 C", "5_3e": "5/3 E", "5_3p": "5/3 P"}
        _txt(p, QRectF(r.left(), r.bottom() - 16, r.width(), 12), names.get(self.ways, self.ways), TEXT, SMALL)
        pk.led(p, r.right() - 8, r.top() + 8, self.air_out(), AIR.name(), 3.2)

    @staticmethod
    def _ways_glyph(p, b: QRectF, i: int, n: int):
        """ทางลมในช่อง: ช่องซ้าย = ทางตรง (ยื่น), ช่องขวา = ทางไขว้ (หด), ช่องกลาง = T ปิด."""
        if n == 3 and i == 1:
            for x in (b.left() + 7, b.right() - 7):
                p.drawLine(QPointF(x, b.bottom() - 4), QPointF(x, b.bottom() - 10))
                p.drawLine(QPointF(x - 3, b.bottom() - 10), QPointF(x + 3, b.bottom() - 10))
            return
        if i == 0:
            for x in (b.left() + 7, b.right() - 7):
                p.drawLine(QPointF(x, b.bottom() - 4), QPointF(x, b.top() + 4))
            p.drawPolygon(QPolygonF([QPointF(b.left() + 7, b.top() + 3), QPointF(b.left() + 4, b.top() + 8),
                                     QPointF(b.left() + 10, b.top() + 8)]))
        else:
            p.drawLine(QPointF(b.left() + 6, b.bottom() - 4), QPointF(b.right() - 6, b.top() + 4))
            p.drawLine(QPointF(b.left() + 6, b.top() + 4), QPointF(b.right() - 6, b.bottom() - 4))

    @staticmethod
    def _actuator(p, b: QRectF, kind: str, on: bool, right: bool = False):
        col = QColor(theme.SIGNAL_COLORS["Y"]) if on else LINE
        p.setPen(QPen(col, 1.3))
        p.setBrush(col.darker(250) if on else QColor("#1E242C"))
        if kind == "spring":
            cy = b.center().y()
            pts = [QPointF(b.left() + k * b.width() / 6, cy + (5 if k % 2 else -5)) for k in range(7)]
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(pts))
        elif kind == "sol":
            p.drawRect(b)
            p.drawLine(b.topLeft(), b.bottomRight())
        elif kind == "pilot":
            p.drawPolygon(QPolygonF([b.topLeft() if not right else b.topRight(),
                                     QPointF(b.right() if not right else b.left(), b.center().y()),
                                     b.bottomLeft() if not right else b.bottomRight()]))
        elif kind == "roller":
            p.drawLine(QPointF(b.right() if not right else b.left(), b.center().y()), b.center())
            p.drawEllipse(b.center() + QPointF(-3 if not right else 3, 0), 4, 4)
        elif kind == "detent":
            p.drawLine(QPointF(b.left(), b.center().y()), QPointF(b.right(), b.center().y()))
            p.drawLine(QPointF(b.center().x(), b.top()), QPointF(b.center().x(), b.bottom()))
        else:                                              # ปุ่มกด / คันโยก / เหยียบ
            p.drawLine(QPointF(b.right() if not right else b.left(), b.center().y()), b.center())
            if kind == "push":
                p.drawArc(QRectF(b.left(), b.top() + 2, 8, b.height() - 4), 90 * 16, 180 * 16)
            elif kind == "lever":
                p.drawLine(b.center(), QPointF(b.left() + 2, b.top()))
            else:
                p.drawLine(QPointF(b.left(), b.bottom()), QPointF(b.center().x(), b.top()))


# ======================= วาล์วตรรกะ AND / OR =======================
class LogicValveItem(DeviceItem):
    W, H = 64, 56

    def __init__(self, spec):
        super().__init__(spec)
        self.out = False

    def inputs(self) -> tuple[bool, bool]:
        return air_of(self.linked("link_in1")), air_of(self.linked("link_in2"))

    def air_out(self) -> bool:
        return self.out

    def tick(self, dt):
        v = pn.logic(str(self.sprop("mode")), *self.inputs())
        if v != self.out:
            self.out = v
            self.update()

    def state_text(self):
        a, b = self.inputs()
        return tr("ลมเข้า 1={0} · 2={1} → ลมออก {2}", int(a), int(b), int(self.out))

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 6, fill="#262D37")
        mode = str(self.sprop("mode")).upper()
        _txt(p, QRectF(r.left(), r.top() + 6, r.width(), 16), mode, TEXT, QFont("Segoe UI", 10, QFont.Bold))
        a, b = self.inputs()
        for k, (x, on) in enumerate(((r.left() + 14, a), (r.right() - 14, b))):
            pk.led(p, x, r.bottom() - 10, on, AIR.name(), 3.2)
        pk.led(p, 0, r.top() + 30, self.out, AIR.name(), 4.2)


# ======================= วาล์วหน่วงเวลา =======================
class DelayValveItem(DeviceItem):
    W, H = 64, 56

    def __init__(self, spec):
        super().__init__(spec)
        self.t = 0.0
        self.out = str(self.sprop("normally")) == "nc"

    def inp(self) -> bool:
        return air_of(self.linked("link_in"))

    def air_out(self) -> bool:
        return self.out

    def tick(self, dt):
        self.t, out = pn.delay_step(self.t, self.inp(), self.fnum("delay_s", 2.0), dt, str(self.sprop("normally")))
        if out != self.out or self.inp():
            self.out = out
            self.update()

    def state_text(self):
        return tr("ลมสั่ง {0} · นับ {1:.1f}/{2:.1f} s · ลมออก {3}", int(self.inp()), min(self.t, self.fnum("delay_s")),
                  self.fnum("delay_s"), int(self.out))

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 6, fill="#262D37")
        _txt(p, QRectF(r.left(), r.top() + 4, r.width(), 12), f"{self.fnum('delay_s'):.1f} s", TEXT, SMALL)
        k = min(self.t / max(self.fnum("delay_s", 2.0), 0.01), 1.0)
        bar = QRectF(r.left() + 8, r.top() + 22, r.width() - 16, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1E242C"))
        p.drawRect(bar)
        p.setBrush(AIR)
        p.drawRect(QRectF(bar.left(), bar.top(), bar.width() * k, bar.height()))
        pk.led(p, r.left() + 12, r.bottom() - 10, self.inp(), AIR.name(), 3.2)
        pk.led(p, r.right() - 12, r.bottom() - 10, self.out, AIR.name(), 3.2)


# ======================= FRL =======================
class FrlItem(DeviceItem):
    W, H = 56, 84

    @property
    def bar(self) -> float:
        src = self.linked("link_air")
        supply = float(src.bar) if (src is not None and hasattr(src, "bar")) else 6.0
        if self.fault == "clogged":
            supply *= 0.4
        return pn.frl_bar(supply, self.fnum("set_bar", 6.0))

    FAULTS = {"clogged": tr("ไส้กรองตัน (แรงดันออกตก)")}

    def consume(self, liters: float):
        src = self.linked("link_air")
        if src is not None and hasattr(src, "consume"):
            src.consume(liters)

    def tick(self, dt):
        self.update()

    def state_text(self):
        return tr("ลมออก {0:.1f} bar (ตั้ง {1:.1f} bar)", self.bar, self.fnum("set_bar", 6.0))

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 6, fill="#262D37")
        c = QPointF(0, r.top() + 22)                     # เกจ
        p.setPen(QPen(LINE, 1.2))
        p.setBrush(QColor("#F1F3F5"))
        p.drawEllipse(c, 13, 13)
        import math
        k = min(self.bar / 10.0, 1.0)
        ang = math.radians(225 - 270 * k)
        p.setPen(QPen(QColor("#E03131"), 2))
        p.drawLine(c, c + QPointF(10 * math.cos(ang), -10 * math.sin(ang)))
        bowl = QRectF(-10, r.top() + 42, 20, 26)        # ถ้วยกรอง
        p.setPen(QPen(LINE, 1))
        p.setBrush(QColor(79, 163, 255, 60))
        p.drawRoundedRect(bowl, 5, 5)
        _txt(p, QRectF(r.left(), r.bottom() - 13, r.width(), 11), f"{self.bar:.1f} bar", TEXT, TINY)


# ======================= วาล์วปรับความเร็ว =======================
class FlowValveItem(DeviceItem):
    W, H = 56, 56

    def factor(self, extend: bool) -> float:
        d = str(self.sprop("dir"))
        if d == "both" or (d == "ext") == extend:
            return pn.flow_factor(self.fnum("open_pct", 50))
        return 1.0

    def on_press(self, pos):                            # คลิก = หมุนปุ่มปรับทีละ 10%
        v = self.fnum("open_pct", 50)
        self.spec.props["open_pct"] = 10 if v >= 100 else min(100, v + 10)
        self.update()
        self.refresh_tooltip()

    def state_text(self):
        d = {"both": tr("ทั้งยื่นและหด"), "ext": tr("เฉพาะยื่น"), "ret": tr("เฉพาะหด")}[str(self.sprop("dir"))]
        return tr("เปิด {0:.0f}% · คุม{1} · คลิก = ปรับ +10%", self.fnum("open_pct", 50), d)

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 6, fill="#262D37")
        p.setPen(QPen(LINE, 1.4))
        p.setBrush(Qt.NoBrush)
        cy = r.top() + 22
        p.drawArc(QRectF(-14, cy - 8, 12, 16), 90 * 16, -180 * 16)
        p.drawArc(QRectF(2, cy - 8, 12, 16), 90 * 16, 180 * 16)
        p.drawLine(QPointF(-12, cy + 12), QPointF(12, cy - 12))
        _txt(p, QRectF(r.left(), r.bottom() - 16, r.width(), 12), f"{self.fnum('open_pct', 50):.0f}%", TEXT, SMALL)


# ======================= ปุ่มกดมีไฟ =======================
class LitButtonItem(PushButtonItem):
    def __init__(self, spec):
        super().__init__(spec)
        self.lamp = False
        self._t = 0.0

    def apply_snapshot(self, snap):
        super().apply_snapshot(snap)
        v = _bit(snap, self.addr_of("addr_lamp"))
        if v != self.lamp:
            self.lamp = v
            self.update()

    def lit(self) -> bool:
        if not self.lamp:
            return False
        return str(self.sprop("blink")) != "blink" or int(self._t * 2) % 2 == 0

    def tick(self, dt):
        super().tick(dt)
        if self.lamp:
            self._t += dt
            self.update()

    def state_text(self):
        return super().state_text() + tr(" · ไฟในปุ่ม {0}", "ON" if self.lamp else "OFF")

    def paint_body(self, p):
        super().paint_body(p)
        if self.lit():
            c = _color(self.prop("color", "green"))
            pk.glow(p, QPointF(0, 3), 22, c, 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 120))
            p.drawEllipse(QPointF(0, 2), 8, 8)


# ======================= พาวเวอร์ซัพพลาย =======================
class PsuItem(DeviceItem):
    W, H = 72, 84
    FAULTS = {"no_ac": tr("ไฟ AC เข้าไม่มา (ไม่มี 24 V)"), "dcok_fail": tr("หน้าสัมผัส DC OK เสีย (ส่ง 0 ตลอด)")}

    def __init__(self, spec):
        super().__init__(spec)
        self._sent = None

    def overloaded(self) -> bool:
        return self.fnum("load_a") > self.fnum("rated_a", 2.5)

    def volts(self) -> float:
        if self.fault == "no_ac":
            return 0.0
        if self.overloaded():
            return max(0.0, 24.0 * self.fnum("rated_a", 2.5) / max(self.fnum("load_a"), 0.01) - 2.0)
        return 24.0

    def dc_ok(self) -> bool:
        return self.volts() >= 21.6 and self.fault != "dcok_fail"     # 24 V −10%

    def input_signals(self):
        a = self.addr_of("addr_ok")
        return [(a, int(self.dc_ok()), False)] if a else []

    def tick(self, dt):
        v = int(self.dc_ok())
        if v != self._sent:
            self._sent = v
            self.emit_bit("addr_ok", v)
            self.update()

    def on_fault_changed(self):
        self._sent = None

    def state_text(self):
        s = tr("ออก {0:.1f} V · โหลด {1:.1f}/{2:.1f} A · DC OK = {3}", self.volts(), self.fnum("load_a"),
               self.fnum("rated_a", 2.5), int(self.dc_ok()))
        if self.overloaded():
            s += tr(" · ⚠ โหลดเกินพิกัด แรงดันตก")
        return s

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 4, fill="#C9CFD7", edge="#EEF1F4")
        _txt(p, QRectF(r.left(), r.top() + 3, r.width(), 10), "24 VDC", "#2B323C", SMALL)
        for i in range(6):                                # ช่องระบายความร้อน
            p.setPen(QPen(QColor("#8A94A3"), 1))
            p.drawLine(QPointF(r.left() + 10, r.top() + 20 + i * 5), QPointF(r.right() - 10, r.top() + 20 + i * 5))
        v = self.volts()
        _txt(p, QRectF(r.left(), r.bottom() - 30, r.width(), 12), f"{v:.1f} V",
             theme.DANGER if v < 21.6 else "#2B323C", SMALL)
        pk.led(p, r.left() + 12, r.bottom() - 10, v > 0, "#22C55E", 3.2)
        _txt(p, QRectF(r.left() + 18, r.bottom() - 15, 40, 10), "DC OK", "#2B323C", TINY, Qt.AlignLeft | Qt.AlignVCenter)


CLASSES = {
    "pvalve": PValveItem, "logic_valve": LogicValveItem, "delay_valve": DelayValveItem,
    "frl": FrlItem, "flow_valve": FlowValveItem, "lit_button": LitButtonItem, "psu": PsuItem,
}
