"""เฟส 4: คำสั่ง GX เพิ่มเติม — ZRST ALT CMP ZCP WAND/WOR/WXOR NEG XCH SWAP BSET/BRST LIMIT
SFT SFTL/SFTR BSFL/BSFR ROR/ROL RCR/RCL(ไม่มี) DECO ENCO และทศนิยม (E+ E- E* E/ EMOV FLT INT DFLT DINT).

แต่ละคำสั่งมี 2 ส่วน:
  effects(args, base) -> (ที่เขียน, ที่อ่าน) หรือ None = operand ผิด
  compute(sim, args)  -> {ชื่อ: ค่า}  (ค่า None = ไม่รู้ ใช้กับตัวจำลอง 3 ค่า)
ทุกคำสั่งมีแบบ P (ทำครั้งเดียวที่ขอบขาขึ้น) ผ่าน model.base_func
"""
from __future__ import annotations

import math
import re
import struct

from ..plc.device import parse_device

BIT_KINDS = {"X", "Y", "M", "L", "B", "SM", "F", "V"}
WORD_KINDS = {"D", "W", "SD", "Z", "T", "C", "ST"}


# ---------------- ชื่อหน่วยความจำ ----------------
def _bit_of(a) -> str:
    k, n = a[:2]
    return {"T": "TS", "C": "CS", "ST": "STS"}[k] + n[len(k):] if k in ("T", "C", "ST") else n


def _word_of(a) -> str:
    k, n = a[:2]
    return {"T": "TN", "C": "CN", "ST": "STN"}[k] + n[len(k):] if k in ("T", "C", "ST") else n


def _shift(name: str, n: int) -> str:
    m = re.match(r"^([A-Z]+)(\d+)$", name)
    return f"{m.group(1)}{int(m.group(2)) + n}" if m else name


def seq(a, count: int, base: int) -> list[str]:
    """ชื่อ device ต่อกัน count ตัวเริ่มที่ a (X/Y นับตามฐานของโปรแกรม)."""
    k, name = a[:2]
    if k in ("X", "Y"):
        d = parse_device(name, base)
        return [d.offset(i).name for i in range(count)]
    return [_shift(name, i) for i in range(count)]


def number_of(a, base: int) -> int:
    k, name = a[:2]
    if k in ("X", "Y"):
        return parse_device(name, base).number
    return int(name[len(k):])


def _is_bit(a) -> bool:
    return isinstance(a, tuple) and a[0] in BIT_KINDS


def _is_word(a) -> bool:
    """word หรือ K4M0 (บิตต่อกัน)."""
    return isinstance(a, tuple) and (a[0] in WORD_KINDS or a[0] == "K")


def _src(a) -> bool:
    return isinstance(a, int) or _is_word(a)


def _cells(a) -> list[str]:
    if not isinstance(a, tuple):
        return []
    return list(a[2]) if a[0] == "K" else [_word_of(a)]


def _pair(a) -> list[str]:
    n = _word_of(a)
    return [n, _shift(n, 1)]


def _const(a) -> bool:
    return isinstance(a, int) and not isinstance(a, bool)


# ---------------- ค่า ----------------
def u16(v):
    return None if v is None else int(v) & 0xFFFF


def s16(v):
    return None if v is None else ((int(v) + 0x8000) & 0xFFFF) - 0x8000


def spread(dst, v) -> dict:
    """เขียนค่า 16 บิตลงปลายทาง (word หรือ K4M0)."""
    if dst[0] == "K":
        return {n: (None if v is None else v >> j & 1) for j, n in enumerate(dst[2])}
    return {_word_of(dst): s16(v)}


def f_words(v: float | None) -> tuple[int | None, int | None]:
    if v is None:
        return None, None
    raw = struct.unpack("<I", struct.pack("<f", v))[0]
    return s16(raw & 0xFFFF), s16(raw >> 16)


def f_value(lo, hi) -> float | None:
    if lo is None or hi is None:
        return None
    return struct.unpack("<f", struct.pack("<I", (int(hi) & 0xFFFF) << 16 | (int(lo) & 0xFFFF)))[0]


def read_float(sim, a) -> float | None:
    if isinstance(a, float):
        return a
    if isinstance(a, int):
        return float(a)
    if not isinstance(a, tuple) or a[0] not in ("D", "W", "SD"):
        return None
    lo, hi = (sim.get(n) for n in _pair(a))
    return f_value(lo, hi)


