"""ตัวแก้วงจร DC 24 V ของโหมดเดินสาย (ไม่ใช้ Qt).

แนวคิด: ขั้วที่ต่อถึงกัน (สาย + หน้าสัมผัสที่ปิด) รวมเป็น net เดียว (union-find)
net ที่ต่อกับขั้ว + ของแหล่งจ่าย = "P", ขั้ว − = "N" · โหลด (คอยล์/หลอด/ขา X) ทำงานเมื่อขั้วหนึ่งอยู่ P อีกขั้วอยู่ N
P กับ N อยู่ net เดียวกัน = ลัดวงจร → แหล่งจ่ายตัด (โหลดทุกตัวดับ)
หน้าสัมผัสที่ขึ้นกับผลของวงจรเอง (เอาต์พุตเซนเซอร์, หน้าสัมผัสช่วยคอนแทคเตอร์) วนคำนวณจนนิ่ง

ไฟกำลัง 3 เฟส ใช้ union-find ชุดเดียวกัน: net ที่ต่อกับ L1/L2/L3 ของแหล่งจ่ายมีศักย์ "L1"/"L2"/"L3"
มอเตอร์หมุนเมื่อ U V W ได้ครบ 3 เฟสต่างกัน · ลำดับเฟสวนตาม L1→L2→L3 = หมุนหน้า, สลับสองเฟส = หมุนกลับ
ได้แค่ 2 เฟส = ขาดเฟส (มอเตอร์ครางไม่หมุน) · สองเฟสอยู่ net เดียวกัน = เฟสชนเฟส (เบรกเกอร์ต้องทริป)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .terminals import (BRK_LINE, BRK_LOAD, BUZZER_KINDS, COIL_KINDS, CONTACT_KINDS, LAMP_KINDS, MAIN_LINE,
                        MAIN_LOAD, MOTOR3_KINDS, PHASES, SENSOR_KINDS, node, plc_model, split, terminals)

MAX_ITER = 12


NEUTRAL = "NA"                     # ศักย์นิวทรัลของไฟ AC (ต่างจาก "N" = 0 V ของไฟ DC)
AC = {*PHASES, NEUTRAL}


@dataclass
class PartState:
    """สถานะของอุปกรณ์ 1 ตัวที่ตัวแก้วงจรต้องรู้ (สร้างจาก DeviceItem ใน UI หรือมือในเทสต์)."""
    id: str
    kind: str
    actuated: bool = False         # ปุ่มถูกกด / สวิตช์บิด / เซนเซอร์เจอชิ้นงาน / OL ทริป / เบรกเกอร์ต่ออยู่
    output: str = "npn"            # เซนเซอร์ npn | pnp
    source_ok: bool = True         # ซัพพลายมีไฟ
    y: dict = field(default_factory=dict)      # PLC: index Y → 0/1
    model: str = ""                            # PLC: รุ่น (terminals.PLC_MODELS) · supply_dc: แรงดัน "12"


@dataclass
class Solution:
    energized: dict[str, bool] = field(default_factory=dict)     # id อุปกรณ์ → โหลดทำงาน
    x_in: dict[int, int] = field(default_factory=dict)            # index X ของ PLC → 0/1
    net_of: dict[str, int] = field(default_factory=dict)          # ขั้ว → เลข net
    potential: dict[int, str] = field(default_factory=dict)       # net → "P" | "N" | "" (ลอย) | "S" (ลัด)
    short: bool = False
    iterations: int = 0
    motor_dir: dict[str, int] = field(default_factory=dict)       # มอเตอร์ 3 เฟส → 1 หน้า / -1 กลับ / 0 หยุด
    single_phase: set = field(default_factory=set)                # มอเตอร์ที่ได้ไฟไม่ครบเฟส
    short3: bool = False                                          # เฟสชนเฟส / เฟสชนไฟ DC / เฟสชนนิวทรัล
    short_ln: bool = False                                        # เฟสชนนิวทรัล (ไฟ 1 เฟสลัด)
    vdc: float = 24.0                                             # แรงดันของแหล่งจ่าย DC (มัลติมิเตอร์)
    ac_on_dc: set = field(default_factory=set)                    # อุปกรณ์ DC (อินพุต PLC/เซนเซอร์) ที่โดนไฟ AC

    def volts(self, a: str, b: str, v: float | None = None, vline: float = 380.0) -> float | None:
        """แรงดันระหว่างขั้ว a กับ b (None = วัดไม่ได้/ลอย) · สองเฟสต่างกัน = 380 V · เฟสกับนิวทรัล = 220 V."""
        v = self.vdc if v is None else v
        pa, pb = (self.potential.get(self.net_of.get(t, -1), "") for t in (a, b))
        if not pa or not pb or "S" in (pa, pb):
            return None
        if {pa, pb} & AC:
            if self.short3 or not {pa, pb} <= AC:
                return None
            if pa == pb:
                return 0.0
            return vline / 3 ** 0.5 if NEUTRAL in (pa, pb) else vline
        if self.short:
            return None
        lv = {"P": v, "N": 0.0}
        return lv[pa] - lv[pb]

    def connected(self, a: str, b: str) -> bool:
        return a in self.net_of and self.net_of.get(a) == self.net_of.get(b)


class _UF:
    def __init__(self):
        self.p: dict[str, str] = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def solve(parts: list[PartState], wires: list[tuple[str, str]], prev: dict | None = None) -> Solution:
    """prev = energized ของรอบก่อน (วงจรรีเลย์ค้างสถานะ เช่น self-hold ด้วยหน้าสัมผัสช่วย)."""
    by_id = {p.id: p for p in parts}
    energized: dict[str, bool] = dict(prev or {})
    sol = Solution()
    kinds = {p.id: p.kind for p in parts}
    for it in range(1, MAX_ITER + 1):
        uf = _UF()
        terms: set[str] = set()
        for a, b in wires:
            if split(a)[0] in by_id and split(b)[0] in by_id:
                uf.union(a, b)
                terms.update((a, b))
        loads: list[tuple[str, str, str]] = []          # (key, ขั้ว a, ขั้ว b)
        srcs: list[tuple[str, str]] = []
        srcs3: list[tuple[str, str]] = []               # (ขั้ว, เฟส)
        motors: list[tuple[str, tuple[str, str, str]]] = []
        for p in parts:
            n = lambda t, p=p: node(p.id, t)          # noqa: E731
            k = p.kind
            if k in CONTACT_KINDS:
                uf.union(n("13" if p.actuated else "11"), n("14" if p.actuated else "12"))
            elif k in SENSOR_KINDS:
                loads.append((p.id, n("BN"), n("BU")))
                if p.actuated and energized.get(p.id):
                    uf.union(n("BK"), n("BU" if p.output == "npn" else "BN"))
            elif k in LAMP_KINDS:
                loads.append((p.id, n("X1"), n("X2")))
            elif k in BUZZER_KINDS:
                loads.append((p.id, n("+"), n("-")))
            elif k == "contactor" or k in COIL_KINDS:
                loads.append((p.id, n("A1"), n("A2")))
                if k == "contactor" and energized.get(p.id):
                    uf.union(n("13"), n("14"))
                    for a, b in zip(MAIN_LINE, MAIN_LOAD):
                        uf.union(n(a), n(b))
            elif k == "overload":                       # ขดความร้อนต่อผ่านเสมอ · ทริป = 95-96 เปิด, 97-98 ปิด
                for a, b in zip(MAIN_LINE, MAIN_LOAD):
                    uf.union(n(a), n(b))
                uf.union(n("97" if p.actuated else "95"), n("98" if p.actuated else "96"))
            elif k == "breaker":
                if p.actuated:
                    for a, b in zip(BRK_LINE, BRK_LOAD):
                        uf.union(n(a), n(b))
            elif k == "supply3":
                if p.source_ok:                          # model = เฟสที่มีไฟ "L1,L2" (ว่าง = ครบ 3 เฟส)
                    live = [x for x in p.model.split(",") if x in PHASES] if p.model else PHASES
                    srcs3.extend((n(ph), ph) for ph in live)
                    srcs3.append((n("3P|N"), NEUTRAL))
            elif k in MOTOR3_KINDS:
                motors.append((p.id, (n("U"), n("V"), n("W"))))
            elif k == "psu":
                if p.source_ok:
                    srcs.append((n("+V"), n("-V")))
            elif k == "supply_dc":
                if p.source_ok:
                    srcs.append((n("+V"), n("-V")))
                    try:
                        sol.vdc = float(p.model or 24)
                    except ValueError:
                        pass
            elif k == "supply1":
                if p.source_ok:
                    srcs3.extend(((n("L"), "L1"), (n("N"), NEUTRAL)))
            elif k == "busbar":
                for t in "23456":
                    uf.union(n("1"), n(t))
            elif k == "plc":
                m = plc_model(p.model)
                if m.plus:
                    srcs.append((n(m.plus), n(m.minus)))
                for t, i in m.inputs:
                    loads.append((f"{p.id}#X{i}", n(t), n(m.ss)))
                for com, ys in m.groups:
                    for t, i in ys:
                        if p.y.get(i):
                            uf.union(n(com), n(t))
        roots: dict[str, set] = {}
        for plus, minus in srcs:
            roots.setdefault(uf.find(plus), set()).add("P")
            roots.setdefault(uf.find(minus), set()).add("N")
        for t, ph in srcs3:
            roots.setdefault(uf.find(t), set()).add(ph)
        short = any({"P", "N"} <= v or (v & {"P", "N"} and v & AC) for v in roots.values())
        short_ln = any(NEUTRAL in v and v & set(PHASES) for v in roots.values())
        short3 = short_ln or any(len(v & set(PHASES)) > 1 or (v & AC and v & {"P", "N"}) for v in roots.values())
        sol.short_ln = short_ln
        pot = {r: ("S" if len(v) > 1 else next(iter(v))) for r, v in roots.items()}
        new = {}
        ac_on_dc = set()
        for key, a, b in loads:
            pa, pb = pot.get(uf.find(a), ""), pot.get(uf.find(b), "")
            ac = pa in PHASES and pb == NEUTRAL or pb in PHASES and pa == NEUTRAL      # 220 VAC (คอยล์/หลอด AC)
            if ac and ("#" in key or kinds.get(key) in SENSOR_KINDS):              # อินพุต PLC/เซนเซอร์ใช้ DC เท่านั้น
                ac_on_dc.add(key.split("#")[0])
                ac = False
            new[key] = (not short) and ({pa, pb} == {"P", "N"} or (ac and not short3))
        sol.ac_on_dc = ac_on_dc
        if new == energized:
            break
        energized = new
    # สรุปผล: เลข net ต่อขั้วทุกขั้วที่รู้จัก
    for mid, uvw in motors:                              # มอเตอร์ 3 เฟส: ลำดับเฟสที่ U V W
        phs = [pot.get(uf.find(t), "") for t in uvw]
        good = [x for x in phs if x in PHASES]
        if short3 or len(set(good)) < 2:
            sol.motor_dir[mid] = 0
        elif len(set(good)) == 2 or len(good) < 3:
            sol.motor_dir[mid] = 0
            sol.single_phase.add(mid)
        else:
            sol.motor_dir[mid] = phase_dir(*phs)
        new[mid] = sol.motor_dir[mid] != 0
    every = set(terms) | {x for _, a, b in loads for x in (a, b)} | {x for s in srcs for x in s}
    every.update(t for t, _ in srcs3)
    for p in parts:
        every.update(node(p.id, t) for t in terminals(p.kind, p.model))
    ids: dict[str, int] = {}
    for t in sorted(every):
        r = uf.find(t)
        sol.net_of[t] = ids.setdefault(r, len(ids))
    sol.potential = {ids[r]: v for r, v in pot.items() if r in ids}
    for net in set(sol.net_of.values()):
        sol.potential.setdefault(net, "")
    sol.short = short
    sol.short3 = bool(short3)
    sol.iterations = it
    for key, on in new.items():
        if "#X" in key:
            sol.x_in[int(key.split("#X")[1])] = int(on)
        else:
            sol.energized[key] = on
    return sol


def phase_dir(u: str, v: str, w: str) -> int:
    """ลำดับเฟสที่ขั้ว U V W: L1-L2-L3 (หรือวนรอบเดียวกัน) = 1 หมุนหน้า · สลับสองเฟส = -1 หมุนกลับ."""
    i = [PHASES.index(x) for x in (u, v, w)]
    return 1 if (i[1] - i[0]) % 3 == 1 and (i[2] - i[1]) % 3 == 1 else -1
