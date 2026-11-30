"""เฟส 7: อุปกรณ์สำหรับโหมดเดินสาย — ตัว PLC หลายรุ่น (วาดตามหน้าตาจริง ไม่มีโลโก้) และเทอร์มินัลบล็อก/บัสบาร์.

ตัว PLC บนผังเป็น "ขั้วต่อ" ของ PLC จริง/จำลอง: ขาอินพุตที่วงจรจ่ายไฟให้ → เขียนบิต X ลง PLC,
บิต Y จาก PLC → รีเลย์ในตัวปิดระหว่างขั้วร่วม–ขาเอาต์พุต (ตัวแก้วงจรอยู่ใน panel/circuit.py)
รุ่นทั้งหมดอยู่ใน panel/terminals.PLC_MODELS — ขาทุกรุ่นแปลงเป็นลำดับ X0, X1 … / Y0, Y1 … ของโปรแกรม
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPen

from ...i18n import tr
from ...panel.terminals import label_of, plc_model, terminals
from ...plc.device import Device
from .. import theme
from . import paintkit as pk
from .items import DeviceItem

SMALL = QFont("Segoe UI", 7, QFont.Bold)
TINY = QFont("Segoe UI", 5.5)
MICRO = QFont("Segoe UI", 4.6)
SIZES = {"fx5u": (430, 150), "fx3u": (430, 156), "s7": (400, 156), "cp1e": (420, 150), "m221": (330, 160),
         "qrack": (300, 220)}
GREEN, RED, AMBER = "#3BE06B", "#FF4D4D", "#FFB020"


def _txt(p, rect, text, color="#2B323C", font=SMALL, align=Qt.AlignCenter):
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(rect, align, text)


def _box(p, r: QRectF, fill, edge=None, radius=2.0, grad=True):
    if grad:
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        c = QColor(fill)
        g.setColorAt(0, c.lighter(108))
        g.setColorAt(1, c.darker(108))
        p.setBrush(g)
    else:
        p.setBrush(QColor(fill))
    p.setPen(QPen(QColor(edge), 0.8) if edge else Qt.NoPen)
    p.drawRoundedRect(r, radius, radius)


class PlcItem(DeviceItem):
    """ตัว PLC ที่มีขั้วต่อจริงตามรุ่น (prop "model")."""

    def __init__(self, spec):
        super().__init__(spec)
        self.active = False              # ผังเดินสาย → ทำงานแทน address
        self.x_in: dict[int, int] = {}
        self.y: dict[int, int] = {}

    # ---------- รุ่น/ขนาด ----------
    @property
    def model(self):
        return plc_model(self.spec.props.get("model"))

    @property
    def W(self):
        return SIZES[self.model.style][0]

    @property
    def H(self):
        return SIZES[self.model.style][1]

    @property
    def xy_base(self) -> int:
        s = self.scene()
        return getattr(getattr(s, "owner", None), "xy_base", 8)

    def x_names(self) -> dict[int, str]:
        return {i: Device("X", i, self.xy_base).name for _, i in self.model.inputs}

    def y_names(self) -> list[str]:
        return [Device("Y", i, self.xy_base).name for i in sorted(self.model.y_terms().values())]

    # ---------- ขั้ว ----------
    def terminal_points(self) -> dict[str, QPointF]:
        m, r = self.model, self.body_rect()
        pts: dict[str, QPointF] = {}
        if m.style == "qrack":
            for terms, x0 in ((m.top, r.left() + 158), (m.bottom, r.left() + 224)):
                for i, t in enumerate(terms):        # ขั้วสกรู 2 แถวสลับ (แบบ 18 จุดของจริง)
                    pts[t] = QPointF(x0 + (22 if i % 2 else 0), r.top() + 76 + i * 7.6)
            return pts
        stagger = m.style != "s7"
        for row, y, d in ((m.top, r.top() + 12, 8), (m.bottom, r.bottom() - 12, -8)):
            step = (r.width() - 24) / (len(row) - 1)
            for i, t in enumerate(row):
                pts[t] = QPointF(r.left() + 12 + i * step, y + (d if stagger and i % 2 else 0))
        return pts

    # ---------- สัญญาณ ----------
    def set_inputs(self, x_in: dict[int, int]):
        """ผลจากตัวแก้วงจร → เขียนเฉพาะขา X ที่เปลี่ยน."""
        for i, name in self.x_names().items():
            v = int(x_in.get(i, 0))
            if self.x_in.get(i) != v:
                self.x_in[i] = v
                if self.active:
                    self.request_write.emit(name, v)
                self.update()

    def input_signals(self):
        if not self.active:
            return []
        return [(n, int(self.x_in.get(i, 0)), False) for i, n in self.x_names().items()]

    def apply_snapshot(self, snap):
        new = {i: int(bool(snap.get(Device("Y", i, self.xy_base).name, 0))) for i in self.model.y_terms().values()}
        if new != self.y:
            self.y = new
            self.update()

    def state_text(self) -> str:
        m = self.model
        on_x = [t for t, i in m.inputs if self.x_in.get(i)]
        on_y = [t for t, i in m.y_terms().items() if self.y.get(i)]
        return tr("{0} {1} · อินพุต ON: {2} · เอาต์พุต ON: {3}", m.brand, m.key,
                  ", ".join(on_x) or "-", ", ".join(on_y) or "-")

    # ---------- วาด ----------
    def paint_body(self, p):
        st = self.model.style
        getattr(self, f"_paint_{st}")(p, self.body_rect())

    def _screws(self, p, label="#E8ECF1", font=MICRO):
        """สกรูขั้ว + ชื่อ: แถวนอกชื่ออยู่ขอบนอก แถวในชื่ออยู่ด้านใน (แบบสกรูสลับ 2 แถวของจริง)."""
        r, top = self.body_rect(), set(self.model.top)
        for t, pt in self.terminal_points().items():
            pk.screw(p, pt.x(), pt.y(), 2.9)
            outer = pt.y() < r.top() + 16 if t in top else pt.y() > r.bottom() - 16
            above = outer if t in top else not outer
            _txt(p, QRectF(pt.x() - 13, pt.y() + (-11.5 if above else 3.5), 26, 8), label_of(t), label, font)

    def _io_leds(self, p, x0, y0, items, data, color, label="#2B323C", per_row=8, dx=11, dy=13, cap=True):
        for n, (t, i) in enumerate(items):
            cx, cy = x0 + (n % per_row) * dx, y0 + (n // per_row) * dy
            pk.led(p, cx, cy, bool(data.get(i)), color, 2.6)
            if cap:
                _txt(p, QRectF(cx - 7, cy + 2.5, 14, 6), label_of(t).lstrip("XY"), label, MICRO)

    def _status(self, p, x, y, names, dark=False, gap=11):
        for k, (name, col, on) in enumerate(names):
            pk.led(p, x, y + k * gap, on, col, 2.6)
            _txt(p, QRectF(x + 5, y + k * gap - 4, 40, 8), name, "#E8ECF1" if dark else "#2B323C", MICRO,
                 Qt.AlignLeft | Qt.AlignVCenter)

    def _covers(self, p, r, fill, h=30):
        _box(p, QRectF(r.left() + 3, r.top() + 2, r.width() - 6, h), fill, "#1B1F24")
        _box(p, QRectF(r.left() + 3, r.bottom() - h - 2, r.width() - 6, h), fill, "#1B1F24")

    def _paint_fx5u(self, p, r):
        m = self.model
        _box(p, r, "#E9ECEF", "#B8BEC6", 4)
        self._covers(p, r, "#3A4048")
        self._screws(p)
        mid = QRectF(r.left() + 6, r.top() + 36, r.width() - 12, r.height() - 72)
        _box(p, QRectF(mid.left(), mid.top(), 78, mid.height()), "#D9DDE2", None, 2)   # แผงซ้าย
        self._status(p, mid.left() + 8, mid.top() + 8, [("PWR", GREEN, True), ("ERR", RED, False),
                                                       ("P.RUN", GREEN, self.active), ("BAT", RED, False)], gap=9)
        _box(p, QRectF(mid.left() + 46, mid.top() + 6, 26, 22), "#2B3037", None, 2)       # RJ45
        _box(p, QRectF(mid.left() + 50, mid.top() + 12, 18, 12), "#0E1013", None, 1, False)
        _txt(p, QRectF(mid.left() + 40, mid.top() + 30, 40, 8), "RUN/STOP", "#5A6472", MICRO)
        _txt(p, QRectF(mid.left() + 90, mid.top() + 4, 150, 12), "MELSEC iQ-F", "#2B323C", SMALL, Qt.AlignLeft)
        _txt(p, QRectF(mid.left() + 90, mid.top() + 16, 150, 10), m.title, "#5A6472", TINY, Qt.AlignLeft)
        self._io_panel(p, QRectF(mid.right() - 128, mid.top() + 4, 124, mid.height() - 8), "#1E2329")

    def _io_panel(self, p, box: QRectF, fill, text="#C9CED6"):
        m = self.model
        _box(p, box, fill, None, 2, False)
        _txt(p, QRectF(box.left() + 2, box.top() + 2, 20, 8), "IN", text, MICRO, Qt.AlignLeft)
        self._io_leds(p, box.left() + 24, box.top() + 6, m.inputs, self.x_in, theme.SIGNAL_COLORS["X"], text,
                      per_row=8, dx=12, dy=11)
        ys = list(m.y_terms().items())
        oy = box.top() + 6 + 11 * ((len(m.inputs) + 7) // 8) + 2
        _txt(p, QRectF(box.left() + 2, oy - 4, 22, 8), "OUT", text, MICRO, Qt.AlignLeft)
        self._io_leds(p, box.left() + 24, oy, ys, self.y, theme.SIGNAL_COLORS["Y"], text, per_row=8, dx=12, dy=11)

    def _paint_fx3u(self, p, r):
        m = self.model
        _box(p, r, "#D8D5CD", "#A9A59B", 3)
        self._covers(p, r, "#50555C", 32)
        for y in (r.top() + 34, r.bottom() - 36):                       # บานพับฝาครอบ
            p.setPen(QPen(QColor("#8E8A80"), 1))
            p.drawLine(QPointF(r.left() + 4, y), QPointF(r.right() - 4, y))
        self._screws(p)
        mid = QRectF(r.left() + 8, r.top() + 40, r.width() - 16, r.height() - 80)
        self._status(p, mid.left() + 4, mid.top() + 6, [("POWER", GREEN, True), ("RUN", GREEN, self.active),
                                                       ("BATT", RED, False), ("ERROR", RED, False)], gap=9)
        p.setBrush(QColor("#3A3E44"))
        p.setPen(QPen(QColor("#1B1F24"), 1))
        p.drawEllipse(QPointF(mid.left() + 72, mid.center().y()), 9, 9)             # พอร์ต peripheral
        _txt(p, QRectF(mid.left() + 92, mid.top() + 6, 140, 16), "FX3U-32M", "#2B323C", QFont("Segoe UI", 11, QFont.Bold),
             Qt.AlignLeft)
        _txt(p, QRectF(mid.left() + 92, mid.top() + 24, 140, 10), m.title, "#5A6472", TINY, Qt.AlignLeft)
        self._io_panel(p, QRectF(mid.right() - 124, mid.top() + 2, 122, mid.height() - 4), "#E6E3DB", "#3A3E44")

    def _paint_s7(self, p, r):
        m = self.model
        _box(p, r, "#C9CDD1", "#8F959C", 3)
        for y in (r.top() + 2, r.bottom() - 32):                         # ฝาปิดขั้วสีเข้ม
            _box(p, QRectF(r.left() + 3, y, r.width() - 6, 30), "#3D4249", "#1B1F24")
        self._screws(p)
        mid = QRectF(r.left() + 6, r.top() + 36, r.width() - 12, r.height() - 72)
        _box(p, mid, "#2E3238", None, 2)
        self._status(p, mid.left() + 8, mid.top() + 8, [("RUN/STOP", GREEN, True), ("ERROR", RED, False),
                                                       ("MAINT", AMBER, False)], dark=True, gap=10)
        _txt(p, QRectF(mid.left() + 70, mid.top() + 4, 160, 12), "S7-1200", "#E8ECF1", SMALL, Qt.AlignLeft)
        _txt(p, QRectF(mid.left() + 70, mid.top() + 16, 180, 10), m.title, "#AEB6C0", TINY, Qt.AlignLeft)
        _box(p, QRectF(mid.left() + 70, mid.bottom() - 26, 30, 20), "#1A1D21", "#5A6472", 1, False)   # PROFINET
        _txt(p, QRectF(mid.left() + 102, mid.bottom() - 20, 40, 8), "X1 P1", "#AEB6C0", MICRO, Qt.AlignLeft)
        ins = m.inputs
        qs = list(m.y_terms().items())
        bx = mid.right() - 150
        for k, (lab, items, data, col) in enumerate((("DI a", ins[:8], self.x_in, "X"), ("DI b", ins[8:], self.x_in, "X"),
                                                     ("DQ a", qs[:8], self.y, "Y"), ("DQ b", qs[8:], self.y, "Y"))):
            y = mid.top() + 8 + k * 11
            _txt(p, QRectF(bx - 2, y - 4, 26, 8), lab, "#AEB6C0", MICRO, Qt.AlignLeft)
            self._io_leds(p, bx + 30, y, items, data, theme.SIGNAL_COLORS[col], cap=False, dx=13)

    def _paint_cp1e(self, p, r):
        m = self.model
        _box(p, r, "#ECEAE3", "#B5B1A6", 3)
        self._covers(p, r, "#202326", 30)
        self._screws(p)
        mid = QRectF(r.left() + 8, r.top() + 38, r.width() - 16, r.height() - 76)
        self._status(p, mid.left() + 4, mid.top() + 4, [("POWER", GREEN, True), ("RUN", GREEN, self.active),
                                                       ("ERR/ALM", RED, False), ("INH", AMBER, False),
                                                       ("PRPHL", AMBER, False), ("BKUP", AMBER, False)], gap=7)
        _box(p, QRectF(mid.left() + 56, mid.top() + 6, 14, 10), "#9AA0A8", "#5A6472", 1, False)       # USB
        _txt(p, QRectF(mid.left() + 80, mid.top() + 4, 120, 16), "CP1E", "#2B323C", QFont("Segoe UI", 11, QFont.Bold),
             Qt.AlignLeft)
        _txt(p, QRectF(mid.left() + 80, mid.top() + 22, 140, 10), "N30DR-A", "#5A6472", TINY, Qt.AlignLeft)
        box = QRectF(mid.right() - 150, mid.top() + 2, 148, mid.height() - 4)
        _box(p, box, "#2A2D31", None, 2, False)
        for k, (lab, items, data, col) in enumerate((("CH 0", m.inputs[:12], self.x_in, "X"),
                                                     ("CH 1", m.inputs[12:], self.x_in, "X"),
                                                     ("CH 100", list(m.y_terms().items())[:8], self.y, "Y"),
                                                     ("CH 101", list(m.y_terms().items())[8:], self.y, "Y"))):
            y = box.top() + 8 + k * 11
            _txt(p, QRectF(box.left() + 3, y - 4, 30, 8), lab, "#C9CED6", MICRO, Qt.AlignLeft)
            self._io_leds(p, box.left() + 36, y, items, data, theme.SIGNAL_COLORS[col], cap=False, per_row=12, dx=9)

    def _paint_m221(self, p, r):
        """Modicon M221: ตัวขาว ฝาขั้วเทาเข้ม ไฟสถานะซ้าย ไฟ I/O ขวา."""
        m = self.model
        _box(p, r, "#F3F4F5", "#B9BEC4", 3)
        self._covers(p, r, "#3B4148", 32)
        self._screws(p)
        mid = QRectF(r.left() + 6, r.top() + 40, r.width() - 12, r.height() - 80)
        self._status(p, mid.left() + 6, mid.top() + 6, [("PWR", GREEN, True), ("RUN", GREEN, self.active),
                                                       ("ERR", RED, False), ("STAT", GREEN, False)], gap=9)
        _txt(p, QRectF(mid.left() + 56, mid.top() + 4, 120, 14), "Modicon M221", "#2B323C", SMALL, Qt.AlignLeft)
        _txt(p, QRectF(mid.left() + 56, mid.top() + 18, 120, 10), m.title, "#5A6472", TINY, Qt.AlignLeft)
        _box(p, QRectF(mid.left() + 56, mid.bottom() - 26, 26, 20), "#2B3037", None, 2)        # Ethernet
        _box(p, QRectF(mid.left() + 88, mid.bottom() - 22, 16, 12), "#8C939C", None, 1)        # USB mini
        box = QRectF(mid.right() - 120, mid.top() + 2, 118, mid.height() - 4)
        _box(p, box, "#2A2F35", None, 2, False)
        for k, (lab, items, data, col) in enumerate((("IN", m.inputs, self.x_in, "X"),
                                                     ("OUT", list(m.y_terms().items()), self.y, "Y"))):
            y = box.top() + 10 + k * 18
            _txt(p, QRectF(box.left() + 3, y - 4, 24, 8), lab, "#C9CED6", MICRO, Qt.AlignLeft)
            self._io_leds(p, box.left() + 28, y, items, data, theme.SIGNAL_COLORS[col], "#C9CED6", per_row=9, dx=9.5,
                          cap=False)

    def _paint_qrack(self, p, r):
        _box(p, r, "#2A2E34", "#14171B", 3)                                    # ฐาน (base unit)
        for y in (r.top() + 8, r.bottom() - 8):
            p.setPen(QPen(QColor("#4A5058"), 2))
            p.drawLine(QPointF(r.left() + 6, y), QPointF(r.right() - 6, y))
        mods = [("Q61P", 56), ("Q03UDE", 52), ("QX40", 66), ("QY10", 66)]
        x = r.left() + 8
        rects = []
        for name, w in mods:
            mr = QRectF(x, r.top() + 14, w - 4, r.height() - 28)
            _box(p, mr, "#C8CCD2", "#7D848C", 2)
            _txt(p, QRectF(mr.left(), mr.top() + 3, mr.width(), 9), name, "#2B323C", TINY)
            rects.append(mr)
            x += w
        pw, cpu, qx, qy = rects
        self._status(p, pw.left() + 8, pw.top() + 20, [("POWER", GREEN, True)], gap=9)
        for k, t in enumerate(("INPUT", "100-240VAC")):
            _txt(p, QRectF(pw.left(), pw.top() + 40 + k * 9, pw.width(), 8), t, "#5A6472", MICRO)
        self._status(p, cpu.left() + 6, cpu.top() + 20, [("MODE", GREEN, True), ("RUN", GREEN, self.active),
                                                        ("ERR.", RED, False), ("USER", RED, False),
                                                        ("BAT.", AMBER, False), ("BOOT", GREEN, False)], gap=8)
        _box(p, QRectF(cpu.left() + 10, cpu.bottom() - 34, 26, 20), "#1A1D21", "#5A6472", 1, False)
        m = self.model
        for mr, items, data, col in ((qx, m.inputs, self.x_in, "X"), (qy, list(m.y_terms().items()), self.y, "Y")):
            win = QRectF(mr.left() + 4, mr.top() + 14, mr.width() - 8, 34)
            _box(p, win, "#15181C", None, 1, False)
            self._io_leds(p, win.left() + 6, win.top() + 7, items, data, theme.SIGNAL_COLORS[col], "#C9CED6",
                          per_row=8, dx=6.6, dy=15, cap=False)
            for k in range(2):
                _txt(p, QRectF(win.left(), win.top() + 10 + k * 15, win.width(), 6), "0 … 7" if k == 0 else "8 … F",
                     "#8C96A3", MICRO)
            _box(p, QRectF(mr.left() + 3, mr.top() + 56, mr.width() - 6, mr.height() - 60), "#30353C", None, 1, False)
        for t, pt in self.terminal_points().items():
            pk.screw(p, pt.x(), pt.y(), 2.7)
            left = (m.top.index(t) if t in m.top else m.bottom.index(t)) % 2 == 0
            _txt(p, QRectF(pt.x() + (-22 if left else 4), pt.y() - 4, 18, 8), label_of(t), "#E8ECF1", MICRO,
                 (Qt.AlignRight if left else Qt.AlignLeft) | Qt.AlignVCenter)


class BusbarItem(DeviceItem):
    """เทอร์มินัลบล็อก/บัสบาร์ 6 ขั้วที่ต่อถึงกันหมด — ใช้แจกไฟ +24V / 0V ไปหลายอุปกรณ์."""
    W, H = 132, 26

    def terminal_points(self) -> dict[str, QPointF]:
        r = self.body_rect()
        ts = terminals("busbar")
        step = (r.width() - 20) / (len(ts) - 1)
        return {t: QPointF(r.left() + 10 + i * step, r.center().y()) for i, t in enumerate(ts)}

    def state_text(self) -> str:
        return tr("ขั้ว 1–6 ต่อถึงกันหมด")

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 3, fill="#3A4250", edge="#56606F")
        p.setPen(QPen(QColor("#C9A227"), 4))
        p.drawLine(QPointF(r.left() + 8, r.center().y()), QPointF(r.right() - 8, r.center().y()))
        for t, pt in self.terminal_points().items():
            pk.screw(p, pt.x(), pt.y(), 3.2)


class Supply3Item(DeviceItem):
    """แหล่งจ่ายไฟ 3 เฟส 380/220 V: ขั้ว L1 L2 L3 N PE + ไฟแสดงเฟส · คลิก = เปิด/ปิดสวิตช์ตัดตอน."""
    W, H = 150, 58
    FAULTS = {"lost_l3": tr("ไฟเฟส L3 หาย (ขาดเฟส)"), "lost_all": tr("ไฟดับ (ไม่มีไฟเข้าตู้)")}
    COLORS = {"L1": "#A0622D", "L2": "#2B2F35", "L3": "#9AA3AE", "3P|N": "#3B82F6", "3P|PE": "#4CAF50"}
    KIND, TITLE = "supply3", "3~ 380 V"

    def __init__(self, spec):
        super().__init__(spec)
        self.on = True

    def phases_ok(self) -> tuple[str, ...]:
        if not self.on or self.fault == "lost_all":
            return ()
        return ("L1", "L2") if self.fault == "lost_l3" else ("L1", "L2", "L3")

    def on_press(self, pos):
        self.on = not self.on
        self.update()

    def state_text(self) -> str:
        ph = self.phases_ok()
        if not ph:
            return tr("ปิด (ไม่มีไฟ)")
        return tr("มีไฟ {0} · 380 V ระหว่างเฟส", " ".join(ph))

    def terminal_points(self) -> dict[str, QPointF]:
        r = self.body_rect()
        ts = terminals(self.KIND)
        step = (r.width() - 24) / (len(ts) - 1)
        return {t: QPointF(r.left() + 12 + i * step, r.top() + 12) for i, t in enumerate(ts)}

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 4, fill="#3A4250", edge="#56606F")
        head = QRectF(r.left() + 4, r.bottom() - 25, r.width() - 8, 21)
        _box(p, head, "#2A3038", "#4A5260", 2, False)
        ph = self.phases_ok()
        for i, name in enumerate([t for t in terminals(self.KIND) if t in ("L", "L1", "L2", "L3")]):
            x = head.left() + 14 + i * 22
            pk.led(p, x, head.center().y(), name in ph, "#FFB020", 3)
            _txt(p, QRectF(x + 4, head.top(), 18, head.height()), name, "#E8ECF1", MICRO, Qt.AlignLeft | Qt.AlignVCenter)
        _txt(p, QRectF(head.right() - 60, head.top(), 56, head.height()), self.TITLE, "#E8ECF1", SMALL,
             Qt.AlignRight | Qt.AlignVCenter)
        for t, pt in self.terminal_points().items():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.COLORS[t]))
            p.drawRoundedRect(QRectF(pt.x() - 9, pt.y() - 8, 18, 16), 2, 2)
            pk.screw(p, pt.x(), pt.y(), 3.2)
            _txt(p, QRectF(pt.x() - 12, pt.y() + 8, 24, 8), label_of(t), "#E8ECF1", MICRO)


class Supply1Item(Supply3Item):
    """แหล่งจ่ายไฟ 1 เฟส 220 V: ขั้ว L N PE · คลิก = เปิด/ปิด."""
    W, H = 110, 58
    FAULTS = {"lost_all": tr("ไฟดับ (ไม่มีไฟเข้าตู้)")}
    COLORS = {"L": "#A0622D", "N": "#3B82F6", "1P|PE": "#4CAF50"}
    KIND, TITLE = "supply1", "1~ 220 V"

    def phases_ok(self) -> tuple[str, ...]:
        return () if not self.on or self.fault == "lost_all" else ("L",)

    def state_text(self) -> str:
        return tr("มีไฟ 220 V (L–N)") if self.phases_ok() else tr("ปิด (ไม่มีไฟ)")


class SupplyDCItem(Supply3Item):
    """แหล่งจ่ายไฟ DC แบบตั้งโต๊ะ: จอแสดงแรงดัน + ขั้ว + / − · คลิก = เปิด/ปิด."""
    W, H = 96, 62
    FAULTS = {"lost_all": tr("ไฟดับ (ไม่มีไฟออก)")}
    COLORS = {"+V": "#D33A3A", "-V": "#2B2F35"}
    KIND = "supply_dc"

    def volts(self) -> float:
        try:
            v = float(self.spec.props.get("volts", 24) or 24)
        except (TypeError, ValueError):
            v = 24.0
        return v if self.on and self.fault != "lost_all" else 0.0

    def phases_ok(self) -> tuple[str, ...]:
        return ("+",) if self.volts() > 0 else ()

    def state_text(self) -> str:
        v = self.volts()
        return tr("จ่าย {0:g} VDC", v) if v else tr("ปิด (ไม่มีไฟ)")

    def terminal_points(self) -> dict[str, QPointF]:
        r = self.body_rect()
        return {"+V": QPointF(r.right() - 34, r.bottom() - 13), "-V": QPointF(r.right() - 13, r.bottom() - 13)}

    def paint_body(self, p):
        r = self.body_rect()
        pk.plate(p, r, 4, fill="#2F3540", edge="#56606F")
        disp = QRectF(r.left() + 6, r.top() + 6, r.width() - 12, 24)
        _box(p, disp, "#0B0F0C", "#4A5260", 2, False)
        v = self.volts()
        _txt(p, disp, f"{v:04.1f} V" if v else "--.- V", "#FF4D4D" if v else "#5A2020", SMALL)
        pk.led(p, r.left() + 12, r.bottom() - 13, bool(v), "#4CAF50", 3)
        _txt(p, QRectF(r.left() + 18, r.bottom() - 19, 28, 12), "DC", "#E8ECF1", MICRO, Qt.AlignLeft | Qt.AlignVCenter)
        for t, pt in self.terminal_points().items():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.COLORS[t]))
            p.drawEllipse(pt, 7.5, 7.5)
            pk.screw(p, pt.x(), pt.y(), 3.0)
            _txt(p, QRectF(pt.x() - 8, pt.y() - 19, 16, 8), "+" if t == "+V" else "−", "#E8ECF1", MICRO)


CLASSES = {"plc": PlcItem, "busbar": BusbarItem, "supply3": Supply3Item, "supply1": Supply1Item,
           "supply_dc": SupplyDCItem}
