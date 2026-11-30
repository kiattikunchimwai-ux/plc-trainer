"""ไฟกำลัง 3 เฟสในตัวแก้วงจร: ลำดับเฟส → ทิศหมุน, ขาดเฟส, เฟสชนเฟส, เบรกเกอร์/คอนแทคเตอร์/OL (ไม่ใช้ Qt)."""
import pytest

from plc_game.panel.circuit import PartState, phase_dir, solve
from plc_game.panel.terminals import terminals


def power(*extra_wires, k1=True, brk=True, ol=False, k2=None):
    """แหล่งจ่าย → เบรกเกอร์ → K1 → OL → มอเตอร์ (ต่อตรงลำดับเฟส) + คอยล์ K1 ด้วย 24 V."""
    parts = [PartState("src", "supply3"), PartState("q1", "breaker", actuated=brk), PartState("k1", "contactor"),
             PartState("f1", "overload", actuated=ol), PartState("m", "motor"), PartState("psu", "psu")]
    w = [("src:L1", "q1:1"), ("src:L2", "q1:3"), ("src:L3", "q1:5"),
         ("q1:2", "k1:1/L1"), ("q1:4", "k1:3/L2"), ("q1:6", "k1:5/L3"),
         ("k1:2/T1", "f1:1/L1"), ("k1:4/T2", "f1:3/L2"), ("k1:6/T3", "f1:5/L3"),
         ("f1:2/T1", "m:U"), ("f1:4/T2", "m:V"), ("f1:6/T3", "m:W"),
         ("k1:A2", "psu:-V")]
    if k1:                                   # คอยล์ K1 ผ่าน OL 95-96 (ทริปแล้วคอยล์หลุด เหมือนจริง)
        w += [("psu:+V", "f1:95"), ("f1:96", "k1:A1")]
    if k2 is not None:
        parts.append(PartState("k2", "contactor"))
        w += k2
    return parts, w + list(extra_wires)


def test_phase_dir():
    assert phase_dir("L1", "L2", "L3") == 1 and phase_dir("L2", "L3", "L1") == 1
    assert phase_dir("L2", "L1", "L3") == -1 and phase_dir("L1", "L3", "L2") == -1


def test_terminal_names():
    assert terminals("supply3")[:3] == ["L1", "L2", "L3"]
    assert {"1/L1", "6/T3", "A1", "13"} <= set(terminals("contactor"))
    assert {"95", "96", "97", "98", "2/T1"} <= set(terminals("overload"))
    assert terminals("motor")[:3] == ["U", "V", "W"]


def test_motor_runs_forward_through_chain():
    s = solve(*power())
    assert s.energized["k1"] and s.motor_dir["m"] == 1 and s.energized["m"] and not s.short3
    assert s.volts("m:U", "m:V") == 380 and s.volts("m:U", "src:L1") == 0


def test_no_coil_or_breaker_off_or_ol_trip_stops():
    assert solve(*power(k1=False)).motor_dir["m"] == 0
    assert solve(*power(brk=False)).motor_dir["m"] == 0
    s = solve(*power(ol=True))                        # OL ทริป: 95-96 เปิด → คอยล์หลุด → มอเตอร์หยุด
    assert not s.energized["k1"] and s.motor_dir["m"] == 0


def test_swap_two_phases_reverses():
    parts, w = power()
    w = [(a, "m:W") if b == "m:V" else (a, "m:V") if b == "m:W" else (a, b) for a, b in w]
    assert solve(parts, w).motor_dir["m"] == -1


def test_lost_phase_is_single_phasing():
    parts, w = power()
    w = [x for x in w if x != ("f1:6/T3", "m:W")]
    s = solve(parts, w)
    assert s.motor_dir["m"] == 0 and "m" in s.single_phase and not s.energized["m"]


def test_fwd_rev_both_on_is_phase_short():
    """ชุดกลับทาง: K2 สลับ L1↔L3 · K1 + K2 ดูดพร้อมกัน = เฟสชนเฟส."""
    k2 = [("q1:2", "k2:1/L1"), ("q1:4", "k2:3/L2"), ("q1:6", "k2:5/L3"),
          ("k2:2/T1", "f1:5/L3"), ("k2:4/T2", "f1:3/L2"), ("k2:6/T3", "f1:1/L1"),
          ("k2:A2", "psu:-V")]
    parts, w = power(k2=k2, k1=False)
    s = solve(parts, w + [("psu:+V", "k2:A1")])           # เฉพาะ K2 → หมุนกลับ
    assert s.motor_dir["m"] == -1 and not s.short3
    s = solve(parts, w + [("psu:+V", "k2:A1"), ("psu:+V", "k1:A1")])
    assert s.short3 and s.motor_dir["m"] == 0
    assert s.volts("m:U", "m:V") is None
    assert not s.short                                    # ไฟ DC ยังปกติ (คอยล์ยังดูด)


def test_phase_to_dc_is_short():
    parts, w = power()
    s = solve(parts, w + [("src:L1", "psu:+V")])
    assert s.short3 and s.short


@pytest.mark.parametrize("kind", ["contactor", "overload", "breaker", "supply3", "motor", "motor_rev"])
def test_no_duplicates(kind):
    ts = terminals(kind)
    assert len(ts) == len(set(ts))
