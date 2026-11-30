"""เอนโค้ดเดอร์ติดเพลามอเตอร์ + ตัวนับความเร็วสูง → D (นับลงเมื่อหมุนกลับ) + หน้าตาตามยี่ห้อ."""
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
    v.request_write_word.connect(lambda a, x: w.append((a, x, "w")))
    return v, w, {it.spec.kind: it for it in v.items_by_id.values()}


def run(v, s, dt=0.05):
    for _ in range(round(s / dt)):
        v.step(dt)


def enc(link, **kw):
    base = dict(address="X3", addr_motor="", addr_count="D70", link_motor=link, ppr=100)
    base.update(kw)
    return DeviceSpec.new("encoder", **base)


def test_physics():
    assert physics.shaft_encoder_hz(1500, 100) == pytest.approx(2500)
    assert physics.shaft_encoder_hz(-5, 100) == 0
    assert physics.wrap_counter(2**31) == -2**31 and physics.wrap_counter(-5) == -5


def test_shaft_mounted_counts_all_pulses(app):
    m = DeviceSpec.new("motor", address="Y0", rpm=600, accel_s=0.0, decel_s=0.0)
    v, w, it = make(m, enc(m.id))
    e = it["encoder"]
    it["motor"].apply_snapshot({"Y0": 1})
    run(v, 1.0)
    assert e.hz == pytest.approx(1000)                    # 600 rpm ÷ 60 × 100 PPR
    assert e.hsc == pytest.approx(1000, abs=60)           # ตัวนับเร็วนับครบ แม้เร็วเกินรอบสแกน
    assert ("D70", e.hsc, "w") in w and ("D70", e.hsc, True) in e.input_signals()
    assert "เร็วเกิน" in e.state_text() and "ตัวนับเร็ว" in e.state_text()
    it["motor"].apply_snapshot({"Y0": 0})
    run(v, 0.5)
    n = e.hsc
    run(v, 0.5)
    assert e.hsc == n and not e.running()


def test_reverse_counts_down_and_phase_b_fault(app):
    m = DeviceSpec.new("motor_rev", address="Y0", addr_rev="Y1", rpm=600, accel_s=0.0, decel_s=0.0)
    v, w, it = make(m, enc(m.id))
    e, mo = it["encoder"], it["motor_rev"]
    mo.apply_snapshot({"Y0": 1})
    run(v, 0.5)
    up = e.hsc
    mo.apply_snapshot({"Y0": 0})
    run(v, 0.2)
    mo.apply_snapshot({"Y1": 1})
    run(v, 0.5)
    assert e.direction() == -1 and e.hsc < up - 300       # หมุนกลับ = นับลง
    e.fault = "phase_b"
    n = e.hsc
    run(v, 0.3)
    assert e.hsc > n                                      # เฟส B ขาด = นับขึ้นอย่างเดียว


def test_old_modes_unchanged(app):
    v, w, it = make(DeviceSpec.new("encoder", address="X3", addr_motor="Y0", pulse_hz=4))
    e = it["encoder"]
    e.apply_snapshot({"Y0": 1})
    run(v, 1.0)
    assert e.running() and e.count in (4, 5) and e.hz == 4          # พัลส์แรกนับตอนเริ่มหมุน
    assert all(len(s) == 3 for s in e.input_signals())


@pytest.mark.parametrize("brand", ["generic", "schneider", "siemens", "omron"])
def test_brand_paint(app, brand):
    m = DeviceSpec.new("motor", address="Y0")
    v, w, it = make(m, enc(m.id, brand=brand))
    it["motor"].apply_snapshot({"Y0": 1})
    run(v, 0.3)
    img = QImage(300, 200, QImage.Format_ARGB32)
    p = QPainter(img)
    p.translate(150, 100)
    it["encoder"].paint(p, None)
    p.end()
