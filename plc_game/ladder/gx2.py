"""ladder ↔ GX Works2 (FX3U/FX3G/FX2N และ Q series) — แปลงคำสั่งที่ต่างจาก GX Works3 (ไม่ใช้ Qt).

นำเข้า: CSV จาก GX Works2 (หัวตาราง I/O(Device) / PLC Information) → คำสั่งแบบ FX5/iQ-R ที่ PLC ในตัวรันได้
ส่งออก: โปรแกรม → CSV ที่ GX Works2 อ่านได้ พร้อมรายการคำสั่งที่รุ่นปลายทางไม่มี (ไม่เดาแทน)
"""
from __future__ import annotations

import re

from ..i18n import tr
from .csvio import Instr, Program

# รีเลย์พิเศษ FX3 (M8xxx) ↔ FX5/iQ-R (SM)
FX3_SM = {"M8000": "SM400", "M8001": "SM401", "M8002": "SM402", "M8003": "SM403",
          "M8011": "SM409", "M8012": "SM410", "M8013": "SM412", "M8014": "SM8014"}
SM_FX3 = {v: k for k, v in FX3_SM.items()}
# ชื่อคำสั่ง FX3 → FX5 (ตัวที่มี P ต่อท้ายแปลงตามกัน)
FX3_OPS = {"ADD": "+", "SUB": "-", "MUL": "*", "DIV": "/", "DADD": "D+", "DSUB": "D-", "DMUL": "D*", "DDIV": "D/",
           "DEADD": "E+", "DESUB": "E-", "DEMUL": "E*", "DEDIV": "E/", "DEMOV": "EMOV",
           "DECMP": "ECMP", "INCP": "INCP", "DECP": "DECP"}
OPS_FX3 = {v: k for k, v in FX3_OPS.items() if k != v}
# คำสั่งที่ FX3 ไม่มี (ส่งออกแล้วต้องแก้เองใน GX Works2)
FX3_MISSING = {"OUTH", "BSET", "BRST", "LIMIT", "BSFL", "BSFR", "INT2FLT", "FLT2INT", "DINT2FLT", "FLT2DINT", "CJP"}
FX3_10MS = range(200, 246)          # T200–T245 = timer 10 ms ของ FX3
FX3_RETENTIVE = range(246, 256)     # T246–T255 = timer สะสม (FX5 ใช้ ST)
_DEV = re.compile(r"^(K\d)?(M8\d{3})$")


def is_fx3(module: str) -> bool:
    m = module.upper().replace(" ", "")
    return any(x in m for x in ("FX3", "FX2", "FX1", "FX0")) and "FX5" not in m


def _op(op: str, table: dict) -> str:
    if op in table:
        return table[op]
    if op.endswith("P") and op[:-1] in table:
        return table[op[:-1]] + "P"
    return op


def _sm(arg: str, table: dict) -> str:
    return table.get(arg, arg)


def from_gx2(prog: Program) -> tuple[Program, list[str]]:
    """CSV ของ GX Works2 → คำสั่งแบบ FX5 (โปรแกรม FX3) — คืน (โปรแกรม, หมายเหตุสิ่งที่แปลง/ต้องตรวจ)."""
    if not is_fx3(prog.module):
        return prog, []
    notes: list[str] = []
    out = []
    changed_ops: set[str] = set()
    changed_sm: set[str] = set()
    for i in prog.instrs:
        op = _op(i.op, FX3_OPS)
        if op != i.op:
            changed_ops.add(f"{i.op}→{op}")
        args = []
        for a in i.args:
            b = _sm(a, FX3_SM)
            if b != a:
                changed_sm.add(f"{a}→{b}")
            elif _DEV.match(a):
                notes.append(tr("{0}: รีเลย์พิเศษ {1} ยังไม่มีคู่ใน FX5 — ตรวจเอง", i.text, a))
            args.append(b)
        if op == "OUT" and args and re.match(r"^T\d+$", args[0]):
            n = int(args[0][1:])
            if n in FX3_10MS:
                op = "OUTH"
                changed_ops.add(tr("{0} (10 ms)→OUTH", args[0]))
            elif n in FX3_RETENTIVE:
                notes.append(tr("{0}: timer สะสมของ FX3 — ใน FX5 ใช้ ST แทน (ตอนนี้รันเป็น timer ธรรมดา)", i.text))
        out.append(Instr(i.step, op, tuple(args)))
    if changed_ops:
        notes.insert(0, tr("แปลงคำสั่ง FX3 → FX5: {0}", ", ".join(sorted(changed_ops))))
    if changed_sm:
        notes.insert(0, tr("แปลงรีเลย์พิเศษ: {0}", ", ".join(sorted(changed_sm))))
    p = Program(prog.name, "FX5UCPU", out, dict(prog.comments), prog.dropped)
    return p, notes


def to_gx2(prog: Program, target: str = "FX3U", app_base: int = 8) -> tuple[Program, list[str]]:
    """โปรแกรม (แบบ FX5/iQ-R, เลข X/Y ฐาน app_base) → GX Works2 รุ่น target ("FX3U" หรือ "Q")
    — คืน (โปรแกรม, คำสั่งที่ต้องแก้เอง) · เลข X/Y แปลงเป็นฐานของรุ่นปลายทาง (FX = 8, Q = 16)."""
    from .editor import rebase
    notes: list[str] = []
    src = Program(prog.name, "FX5UCPU" if app_base == 8 else "R04CPU", list(prog.instrs), dict(prog.comments))
    if target.upper().startswith("Q"):
        q = rebase(src, 16)
        return Program(prog.name, "Q03UDE", q.instrs, dict(prog.comments)), notes
    prog = rebase(src, 8)
    out = []
    for i in prog.instrs:
        op = i.op
        base = op[:-1] if op.endswith("P") and op[:-1] in FX3_MISSING else op
        args = tuple(_sm(a, SM_FX3) for a in i.args)
        if op == "OUTH" and args and re.match(r"^T\d+$", args[0]):
            n = int(args[0][1:])
            if n not in FX3_10MS:
                notes.append(tr("{0}: FX3 ใช้ timer 10 ms ได้เฉพาะ T200–T245", i.text))
            op = "OUT"
        elif base in FX3_MISSING:
            notes.append(tr("{0}: FX3 ไม่มีคำสั่งนี้", i.text))
        elif any(re.match(r"^ST\d+$", a) for a in args):
            notes.append(tr("{0}: FX3 ไม่มี ST — ใช้ T246–T255 (timer สะสม)", i.text))
        elif any(re.match(r"^SM\d+$", a) for a in args):
            notes.append(tr("{0}: รีเลย์พิเศษนี้ไม่มีคู่ใน FX3", i.text))
        op = _op(op, OPS_FX3)
        out.append(Instr(i.step, op, args))
    return Program(prog.name, "FX3U/FX3UC", out, dict(src.comments)), notes
