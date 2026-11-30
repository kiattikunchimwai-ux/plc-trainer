"""เฟส 7.5 ข้อ 6: ไฟกำลัง 3 เฟสบนผังจริง — PLC → คอยล์ K1/K2 → มอเตอร์หมุนหน้า/กลับ, เฟสชนเฟส → เบรกเกอร์ทริป."""
import pytest
from PySide6.QtWidgets import QApplication

from plc_game.panel.catalog import CATALOG
from plc_game.panel.model import DeviceSpec, PanelDoc


@pytest.fixture
def view():
    QApplication.instance() or QApplication([])
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    yield v
    v.deleteLater()


def dev(kind, i, x=0, y=0, **props):
    return DeviceSpec(kind=kind, x=x, y=y, props={**CATALOG[kind].defaults, **props}, id=i)


# ชุดกลับทางมาตรฐาน: Q1 → K1 (ตรง) / K2 (สลับ L1↔L3) → F1 → M1 · คอยล์ K1 = Y0, K2 = Y1 ผ่าน OL 95-96
POWER = [("src:L1", "q1:1"), ("src:L2", "q1:3"), ("src:L3", "q1:5"),
         ("q1:2", "k1:1/L1"), ("q1:4", "k1:3/L2"), ("q1:6", "k1:5/L3"),
         ("q1:2", "k2:1/L1"), ("q1:4", "k2:3/L2"), ("q1:6", "k2:5/L3"),
         ("k1:2/T1", "f1:1/L1"), ("k1:4/T2", "f1:3/L2"), ("k1:6/T3", "f1:5/L3"),
         ("k2:2/T1", "f1:5/L3"), ("k2:4/T2", "f1:3/L2"), ("k2:6/T3", "f1:1/L1"),
         ("f1:2/T1", "m1:U"), ("f1:4/T2", "m1:V"), ("f1:6/T3", "m1:W")]
CONTROL = [("psu:+V", "f1:95"), ("f1:96", "plc:COM0"), ("plc:Y0", "k1:A1"), ("plc:Y1", "k2:A1"),
           ("k1:A2", "psu:-V"), ("k2:A2", "psu:-V")]


def panel(wires=POWER + CONTROL):
    devs = [dev("plc", "plc", 0, 0), dev("psu", "psu", -300, 0), dev("supply3", "src", -300, 250),
            dev("breaker", "q1", -100, 250, label="Q1"),
            dev("contactor", "k1", 0, 250, label="K1", address="Y0"),
            dev("contactor", "k2", 100, 250, label="K2", address="Y1"),
            dev("overload", "f1", 200, 250, label="F1", address="X5"),
            dev("motor_rev", "m1", 320, 250, label="M1", address="Y0", addr_rev="Y1", accel_s=0.0, decel_s=0.0)]
    return PanelDoc(name="3ph", devices=devs, wires=[{"a": a, "b": b, "color": ""} for a, b in wires])


def run(view, snap, n=4):
    view.apply_snapshot(snap)
    for _ in range(n):
        view.step(0.05)


def test_forward_reverse_by_contactors(view):
    view.load_doc(panel())
    view.set_run_mode(True)
    m = view.items_by_id["m1"]
    assert m.wired and not view.items_by_id["q1"].wired and not view.items_by_id["src"].wired
    run(view, {"Y0": 1})
    assert view.solution.motor_dir["m1"] == 1 and m.fwd and not m.rev
    run(view, {}, 10)
    assert view.solution.motor_dir["m1"] == 0 and not m.fwd
    run(view, {"Y1": 1})
    assert view.solution.motor_dir["m1"] == -1 and m.rev and not m.fwd


def test_both_contactors_trip_breaker(view):
    msgs = []
    view.status.connect(msgs.append)
    view.load_doc(panel())
    view.set_run_mode(True)
    run(view, {"Y0": 1, "Y1": 1})
    q1 = view.items_by_id["q1"]
    assert not q1.closed and q1.reason == "short"
    assert any("เฟสชนเฟส" in s for s in msgs)
    assert view.solution.motor_dir["m1"] == 0 and not view.solution.short3   # ตัดแล้ว ไม่ลัดต่อ


def test_ol_trip_drops_coil_and_lost_phase(view):
    msgs = []
    view.status.connect(msgs.append)
    view.load_doc(panel())
    view.set_run_mode(True)
    run(view, {"Y0": 1})
    view.items_by_id["f1"].set_actuated(True)                 # OL ทริป: 95-96 เปิด → คอยล์ K1 หลุด
    run(view, {"Y0": 1})
    assert view.solution.motor_dir["m1"] == 0 and not view.solution.energized["k1"]
    view.items_by_id["f1"].set_actuated(False)
    view.items_by_id["src"].fault = "lost_l3"
    run(view, {"Y0": 1})
    assert "m1" in view.solution.single_phase and any("ขาดเฟส" in s for s in msgs)


def test_auto_color_and_terminal_layout(view):
    from plc_game.ui.panel.wire_layer import auto_color, terminal_points
    assert auto_color("src:L1", "q1:1") == "brown" and auto_color("q1:4", "k1:3/L2") == "black"
    assert auto_color("f1:6/T3", "m1:W") == "grey" and auto_color("psu:+V", "f1:95") == "red"
    view.load_doc(panel())
    k1 = view.items_by_id["k1"]
    pts = terminal_points(k1)
    r = k1.body_rect()
    assert pts["1/L1"].y() < r.center().y() < pts["2/T1"].y()     # ไฟเข้าบน ไฟออกล่าง
    assert pts["A1"].y() < r.top()
