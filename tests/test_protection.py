"""เฟส 1: OL / ลัดวงจร เหมือนงานจริง — เบรกเกอร์/ฟิวส์ตัดไฟกำลัง, OL ต่อ 95-96 ตัดคอยล์ตรง."""
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from plc_game.panel import DeviceSpec, PanelDoc, physics  # noqa: E402
from plc_game.ui.panel.view import PanelView  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make(*specs):
    v = PanelView(xy_base=8)
    v.load_doc(PanelDoc(devices=list(specs)))
    v.set_run_mode(True)
    w = []
    v.request_write.connect(lambda a, x: w.append((a, x)))
    return v, w, list(v.items_by_id.values())


def run(v, s, dt=0.05):
    for _ in range(round(s / dt)):
        v.step(dt)


def snap(items, d):
    for it in items:
        it.apply_snapshot(d)


def paints(item):
    img = QImage(300, 200, QImage.Format_ARGB32)
    p = QPainter(img)
    p.translate(150, 100)
    item.paint_body(p)
    p.end()


def mrev(**kw):
    base = dict(address="Y0", addr_rev="Y1", fla=1.9, accel_s=0.5, decel_s=0.5)
    base.update(kw)
    return DeviceSpec.new("motor_rev", **base)


def brk(**kw):
    base = dict(address="X12", addr_motor="Y0", brk_type="mpcb", rating_a=2.0)
    base.update(kw)
    return DeviceSpec.new("breaker", **base)


# ---------------- สูตร ----------------
def test_physics_short_and_breaker():
    assert physics.short_current(1.9) == pytest.approx(38.0)
    assert physics.short_current(0) == 0
    th, why = physics.breaker_step(0, 40, 2.0, "mpcb")          # 20×In ≥ 13×In → แม่เหล็กตัดทันที
    assert why == "short"
    th, why = physics.breaker_step(0, 2.0, 2.0, "mpcb", dt=600)  # พิกัดพอดี ไม่ทริป
    assert why == ""
    th, why = physics.breaker_step(0, 12, 2.0, "mccb", "C")      # 6×In < 10×In (curve C) → ไม่ทันที
    assert why == ""
    assert physics.breaker_step(0, 12, 2.0, "mccb", "B")[1] == "short"   # curve B 5×In
    assert physics.breaker_step(0, 25, 2.0, "fuse")[1] == "short"
    assert physics.breaker_step(0, 5, 0, "fuse") == (0, "")             # ไม่ตั้งพิกัด = ไม่ทำอะไร
    # ทริปความร้อน: 3×In ต้องทริปในไม่กี่สิบวินาที
    th, t, why = 0.0, 0.0, ""
    while not why and t < 120:
        th, why = physics.breaker_step(th, 6.0, 2.0, "mpcb", dt=0.1)
        t += 0.1
    assert why == "overload" and 5 < t < 60
    assert physics.yd_current(15, "short", 0, 80) == pytest.approx(300)
    assert math.isinf(physics.ol_trip_time(1.05))


# ---------------- ลัดวงจร + เบรกเกอร์ ----------------
def test_reversing_short_trips_breaker_and_cuts_power(app):
    v, w, items = make(mrev(), brk())
    m, b = items
    snap(items, {"Y0": 1})
    run(v, 1.0)
    assert m.speed > 0.9 and b.closed and ("X12", 1) in w
    snap(items, {"Y0": 1, "Y1": 1})                     # สั่ง FWD+REV พร้อมกัน
    v.step(0.05)
    v.step(0.05)
    assert not b.closed and b.reason == "short" and b.peak == pytest.approx(38.0)
    assert ("X12", 0) in w                              # หน้าสัมผัสช่วยบอก PLC
    assert "ลัดวงจร" in b.state_text() and m.cut
    snap(items, {"Y0": 1})                              # แก้แล้วยังไม่หมุน — ไฟถูกตัด
    run(v, 1.0)
    assert m.speed == 0 and "ไฟถูกตัด" in m.state_text()
    b.on_press(None)                                    # รีเซ็ต (ทริปแม่เหล็ก ไม่ต้องรอเย็น)
    run(v, 1.0)
    assert b.closed and m.speed > 0.9
    paints(b)


def test_reset_while_still_shorted_trips_again(app):
    v, w, items = make(mrev(), brk())
    m, b = items
    snap(items, {"Y0": 1, "Y1": 1})
    run(v, 0.2)
    assert not b.closed
    b.on_press(None)
    assert "ยังลัดวงจร" in b.state_text()
    run(v, 0.2)
    assert not b.closed and b.reason == "short"


def test_breaker_manual_off_and_aux_fault(app):
    v, w, items = make(mrev(), brk())
    m, b = items
    b.on_press(None)                                    # โยกปิดด้วยมือ
    assert not b.closed and b.reason == "manual" and ("X12", 0) in w
    snap(items, {"Y0": 1})
    run(v, 0.5)
    assert m.speed == 0
    b.on_press(None)
    run(v, 0.2)
    assert b.closed and ("X12", 1) in w[-3:] or b.signal() == 1
    b.set_fault("aux_fail")
    assert b.signal() == 0 and b.closed


