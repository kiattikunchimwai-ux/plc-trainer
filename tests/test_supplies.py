"""แหล่งจ่ายไฟ 1 เฟส 220 V และแหล่งจ่าย DC ปรับแรงดัน: ตัวแก้วงจร + บนผังจริง + ปุ่มเดินสายบนหน้าแรก."""
import pytest
from PySide6.QtWidgets import QApplication

from plc_game.panel.catalog import CATALOG
from plc_game.panel.circuit import PartState, solve
from plc_game.panel.knowledge import KNOW
from plc_game.panel.model import DeviceSpec, PanelDoc
from plc_game.panel.terminals import terminals


def test_terminals_and_catalog():
    assert terminals("supply1") == ["L", "N", "1P|PE"]
    assert terminals("supply_dc") == ["+V", "-V"]
    for k in ("supply1", "supply_dc"):
        assert CATALOG[k].category == "wiring" and k in KNOW


def _ac(*extra, on=True, brk=True):
    parts = [PartState("s", "supply1", source_ok=on), PartState("q1", "breaker", actuated=brk),
             PartState("k1", "contactor"), PartState("h1", "lamp")]
    w = [("s:L", "q1:1"), ("q1:2", "k1:A1"), ("k1:A2", "s:N"), ("q1:2", "h1:X1"), ("h1:X2", "s:N")]
    return parts, w + list(extra)


def test_single_phase_powers_ac_coil_and_lamp():
    s = solve(*_ac())
    assert s.energized["k1"] and s.energized["h1"] and not s.short3
    assert s.volts("k1:A1", "k1:A2") == pytest.approx(220, abs=1)
    assert solve(*_ac(on=False)).energized["k1"] is False
    assert solve(*_ac(brk=False)).energized["h1"] is False


def test_line_to_neutral_short():
    s = solve(*_ac(("q1:2", "s:N")))
    assert s.short3 and s.short_ln and not s.energized["k1"]


def test_ac_into_dc_is_short():
    parts, w = _ac()
    parts.append(PartState("dc", "supply_dc"))
    s = solve(parts, w + [("s:L", "dc:+V")])
    assert s.short3 and s.short


def test_dc_supply_voltage_and_load():
    parts = [PartState("dc", "supply_dc", model="12"), PartState("h1", "lamp")]
    s = solve(parts, [("dc:+V", "h1:X1"), ("h1:X2", "dc:-V")])
    assert s.energized["h1"] and s.volts("h1:X1", "h1:X2") == 12
    s = solve(parts, [("dc:+V", "dc:-V")])
    assert s.short
    s = solve([PartState("dc", "supply_dc", source_ok=False), PartState("h1", "lamp")],
              [("dc:+V", "h1:X1"), ("h1:X2", "dc:-V")])
    assert not s.energized["h1"]


def test_three_phase_neutral_gives_220():
    parts = [PartState("s3", "supply3"), PartState("k1", "contactor")]
    s = solve(parts, [("s3:L2", "k1:A1"), ("k1:A2", "s3:3P|N")])
    assert s.energized["k1"] and s.volts("k1:A1", "k1:A2") == pytest.approx(220, abs=1)
    assert s.volts("s3:L1", "s3:L2") == 380


@pytest.fixture
def view():
    QApplication.instance() or QApplication([])
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    yield v
    v.deleteLater()


def dev(kind, i, x=0, y=0, **props):
    return DeviceSpec(kind=kind, x=x, y=y, props={**CATALOG[kind].defaults, **props}, id=i)


def test_panel_dc_supply_drives_plc_input(view):
    """แหล่งจ่าย DC แทน PSU: ปุ่ม Start (sink) → X0 ของ PLC."""
    doc = PanelDoc(name="dc", devices=[dev("plc", "plc"), dev("supply_dc", "dc", -200, 0),
                                       dev("pushbutton", "pb", -200, 200, label="Start", address="X0")],
                   wires=[{"a": a, "b": b, "color": ""} for a, b in
                          (("dc:+V", "plc:S/S"), ("plc:X0", "pb:13"), ("pb:14", "dc:-V"))])
    writes = []
    view.request_write.connect(lambda a, v: writes.append((a, v)))
    view.load_doc(doc)
    view.set_run_mode(True)
    pb, dc = view.items_by_id["pb"], view.items_by_id["dc"]
    pb.set_actuated(True)
    view.step(0.05)
    assert view.solution.x_in.get(0) == 1 and view.solution.vdc == 24
    dc.on_press(None)                                            # ปิดแหล่งจ่าย → อินพุตหลุด
    view.step(0.05)
    assert not view.solution.x_in.get(0)
    assert not dc.phases_ok()


