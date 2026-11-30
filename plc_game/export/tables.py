"""ข้อมูลรายงานเป็นตาราง (หัวตาราง + แถว) — ใช้ร่วมกันทั้ง Excel และ PDF."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..i18n import tr, tr_data
from ..panel.catalog import CATALOG
from ..panel.model import validate_address

MAX_SAMPLES = 72_000          # บันทึกได้ ~1 ชั่วโมงที่ 20 Hz


@dataclass
class Recorder:
    """เก็บค่าทุกรอบอ่าน (เฉพาะเมื่อมีค่าเปลี่ยน) ระหว่างกดบันทึก."""
    samples: list[tuple[float, dict]] = field(default_factory=list)
    active: bool = False
    t0: float | None = None
    started: str = ""

    def start(self) -> None:
        self.samples, self.active, self.t0 = [], True, None
        self.started = time.strftime("%Y-%m-%d %H:%M:%S")

    def stop(self) -> None:
        self.active = False

    def feed(self, t: float, snap: dict) -> None:
        if not self.active or len(self.samples) >= MAX_SAMPLES:
            return
        if self.t0 is None:
            self.t0 = t
        if not self.samples or self.samples[-1][1] != snap:
            self.samples.append((t - self.t0, dict(snap)))


def names_in(samples) -> list[str]:
    seen: dict[str, None] = {}
    for _, s in samples:
        for k in s:
            seen.setdefault(k, None)
    return list(seen)


def recording_table(samples, names: list[str]) -> tuple[list[str], list[list]]:
    """แถวละช่วงเวลาที่มีค่าเปลี่ยน — ช่องที่ไม่มีค่าใช้ค่าก่อนหน้า."""
    head = [tr("เวลา (s)")] + list(names)
    rows, last = [], {n: 0 for n in names}
    for t, s in samples:
        changed = False
        for n in names:
            if n in s and s[n] != last[n]:
                last[n] = s[n]
                changed = True
        if changed or not rows:
            rows.append([round(t, 3)] + [last[n] for n in names])
    return head, rows


def iolist_table(rows) -> tuple[list[str], list[list]]:
    head = [tr("Address"), tr("ทิศทาง"), tr("ชื่อ"), tr("อุปกรณ์"), tr("หน้าที่"), tr("หน้าสัมผัส")]
    io_name = {"in": tr("อินพุต"), "out": tr("เอาต์พุต"), "word": tr("ค่าตัวเลข (อ่าน)"), "wordin": tr("ค่าตัวเลข (เขียน)")}
    return head, [[r.address, io_name.get(r.io, r.io), r.label, r.device, r.slot, r.contact] for r in rows]


def _spec_text(spec) -> str:
    info = CATALOG[spec.kind]
    parts = []
    for f in info.specs:
        if f.group != "spec" or f.prop not in spec.props:
            continue
        v = spec.props[f.prop]
        if f.type == "num":
            v = f"{float(v):.{f.dec}f}{f.unit}"
        parts.append(f"{f.label} {v}")
    return " · ".join(parts)


def bom_table(devices, xy_base: int = 8) -> tuple[list[str], list[list]]:
    """รายการอุปกรณ์: รวมชนิด+สเปกเดียวกันเป็นแถวเดียว พร้อมจำนวน ชื่อ และ address ที่ใช้."""
    groups: dict[tuple, dict] = {}
    for d in devices:
        info = CATALOG.get(d.kind)
        if info is None or info.category == "annotation":
            continue
        key = (d.kind, _spec_text(d))
        g = groups.setdefault(key, {"name": info.name, "spec": key[1], "labels": [], "addrs": []})
        lab = tr_data(str(d.props.get("label", "") or ""))
        if lab:
            g["labels"].append(lab)
        for prop, _io, raw in d.all_io():
            ok, name = validate_address(d.kind, raw, xy_base, prop)
            if ok and name:
                g["addrs"].append(name)
    head = [tr("ลำดับ"), tr("รายการ"), tr("สเปก"), tr("จำนวน"), tr("ชื่อบนผัง"), tr("Address")]
    rows = []
    for i, g in enumerate(sorted(groups.values(), key=lambda g: (g["name"], g["spec"])), 1):
        rows.append([i, g["name"], g["spec"], max(1, len(g["labels"]) or 1), ", ".join(g["labels"]),
                     ", ".join(dict.fromkeys(g["addrs"]))])
    return head, rows


def student_table(student: str, levels, data: dict) -> tuple[list[str], list[list], list[str]]:
    """รายงานรายคน: ด่าน · ดาวดีที่สุด · ครั้ง · ตรวจล่าสุด · ข้อที่ยังไม่ผ่าน — คืน (หัว, แถว, สรุปสั้น)."""
    mine = data.get(student, {}) if isinstance(data, dict) else {}
    head = [tr("ด่าน"), tr("ดาวดีที่สุด"), tr("ตรวจ (ครั้ง)"), tr("ตรวจล่าสุด"), tr("ดาวล่าสุด"), tr("ข้อที่ยังไม่ผ่าน (ครั้งล่าสุด)")]
    rows, passed, stars = [], 0, 0
    for lv in levels:
        st = mine.get(lv.id)
        if not isinstance(st, dict) or not st.get("attempts"):
            rows.append([lv.title, 0, 0, "", "", ""])
            continue
        fails = [f"{d.get('case', '')}: {d.get('msg', '')}" for d in st.get("last_detail", [])
                 if not d.get("passed") and not d.get("skipped")]
        best = int(st.get("best_stars", 0))
        passed += best >= 1
        stars += best
        rows.append([lv.title, best, int(st.get("attempts", 0)), st.get("last_time", ""), st.get("last_stars", ""),
                     "\n".join(fails[:6])])
    summary = [tr("ผ่าน {0}/{1} ด่าน", passed, len(levels)), tr("ดาวรวม {0}/{1}", stars, 3 * len(levels))]
    return head, rows, summary
