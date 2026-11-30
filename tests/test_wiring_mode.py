"""เฟส 7.3–7.5: โหมดเดินสายบนผังจริง (PanelView) — ผังทำงานตามสายที่ต่อ, ไฟล์/undo, มัลติมิเตอร์."""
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


def panel(wires):
    devs = [dev("plc", "plc", 0, 0), dev("psu", "psu", -300, 0),
            dev("pushbutton", "start", -200, 200, label="Start", address="X0"),
            dev("lamp", "run", 200, 200, label="Run", address="Y0")]
    return PanelDoc(name="w", devices=devs, wires=[{"a": a, "b": b, "color": ""} for a, b in wires])


GOOD = [("plc:S/S", "plc:24V"), ("plc:X0", "start:13"), ("start:14", "plc:0V"),
        ("psu:+V", "plc:COM0"), ("plc:Y0", "run:X1"), ("run:X2", "psu:-V")]


def test_old_panels_unchanged():
    d = PanelDoc(name="x", devices=[dev("lamp", "a")])
    assert "wires" not in d.to_json()
    d2 = PanelDoc.from_json(panel(GOOD).to_json())
    assert len(d2.wires) == 6 and d2.wires[0]["a"] == "plc:S/S"
    bad = panel([("plc:X0", "ghost:1")]).to_json()
    assert PanelDoc.from_json(bad).wires == []                 # สายที่อุปกรณ์หายไปถูกตัดทิ้ง


def test_wired_panel_runs_by_wires(view):
    bits = []
    view.request_write.connect(lambda a, v: bits.append((a, v)))
    view.load_doc(panel(GOOD))
    view.set_run_mode(True)
    view.step(0.05)
    start, lamp = view.items_by_id["start"], view.items_by_id["run"]
    assert start.wired and lamp.wired and not view.items_by_id["plc"].wired
    assert "Y0" in view.addresses() and "Y17" in view.addresses()
    bits.clear()
    start.set_actuated(True)
    view.step(0.05)
    assert bits == [("X0", 1)]                                 # มาจากตัว PLC (สาย) ไม่ใช่ปุ่มเอง
    view.apply_snapshot({"Y0": 1})
    view.step(0.05)
    assert lamp.on
    view.apply_snapshot({"Y0": 0})
    view.step(0.05)
    assert not lamp.on
    assert ("X0", 1, False) in view.input_states()


def test_missing_wire_means_no_signal(view):
    bits = []
    view.request_write.connect(lambda a, v: bits.append((a, v)))
    view.load_doc(panel([w for w in GOOD if w != ("plc:S/S", "plc:24V")]))   # ลืม S/S
    view.step(0.05)
    view.items_by_id["start"].set_actuated(True)
    view.step(0.05)
    assert ("X0", 1) not in bits
    view.apply_snapshot({"Y0": 1})
    view.step(0.05)
    assert view.items_by_id["run"].on                          # ฝั่งเอาต์พุตต่อถูก


def test_add_remove_wires_with_undo(view):
    view.load_doc(panel([]))
    view.set_run_mode(False)
    view.set_wire_mode(True)
    assert view.add_wire("plc:X0", "start:13")
    assert not view.add_wire("start:13", "plc:X0")             # ซ้ำ
    assert view.to_doc().wires[0]["color"] == "orange"
    assert view.add_wire("psu:+V", "plc:COM0") and view.to_doc().wires[1]["color"] == "red"
    view.undo.undo()
    assert len(view.wires) == 1
    view.undo.redo()
    assert len(view.wires) == 2
    view.wire_items[0].setSelected(True)
    view.remove_selected()
    assert len(view.wires) == 1 and view.wires[0]["a"] == "psu:+V"
    view.set_wire_mode(False)
    view.items_by_id["psu"].setSelected(True)
    view.remove_selected()
    assert view.wires == []                                    # ลบอุปกรณ์ → สายของมันหายด้วย


def test_terminal_hit_and_meter(view):
    view.load_doc(panel(GOOD))
    view.step(0.05)
    from plc_game.ui.panel.wire_layer import terminal_points
    it = view.items_by_id["start"]
    sp = it.mapToScene(terminal_points(it)["13"])
    assert view.terminal_at(sp) == "start:13"
    view.set_meter_mode(True)
    view.meter = ["plc:24V", "plc:0V"]
    assert view.meter_reading() == "+24.0 V"
    view.meter = ["plc:X0", "plc:0V"]                          # ปุ่มยังไม่กด: X0 ลอย
    assert "ไม่ต่อ" in view.meter_reading()
    view.items_by_id["start"].set_actuated(True)
    view.step(0.05)
    assert view.meter_reading() == "+0.0 V"


def test_short_circuit_status(view):
    msgs = []
    view.status.connect(msgs.append)
    view.load_doc(panel(GOOD + [("psu:+V", "psu:-V")]))
    view.step(0.05)
    assert view.solution.short and any("ลัดวงจร" in m for m in msgs)
    view.apply_snapshot({"Y0": 1})
    view.step(0.05)
    assert not view.items_by_id["run"].on