def test_panel_single_phase_breaker_trips_on_short(view):
    msgs = []
    view.status.connect(msgs.append)
    doc = PanelDoc(name="ac", devices=[dev("supply1", "s"), dev("breaker", "q1", 150, 0, label="Q1"),
                                       dev("lamp", "h1", 300, 0, label="H1", address="")],
                   wires=[{"a": a, "b": b, "color": ""} for a, b in
                          (("s:L", "q1:1"), ("q1:2", "h1:X1"), ("h1:X2", "s:N"), ("q1:2", "s:N"))])
    view.load_doc(doc)
    view.set_run_mode(True)
    view.step(0.05)
    assert not view.items_by_id["q1"].closed and any("L ชน N" in s for s in msgs)


def test_auto_color_l_n():
    from plc_game.ui.panel.wire_layer import auto_color
    assert auto_color("s:L", "q1:1") == "brown" and auto_color("h1:X2", "s:N") == "blue"
    assert auto_color("dc:+V", "plc:S/S") == "red"


def test_home_tab_has_wire_buttons(monkeypatch, tmp_path):
    QApplication.instance() or QApplication([])
    from plc_game import classroom
    from plc_game.levels import scores
    from plc_game.ui import state
    from plc_game.ui.shell import sidebar
    monkeypatch.setattr(state, "PANEL_DIR", tmp_path)
    monkeypatch.setattr(state, "STATE_FILE", tmp_path / "ui_state.json")
    monkeypatch.setattr(state, "_OLD_LAST", tmp_path / "last.txt")
    monkeypatch.setattr(sidebar, "ANIMATE", False)
    monkeypatch.setattr(classroom, "STUDENT_FILE", tmp_path / "students.json")
    monkeypatch.setattr(scores, "SCORE_FILE", tmp_path / "scores.json")
    from plc_game.ui.main_window import MainWindow
    w = MainWindow({"backend": "mock", "xy_base": 8})
    try:
        w.b_wire_home.setChecked(True)
        assert w.panel.wire_mode and w.b_wiremode.isChecked()
        w.b_meter_home.setChecked(True)                          # มัลติมิเตอร์ปิดโหมดเดินสาย
        assert not w.panel.wire_mode and not w.b_wire_home.isChecked() and w.b_meter.isChecked()
        w.b_meter.setChecked(False)
        assert not w.b_meter_home.isChecked()
        w.b_wiremode.setChecked(True)
        w.set_edit_mode(False)                                   # ออกจากแก้ไข → ปุ่มทั้งสองดับ
        assert not w.b_wire_home.isChecked() and not w.b_wiremode.isChecked()
    finally:
        w.shutdown()
        w.deleteLater()


def test_ac_into_plc_input_or_sensor_does_not_turn_on():
    """ไฟ 220 VAC เข้าขาอินพุต PLC / เซนเซอร์ = ไม่ทำงาน (ของจริงพัง) และแจ้ง ac_on_dc."""
    parts = [PartState("s", "supply1"), PartState("plc", "plc", model="FX5U-32MR"),
             PartState("ps", "sensor", actuated=True)]
    s = solve(parts, [("s:L", "plc:X0"), ("s:N", "plc:S/S"), ("s:L", "ps:BN"), ("ps:BU", "s:N")])
    assert not s.x_in.get(0) and not s.energized["ps"]
    assert {"plc", "ps"} <= s.ac_on_dc


def test_panel_warns_ac_on_dc_and_ln_short_without_breaker(view):
    msgs = []
    view.status.connect(msgs.append)
    doc = PanelDoc(name="x", devices=[dev("supply1", "s"), dev("plc", "plc", 200, 0)],
                   wires=[{"a": "s:L", "b": "plc:X0", "color": ""}, {"a": "s:N", "b": "plc:S/S", "color": ""}])
    view.load_doc(doc)
    view.set_run_mode(True)
    view.step(0.05)
    assert any("24 VDC" in m for m in msgs)
    view.load_doc(PanelDoc(name="y", devices=[dev("supply1", "s")], wires=[{"a": "s:L", "b": "s:N", "color": ""}]))
    view.set_run_mode(True)
    view.step(0.05)
    assert any("L ชน N และไม่มีเบรกเกอร์" in m for m in msgs)
