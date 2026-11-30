"""เฟส 7.1–7.2: ขั้วอุปกรณ์ + ตัวแก้วงจร DC 24 V (ไม่ใช้ Qt)."""
from plc_game.panel import terminals
from plc_game.panel.circuit import PartState, solve


def W(*pairs):
    return [tuple(p.split("-", 1)) if "-" in p and p.count(":") == 2 else p for p in pairs]


def test_terminal_names():
    assert terminals.terminals("pushbutton") == ["13", "14", "11", "12"]
    assert terminals.terminals("sensor") == ["BN", "BU", "BK"]
    plc = terminals.terminals("plc")
    assert "X17" in plc and "X20" not in plc and "COM3" in plc and "Y17" in plc
    fx = terminals.plc_model("FX5U-32MR")
    assert fx.com_of("Y5") == "COM1" and fx.x_terms()["X10"] == 8 and not terminals.has_terminals("note")
    assert terminals.plc_model("FX3U-32MR").com_of("Y0") == "COM1"
    s7 = terminals.plc_model("S7-1200")
    assert s7.x_terms()["I1.5"] == 13 and s7.com_of("Q0.5") == "2L" and s7.ss == "1M"
    cp = terminals.plc_model("CP1E")
    assert cp.x_terms()["1.05"] == 17 and cp.y_terms()["101.03"] == 11 and cp.com_of("100.03") == "COM2"
    assert terminals.label_of("AC|L") == "L" and terminals.plc_model("??").key == "FX5U-32MR"


def test_each_model_input_and_output():
    """ทุกรุ่น: ต่อแบบ sink กับซัพพลายภายนอก → อินพุตตัวแรกเข้า X0, เอาต์พุตตัวที่สองจ่ายหลอด."""
    for m in terminals.PLC_MODELS.values():
        x0 = m.inputs[0][0]
        y_t, y_i = m.groups[-1][1][-1]
        com = m.com_of(y_t)
        parts = [PartState("plc", "plc", model=m.key, y={y_i: 1}), PartState("psu", "psu"),
                 PartState("pb", "pushbutton", actuated=True), PartState("l", "lamp")]
        wires = [("psu:+V", f"plc:{m.ss}"), (f"plc:{x0}", "pb:13"), ("pb:14", "psu:-V"),
                 ("psu:+V", f"plc:{com}"), (f"plc:{y_t}", "l:X1"), ("l:X2", "psu:-V")]
        s = solve(parts, wires)
        assert s.x_in[0] == 1 and s.energized["l"], m.key
        assert sum(s.x_in.values()) == 1, m.key


def sink_button(pressed: bool, nc=False):
    """sink: S/S → 24V, ปุ่มต่อ X0 ↔ 0V."""
    parts = [PartState("plc", "plc"), PartState("pb", "pushbutton", actuated=pressed)]
    a, b = ("11", "12") if nc else ("13", "14")
    wires = [("plc:S/S", "plc:24V"), ("plc:X0", f"pb:{a}"), (f"pb:{b}", "plc:0V")]
    return solve(parts, wires)


def test_sink_input_follows_button():
    assert sink_button(False).x_in[0] == 0
    assert sink_button(True).x_in[0] == 1
    assert sink_button(False, nc=True).x_in[0] == 1     # NC ปล่อย = ON
    assert sink_button(True, nc=True).x_in[0] == 0


def test_source_input_and_wrong_common():
    parts = [PartState("plc", "plc"), PartState("pb", "pushbutton", actuated=True)]
    src = [("plc:S/S", "plc:0V"), ("plc:24V", "pb:13"), ("pb:14", "plc:X1")]
    assert solve(parts, src).x_in[1] == 1
    no_ss = src[1:]                                       # ลืมต่อ S/S → ไม่มีอินพุต
    assert solve(parts, no_ss).x_in[1] == 0


