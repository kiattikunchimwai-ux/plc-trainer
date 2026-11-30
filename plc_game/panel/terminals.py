"""ขั้วต่อสายของอุปกรณ์ (โหมดเดินสาย) — ไม่ใช้ Qt.

ชื่อขั้วตามมาตรฐานที่พบบนอุปกรณ์จริง:
  หน้าสัมผัส 13-14 (NO) / 11-12 (NC) · เซนเซอร์ 3 สาย BN(+) BU(−) BK(สัญญาณ)
  หลอด X1-X2 · คอยล์/โซลินอยด์ A1-A2 · คอนแทคเตอร์ A1-A2 + ช่วย 13-14
  ซัพพลาย +V/−V · บัสบาร์ 1–6 (ต่อถึงกันหมด)
  ไฟกำลัง 3 เฟส: แหล่งจ่าย L1 L2 L3 · เบรกเกอร์ 1-2 / 3-4 / 5-6 · คอนแทคเตอร์ 1/L1–2/T1 … 5/L3–6/T3
  · โอเวอร์โหลด 1/L1–6/T3 + 95-96 (NC) / 97-98 (NO) · มอเตอร์ U V W
  ตัว PLC: หลายรุ่นตามของจริง (PLC_MODELS) — ขา I/O ทุกรุ่นแปลงเป็นลำดับ X/Y ของโปรแกรม (index 0, 1, 2 …)
ชนิดที่ไม่มีขั้วยังทำงานแบบ address ตามเดิม
"""
from __future__ import annotations

from dataclasses import dataclass

CONTACT_KINDS = {"pushbutton", "selector", "estop", "limit", "lit_button", "selector3",
                 "float_switch", "pressure_switch", "safety_door"}
SENSOR_KINDS = {"sensor"}
LAMP_KINDS = {"lamp"}
BUZZER_KINDS = {"buzzer"}
COIL_KINDS = {"valve", "relay", "ssr",
              "conveyor", "compressor", "contactor"}
MOTOR3_KINDS = {"motor", "motor_rev"}           # มอเตอร์ 3 เฟส U V W (ทิศหมุนตามลำดับเฟส)
PHASES = ("L1", "L2", "L3")
MAIN_LINE = ("1/L1", "3/L2", "5/L3")            # ขั้วเมนด้านไฟเข้า (คอนแทคเตอร์ / โอเวอร์โหลด)
MAIN_LOAD = ("2/T1", "4/T2", "6/T3")            # ขั้วเมนด้านโหลด
BRK_LINE, BRK_LOAD = ("1", "3", "5"), ("2", "4", "6")
DECOR = "|"          # ขั้วที่ชื่อซ้ำ/ไม่มีผลในวงจร DC (ไฟ AC เข้า, กราวด์) "<กลุ่ม>|<ชื่อ>" — แสดงเฉพาะชื่อ


@dataclass(frozen=True)
class PlcModel:
    key: str
    brand: str
    title: str                       # ชื่อรุ่นที่พิมพ์บนตัวเครื่อง
    style: str                       # fx5u | fx3u | s7 | cp1e | m221 | qrack
    plus: str                        # ขั้วไฟเลี้ยง 24 V ที่ PLC จ่ายออก ("" = ไม่มี ต้องใช้ซัพพลายภายนอก)
    minus: str
    ss: str                          # ขั้วร่วมของอินพุต (S/S, 1M, COM …)
    inputs: tuple                    # ((ชื่อขั้ว, index X), …)
    groups: tuple                    # ((ขั้วร่วมเอาต์พุต, ((ชื่อขั้ว, index Y), …)), …)
    top: tuple                       # ลำดับขั้วแถวบน (รวมขั้วตกแต่ง)
    bottom: tuple                    # ลำดับขั้วแถวล่าง

    def terms(self) -> list[str]:
        return list(dict.fromkeys(self.top + self.bottom))

    def x_terms(self) -> dict[str, int]:
        return dict(self.inputs)

    def y_terms(self) -> dict[str, int]:
        return {t: i for _, ys in self.groups for t, i in ys}

    def com_of(self, term: str) -> str:
        return next(c for c, ys in self.groups for t, _ in ys if t == term)


def label_of(term: str) -> str:
    """ชื่อที่พิมพ์บนขั้ว (ตัดชื่อกลุ่มของขั้วตกแต่ง/ขั้วซ้ำชื่อ)."""
    return term.split(DECOR, 1)[-1]


def _oct(prefix, n):
    return [(f"{prefix}{i // 8}{i % 8}" if i >= 8 else f"{prefix}{i}", i) for i in range(n)]


def _fx(key, title, style, com0: int):
    xs = _oct("X", 16)
    ys = _oct("Y", 16)
    groups = tuple((f"COM{g + com0}", tuple(ys[g * 4:(g + 1) * 4])) for g in range(4))
    top = ("AC|L", "AC|N", "AC|⏚", "S/S", "0V", "24V") + tuple(t for t, _ in xs)
    bottom = tuple(x for c, g in groups for x in (c, *(t for t, _ in g)))
    return PlcModel(key, "Mitsubishi", title, style, "24V", "0V", "S/S", tuple(xs), groups, top, bottom)


