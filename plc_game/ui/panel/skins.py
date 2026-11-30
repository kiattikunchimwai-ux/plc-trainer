"""หน้าตาอุปกรณ์ตามยี่ห้อ (prop "brand") — วาดเองให้ใกล้ของจริง ไม่ใช้ภาพถ่าย/โลโก้.

ขนาดตัวอุปกรณ์ (body_rect) เท่าแบบทั่วไปทุกยี่ห้อ ผังเก่าจึงไม่เพี้ยน · brand ว่าง/"generic" = แบบเดิม
ปุ่ม/หลอด: Schneider (ขอบโลหะแบบ XB4) · Siemens (ขอบโลหะบาง ปุ่มยก แบบ 3SU1) · Omron (ขอบเหลี่ยมดำ แบบ A22NN/M22N)
คอนแทคเตอร์: Mitsubishi S-T10 · Schneider LC1D09 · Siemens 3RT2015 · Omron J7KNA-09
เซนเซอร์: Omron (E3Z / E2E) · Schneider (XU / XS) · Siemens (กล่องเทา ฝาเขียวอมฟ้า)
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QRadialGradient

from ...panel import brands as B
from .. import theme
from . import paintkit as pk

BRANDS = {"pilot": B.brands_of("pushbutton"), "contactor": B.brands_of("contactor"), "sensor": B.brands_of("sensor")}
# สีป้ายรุ่นตามโทนของแต่ละยี่ห้อ (พื้น, ตัวอักษร, แถบสี) — ไม่ใช้โลโก้
STYLE = {"mitsubishi": ("#ECEEF0", "#2B323C", "#D7263D"), "schneider": ("#2F3338", "#F2F5F8", "#3DCD58"),
         "siemens": ("#E9E7E1", "#1F3A44", "#009999"), "omron": ("#F2F4F7", "#1D2A3A", "#005EB8")}
OWN_TAG = {"pushbutton", "lit_button", "lamp", "contactor", "sensor", "plc"}   # วาดชื่อรุ่นเองแล้ว
BEZEL_KINDS = {"selector", "estop"}                                              # ใช้ pk.bezel → เปลี่ยนเป็นขอบตามยี่ห้อ
TINY = QFont("Segoe UI", 5, QFont.Bold)
MICRO = QFont("Segoe UI", 4.4)
CHROME = ((0, "#F4F6F8"), (0.35, "#AEB5BE"), (0.55, "#E6EAEE"), (1, "#7E8792"))


def brand(item) -> str:
    """ยี่ห้อที่ใช้ได้กับชนิดนี้ ("generic" ถ้าไม่ได้ตั้งหรือชนิดนี้ไม่มียี่ห้อนั้น)."""
    b = str(item.spec.props.get("brand") or "generic").lower()
    return b if B.model_of(item.spec.kind, b) else "generic"


def _tag(p, rect, text, color="#9AA4B1", font=MICRO, align=Qt.AlignRight | Qt.AlignBottom):
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(rect, align, text)


def _ring(p, c: QPointF, r_out, r_in, stops):
    rect = QRectF(c.x() - r_out, c.y() - r_out, 2 * r_out, 2 * r_out)
    p.setPen(QPen(pk.INK, 0.8))
    p.setBrush(pk.lin(rect, stops))
    p.drawEllipse(c, r_out, r_out)
    p.setBrush(QColor("#15181D"))
    p.drawEllipse(c, r_in, r_in)


def _bezel(p, b: str, c: QPointF, rad: float = 23.0):
    """ขอบปุ่ม/หลอด 22 มม. ตามยี่ห้อ (rad = รัศมีนอกโดยประมาณ) — คืนรัศมีช่องด้านใน."""
    k = rad / 23.0
    if b == "schneider":                       # ขอบโลหะหนา
        _ring(p, c, 23.5 * k, 18.6 * k, CHROME)
        return 18.0 * k
    if b == "siemens":                         # ขอบโลหะบาง + ปลอกดำ
        _ring(p, c, 22.5 * k, 20.2 * k, CHROME)
        p.setBrush(QColor("#22262C"))
        p.drawEllipse(c, 19.4 * k, 19.4 * k)
        return 16.6 * k
    sq = QRectF(c.x() - 23 * k, c.y() - 23 * k, 46 * k, 46 * k)  # omron: ขอบเหลี่ยมดำ
    p.setPen(QPen(pk.INK, 0.8))
    p.setBrush(pk.lin(sq, ((0, "#3C424A"), (1, "#14171B"))))
    p.drawRoundedRect(sq, 6 * k, 6 * k)
    p.setBrush(QColor("#0F1215"))
    p.drawEllipse(c, 19.2 * k, 19.2 * k)
    return 18.0 * k


def bezel_hook(item):
    """ฟังก์ชันแทน pk.bezel ระหว่างวาดตัวอุปกรณ์ (None = ใช้ขอบเดิม)."""
    b = brand(item)
    if item.spec.kind not in BEZEL_KINDS or b == "generic":
        return None
    return lambda p, c, rad: _bezel(p, b, c, rad)


def pilot_ring(item, p, c: QPointF, rad: float) -> bool:
    """ขอบ 22 มม. ตามยี่ห้อสำหรับอุปกรณ์ที่วาดขอบเอง (สวิตช์ 3 ตำแหน่ง, บัซเซอร์)."""
    b = brand(item)
    if b == "generic":
        return False
    _bezel(p, b, c, rad)
    return True


def paint_nameplate(item, p):
    """ป้ายรุ่นตามยี่ห้อ: อุปกรณ์หน้าตู้ = ตัวอักษรเล็กมุมขวาล่าง · อื่น ๆ = ป้ายคาดขอบล่างตัวเครื่อง."""
    kind = item.spec.kind
    b = brand(item)
    if b == "generic" or kind in OWN_TAG:
        return
    code = B.model_of(kind, b)
    r = item.body_rect()
    if kind in BEZEL_KINDS or kind in ("selector3", "buzzer"):
        _tag(p, QRectF(r.left() + 2, r.bottom() - 10, r.width() - 5, 9), code,
             "#5A4A00" if kind == "estop" else "#9AA4B1")
        return
    bg, ink, accent = STYLE[b]
    font = QFont("Segoe UI", 5.2, QFont.Bold)
    p.setFont(font)
    w = min(p.fontMetrics().horizontalAdvance(code) + 11, r.width())
    tag = QRectF(r.right() - w + 4, r.bottom() - 2.5, w, 9.5)
    p.setPen(QPen(QColor(0, 0, 0, 140), 0.8))
    p.setBrush(QColor(bg))
    p.drawRoundedRect(tag, 2, 2)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(accent))
    p.drawRect(QRectF(tag.left() + 1.5, tag.top() + 1.5, 3, tag.height() - 3))
    p.setPen(QColor(ink))
    p.drawText(tag.adjusted(6, 0, -2, 0), Qt.AlignVCenter | Qt.AlignLeft, code)




def paint_button(item, p) -> bool:
    b = brand(item)
    if b not in BRANDS["pilot"]:
        return False
    from .items import _color
    r = item.body_rect()
    pk.plate(p, r, 8)
    c = QPointF(0, 3)
    inner = _bezel(p, b, c)
    col = _color(item.prop("color", "green"))
    pressed = item.actuated
    rad = inner - (1.6 if pressed else 0.6)
    top = c + QPointF(0, 1.2 if pressed else (-1.2 if b == "siemens" else -0.4))
    if b == "siemens" and not pressed:          # ปุ่มยกสูง: เห็นขอบข้าง
        p.setPen(Qt.NoPen)
        p.setBrush(col.darker(240))
        p.drawEllipse(c + QPointF(0, 1.6), rad, rad)
    g = QRadialGradient(top + QPointF(-rad * 0.3, -rad * 0.35), rad * 1.4)
    base = col.darker(118) if pressed else col
    g.setColorAt(0, base.lighter(135))
    g.setColorAt(0.6, base)
    g.setColorAt(1, base.darker(150))
    p.setPen(QPen(col.darker(230), 1))
    p.setBrush(g)
    p.drawEllipse(top, rad, rad)
    if b == "schneider":                        # หน้าปุ่มเว้าเล็กน้อย
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(top, rad * 0.72, rad * 0.72)
    _tag(p, QRectF(r.left() + 2, r.bottom() - 10, r.width() - 5, 9), B.model_of(item.spec.kind, b))
    item.paint_contact_tag(p)
    item.paint_led(p, r.right() - 8, r.top() + 8)
    return True


def paint_lamp(item, p, k: float) -> bool:
    b = brand(item)
    if b not in BRANDS["pilot"]:
        return False
    from .items import _color
    r = item.body_rect()
    pk.plate(p, r, 8)
    c = QPointF(0, 0)
    inner = _bezel(p, b, c)
    col = _color(item.prop("color", "green"))
    if k > 0.02:                                 # แสงฟุ้ง
        halo = QRadialGradient(c, inner * 2.0)
        hc = QColor(col)
        hc.setAlpha(int(120 * k))
        halo.setColorAt(0, hc)
        halo.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, inner * 2.0, inner * 2.0)
    pk.dome(p, c, inner - 0.5, col, k)
    p.setBrush(Qt.NoBrush)                       # ลายเลนส์เฟรสเนล
    for i in range(1, 4):
        p.setPen(QPen(QColor(255, 255, 255, 30 + int(40 * k)), 0.7))
        p.drawEllipse(c, inner * i / 4, inner * i / 4)
    _tag(p, QRectF(r.left() + 2, r.bottom() - 10, r.width() - 5, 9), B.model_of("lamp", b))
    return True


# ---------- คอนแทคเตอร์ ----------
CONTACTOR = {   # สีตัว, สีฝาขั้ว, สีตัวอักษร, ชื่อรุ่น, บรรทัดสอง
    "mitsubishi": ("#E6E8EA", "#4A5058", "#2B323C", "S-T10", "AC-3 4kW"),
    "schneider": ("#B7BCC2", "#2B2F34", "#1D2228", "LC1D09", "AC-3 4kW"),
    "siemens": ("#CFCBC1", "#3E4349", "#2B323C", "3RT2015", "S00 3kW"),
    "omron": ("#ECEAE3", "#202326", "#2B323C", "J7KNA-09", "AC-3 4kW"),
}


def paint_contactor(item, p) -> bool:
    b = brand(item)
    if b not in CONTACTOR:
        return False
    body, cover, ink, model, line2 = CONTACTOR[b]
    r = item.body_rect()
    pk.plate(p, r, 4, fill=body, edge=QColor(body).lighter(108).name())
    if item.pulled:
        p.setPen(QPen(QColor(theme.SIGNAL_COLORS["Y"]), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 5, 5)
    for y, nums in ((r.top() + 3, ("1/L1", "3/L2", "5/L3")), (r.bottom() - 16, ("2/T1", "4/T2", "6/T3"))):
        strip = QRectF(r.left() + 4, y, r.width() - 8, 13)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(strip, ((0, QColor(cover).lighter(125).name()), (1, cover))))
        p.drawRoundedRect(strip, 2, 2)
        for x, n in zip((-18, 0, 18), nums):
            pk.screw(p, x, strip.center().y(), 3.4, angle=30)
            _tag(p, QRectF(x - 9, strip.bottom() - 0.5 if y < 0 else strip.top() - 6.5, 18, 6), n,
                 "#5A6472" if b != "schneider" else "#E8ECF1", MICRO, Qt.AlignCenter)
    front = QRectF(r.left() + 7, r.top() + 22, r.width() - 14, 30)
    if b == "schneider":                         # หน้าเทาเข้มมีขั้วคอยล์ A1/A2 ด้านหน้า
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#9DA3AA"))
        p.drawRoundedRect(front, 3, 3)
    elif b == "siemens":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#BDB8AD"))
        p.drawRoundedRect(front, 3, 3)
    p.setFont(QFont("Segoe UI", 5.6, QFont.Bold))
    p.setPen(QColor(ink))
    p.drawText(QRectF(front.left() + 1, front.top() + 1, 36, 9), Qt.AlignLeft | Qt.AlignVCenter, model)
    _tag(p, QRectF(front.left() + 1, front.top() + 10, 34, 7), line2, "#5A6472", MICRO, Qt.AlignLeft | Qt.AlignVCenter)
    _tag(p, QRectF(front.left() + 1, front.bottom() - 9, 30, 8), "A1  A2", ink, MICRO, Qt.AlignLeft | Qt.AlignVCenter)
    win = QRectF(front.right() - 12, front.top() + 3, 10, front.height() - 6)    # หน้าต่างแสดงการดูด
    p.setPen(QPen(pk.INK, 0.8))
    p.setBrush(QColor("#1A1E24"))
    p.drawRect(win)
    flag = QRectF(win.left() + 1.5, win.top() + (win.height() / 2 if item.pulled else 1.5), win.width() - 3,
                  win.height() / 2 - 1.5)
    p.setBrush(QColor("#E5484D" if item.pulled else "#22C55E") if b == "mitsubishi"
               else pk.lin(flag, ((0, "#FFB347"), (1, "#D9781A"))))
    p.drawRect(flag)
    pk.led(p, front.right() - 19, front.bottom() - 5, item.on, theme.SIGNAL_COLORS["Y"], 2.4)
    return True


# ---------- เซนเซอร์ ----------
def paint_sensor_body(item, p) -> bool:
    """ตัวเซนเซอร์ตามยี่ห้อ (ลำแสง/สนาม ใต้ตัว วาดต่อโดย SensorItem)."""
    b = brand(item)
    if b not in BRANDS["sensor"]:
        return False
    photo = item.sense == "photo"
    on = item.actuated
    pk.cable(p, [QPointF(-6, -16), QPointF(-16, -17), QPointF(-27, -12)], width=3)
    if photo and b == "omron":                   # E3Z: กล่องดำเล็ก เลนส์ด้านล่าง ไฟส้ม/เขียวด้านบน
        box = QRectF(-11, -20, 22, 38)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(box, ((0, "#3A3F46"), (1, "#121417")), vertical=False))
        p.drawRoundedRect(box, 2.5, 2.5)
        lens = QRectF(-7, 10, 14, 7)
        p.setBrush(pk.lin(lens, ((0, "#6B1F1F"), (1, "#2A0A0A"))))
        p.drawRoundedRect(lens, 1.5, 1.5)
        pk.led(p, -4, -15, on, "#FF9F1C", 2.2)
        pk.led(p, 4, -15, True, "#22C55E", 2.2)
        p.setPen(QPen(QColor("#5A626C"), 0.8))
        p.drawLine(QPointF(-7, -6), QPointF(7, -6))
    elif photo:                                  # Schneider XU / Siemens: ทรงกระบอกพลาสติก
        body = "#5C6670" if b == "schneider" else "#C8CBCE"
        cap = "#2B3036" if b == "schneider" else "#009B9B"
        pk.thread(p, QRectF(-9, -10, 18, 24))
        cyl = QRectF(-9, -10, 18, 24)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(cyl, ((0, QColor(body).lighter(130).name()), (0.5, body), (1, QColor(body).darker(140).name())),
                          vertical=False))
        p.drawRect(cyl)
        ct = QRectF(-9, -20, 18, 10)
        p.setBrush(pk.lin(ct, ((0, QColor(cap).lighter(130).name()), (1, cap)), vertical=False))
        p.drawRoundedRect(ct, 2, 2)
        pk.led(p, 0, -15, on, "#FF9F1C", 2.2)
        lens = QRectF(-8, 14, 16, 5)
        p.setBrush(QColor("#2A0A0A"))
        p.drawRoundedRect(lens, 1.5, 1.5)
        p.setPen(QPen(QColor("#F2F5F8" if b == "schneider" else "#5A6472"), 0.8))
        p.drawLine(QPointF(-6, 2), QPointF(6, 2))
    else:                                        # proximity: ทรงกระบอกเกลียวโลหะ + ฝาท้ายตามยี่ห้อ
        cap = {"omron": "#E8913A", "schneider": "#3A4048", "siemens": "#009B9B"}[b]
        ct = QRectF(-8, -20, 16, 8)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(ct, ((0, QColor(cap).lighter(130).name()), (1, cap)), vertical=False))
        p.drawRoundedRect(ct, 2, 2)
        pk.led(p, 0, -16, on, "#FF9F1C", 2.2)
        pk.thread(p, QRectF(-8, -12, 16, 26))
        pk.hex_nut(p, 0, -5, 24, 5)
        pk.hex_nut(p, 0, 8, 24, 5)
        face = QRectF(-8, 14, 16, 6)
        face_col = "#E8913A" if item.sense == "inductive" else "#3B7DD8"
        p.setBrush(pk.lin(face, ((0, QColor(face_col).lighter(140)), (1, face_col)), vertical=False))
        p.drawRoundedRect(face, 1.5, 1.5)
    code = {"omron": "E3Z" if photo else "E2E", "schneider": "XU" if photo else "XS",
            "siemens": "PXO" if photo else "PXI"}[b]
    p.setFont(QFont("Segoe UI", 7))
    p.setPen(QColor("#8C96A3"))
    p.drawText(QRectF(13, -6, 26, 12), Qt.AlignLeft | Qt.AlignVCenter, "NC" if item.nc else "NO")
    p.setFont(QFont("Segoe UI", 6, QFont.Bold))
    p.setPen(QColor("#9AC8FF"))
    p.drawText(QRectF(13, 5, 26, 12), Qt.AlignLeft | Qt.AlignVCenter, code)
    return True


# ---------- เอนโค้ดเดอร์ (มองจากด้านเพลา) ----------
def paint_encoder(item, p) -> bool:
    """Omron E6B2 (ตัวดำ Ø40) · Schneider XCC (หน้าแปลนเหลี่ยมอะลูมิเนียม Ø58) · Siemens 6FX2001 (ตัวเงิน + synchro flange)."""
    b = brand(item)
    if b == "generic":
        return False
    r = item.body_rect()
    pk.plate(p, r, 8)
    c = QPointF(0, 3)
    pk.cable(p, [QPointF(14, 14), QPointF(24, 22), QPointF(30, 28)], width=3.2)
    if b == "schneider":
        sq = QRectF(c.x() - 24, c.y() - 24, 48, 48)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(sq, CHROME))
        p.drawRoundedRect(sq, 4, 4)
        for dx, dy in ((-18, -18), (18, -18), (-18, 18), (18, 18)):
            pk.screw(p, c.x() + dx, c.y() + dy, 2.4)
        p.setBrush(pk.lin(sq, ((0, "#D9DDE2"), (1, "#8C949E"))))
        p.drawEllipse(c, 15, 15)
    elif b == "siemens":
        p.setPen(QPen(pk.INK, 0.8))
        rr = QRectF(c.x() - 24, c.y() - 24, 48, 48)
        p.setBrush(pk.lin(rr, CHROME))
        p.drawEllipse(c, 24, 24)
        for ang in (90, 210, 330):                      # ขาจับ synchro flange
            p.save()
            p.translate(c)
            p.rotate(ang)
            p.setBrush(QColor("#4A525E"))
            p.drawRoundedRect(QRectF(-4, -25.5, 8, 6), 1.5, 1.5)
            p.restore()
        p.setBrush(QColor("#3A4048"))
        p.drawEllipse(c, 11, 11)
    else:                                               # omron
        rr = QRectF(c.x() - 21, c.y() - 21, 42, 42)
        p.setPen(QPen(pk.INK, 0.8))
        p.setBrush(pk.lin(rr, ((0, "#4A5058"), (1, "#121417"))))
        p.drawEllipse(c, 21, 21)
        p.setPen(QPen(QColor("#5A6068"), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, 15, 15)
        for ang in (30, 150, 270):                      # รูสกรู M3 บนหน้า
            p.save()
            p.translate(c)
            p.rotate(ang)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#0A0B0D"))
            p.drawEllipse(QPointF(0, -18), 1.6, 1.6)
            p.restore()
    # เพลา Ø6 + รอยบาก (หมุนตามจริง)
    p.setPen(QPen(pk.INK, 0.8))
    p.setBrush(pk.ball(c, 6, "#C9D0DA", 0.8))
    p.drawEllipse(c, 6, 6)
    p.save()
    p.translate(c)
    p.rotate((item.phase * 360.0 / max(item.fnum("ppr") or 8, 1)) % 360)
    p.setPen(QPen(QColor("#4A525E"), 2.2, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(-3.5, -2), QPointF(3.5, -2))
    p.restore()
    if item.running():
        p.setPen(QPen(QColor(theme.SIGNAL_COLORS["X"]), 1.4))
        p.setBrush(Qt.NoBrush)
        span = 90 * 16 * (1 if item.direction() > 0 else -1)
        p.drawArc(QRectF(c.x() - 28, c.y() - 28, 56, 56), 100 * 16, -span)
    item.paint_contact_tag(p)
    item.paint_led(p, r.right() - 8, r.top() + 8)
    return True
