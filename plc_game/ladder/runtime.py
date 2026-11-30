"""รัน ladder จริง (PLC ในตัว): ใช้กฎเดียวกับ Sim แต่ทุกค่ารู้แน่ — ค่าเริ่ม 0, SM จริง, INC นับทุก scan."""
from __future__ import annotations

from collections import defaultdict

from ..i18n import tr
from .check import number
from . import ext
from .model import CALLS, JUMPS, LOOPS, RETS, Ladder, base_func, digits, is_label, is_wide
from .sim import Sim, k_rise

ALWAYS = {"SM400": 1, "SM401": 0, "SM8000": 1, "SM8001": 0}
FIRST = {"SM402": 1, "SM403": 0, "SM8002": 1, "SM8003": 0}
CLOCK = {"SM410": 0.1, "SM411": 0.2, "SM412": 1.0, "SM413": 2.0,
         "SM8012": 0.1, "SM8013": 1.0, "SM8014": 60.0}               # คาบ (วินาที) เปิดครึ่งปิดครึ่ง
MAX_DT = 1.0                                                          # เครื่องหยุดชั่วขณะ: timer ไม่กระโดด


MAX_CALL = 16
MAX_LOOP = 16                                                         # FOR ซ้อนได้กี่ชั้น


def _offset(a, n: int, base: int):
    """operand ที่เลื่อนไป n ตัว (index Z): D10+Z0, K4M0+Z0, X0+Z0 (ฐานของโปรแกรม)."""
    if not isinstance(a, tuple) or n == 0:
        return a
    if a[0] == "K":
        head = a[1][:2]
        bits = ext.seq((a[2][0][0] if a[2][0][0] in "XYMLBFV" else "SM", a[2][0]), n + 1, base)
        first = bits[-1]
        return digits(head + first, base, base)
    k, name = a[:2]
    if k in ("X", "Y"):
        return k, ext.seq(a, n + 1, base)[-1]
    num = int(name[len(k):]) + n
    if num < 0:
        raise ValueError(name)
    return k, f"{k}{num}"


class RuntimeFault(Exception):
    def __init__(self, k: int, text: str):
        super().__init__(text)
        self.k = k


class Memory:
    """มองหน่วยความจำ {ชนิด: {เลข: ค่า}} ของ PLC เป็น dict ชื่อ→ค่า (ทุก address มีค่าเสมอ เริ่ม 0)."""

    def __init__(self, areas, base: int):
        self.areas, self.base, self._cell = areas, base, {}

    def cell(self, name: str):
        c = self._cell.get(name)
        if c is None:
            kind, n = number(name, self.base)
            c = self._cell[name] = (self.areas[kind], n)
        return c

    def __getitem__(self, name):
        a, n = self.cell(name)
        return a[n]

    def __setitem__(self, name, v):
        a, n = self.cell(name)
        a[n] = v

    def __contains__(self, name):
        return True

    def get(self, name, default=None):
        return self[name]

    def setdefault(self, name, v):
        return self[name]


class Runtime(Sim):
    def __init__(self, ladder: Ladder, areas=None):
        super().__init__(ladder)
        self.mem = Memory(areas if areas is not None else defaultdict(lambda: defaultdict(int)), ladder.app_base)
        self.elapsed = 0.0
        self.first = True
        self._k = -1
        self.labels = {i.op: k for k, i in enumerate(ladder.instrs) if is_label(i.op)}
        self._loops: list[list[int]] = []          # [คำสั่งหลัง FOR, รอบที่เหลือ]

    def scan(self, dt: float):
        dt = min(max(dt, 0.0), MAX_DT)
        self.elapsed += dt
        for n, v in ALWAYS.items():
            self.mem[n] = v
        for n, v in FIRST.items():
            self.mem[n] = v if self.first else 1 - v
        for n, p in CLOCK.items():
            self.mem[n] = int(self.elapsed % p >= p / 2)
        self._loops = []
        super().scan(dt)
        self.first = False

    # ---------- index Z ----------
    def _args(self, k):
        idx = self.L.index.get(k)
        if not idx:
            return self.L.args[k]
        args = list(self.L.args[k])
        for i, z in idx.items():
            try:
                args[i] = _offset(args[i], int(self.mem[z] or 0), self.L.app_base)
            except (ValueError, TypeError, IndexError):
                raise RuntimeFault(k, tr("{0}: index {1} ชี้นอกช่วง device", self.L.instrs[k].text, z)) from None
        return args

    def _effects(self, k, args):
        if k in self.L.index:
            return self.L.effects_of(self.L.instrs[k].op, args)
        return self.L.effects(k)

    def _acc_op(self, k):
        return False

    def _jump(self, k, op, st, mps, frames, pc):
        if op in RETS:
            if not frames:
                return pc
            back, s, m = frames.pop()
            st[:], mps[:] = s, m
            return back
        if op in LOOPS:
            return self._loop(k, op, pc)
        if op not in JUMPS | CALLS:
            return pc
        c = 1
        if op != "JMP":
            c = self.cond[k] = st[-1] if st else 1
            if op in ("CJP", "CALLP"):
                c = k_rise(self._edge((k,), c), c)
        if c != 1:
            return pc
        if op in CALLS:
            if len(frames) >= MAX_CALL:
                raise RuntimeFault(k, tr("{0}: เรียกโปรแกรมย่อยซ้อนเกิน {1} ชั้น", self.L.instrs[k].text, MAX_CALL))
            frames.append((pc, list(st), list(mps)))
        st.clear()
        mps.clear()
        return self.labels[self.L.instrs[k].args[0]] + 1

    def _loop(self, k, op, pc):
        """FOR n … NEXT: ทำซ้ำ n รอบใน scan เดียว (n ≤ 0 = 1 รอบ เหมือน GX)."""
        if op == "FOR":
            if len(self._loops) >= MAX_LOOP:
                raise RuntimeFault(k, tr("FOR ซ้อนเกิน {0} ชั้น", MAX_LOOP))
            n = self._word(self._args(k)[0]) if self.L.args[k] else 1
            self._loops.append([pc, max(int(n or 1), 1)])
            return pc
        if not self._loops:
            raise RuntimeFault(k, tr("NEXT ไม่มี FOR คู่กัน"))
        top = self._loops[-1]
        top[1] -= 1
        if top[1] > 0:
            return top[0]
        self._loops.pop()
        return pc

    def _runaway(self, k):
        raise RuntimeFault(k, tr("ladder วนไม่จบใน 1 scan (ตรวจ CJ/JMP ที่กระโดดย้อนกลับ): {0}", self.L.instrs[k].text))

    def _output(self, k, op, args, c, power, dt):
        self._k = k
        super()._output(k, op, args, c, power, dt)

    def _compute(self, f, args, w):
        out = super()._compute(f, args, w)
        if None in out.values():
            ins = self.L.instrs[self._k]
            base = base_func(ins.op)[0]
            if base in ("/", "D/"):
                text = tr("หารด้วยศูนย์: {0}", ins.text)
            elif base.endswith("BCD"):
                text = tr("{0}: ค่าต้องอยู่ใน 0–{1} จึงแปลงเป็น BCD ได้", ins.text, 99999999 if is_wide(ins.op) else 9999)
            elif base.endswith("BIN"):
                text = tr("{0}: ค่าต้นทางไม่ใช่ BCD (มีหลักที่เกิน 9)", ins.text)
            else:
                text = tr("คำนวณไม่ได้: {0}", ins.text)
            raise RuntimeFault(self._k, text)
        return out