def float_ok(v) -> bool:
    return v is not None and math.isfinite(v) and abs(v) < 3.4e38


def _fsrc(a) -> bool:
    return isinstance(a, (int, float)) or isinstance(a, tuple) and a[0] in ("D", "W", "SD")


def _fdst(a) -> bool:
    return isinstance(a, tuple) and a[0] in ("D", "W")


# ======================================================================
# effects: (written, read) | None
# ======================================================================
def _e_zrst(args, base):
    if len(args) != 2 or not all(isinstance(a, tuple) and a[0] != "K" for a in args) or args[0][0] != args[1][0]:
        return None
    a, b = args
    n = number_of(b, base) - number_of(a, base) + 1
    if not 0 < n <= 1024:
        return None
    if a[0] in ("T", "C", "ST"):
        return [x for i in range(n) for x in (_shift(_bit_of(a), i), _shift(_word_of(a), i))], []
    return seq(a, n, base), []


def _e_alt(args, base):
    if len(args) != 1 or not _is_bit(args[0]):
        return None
    return [args[0][1]], [args[0][1]]


def _e_cmp(args, base):
    if len(args) != 3 or not (_src(args[0]) and _src(args[1]) and _is_bit(args[2])):
        return None
    return seq(args[2], 3, base), _cells(args[0]) + _cells(args[1])


def _e_zcp(args, base):
    if len(args) != 4 or not (all(_src(a) for a in args[:3]) and _is_bit(args[3])):
        return None
    return seq(args[3], 3, base), [n for a in args[:3] for n in _cells(a)]


def _e_logic(args, base):
    if len(args) == 2 and _src(args[0]) and _is_word(args[1]):
        return _cells(args[1]), _cells(args[0]) + _cells(args[1])
    if len(args) == 3 and _src(args[0]) and _src(args[1]) and _is_word(args[2]):
        return _cells(args[2]), _cells(args[0]) + _cells(args[1])
    return None


def _e_self(args, base):
    if len(args) != 1 or not _is_word(args[0]):
        return None
    return _cells(args[0]), _cells(args[0])


def _e_xch(args, base):
    if len(args) != 2 or not all(_is_word(a) for a in args):
        return None
    c = _cells(args[0]) + _cells(args[1])
    return c, c


def _e_bset(args, base):
    if len(args) != 2 or not _is_word(args[0]) or not (_const(args[1]) and 0 <= args[1] <= 15 or _is_word(args[1])):
        return None
    return _cells(args[0]), _cells(args[0]) + _cells(args[1])


def _e_limit(args, base):
    if len(args) != 4 or not (all(_src(a) for a in args[:3]) and _is_word(args[3])):
        return None
    return _cells(args[3]), [n for a in args[:3] for n in _cells(a)]


def _e_sft(args, base):
    if len(args) != 1 or not _is_bit(args[0]) or number_of(args[0], base) < 1:
        return None
    a = args[0]
    k, name = a
    prev = (parse_device(name, base).offset(-1).name if k in ("X", "Y") else _shift(name, -1))
    return [name, prev], [prev]


def _e_sftlr(args, base):
    """SFTL/SFTR s d n1 n2 — d n1 บิตเลื่อนไป n2 บิต รับบิตจาก s."""
    if len(args) != 4 or not (_is_bit(args[0]) and _is_bit(args[1]) and _const(args[2]) and _const(args[3])):
        return None
    n1, n2 = args[2], args[3]
    if not 0 < n2 <= n1 <= 1024:
        return None
    d = seq(args[1], n1, base)
    return d, d + seq(args[0], n2, base)


def _e_bsf(args, base):
    if len(args) != 2 or not _is_bit(args[0]) or not (_const(args[1]) and 0 < args[1] <= 1024):
        return None
    d = seq(args[0], args[1], base)
    return d, d


def _e_rot(args, base):
    if len(args) != 2 or not _is_word(args[0]) or not (_const(args[1]) and 0 <= args[1] <= 15 or _is_word(args[1])):
        return None
    return _cells(args[0]), _cells(args[0]) + _cells(args[1])


