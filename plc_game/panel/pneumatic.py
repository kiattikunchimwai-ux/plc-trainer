"""ตรรกะวาล์วนิวแมติกแยกตัว (ไม่ใช้ Qt — เทสต์ได้ตรง).

วาล์ว: ways = 3_2 (สปริงคืน/ค้าง, ปกติปิด) · 5_2 · 5_3c (กลางปิด) · 5_3e (กลางระบาย) · 5_3p (กลางจ่ายลม)
ฝั่ง A (ตำแหน่ง "a" = จ่ายลมไปพอร์ต 4/2 → กระบอกยื่น) สั่งด้วย act_a · ฝั่ง B (ตำแหน่ง "b" = หด) คืนด้วย ret
act_a: sol (โซลินอยด์ Y) · push (ปุ่มกด, กดค้าง) · lever (คันโยก, ค้างตำแหน่ง) · pedal (เหยียบ, กดค้าง)
       roller (ลูกกลิ้ง — กระบอกที่ผูกไปชนที่ปลาย) · pilot (ลมสั่งจากวาล์วอื่น)
ret:   spring (สปริงคืน) · detent (ค้างตำแหน่ง ต้องสั่งอีกฝั่ง) · sol (โซลินอยด์ B) · pilot (ลมสั่งฝั่ง B)
"""
from __future__ import annotations

WAYS = ("3_2", "5_2", "5_3c", "5_3e", "5_3p")
ACT_A = ("sol", "push", "lever", "pedal", "roller", "pilot")
RET = ("spring", "detent", "sol", "pilot")
MANUAL = ("push", "lever", "pedal")
CENTER_OF = {"5_3c": "c_closed", "5_3e": "c_exhaust", "5_3p": "c_pressure"}


def three_pos(ways: str) -> bool:
    return ways.startswith("5_3")


def spool_step(ways: str, ret: str, spool: str, a_on: bool, b_on: bool) -> tuple[str, bool]:
    """ตำแหน่งแกนวาล์วใหม่ + สั่งชนกันไหม (5/3 สั่ง A และ B พร้อมกัน).

    spool: "a" (ยื่น) / "b" (หด) / "mid" (กลาง 5/3)."""
    if three_pos(ways):                      # สปริงสองข้างดันกลับกลาง
        if a_on and b_on:
            return "mid", True
        return ("a" if a_on else "b" if b_on else "mid"), False
    if ret == "spring":                      # ปล่อยแล้วสปริงดันกลับ
        return ("a" if a_on else "b"), False
    if a_on and not b_on:                    # ค้างตำแหน่ง: ต้องสั่งอีกฝั่งจึงเปลี่ยน
        return "a", False
    if b_on and not a_on:
        return "b", False
    return (spool if spool in ("a", "b") else "b"), False


def output_pressure(ways: str, spool: str, supply: bool) -> bool:
    """พอร์ตออก (2 ของวาล์ว 3/2 หรือ 4 ของ 5 ทาง) มีลมไหม — ใช้เป็นลมสั่ง (pilot) ของวาล์วอื่น."""
    if not supply:
        return False
    if spool == "mid":
        return ways == "5_3p"
    return spool == "a"


def cylinder_spool(ways: str, spool: str) -> str:
    """ตำแหน่งที่กระบอกสูบเห็น: ext / ret / mid."""
    return {"a": "ext", "b": "ret"}.get(spool, "mid")


def cylinder_valve_kind(ways: str, ret: str) -> str:
    """แปลงเป็นชนิดวาล์วแบบเดิมของ CylinderItem (ใช้พฤติกรรมตำแหน่งกลางเดิม)."""
    if three_pos(ways):
        return CENTER_OF[ways]
    return "single" if ret == "spring" else "double"


def logic(mode: str, a: bool, b: bool) -> bool:
    """วาล์วตรรกะ: and = two-pressure (ต้องมีลมทั้งสองทาง) · or = shuttle (ทางไหนก็ได้)."""
    return (a and b) if mode == "and" else (a or b)


def delay_step(t: float, inp: bool, delay_s: float, dt: float, normally: str = "no") -> tuple[float, bool]:
    """วาล์วหน่วงเวลาลม (ถังลมเล็ก + วาล์วปรับลม): ลมเข้าค้างครบเวลาจึงสลับ · ลมหาย = คืนทันที.

    คืน (เวลาสะสม, ลมออก) · normally "no" = ปกติปิด (หน่วงแล้วจ่าย), "nc" = ปกติจ่าย (หน่วงแล้วตัด)."""
    t = min(t + dt, delay_s + 1.0) if inp else 0.0
    done = inp and t >= delay_s - 1e-9
    return t, (done if normally == "no" else not done)


def frl_bar(supply_bar: float, set_bar: float) -> float:
    """ตัวปรับแรงดัน: ออกไม่เกินค่าตั้ง และไม่เกินลมที่เข้ามา."""
    return max(0.0, min(supply_bar, set_bar))


def flow_factor(open_pct: float) -> float:
    """วาล์วปรับความเร็ว (throttle): เปิด 100% = เร็วปกติ · 10% = ช้าลง ~10 เท่า · 0 = ไม่ขยับ."""
    return max(0.0, min(open_pct, 100.0)) / 100.0