def _s7():
    ins = [(f"I{a}.{b}", i) for i, (a, b) in enumerate([(0, k) for k in range(8)] + [(1, k) for k in range(6)])]
    qs = [(f"Q{a}.{b}", i) for i, (a, b) in enumerate([(0, k) for k in range(8)] + [(1, 0), (1, 1)])]
    groups = (("1L", tuple(qs[:5])), ("2L", tuple(qs[5:])))
    top = ("IN|L+", "IN|M", "IN|⏚", "1M") + tuple(t for t, _ in ins) + ("AI|2M", "AI|0", "AI|1")
    bottom = ("L+", "M") + tuple(x for c, g in groups for x in (c, *(t for t, _ in g)))
    return PlcModel("S7-1200", "Siemens", "CPU 1214C DC/DC/RLY", "s7", "L+", "M", "1M", tuple(ins), groups,
                    top, bottom)


def _cp1e():
    ins = [(f"0.{k:02d}", k) for k in range(12)] + [(f"1.{k:02d}", 12 + k) for k in range(6)]
    outs = [(f"100.{k:02d}", k) for k in range(8)] + [(f"101.{k:02d}", 8 + k) for k in range(4)]
    split_at = ((0, 1), (1, 2), (2, 4), (4, 8), (8, 12))
    groups = tuple((f"COM{n}", tuple(outs[a:b])) for n, (a, b) in enumerate(split_at))
    top = ("AC|L1", "AC|L2/N", "COM") + tuple(t for t, _ in ins)
    bottom = ("+", "-") + tuple(x for c, g in groups for x in (c, *(t for t, _ in g)))
    return PlcModel("CP1E", "Omron", "CP1E-N30DR-A", "cp1e", "+", "-", "COM", tuple(ins), groups, top, bottom)


def _m221():
    ins = [(f"I0.{k}", k) for k in range(9)]
    outs = [(f"Q0.{k}", k) for k in range(7)]
    groups = (("COM1", tuple(outs[:4])), ("COM2", tuple(outs[4:])))
    top = ("AC|L", "AC|N", "AC|⏚", "24V", "0V", "COM0") + tuple(t for t, _ in ins)
    bottom = tuple(x for c, g in groups for x in (c, *(t for t, _ in g)))
    return PlcModel("M221", "Schneider", "TM221CE16R", "m221", "24V", "0V", "COM0", tuple(ins), groups, top, bottom)


def _q():
    xs = [(f"X{i:X}", i) for i in range(16)]
    ys = [(f"Y{i:X}", i) for i in range(16)]
    groups = (("Y|COM", tuple(ys)),)
    top = tuple(t for t, _ in xs) + ("X|COM",)          # QX40
    bottom = tuple(t for t, _ in ys) + ("Y|COM",)       # QY10
    return PlcModel("Q", "Mitsubishi", "Q03UDE · QX40 · QY10", "qrack", "", "", "X|COM", tuple(xs), groups,
                    top, bottom)


PLC_MODELS: dict[str, PlcModel] = {m.key: m for m in (
    _fx("FX5U-32MR", "FX5U-32MR/ES", "fx5u", 0),
    _fx("FX3U-32MR", "FX3U-32MR/ES", "fx3u", 1),
    _q(),
    _s7(),
    _cp1e(),
    _m221(),
)}
DEFAULT_MODEL = "FX5U-32MR"


def plc_model(key: str | None) -> PlcModel:
    return PLC_MODELS.get(str(key or ""), PLC_MODELS[DEFAULT_MODEL])


def terminals(kind: str, model: str | None = None) -> list[str]:
    """รายชื่อขั้วของชนิดนี้ ([] = ยังไม่รองรับโหมดเดินสาย)."""
    if kind in CONTACT_KINDS:
        return ["13", "14", "11", "12"]
    if kind in SENSOR_KINDS:
        return ["BN", "BU", "BK"]
    if kind in LAMP_KINDS:
        return ["X1", "X2"]
    if kind in BUZZER_KINDS:
        return ["+", "-"]
    if kind == "contactor":
        return ["A1", "A2", "13", "14", *MAIN_LINE, *MAIN_LOAD]
    if kind == "overload":
        return [*MAIN_LINE, *MAIN_LOAD, "95", "96", "97", "98"]
    if kind in MOTOR3_KINDS:
        return ["U", "V", "W", "M|PE"]
    if kind == "breaker":
        return [*BRK_LINE, *BRK_LOAD]
    if kind == "supply3":
        return [*PHASES, "3P|N", "3P|PE"]
    if kind == "supply1":
        return ["L", "N", "1P|PE"]
    if kind == "supply_dc":
        return ["+V", "-V"]
    if kind in COIL_KINDS:
        return ["A1", "A2"]
    if kind == "psu":
        return ["+V", "-V"]
    if kind == "busbar":
        return ["1", "2", "3", "4", "5", "6"]
    if kind == "plc":
        return plc_model(model).terms()
    return []


def has_terminals(kind: str) -> bool:
    return bool(terminals(kind))


def node(dev_id: str, term: str) -> str:
    return f"{dev_id}:{term}"


def split(n: str) -> tuple[str, str]:
    dev, _, term = n.partition(":")
    return dev, term
