"""ใบ้ทีละระดับระหว่างเขียน ladder (ออฟไลน์ ไม่ใช้ Qt).

ระดับ 1 = แนวคิด (งานนี้ต้องใช้อะไร) · ระดับ 2 = อุปกรณ์/คำสั่ง · ระดับ 3 = ตำแหน่งใน ladder ของผู้เรียน
อ่านจาก Profile (ai/spec.py) ของเงื่อนไขด่าน + ladder ที่ผู้เรียนเขียน — ไม่ให้เฉลยทั้งโปรแกรม
"""
from __future__ import annotations

from dataclasses import dataclass

from ..i18n import tr
from ..ladder.model import Ladder
from .spec import Fact, Profile

ORDER = ("latch", "delay", "count", "interlock", "sequence", "on", "off", "blink", "word")
MAX_LEVEL = 3


@dataclass
class Hint:
    level: int                    # 1–3
    title: str
    text: str
    out: str = ""
    step: int | None = None       # คำสั่งใน ladder ที่ควรดู (ไปที่ rung ได้)


def _n(names, a) -> str:
    return f"{names[a]} ({a})" if names.get(a) else a


def pick(p: Profile, fail_outs=()) -> Fact | None:
    """เรื่องที่ควรใบ้ก่อน: output ที่ตรวจไม่ผ่าน → ข้อที่มั่นใจ → ตามลำดับความยาก."""
    facts = sorted(p.facts, key=lambda f: ORDER.index(f.kind) if f.kind in ORDER else 99)
    for f in facts:
        if f.out in fail_outs or f.other in fail_outs:
            return f
    return next((f for f in facts if f.sure), facts[0] if facts else None)


def _start_stop(p: Profile, out: str) -> tuple[str, str]:
    on = next((f.inp for f in p.get("on", out)), "") or next((f.inp for f in p.get("delay", out)), "")
    off = next((f.inp for f in p.get("off", out)), "")
    return on, off


def _timer_k(f: Fact) -> int:
    """ค่าตั้ง K ของ timer 100 ms ที่อยู่กลางช่วงเวลาที่ตรวจ."""
    mid = (f.lo + f.hi) / 2 if f.hi > f.lo else f.lo
    return max(1, round(mid * 10))


def concept(f: Fact, p: Profile) -> str:
    N = p.names
    return {
        "latch": lambda: tr("{0} ต้องติดค้างหลังปล่อยปุ่ม — PLC ต้อง 'จำ' ว่าเคยกด (วงจรจำสถานะ / self-holding)", _n(N, f.out)),
        "delay": lambda: tr("{0} ไม่ได้ติดทันทีที่กด {1} แต่รอประมาณ {2:g}–{3:g} วินาที — ต้องใช้ตัวตั้งเวลา (Timer)",
                            _n(N, f.out), _n(N, f.inp), f.lo, f.hi),
        "count": lambda: tr("{0} ติดเมื่อ {1} มาครบ {2} ครั้ง — ต้องนับจำนวน (Counter)", _n(N, f.out), _n(N, f.inp), int(f.lo)),
        "interlock": lambda: tr("{0} กับ {1} ห้ามติดพร้อมกัน — วงจรของแต่ละตัวต้องรู้ว่าอีกตัวทำงานอยู่ (Interlock)",
                                _n(N, f.out), _n(N, f.other)),
        "sequence": lambda: tr("{0} ทำงานก่อน แล้วสลับไป {1} ตามเวลา — แบ่งเป็นขั้น แต่ละขั้นมีเงื่อนไขเริ่ม/จบของตัวเอง",
                               _n(N, f.out), _n(N, f.other)),
        "on": lambda: tr("กด {0} แล้ว {1} ต้องติดทันที", _n(N, f.inp), _n(N, f.out)),
        "off": lambda: tr("กด {0} แล้ว {1} ต้องดับ — ปุ่มนี้ต้องตัดวงจรของ {1}", _n(N, f.inp), _n(N, f.out)),
        "blink": lambda: tr("{0} ต้องกระพริบ — ติด/ดับสลับกันเป็นจังหวะ", _n(N, f.out)),
        "word": lambda: tr("ด่านตรวจค่าตัวเลขใน {0} — ต้องเขียนค่าด้วยคำสั่ง เช่น MOV / + / INC", _n(N, f.out)),
    }[f.kind]()


