"""เครื่องวัดรอบมอเตอร์ (tacho): อ่านรอบ → D, รอบต่ำ/รอบเกิน → X, หน่วงตอนสตาร์ท, ผูกมอเตอร์ได้หลายแบบ."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from plc_game.panel import DeviceSpec, PanelDoc, physics  # noqa: E402
from plc_game.panel.catalog import CATALOG  # noqa: E402
from plc_game.panel.knowledge import KNOW  # noqa: E402
from plc_game.panel.presets import PRESETS  # noqa: E402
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
    v.request_write_word.connect(lambda a, x: w.append((a, x, "w")))
    return v, w, {it.spec.kind: it for it in v.items_by_id.values()}


def run(v, s, dt=0.05):
    for _ in range(round(s / dt)):
        v.step(dt)


def motor(**kw):
    base = dict(address="Y0", rpm=1400, accel_s=1.0, decel_s=1.0)
    base.update(kw)
    return DeviceSpec.new("motor", **base)


def tacho(link, **kw):
    base = dict(address="D60", addr_low="X10", addr_high="X11", link_motor=link, low_rpm=300, high_rpm=0,
                start_delay_s=2, filter_ms=0)
    base.update(kw)
    return DeviceSpec.new("tacho", **base)


def test_physics_helpers():
    assert physics.tacho_filter(0, 1000, 0.1, 0) == 1000
    assert 0 < physics.tacho_filter(0, 1000, 0.05, 200) < 1000
    assert physics.speed_alarm(100, 300, 0, -1, 2) == (False, False)      # มอเตอร์ไม่ได้ไฟ = ไม่เตือน
    assert physics.speed_alarm(100, 300, 0, 1.0, 2) == (False, False)     # ยังอยู่ในช่วงหน่วงสตาร์ท
    assert physics.speed_alarm(100, 300, 0, 2.5, 2) == (True, False)
    assert physics.speed_alarm(1700, 0, 1600, 5, 2) == (False, True)


def test_reads_rpm_into_d(app):
    m = motor()
    v, w, it = make(m, tacho(m.id))
    t = it["tacho"]
    it["motor"].apply_snapshot({"Y0": 1})
    run(v, 1.5)
    assert t.value == 1400 and ("D60", 1400, "w") in w
    assert (("D60", 1400, True)) in t.input_signals()
    assert not t.low and "1400 rpm" in t.state_text()
    it["motor"].apply_snapshot({"Y0": 0})
    run(v, 1.5)
    assert t.value == 0 and not t.low                   # หยุดตามสั่ง = ไม่เตือนรอบต่ำ


def test_jam_trips_underspeed_after_start_delay(app):
    m = motor()
    v, w, it = make(m, tacho(m.id))
    t, mo = it["tacho"], it["motor"]
    mo.fault = "jammed"
    mo.apply_snapshot({"Y0": 1})
    run(v, 1.0)
    assert t.value == 0 and not t.low                   # ยังอยู่ในเวลาหน่วงสตาร์ท 2 s
    run(v, 1.5)
    assert t.low and ("X10", 1) in w and "รอบต่ำ" in t.state_text()
    mo.apply_snapshot({"Y0": 0})
    run(v, 0.1)
    assert not t.low and ("X10", 0) in w


def test_overspeed_and_unlinked(app):
    m = motor(rpm=2900)
    v, w, it = make(m, tacho(m.id, low_rpm=0, high_rpm=1600))
    it["motor"].apply_snapshot({"Y0": 1})
    run(v, 1.5)
    assert it["tacho"].high and ("X11", 1) in w
    v, w, it = make(tacho(""))
    run(v, 0.5)
    assert it["tacho"].value == 0 and "ไม่ได้ผูก" in it["tacho"].state_text()


def test_links_vfd_and_stepper(app):
    vf = DeviceSpec.new("vfd", address="Y0", addr_hz="D0", motor_rpm=1450)
    v, w, it = make(vf, tacho(vf.id))
    it["vfd"].apply_snapshot({"Y0": 1, "D0": 500})        # 50.0 Hz
    run(v, 6.0)
    assert it["tacho"].value == pytest.approx(1450, abs=15)
    st = DeviceSpec.new("stepper")
    v, w, it = make(st, tacho(st.id))
    s = it["stepper"]
    s.v = s.spr * 5                                      # 5 รอบ/วินาที = 300 rpm
    s.ena = True
    from plc_game.ui.panel.items_ext3 import source_rpm
    assert source_rpm(s) == (pytest.approx(300), True)


def test_faults(app):
    m = motor()
    v, w, it = make(m, tacho(m.id))
    t = it["tacho"]
    t.fault = "probe_gap"
    it["motor"].apply_snapshot({"Y0": 1})
    run(v, 3.0)
    assert t.value == 0 and t.low                       # อ่านไม่ได้ = ดูเหมือนรอบต่ำ
    t.fault = "relay_stuck"
    run(v, 0.1)
    assert t.low and t.high


def test_registration_and_paint(app):
    assert "tacho" in CATALOG and "tacho" in KNOW and PRESETS.get("tacho")
    m = motor()
    v, w, it = make(m, tacho(m.id))
    for t in (it["tacho"],):
        img = QImage(300, 200, QImage.Format_ARGB32)
        p = QPainter(img)
        p.translate(150, 100)
        t.paint(p, None)
        p.end()
