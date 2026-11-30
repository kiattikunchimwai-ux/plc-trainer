"""เฟส 3: วาล์วนิวแมติกแยกตัว + วงจรลมล้วน (มือ/ลูกกลิ้ง/ลมสั่ง/AND/หน่วงเวลา) + FRL/ปรับความเร็ว + ปุ่มมีไฟ/PSU."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from plc_game.panel import DeviceSpec, PanelDoc  # noqa: E402
from plc_game.panel import pneumatic as pn  # noqa: E402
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
    by = {it.spec.props.get("label"): it for it in v.items_by_id.values()}
    return v, w, by


def run(v, s, dt=0.05):
    for _ in range(round(s / dt)):
        v.step(dt)


def paints(item):
    img = QImage(300, 200, QImage.Format_ARGB32)
    p = QPainter(img)
    p.translate(150, 100)
    item.paint_body(p)
    p.end()


def spec(kind, label, **kw):
    s = DeviceSpec.new(kind, label=label, **kw)
    return s


def cyl(label="A", **kw):
    base = dict(address="M100", addr_ret="X10", addr_ext="X11", stroke_s=0.5)
    base.update(kw)
    return spec("cylinder", label, **base)


# ---------------- ตรรกะล้วน ----------------
def test_spool_logic():
    assert pn.spool_step("5_2", "spring", "b", True, False) == ("a", False)
    assert pn.spool_step("5_2", "spring", "a", False, False) == ("b", False)      # ปล่อย → สปริงคืน
    assert pn.spool_step("5_2", "detent", "a", False, False) == ("a", False)      # ค้างตำแหน่ง
    assert pn.spool_step("5_2", "sol", "a", False, True) == ("b", False)
    assert pn.spool_step("5_2", "sol", "a", True, True) == ("a", False)           # สั่งพร้อมกัน = ค้างเดิม
    assert pn.spool_step("5_3c", "spring", "a", False, False) == ("mid", False)
    assert pn.spool_step("5_3c", "spring", "a", True, True) == ("mid", True)
    assert pn.output_pressure("3_2", "a", True) and not pn.output_pressure("3_2", "a", False)
    assert pn.output_pressure("5_3p", "mid", True) and not pn.output_pressure("5_3c", "mid", True)
    assert pn.cylinder_valve_kind("5_3e", "spring") == "c_exhaust"
    assert pn.cylinder_valve_kind("5_2", "detent") == "double"
    assert pn.logic("and", True, False) is False and pn.logic("or", True, False) is True
    t, out = 0.0, False
    for _ in range(19):
        t, out = pn.delay_step(t, True, 2.0, 0.1)
    assert not out
    t, out = pn.delay_step(t, True, 2.0, 0.1)
    assert out
    assert pn.delay_step(t, False, 2.0, 0.1) == (0.0, False)
    assert pn.delay_step(0.0, False, 2.0, 0.1, "nc") == (0.0, True)
    assert pn.frl_bar(8, 6) == 6 and pn.frl_bar(3, 6) == 3
    assert pn.flow_factor(150) == 1.0 and pn.flow_factor(-5) == 0.0


# ---------------- วาล์วโซลินอยด์ → กระบอก ----------------
def test_solenoid_valve_drives_cylinder(app):
    v, w, by = make(cyl(), spec("pvalve", "V1", addr_sol_a="Y5", ways="5_2", act_a="sol", ret="spring"))
    c, vl = by["A"], by["V1"]
    c.spec.props["link_valve"] = vl.spec.id
    c.apply_snapshot({"M100": 1})                       # address เดิมของกระบอกไม่มีผลเมื่อต่อท่อจากวาล์ว
    run(v, 1.0)
    assert c.pos_k == 0.0
    for it in (c, vl):
        it.apply_snapshot({"Y5": 1})
    run(v, 0.8)
    assert vl.spool == "a" and vl.air_out() and c.pos_k == 1.0 and ("X11", 1) in w
    vl.apply_snapshot({})
    run(v, 0.8)
    assert c.pos_k == 0.0                               # สปริงคืน
    vl.set_fault("sol_burn")
    vl.apply_snapshot({"Y5": 1})
    run(v, 0.8)
    assert c.pos_k == 0.0 and "สปริง" not in vl.state_text()
    paints(vl)


def test_double_solenoid_detent_and_53_conflict(app):
    v, _, by = make(cyl(), spec("pvalve", "V1", addr_sol_a="Y5", addr_sol_b="Y6", ways="5_3c", act_a="sol", ret="sol"))
    c, vl = by["A"], by["V1"]
    c.spec.props["link_valve"] = vl.spec.id
    vl.apply_snapshot({"Y5": 1})
    run(v, 0.2)
    vl.apply_snapshot({})                               # 5/3 กลางปิด: ปล่อยกลางทาง = ค้าง
    run(v, 0.5)
    pos = c.pos_k
    assert 0.1 < pos < 0.9 and c.three_pos and c.valve_kind == "c_closed"
    vl.apply_snapshot({"Y5": 1, "Y6": 1})
    run(v, 0.1)
    assert vl.conflict and c.sol_conflict and "พร้อมกัน" in c.state_text()
    paints(vl)


# ---------------- วงจรลมล้วน ----------------
def test_manual_push_valve_hold_to_extend(app):
    v, _, by = make(cyl(), spec("pvalve", "PB", ways="3_2", act_a="push", ret="spring"))
    c, vl = by["A"], by["PB"]
    c.spec.props["link_valve"] = vl.spec.id
    vl.on_press(None)
    run(v, 0.8)
    assert c.pos_k == 1.0
    vl.on_release(None)
    run(v, 0.8)
    assert c.pos_k == 0.0
    paints(vl)


def test_lever_valve_latches(app):
    v, _, by = make(cyl(), spec("pvalve", "LV", ways="5_2", act_a="lever", ret="detent"))
    c, vl = by["A"], by["LV"]
    c.spec.props["link_valve"] = vl.spec.id
    vl.on_press(None)
    vl.on_release(None)
    run(v, 0.8)
    assert c.pos_k == 1.0 and vl.lever
    vl.on_press(None)
    run(v, 0.8)
    assert c.pos_k == 0.0
    paints(vl)


def test_two_hand_and_pilot_with_roller_return(app):
    """ปุ่ม 3/2 สองตัว → AND → ลมสั่ง 5/2 (ค้าง) → กระบอกยื่น → ชนลูกกลิ้ง → ลมสั่งฝั่ง 12 → หด."""
    v, _, by = make(cyl(), spec("pvalve", "L", ways="3_2", act_a="push", ret="spring"),
                    spec("pvalve", "R", ways="3_2", act_a="push", ret="spring"),
                    spec("logic_valve", "AND", mode="and"),
                    spec("pvalve", "MAIN", ways="5_2", act_a="pilot", ret="pilot"),
                    spec("pvalve", "ROLL", ways="3_2", act_a="roller", ret="spring", roller_end="ext"))
    c, left, right, g, main, roll = (by[k] for k in ("A", "L", "R", "AND", "MAIN", "ROLL"))
    g.spec.props.update(link_in1=left.spec.id, link_in2=right.spec.id)
    main.spec.props.update(link_pilot_a=g.spec.id, link_pilot_b=roll.spec.id)
    roll.spec.props["link_roller"] = c.spec.id
    c.spec.props["link_valve"] = main.spec.id
    left.on_press(None)                                 # มือเดียว = ไม่ทำงาน
    run(v, 0.6)
    assert c.pos_k == 0.0 and not g.air_out()
    right.on_press(None)
    run(v, 0.3)
    left.on_release(None)
    right.on_release(None)
    top = 0.0
    for _ in range(10):
        v.step(0.05)
        top = max(top, c.pos_k)
    assert top == 1.0                                   # ปล่อยมือแล้ววาล์วหลักค้างตำแหน่ง → ยื่นจนสุด
    run(v, 1.5)
    assert c.pos_k == 0.0 and main.spool == "b"         # ชนลูกกลิ้งแล้วกลับเอง
    for it in (g, main, roll):
        paints(it)
    assert "ลมเข้า" in g.state_text()


def test_delay_valve_chain(app):
    v, _, by = make(cyl(), spec("pvalve", "PB", ways="3_2", act_a="lever", ret="spring"),
                    spec("delay_valve", "T1", delay_s=1.0, normally="no"),
                    spec("pvalve", "MAIN", ways="5_2", act_a="pilot", ret="spring"))
    c, pb, t1, main = by["A"], by["PB"], by["T1"], by["MAIN"]
    t1.spec.props["link_in"] = pb.spec.id
    main.spec.props["link_pilot_a"] = t1.spec.id
    c.spec.props["link_valve"] = main.spec.id
    pb.on_press(None)
    run(v, 0.6)
    assert not t1.air_out() and c.pos_k == 0.0
    run(v, 1.2)
    assert t1.air_out() and c.pos_k > 0.5
    paints(t1)


# ---------------- ลม: FRL / ปรับความเร็ว ----------------
def test_frl_limits_pressure(app):
    v, _, by = make(cyl(timing="spec", bore_mm=32, stroke_mm=100, load_kg=20), spec("frl", "FRL", set_bar=1.5),
                    spec("pvalve", "V1", ways="5_2", act_a="lever", ret="detent"))
    c, frl, vl = by["A"], by["FRL"], by["V1"]
    vl.spec.props["link_air"] = frl.spec.id
    c.spec.props["link_valve"] = vl.spec.id
    assert frl.bar == 1.5 and c.air_bar() == 1.5 and not vl.supply_ok()
    vl.on_press(None)
    run(v, 1.0)
    assert c.pos_k == 0.0 and "ไม่มีลม" in vl.state_text()
    frl.spec.props["set_bar"] = 6.0
    run(v, 2.0)
    assert c.pos_k == 1.0
    frl.set_fault("clogged")
    assert frl.bar == pytest.approx(2.4)
    paints(frl)


def test_flow_valve_slows_cylinder(app):
    v, _, by = make(cyl(stroke_s=1.0, address="Y5"), spec("flow_valve", "FC", open_pct=50, dir="ext"))
    c, fc = by["A"], by["FC"]
    fc.spec.props["link_cyl"] = c.spec.id
    c.apply_snapshot({"Y5": 1})
    run(v, 1.0)
    assert 0.4 < c.pos_k < 0.6                         # ช้าลงครึ่งหนึ่ง
    run(v, 1.1)
    assert c.pos_k == 1.0
    c.apply_snapshot({})
    run(v, 1.05)
    assert c.pos_k == 0.0                              # หดไม่ได้คุม = เร็วปกติ
    fc.on_press(None)
    assert fc.fnum("open_pct") == 60 and "60%" in fc.state_text()
    paints(fc)


# ---------------- ไฟฟ้า ----------------
def test_lit_button_and_psu(app):
    v, w, by = make(spec("lit_button", "Start", address="X0", addr_lamp="Y0", blink="blink"),
                    spec("psu", "PSU", addr_ok="X20", rated_a=2.5, load_a=1.0))
    b, ps = by["Start"], by["PSU"]
    b.apply_snapshot({"Y0": 1})
    seen = set()
    for _ in range(30):
        v.step(0.05)
        seen.add(b.lit())
    assert seen == {True, False} and "ไฟในปุ่ม ON" in b.state_text()
    b.on_press(None)
    assert ("X0", 1) in w
    paints(b)
    run(v, 0.1)
    assert ps.dc_ok() and ("X20", 1) in w
    ps.spec.props["load_a"] = 4.0
    run(v, 0.1)
    assert not ps.dc_ok() and ps.volts() < 21.6 and ("X20", 0) in w and "โหลดเกิน" in ps.state_text()
    ps.spec.props["load_a"] = 1.0
    ps.set_fault("no_ac")
    run(v, 0.1)
    assert ps.volts() == 0
    paints(ps)


# ---------------- กลุ่มอุปกรณ์สำเร็จ ----------------
def test_kits_place_with_free_addresses_and_links(app):
    from PySide6.QtCore import QPointF
    from plc_game.panel import kits
    v = PanelView(xy_base=8)
    v.load_doc(PanelDoc(devices=[DeviceSpec.new("lamp", address="Y0"), DeviceSpec.new("pushbutton", address="X0")]))
    items = v.add_kit("starter", QPointF(0, 0))
    by = {it.spec.kind: it for it in items}
    y = by["contactor"].spec.address
    assert y != "Y0" and by["motor"].spec.address == y and by["lamp"].spec.address == y
    assert by["overload"].spec.props["addr_motor"] == y             # OL ในชุดเฝ้ามอเตอร์ของชุดเอง
    assert "X0" not in [it.spec.address for it in items if it.spec.kind == "pushbutton"]
    cyl_items = v.add_kit("cylinder", QPointF(400, 0))
    c = next(it for it in cyl_items if it.spec.kind == "cylinder")
    valve = next(it for it in cyl_items if it.spec.kind == "pvalve")
    assert c.spec.props["link_valve"] == valve.spec.id and c.ext_valve() is valve
    for key in kits.KITS:
        assert kits.build(key)
    v.set_run_mode(True)
    valve.apply_snapshot({valve.spec.props["addr_sol_a"]: 1})
    for _ in range(40):
        v.step(0.05)
    assert c.pos_k == 1.0


def test_wiring_symbols_for_new_devices():
    from plc_game.panel import wiring
    w = wiring.build([DeviceSpec.new("lit_button", address="X0", addr_lamp="Y3"),
                      DeviceSpec.new("pvalve", addr_sol_a="Y4")])
    sym = {t.addr: t.symbol for t in w.outputs}
    assert sym == {"Y3": "lamp", "Y4": "coil"}