def device(f: Fact, p: Profile) -> str:
    N = p.names
    start, stop = _start_stop(p, f.out)
    nc = stop in p.nc
    if f.kind == "latch":
        return tr("ต่อหน้าสัมผัส NO ของ {0} ขนานกับ {1} (OR {2}) แล้วอนุกรมกับปุ่มหยุด {3} ก่อนคอยล์ OUT {2}",
                  _n(N, f.out), _n(N, start or "?"), f.out, (("LD " if nc else "ANI ") + stop) if stop else tr("(ปุ่มหยุด)"))
    if f.kind == "delay":
        return tr("ใช้ OUT T0 K{0} (≈ {1:g} วินาที เมื่อ 1 = 0.1 s) ให้ทำงานระหว่างที่เงื่อนไขยังจริง แล้วใช้หน้าสัมผัส T0 สั่ง {2}",
                  _timer_k(f), _timer_k(f) / 10, _n(N, f.out))
    if f.kind == "count":
        return tr("ใช้ OUT C0 K{0} โดยให้ {1} เป็นเงื่อนไขนับ · ใช้หน้าสัมผัส C0 สั่ง {2} · อย่าลืม RST C0 ด้วยปุ่ม Reset",
                  int(f.lo), _n(N, f.inp), _n(N, f.out))
    if f.kind == "interlock":
        return tr("ใส่หน้าสัมผัส NC ของ {1} (ANI {1}) อนุกรมในวงจรของ {0} และใส่ ANI {0} ในวงจรของ {1}", f.out, f.other)
    if f.kind == "sequence":
        return tr("ใช้ Timer จับเวลาขั้นแรก · หน้าสัมผัส T NC ตัด {0} และ T NO สั่ง {1} (หรือใช้ M เป็นขั้น)", f.out, f.other)
    if f.kind == "on":
        return tr("LD {0} → OUT {1} (ปุ่ม NC ให้ใช้ LDI)", f.inp, f.out) if f.inp not in p.nc else tr("LDI {0} → OUT {1}", f.inp, f.out)
    if f.kind == "off":
        return tr("ใส่ {0} อนุกรมในวงจรของ {1} ({2})", f.inp, f.out, "AND " + f.inp if f.inp in p.nc else "ANI " + f.inp)
    if f.kind == "blink":
        return tr("ใช้ SM412 (1 วินาที) หรือ Timer สองตัวสลับกัน แล้ว AND กับเงื่อนไขที่ให้กระพริบ")
    return tr("ใช้ MOV K… {0} หรือคำสั่งคำนวณ เขียนค่าลง {0}", f.out)


def _rung_text(L: Ladder, k: int) -> list[str]:
    """หน้าสัมผัสก่อนคอยล์ k (ไม่รวมคอยล์ตัวเอง)."""
    start = L.rung_of[k]
    return [L.instrs[j].text for j in range(start, k) if L.kinds[j] in ("contact", "compare", "stack")]


def location(f: Fact, p: Profile, L: Ladder | None) -> tuple[str, int | None]:
    """ระดับ 3: ชี้ rung ที่สั่ง output นี้ในโปรแกรมของผู้เรียน + สิ่งที่ยังขาด."""
    N = p.names
    if L is None:
        return tr("ยังไม่มี ladder ให้ดู — กด ▶ รัน Ladder (F4) แล้วกดใบ้อีกครั้ง"), None
    ks = [k for k in L.written.get(f.out, []) if L.instrs[k].op in ("OUT", "SET")]
    if not ks:
        return tr("ยังไม่มี rung ไหนสั่ง {0} — เพิ่ม rung ใหม่ที่ลงท้ายด้วย OUT {1}", _n(N, f.out), f.out), None
    k = ks[0]
    step = L.instrs[k].step
    txt = " ".join(_rung_text(L, k))
    words = set(txt.split())
    miss = ""
    if f.kind == "latch" and f.out not in words:
        miss = tr("rung นี้ยังไม่มีหน้าสัมผัสของ {0} เอง (ขาดวงจรจำสถานะ)", f.out)
    elif f.kind == "delay" and not any(w.startswith("T") and w[1:].isdigit() for w in words):
        miss = tr("rung นี้ยังไม่มีหน้าสัมผัสของ Timer")
    elif f.kind == "count" and not any(w.startswith("C") and w[1:].isdigit() for w in words):
        miss = tr("rung นี้ยังไม่มีหน้าสัมผัสของ Counter")
    elif f.kind == "interlock" and f"ANI {f.other}" not in txt and f"LDI {f.other}" not in txt:
        miss = tr("rung นี้ยังไม่มี NC ของ {0}", f.other)
    elif f.kind == "off" and f.inp not in words:
        miss = tr("rung นี้ยังไม่มี {0}", f.inp)
    if len(ks) > 1:
        miss = (miss + " · " if miss else "") + tr("และ {0} ถูกสั่งจากหลายที่ ({1} ครั้ง) — ตัวหลังทับตัวแรก", f.out, len(ks))
    head = tr("ดู rung ที่ step {0} (OUT {1})", step, f.out)
    return (head + (" — " + miss if miss else tr(" — โครงสร้างมีครบแล้ว ลองตรวจเงื่อนไขและเลข address อีกครั้ง"))), step


def hint(p: Profile, level: int, ladder: Ladder | None = None, fail_outs=(), fact: Fact | None = None) -> Hint | None:
    """ใบ้ระดับที่ขอ (1–3) ของเรื่องที่ควรแก้ก่อน."""
    f = fact or pick(p, fail_outs)
    if f is None:
        return None
    level = max(1, min(MAX_LEVEL, level))
    title = {1: tr("💡 ใบ้ 1/3 · แนวคิด"), 2: tr("💡 ใบ้ 2/3 · ใช้อะไร"), 3: tr("💡 ใบ้ 3/3 · แก้ตรงไหน")}[level]
    if level == 1:
        return Hint(1, title, concept(f, p), f.out)
    if level == 2:
        return Hint(2, title, device(f, p), f.out)
    text, step = location(f, p, ladder)
    return Hint(3, title, text, f.out, step)