def test_breaker_overload_by_jam_and_hot_reset(app):
    v, w, items = make(mrev(), brk(rating_a=2.0))
    m, b = items
    m.set_fault("jammed")                               # ล็อกโรเตอร์ 6×FLA ≈ 11.4 A < 13×2 → ทริปความร้อน
    snap(items, {"Y0": 1})
    run(v, 30.0)
    assert not b.closed and b.reason == "overload"
    b.on_press(None)
    assert not b.closed and "ยังร้อน" in b.state_text()
    m.set_fault("")
    snap(items, {})
    run(v, 400.0)
    b.on_press(None)
    assert b.closed


def test_breaker_rating_from_motor_fla(app):
    _, _, (m, b) = make(mrev(fla=4.0), brk(rating_a=0))
    assert b.rating() == pytest.approx(4.6)


def test_fuse_blows_and_must_be_replaced(app):
    v, w, items = make(mrev(), brk(brk_type="fuse", rating_a=2.0))
    m, b = items
    snap(items, {"Y0": 1, "Y1": 1})
    run(v, 0.2)
    assert not b.closed and "ฟิวส์ขาด" in b.state_text() and "เปลี่ยนฟิวส์" in b.state_text()
    paints(b)
    snap(items, {})
    b.on_press(None)
    assert b.closed and "เปลี่ยนฟิวส์ใหม่" in b.state_text()


def test_short_without_breaker_shows_current(app):
    v, _, (m,) = make(mrev())
    snap([m], {"Y0": 1, "Y1": 1})
    run(v, 0.2)
    assert m.is_shorted() and m.current_a == pytest.approx(38.0)
    assert "เบรกเกอร์" in m.state_text() and "ลัดวงจร" in m.motor_text()


def test_yd_short_trips_breaker(app):
    yd = DeviceSpec.new("motor_yd", address="Y0", addr_star="Y1", addr_delta="Y2", fla=15, accel_s=4.0)
    v, _, items = make(yd, brk(rating_a=17))
    m, b = items
    snap(items, {"Y0": 1, "Y1": 1, "Y2": 1})
    run(v, 0.2)
    assert not b.closed and b.reason == "short" and m.mode == "off" and m.cut
    assert not m.ol_tripped                             # ลัดวงจรเป็นงานของเบรกเกอร์ ไม่ใช่ OL


# ---------------- OL ต่อ 95-96 ตัดคอยล์ ----------------
def ol(**kw):
    base = dict(address="X7", contact="NC", addr_motor="Y0", ir_a=1.9, trip_class="10", reset="manual")
    base.update(kw)
    return DeviceSpec.new("overload", **base)


def test_hardwired_ol_stops_motor_without_plc(app):
    mot = DeviceSpec.new("motor", address="Y0", fla=1.9, accel_s=0.5)
    v, w, items = make(mot, ol(hardwire="on"))
    m, o = items
    snap(items, {"Y0": 1})
    run(v, 1.0)
    assert m.speed > 0.9
    o.on_press(None)                                    # ทริป (คลิก) — PLC ยังสั่ง Y0 อยู่
    run(v, 2.0)
    assert o.tripped and m.speed == 0 and "OL1" in m.cut
    o.on_press(None)                                    # เย็นอยู่ → รีเซ็ตได้
    run(v, 1.0)
    assert m.speed > 0.9 and not m.cut


def test_ol_without_hardwire_keeps_old_behaviour(app):
    mot = DeviceSpec.new("motor", address="Y0", fla=1.9, accel_s=0.5)
    v, w, items = make(mot, ol(hardwire="off"))
    m, o = items
    snap(items, {"Y0": 1})
    o.on_press(None)
    run(v, 1.0)
    assert o.tripped and m.speed > 0.9 and not m.cut    # PLC ต้องหยุดเอง (พฤติกรรมเดิม)


def test_simple_ol_trips_on_short(app):
    """OL โหมดง่าย (ไม่ตั้ง Ir) เฝ้ามอเตอร์กลับทาง → ลัดวงจรแล้วทริปใน ~1 s."""
    v, w, items = make(mrev(fla=0), ol(ir_a=0, addr_motor="Y0", hardwire="on"))
    m, o = items
    snap(items, {"Y0": 1, "Y1": 1})
    run(v, 1.2)
    assert o.tripped and ("X7", 0) in w
    run(v, 0.1)
    assert m.cut and not m.is_shorted()


def test_dc_motor_short_trips_fuse(app):
    dc = DeviceSpec.new("dc_motor", address="Y0", addr_rev="Y1", drive="brushed")
    v, _, items = make(dc, brk(brk_type="fuse", rating_a=3.0))
    m, b = items
    snap(items, {"Y0": 1})
    run(v, 1.0)
    assert m.speed > 0.9 and b.closed
    snap(items, {"Y0": 1, "Y1": 1})
    run(v, 0.2)
    assert not b.closed and b.reason == "short" and m.cut and "ไฟถูกตัด" in m.state_text()


def test_analyzer_mentions_breaker():
    from plc_game.ai.analyzer import analyze_live
    m = DeviceSpec.new("motor_rev", address="Y0", addr_rev="Y1")
    hist = [(0.0, {}), (1.0, {"Y0": 1, "Y1": 1}), (2.0, {})]
    plain = analyze_live(hist, [m])
    assert any("วางเบรกเกอร์" in f.title for f in plain)
    with_b = analyze_live(hist, [m, DeviceSpec.new("breaker", label="Q1", addr_motor="Y0")])
    assert any("Q1" in f.title and f.level == "info" for f in with_b)
    ok = analyze_live([(0.0, {}), (1.0, {"Y0": 1}), (2.0, {})], [m])
    assert not any("เบรกเกอร์" in f.title for f in ok)
