"""ช่วยสร้างด่านจากโจทย์ที่พิมพ์ (ไทย/อังกฤษ) — กฎในเครื่อง ไม่ใช้อินเทอร์เน็ต ไม่ใช้ Qt.

อ่านคำสำคัญ (กด/ติดค้าง/หน่วง/นับ/สลับ/ลำดับ) + ชื่ออุปกรณ์/address บนผัง → เลือกแม่แบบ + อุปกรณ์ + ค่าเวลา/จำนวน
ผลเป็นข้อเสนอ ครูแก้ต่อในวิซาร์ดได้ — สิ่งที่ไม่แน่ใจจะบอกไว้ใน unsure
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..i18n import tr

# i18n: skip-file — คำไทยในไฟล์นี้เป็นคำค้นไว้จับคู่กับโจทย์ ไม่ได้แสดงผล (ข้อความที่แสดงผ่าน tr ทั้งหมด)

STOP_W = ("stop", "หยุด", "reset", "รีเซ็ต", "รีเซต", "off", "ปิด", "emergency", "ฉุกเฉิน")
START_W = ("start", "เริ่ม", "เดิน", "on", "run", "เปิด")
# (แม่แบบ, คำที่บ่งบอก) ตรวจตามลำดับนี้ — ตัวแรกที่เจอชนะ
RULES = (
    ("interlock", (r"สลับทาง", r"กลับทาง", r"interlock", r"ห้าม.{0,12}พร้อมกัน", r"ไม่ให้.{0,12}พร้อมกัน",
                   r"เดินหน้า.{0,20}ถอยหลัง", r"forward.{0,20}reverse", r"ซ้าย.{0,20}ขวา")),
    ("counter", (r"นับ", r"count", r"ครบ\s*\d+\s*(ครั้ง|ชิ้น|รอบ)", r"\d+\s*(times|pcs|pieces)")),
    ("sequence", (r"ลำดับ", r"sequence", r"ตามด้วย", r"ต่อด้วย", r"สลับไป", r"แล้วจึง.{0,20}(ติด|ทำงาน)", r"then\s+switch")),
    ("ondelay", (r"หน่วง", r"delay", r"รอ\s*\d", r"หลัง(จาก)?.{0,20}\d+(\.\d+)?\s*(วินาที|วิ|s\b|sec)", r"after\s+\d")),
    ("selfhold", (r"ติดค้าง", r"ค้าง", r"self.?hold", r"latch", r"กดติด.{0,6}กดดับ", r"start.{0,30}stop", r"ติด.{0,20}ดับ")),
)
SECONDS = re.compile(r"(\d+(?:\.\d+)?)\s*(วินาที|วิ(?!ธี)|sec(?:ond)?s?\b|s\b)", re.I)
COUNT = re.compile(r"(\d+)\s*(ครั้ง|ชิ้น|รอบ|times|pcs|pieces)", re.I)
# ชนิดอุปกรณ์ (คำในชื่อชนิด) → คำที่ครูมักพิมพ์ถึง
KIND_WORDS = {"มอเตอร์": ("มอเตอร์", "motor"), "motor": ("มอเตอร์", "motor"),
              "หลอด": ("ไฟ", "หลอด", "lamp", "light"), "lamp": ("ไฟ", "หลอด", "lamp", "light"),
              "เซนเซอร์": ("เซนเซอร์", "sensor"), "sensor": ("เซนเซอร์", "sensor"),
              "ออด": ("ออด", "buzzer"), "buzzer": ("ออด", "buzzer"),
              "กระบอก": ("กระบอก", "cylinder"), "cylinder": ("กระบอก", "cylinder"),
              "วาล์ว": ("วาล์ว", "valve"), "valve": ("วาล์ว", "valve"),
              "สายพาน": ("สายพาน", "conveyor"), "conveyor": ("สายพาน", "conveyor"),
              "ปั๊ม": ("ปั๊ม", "pump"), "pump": ("ปั๊ม", "pump")}
ADDR = re.compile(r"(?<![A-Z0-9])([XY][0-9A-F]{1,4})(?![0-9A-Z])", re.I)


@dataclass
class Reading:
    key: str = "selfhold"
    roles: dict[str, str] = field(default_factory=dict)
    params: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    unsure: list[str] = field(default_factory=list)


def _mentions(text: str, rows) -> list[tuple[int, float, str, str]]:
    """อุปกรณ์ที่โจทย์พูดถึง: [(ความชัด, ตำแหน่ง, address, io)] — address ที่พิมพ์ตรง ๆ (0) > ชื่อบนผัง (1) > ชนิด (2)."""
    low = text.lower()
    found: dict[str, tuple[int, str]] = {}
    by_addr = {r.address.upper(): r for r in rows if not getattr(r, "is_reference", False)}
    for m in ADDR.finditer(text):
        a = m.group(1).upper()
        if a in by_addr:
            found.setdefault(a, (0, m.start(), by_addr[a].io))
    for r in rows:                                   # ชื่อที่ตั้งบนผัง (เต็ม หรือคำแรก)
        a = r.address.upper()
        if a not in by_addr or a in found:
            continue
        name = (r.label or "").strip().lower()
        keys = [name, re.split(r"[\s(]", name)[0]]
        for key in keys:
            i = low.find(key) if len(key) >= 2 else -1
            if i >= 0:
                found[a] = (1, i, r.io)
                break
    for r in rows:                                   # ชนิดอุปกรณ์ เช่น "มอเตอร์", "ไฟ"
        a = r.address.upper()
        if a not in by_addr or a in found:
            continue
        dev = (r.device or "").lower()
        for k, words in KIND_WORDS.items():
            if k in dev:
                i = min((low.find(w) for w in words if low.find(w) >= 0), default=-1)
                if i >= 0:
                    found[a] = (2, i, r.io)
                break
    return sorted((pr, pos, a, io) for a, (pr, pos, io) in found.items())


def _near(text: str, pos: int, words, span: int = 14) -> bool:
    seg = text[max(0, pos - span):pos + span].lower()
    return any(w in seg for w in words)


def read_task(text: str, rows, users=()) -> Reading:
    """โจทย์ → แม่แบบ + อุปกรณ์ + ค่า (rows = iolist.rows ของผัง, users = input ที่คนกด)."""
    r = Reading()
    t = " ".join(text.split())
    low = t.lower()
    from ..levels.conditions import panel_names
    names = {k.upper(): v for k, v in panel_names(rows).items()}
    for key, pats in RULES:
        if any(re.search(p, low) for p in pats):
            r.key = key
            break
    else:
        r.unsure.append(tr("ไม่เจอคำที่บอกแบบงาน — เลือก 'กดติด – กดดับ' ไว้ก่อน"))
    sec = SECONDS.search(t)
    cnt = COUNT.search(t)
    if r.key in ("ondelay", "sequence"):
        if sec:
            r.params["sec"] = float(sec.group(1))
        else:
            r.params["sec"] = 3.0
            r.unsure.append(tr("ไม่ได้บอกเวลา — ใช้ 3 วินาที"))
    if r.key == "counter":
        if cnt:
            r.params["n"] = float(cnt.group(1))
        else:
            num = re.search(r"\d+", t)
            r.params["n"] = float(num.group(0)) if num else 3.0
            if not num:
                r.unsure.append(tr("ไม่ได้บอกจำนวน — ใช้ 3 ครั้ง"))

    ms = _mentions(t, rows)
    ins = [(p, a) for _, p, a, io in ms if io == "in"]
    outs = [a for _, p, a, io in ms if io == "out"]
    is_stop = {a: any(w in names.get(a, "").lower() for w in STOP_W) or _near(t, p, ("หยุด", "stop", "reset", "รีเซ็ต", "ดับ"))
               and not any(w in names.get(a, "").lower() for w in START_W) for p, a in ins}
    stops = [a for _, a in ins if is_stop[a]]
    starts = [a for _, a in ins if not is_stop[a]]
    pool_in = [a for a, *_ in users] or [x.address for x in rows if x.io == "in"]
    pool_out = [x.address for x in rows if x.io == "out" and not getattr(x, "is_reference", False)]

    def first(lst, exclude, kind):
        for a in lst:
            if a not in exclude:
                return a
        return ""

    used: set[str] = set()

    def take(role, primary, fallback, label):
        a = first(primary, used, role)
        guessed = False
        if not a:
            want_stop = role == "stop"
            cand = [x for x in fallback if x not in used and
                    (any(w in names.get(x, "").lower() for w in STOP_W) == want_stop)] or [x for x in fallback if x not in used]
            a = cand[0] if cand else ""
            guessed = bool(a)
        if a:
            r.roles[role] = a
            used.add(a)
            if guessed:
                r.unsure.append(tr("{0}: โจทย์ไม่ได้บอก — เลือก {1}", label, _show(a, names)))

    in_roles = {"selfhold": ("start", "stop"), "ondelay": ("start", "stop"), "counter": ("sensor", "stop"),
                "interlock": ("start", "start2", "stop"), "sequence": ("start", "stop")}[r.key]
    out_roles = ("out", "out2") if r.key in ("interlock", "sequence") else ("out",)
    labels = {"start": tr("ปุ่ม Start"), "start2": tr("ปุ่มทางที่ 2"), "stop": tr("ปุ่ม Stop/Reset"),
              "sensor": tr("อินพุตที่นับ"), "out": tr("เอาต์พุต"), "out2": tr("เอาต์พุต 2")}
    for role in in_roles:
        take(role, stops if role == "stop" else starts, pool_in, labels[role])
    for role in out_roles:
        take(role, outs, pool_out, labels[role])

    r.notes.append(tr("แบบงาน: {0}", _tpl_name(r.key)))
    for role in (*in_roles, *out_roles):
        if role in r.roles:
            r.notes.append(f"{labels[role]} = {_show(r.roles[role], names)}")
    if "sec" in r.params:
        r.notes.append(tr("เวลา {0:g} วินาที", r.params["sec"]))
    if "n" in r.params:
        r.notes.append(tr("นับ {0:g} ครั้ง", r.params["n"]))
    return r


def _show(a: str, names) -> str:
    return f"{names[a]} ({a})" if names.get(a) else a


def _tpl_name(key: str) -> str:
    from ..levels.conditions import templates
    return next((t.name for t in templates() if t.key == key), key)