def _deco_dst(d, n, base):
    if _is_bit(d):
        return seq(d, 1 << n, base)
    if isinstance(d, tuple) and d[0] in ("D", "W"):
        return [_shift(d[1], i) for i in range(max(1, (1 << n) // 16))]
    return None


def _e_deco(args, base):
    if len(args) != 3 or not _src(args[0]) or not (_const(args[2]) and 1 <= args[2] <= 8):
        return None
    w = _deco_dst(args[1], args[2], base)
    return (w, _cells(args[0])) if w else None


def _e_enco(args, base):
    if len(args) != 3 or not _is_word(args[1]) or not (_const(args[2]) and 1 <= args[2] <= 8):
        return None
    r = _deco_dst(args[0], args[2], base)
    return (_cells(args[1]), r) if r else None


def _e_farith(args, base):
    if len(args) == 2 and _fsrc(args[0]) and _fdst(args[1]):
        return _pair(args[1]), _fcells(args[0]) + _pair(args[1])
    if len(args) == 3 and _fsrc(args[0]) and _fsrc(args[1]) and _fdst(args[2]):
        return _pair(args[2]), _fcells(args[0]) + _fcells(args[1])
    return None


def _fcells(a):
    return _pair(a) if isinstance(a, tuple) else []


def _e_emov(args, base):
    if len(args) != 2 or not (_fsrc(args[0]) and _fdst(args[1])):
        return None
    return _pair(args[1]), _fcells(args[0])


def _e_flt(args, base):         # ค่า 16 บิต → ทศนิยม
    if len(args) != 2 or not (_src(args[0]) and _fdst(args[1])):
        return None
    return _pair(args[1]), _cells(args[0])


def _e_dflt(args, base):        # ค่า 32 บิต → ทศนิยม
    if len(args) != 2 or not (_fsrc(args[0]) and not isinstance(args[0], float) and _fdst(args[1])):
        return None
    return _pair(args[1]), _fcells(args[0])


def _e_int(args, base):         # ทศนิยม → 16 บิต
    if len(args) != 2 or not (_fsrc(args[0]) and _is_word(args[1])):
        return None
    return _cells(args[1]), _fcells(args[0])


def _e_dint(args, base):        # ทศนิยม → 32 บิต
    if len(args) != 2 or not (_fsrc(args[0]) and _fdst(args[1])):
        return None
    return _pair(args[1]), _fcells(args[0])


# ======================================================================
# compute
# ======================================================================
def _none(w):
    return {n: None for n in w}


def _c_zrst(sim, args, w):
    for n in w:                                  # timer: เวลาที่นับไว้หายด้วย
        if n.startswith("TN"):
            sim._acc["T" + n[2:]] = 0.0
        elif n.startswith("STN"):
            sim._acc["ST" + n[3:]] = 0.0
    return {n: 0 for n in w}


def _c_alt(sim, args, w):
    v = sim._bit(args[0])
    return {args[0][1]: None if v is None else 1 - v}


def _c_cmp(sim, args, w):
    a, b = sim._word(args[0]), sim._word(args[1])
    if a is None or b is None:
        return _none(w)
    return dict(zip(w, (int(a > b), int(a == b), int(a < b))))


def _c_zcp(sim, args, w):
    lo, hi, x = (sim._word(a) for a in args[:3])
    if None in (lo, hi, x):
        return _none(w)
    return dict(zip(w, (int(x < lo), int(lo <= x <= hi), int(x > hi))))


def _logic(op):
    def c(sim, args, w):
        a, b = (sim._word(args[0]), sim._word(args[1])) if len(args) == 3 else (sim._word(args[1]), sim._word(args[0]))
        if a is None or b is None:
            return _none(w)
        return spread(args[-1], op(u16(a), u16(b)))
    return c


def _c_neg(sim, args, w):
    v = sim._word(args[0])
    return spread(args[0], None if v is None else -v)


def _c_xch(sim, args, w):
    a, b = sim._word(args[0]), sim._word(args[1])
    out = spread(args[0], b)
    out.update(spread(args[1], a))
    return out


def _c_swap(sim, args, w):
    v = u16(sim._word(args[0]))
    return spread(args[0], None if v is None else (v >> 8) | (v & 0xFF) << 8)


def _bitop(set_):
    def c(sim, args, w):
        v, n = u16(sim._word(args[0])), sim._word(args[1])
        if v is None or n is None:
            return _none(w)
        n &= 15
        return spread(args[0], v | 1 << n if set_ else v & ~(1 << n))
    return c


def _c_limit(sim, args, w):
    lo, hi, x = (sim._word(a) for a in args[:3])
    if None in (lo, hi, x):
        return _none(w)
    return spread(args[3], lo if x < lo else hi if x > hi else x)


def _c_sft(sim, args, w):
    prev = sim.get(w[1])
    return {w[0]: None if prev is None else int(bool(prev)), w[1]: 0}


def _sftlr(left):
    def c(sim, args, w):
        n1, n2 = args[2], args[3]
        d = w
        src = seq(args[0], n2, sim.L.app_base)
        cur = [sim.get(n) for n in d]
        new_in = [sim.get(n) for n in src]
        if None in cur or None in new_in:
            return _none(d)
        cur = [int(bool(x)) for x in cur]
        new_in = [int(bool(x)) for x in new_in]
        out = new_in + cur[:n1 - n2] if left else cur[n2:] + new_in
        return dict(zip(d, out))
    return c


def _bsf(left):
    def c(sim, args, w):
        cur = [sim.get(n) for n in w]
        if None in cur:
            return _none(w)
        cur = [int(bool(x)) for x in cur]
        out = [0] + cur[:-1] if left else cur[1:] + [0]
        return dict(zip(w, out))
    return c


def _rot(left):
    def c(sim, args, w):
        v, n = u16(sim._word(args[0])), sim._word(args[1])
        if v is None or n is None:
            return _none(w)
        n %= 16
        r = ((v << n) | (v >> (16 - n))) & 0xFFFF if left else ((v >> n) | (v << (16 - n))) & 0xFFFF
        return spread(args[0], r)
    return c


def _c_deco(sim, args, w):
    v, n = sim._word(args[0]), args[2]
    if v is None:
        return _none(w)
    hit = u16(v) & ((1 << n) - 1)
    if _is_bit(args[1]):
        return {name: int(i == hit) for i, name in enumerate(w)}
    return {name: s16(1 << (hit - 16 * i)) if 16 * i <= hit < 16 * (i + 1) else 0 for i, name in enumerate(w)}


def _c_enco(sim, args, w):
    n = args[2]
    names = _deco_dst(args[0], n, sim.L.app_base)
    if _is_bit(args[0]):
        bits = [sim.get(x) for x in names]
    else:
        words = [sim.get(x) for x in names]
        if None in words:
            return _none(w)
        bits = [u16(words[j // 16]) >> (j % 16) & 1 for j in range(1 << n)]
    if None in bits:
        return _none(w)
    top = max((i for i, b in enumerate(bits) if b), default=None)
    return spread(args[1], top) if top is not None else _none(w)


def _farith(op):
    def c(sim, args, w):
        a, b = (read_float(sim, args[0]), read_float(sim, args[1])) if len(args) == 3 \
            else (read_float(sim, args[1]), read_float(sim, args[0]))
        if a is None or b is None or op == "/" and b == 0:
            return _none(w)
        r = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b
        if not float_ok(r):
            return _none(w)
        return dict(zip(w, f_words(r)))
    return c


def _c_emov(sim, args, w):
    return dict(zip(w, f_words(read_float(sim, args[0]))))


def _c_flt(sim, args, w):
    v = sim._word(args[0])
    return dict(zip(w, f_words(None if v is None else float(v))))


def _c_dflt(sim, args, w):
    v = sim._wide(args[0])
    return dict(zip(w, f_words(None if v is None else float(v))))


def _round(v):
    """ปัดแบบ GX: ครึ่งปัดออกจากศูนย์."""
    return int(math.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)


def _c_int(sim, args, w):
    v = read_float(sim, args[0])
    if v is None or not -32768 <= v < 32767.5:
        return _none(w)
    return spread(args[1], _round(v))


def _c_dint(sim, args, w):
    v = read_float(sim, args[0])
    if v is None or not -2147483648 <= v < 2147483647.5:
        return _none(w)
    r = _round(v)
    return {w[0]: s16(r & 0xFFFF), w[1]: s16(r >> 16 & 0xFFFF)}


# ======================================================================
OPS = {
    "ZRST": (_e_zrst, _c_zrst),
    "ALT": (_e_alt, _c_alt),
    "CMP": (_e_cmp, _c_cmp), "ZCP": (_e_zcp, _c_zcp),
    "WAND": (_e_logic, _logic(lambda a, b: a & b)), "WOR": (_e_logic, _logic(lambda a, b: a | b)),
    "WXOR": (_e_logic, _logic(lambda a, b: a ^ b)),
    "NEG": (_e_self, _c_neg), "SWAP": (_e_self, _c_swap), "XCH": (_e_xch, _c_xch),
    "BSET": (_e_bset, _bitop(True)), "BRST": (_e_bset, _bitop(False)),
    "LIMIT": (_e_limit, _c_limit),
    "SFT": (_e_sft, _c_sft),
    "SFTL": (_e_sftlr, _sftlr(True)), "SFTR": (_e_sftlr, _sftlr(False)),
    "BSFL": (_e_bsf, _bsf(True)), "BSFR": (_e_bsf, _bsf(False)),
    "ROL": (_e_rot, _rot(True)), "ROR": (_e_rot, _rot(False)),
    "DECO": (_e_deco, _c_deco), "ENCO": (_e_enco, _c_enco),
    "E+": (_e_farith, _farith("+")), "E-": (_e_farith, _farith("-")),
    "E*": (_e_farith, _farith("*")), "E/": (_e_farith, _farith("/")),
    "EMOV": (_e_emov, _c_emov),
    "FLT": (_e_flt, _c_flt), "INT2FLT": (_e_flt, _c_flt),
    "DFLT": (_e_dflt, _c_dflt), "DINT2FLT": (_e_dflt, _c_dflt),
    "INT": (_e_int, _c_int), "FLT2INT": (_e_int, _c_int),
    "DINT": (_e_dint, _c_dint), "FLT2DINT": (_e_dint, _c_dint),
}
# อ่านค่าตัวเองแล้วเขียนทับ: ไม่มี P = ทำซ้ำทุก scan (ผลขึ้นกับจำนวน scan)
ACCUMULATE = {"ALT", "NEG", "SWAP", "XCH", "SFT", "SFTL", "SFTR", "BSFL", "BSFR", "ROL", "ROR"}
# ใช้ K4M0 แทน word ได้
DIGIT_OK = {"WAND", "WOR", "WXOR", "NEG", "SWAP", "XCH", "BSET", "BRST", "LIMIT", "ROL", "ROR", "CMP", "ZCP",
            "DECO", "ENCO", "FLT", "INT", "INT2FLT", "FLT2INT"}
FLOAT_OPS = {"E+", "E-", "E*", "E/", "EMOV", "FLT", "INT2FLT", "DFLT", "DINT2FLT", "INT", "FLT2INT", "DINT", "FLT2DINT"}
# operand 32 บิต (word คู่) — อ่าน K/H เป็นค่า 32 บิต
WIDE_ARGS = {"DFLT", "DINT2FLT"}

# คำอธิบายสั้นสำหรับหน้าช่วยเหลือ (ไม่แปลชื่อคำสั่ง)
SYNTAX = {
    "ZRST": "ZRST M0 M15", "ALT": "ALTP M0", "CMP": "CMP D0 K100 M10", "ZCP": "ZCP K10 K20 D0 M10",
    "WAND": "WAND D0 H00FF D1", "WOR": "WOR D0 H0F00 D1", "WXOR": "WXOR D0 D1 D2", "NEG": "NEGP D0",
    "SWAP": "SWAPP D0", "XCH": "XCHP D0 D1", "BSET": "BSET D0 K3", "BRST": "BRST D0 K3",
    "LIMIT": "LIMIT K0 K100 D0 D1", "SFT": "SFTP M1", "SFTL": "SFTLP X0 M0 K8 K1", "SFTR": "SFTRP X0 M0 K8 K1",
    "BSFL": "BSFLP M0 K8", "BSFR": "BSFRP M0 K8", "ROL": "ROLP D0 K1", "ROR": "RORP D0 K1",
    "DECO": "DECO D0 M0 K3", "ENCO": "ENCO M0 D0 K3", "E+": "E+ D0 E1.5 D2", "E-": "E- D0 D2 D4",
    "E*": "E* D0 E2.0 D2", "E/": "E/ D0 E3.0 D2", "EMOV": "EMOV E3.14 D0", "FLT": "FLT D0 D10",
    "INT": "INT D10 D0", "DFLT": "DFLT D0 D10", "DINT": "DINT D10 D0", "FOR": "FOR K5", "NEXT": "NEXT",
}


def effects(f: str, args, base: int):
    spec = OPS.get(f)
    if spec is None:
        return None
    try:
        return spec[0](args, base)
    except (ValueError, TypeError, IndexError, KeyError, AttributeError):
        return None


def compute(sim, f: str, args, w) -> dict:
    return OPS[f][1](sim, args, w)