def test_npn_pnp_sensor():
    for out, ss, sig in (("npn", "24V", "BU"), ("pnp", "0V", "BN")):
        for seen in (False, True):
            parts = [PartState("plc", "plc"), PartState("s", "sensor", actuated=seen, output=out)]
            wires = [("plc:S/S", f"plc:{ss}"), ("s:BN", "plc:24V"), ("s:BU", "plc:0V"), ("s:BK", "plc:X2")]
            assert solve(parts, wires).x_in[2] == int(seen), (out, seen)
    # เซนเซอร์ไม่มีไฟเลี้ยง → ไม่ส่งสัญญาณ
    parts = [PartState("plc", "plc"), PartState("s", "sensor", actuated=True)]
    assert solve(parts, [("plc:S/S", "plc:24V"), ("s:BK", "plc:X2")]).x_in[2] == 0


def test_output_relay_drives_lamp_through_com():
    def run(y0):
        parts = [PartState("plc", "plc", y={0: y0}), PartState("psu", "psu"), PartState("l", "lamp")]
        wires = [("psu:+V", "plc:COM0"), ("plc:Y0", "l:X1"), ("l:X2", "psu:-V")]
        return solve(parts, wires)
    assert run(0).energized["l"] is False
    s = run(1)
    assert s.energized["l"] is True and s.volts("l:X1", "l:X2") == 24.0
    # Y4 อยู่กลุ่ม COM1 — ต่อ COM0 ไว้ไม่พอ
    parts = [PartState("plc", "plc", y={4: 1}), PartState("psu", "psu"), PartState("l", "lamp")]
    assert not solve(parts, [("psu:+V", "plc:COM0"), ("plc:Y4", "l:X1"), ("l:X2", "psu:-V")]).energized["l"]


def test_hardwired_self_hold():
    """Start (NO) ขนานกับหน้าสัมผัสช่วย K 13-14 → Stop (NC) → คอยล์ K: กดแล้วปล่อยยังติด, กด Stop ดับ."""
    wires = [("psu:+V", "stop:11"), ("stop:12", "start:13"), ("stop:12", "k:13"),
             ("start:14", "k:A1"), ("k:14", "k:A1"), ("k:A2", "psu:-V")]

    def step(start, stop, prev):
        parts = [PartState("psu", "psu"), PartState("start", "pushbutton", actuated=start),
                 PartState("stop", "pushbutton", actuated=stop), PartState("k", "contactor")]
        return solve(parts, wires, prev).energized

    e = step(False, False, None)
    assert not e["k"]
    e = step(True, False, e)
    assert e["k"]
    e = step(False, False, e)
    assert e["k"]                                   # ค้างด้วยหน้าสัมผัสช่วย
    e = step(False, True, e)
    assert not e["k"]
    e = step(False, False, e)
    assert not e["k"]                               # ปล่อย Stop ไม่ติดเอง


def test_short_circuit_cuts_everything():
    parts = [PartState("psu", "psu"), PartState("pb", "pushbutton", actuated=True), PartState("l", "lamp")]
    wires = [("psu:+V", "l:X1"), ("l:X2", "psu:-V"), ("psu:+V", "pb:13"), ("pb:14", "psu:-V")]
    s = solve(parts, wires)
    assert s.short and not s.energized["l"] and s.volts("l:X1", "l:X2") is None
    s = solve([PartState("psu", "psu"), PartState("pb", "pushbutton"), PartState("l", "lamp")], wires)
    assert not s.short and s.energized["l"]


def test_floating_and_unknown_device_wires():
    parts = [PartState("psu", "psu"), PartState("l", "lamp")]
    s = solve(parts, [("psu:+V", "l:X1"), ("ghost:1", "l:X2")])
    assert not s.energized["l"] and s.volts("l:X1", "psu:-V") == 24.0 and s.volts("l:X2", "psu:-V") is None
    assert s.connected("psu:+V", "l:X1") and not s.connected("l:X2", "psu:-V")


def test_busbar_distributes():
    parts = [PartState("psu", "psu"), PartState("bb", "busbar"), PartState("a", "lamp"), PartState("b", "lamp")]
    wires = [("psu:+V", "bb:1"), ("bb:3", "a:X1"), ("bb:6", "b:X1"), ("a:X2", "psu:-V"), ("b:X2", "psu:-V")]
    s = solve(parts, wires)
    assert s.energized["a"] and s.energized["b"]
