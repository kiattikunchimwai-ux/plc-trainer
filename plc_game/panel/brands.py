"""ยี่ห้อ/รุ่นจริงของอุปกรณ์แต่ละชนิด (prop "brand") — ไม่ใช้ Qt.

รหัสรุ่นจากแคตตาล็อก/ดาต้าชีตของผู้ผลิต (ค้นเมื่อ 2026-11-30) · ใช้แสดงหน้าตาเท่านั้น การทำงานเหมือนกันทุกยี่ห้อ
ชนิดที่ยี่ห้อนั้นไม่ผลิตจะไม่มีให้เลือก (เช่น Mitsubishi ไม่มีปุ่มกด 22 มม. ของตัวเอง, Omron/Schneider ไม่มีมอเตอร์)
อุปกรณ์นิวเมติก (SMC/Festo) และชิ้นงานจำลอง (ถัง สายพาน เตาอบ ป้ายข้อความ) ไม่มียี่ห้อ
"""
from __future__ import annotations

ORDER = ("mitsubishi", "schneider", "siemens", "omron")
NAMES = {"mitsubishi": "Mitsubishi", "schneider": "Schneider", "siemens": "Siemens", "omron": "Omron"}

_PILOT = {"schneider": "Harmony XB4", "siemens": "SIRIUS ACT 3SU1", "omron": "A22NN"}

MODELS: dict[str, dict[str, str]] = {
    # ---- ปุ่ม/สวิตช์หน้าตู้ Ø22 ----
    "pushbutton": {"schneider": "XB4BA31", "siemens": "3SU1150-0AB40", "omron": "A22NN-BNM"},
    "lit_button": {"schneider": "XB4BW33B5", "siemens": "3SU1156-0AB40", "omron": "A22NL-BNM"},
    "selector": {"schneider": "XB4BD21", "siemens": "3SU1152-2BF60", "omron": "A22NS-2BM"},
    "selector3": {"schneider": "XB4BD33", "siemens": "3SU1152-2BL60", "omron": "A22NS-3BM"},
    "estop": {"schneider": "XB4BS8445", "siemens": "3SU1150-1HB20", "omron": "A22NE-M-P202"},
    "lamp": {"schneider": "XB4BVB3", "siemens": "3SU1156-6AA40", "omron": "M22N-BN-TGA"},
    "buzzer": {"schneider": "XB5KSB", "siemens": "3SU1200-6LB10"},
    "tower": {"schneider": "XVGB3", "siemens": "8WD4420"},
    # ---- สวิตช์/เซนเซอร์ภาคสนาม ----
    "limit": {"schneider": "XCKJ10511", "siemens": "3SE5112-0CH01", "omron": "WLCA2-2"},
    "sensor": {"schneider": "XUB / XS618", "siemens": "PXO / PXI", "omron": "E3Z-D61 / E2E"},
    "tacho": {"schneider": "XSAV11801", "siemens": "3UG4651", "omron": "K3HB-R"},
    "encoder": {"schneider": "XCC1406PR", "siemens": "6FX2001-2", "omron": "E6B2-CWZ6C"},
    "safety_door": {"schneider": "XCSA502", "siemens": "3SE5232", "omron": "D4NS-4AF"},
    "light_curtain": {"schneider": "XUSL4E", "omron": "F3SG-4RA"},
    "pressure_switch": {"schneider": "XMLP010BD21", "siemens": "SITRANS P"},
    "level_tx": {"siemens": "SITRANS LU240"},
    "barcode": {"siemens": "SIMATIC MV320", "omron": "V430-F"},
    # ---- รีเลย์/ตัวป้องกัน (ราง DIN) ----
    "contactor": {"mitsubishi": "S-T10", "schneider": "LC1D09", "siemens": "3RT2015", "omron": "J7KNA-09"},
    "overload": {"mitsubishi": "TH-T18", "schneider": "LRD08", "siemens": "3RU2116", "omron": "J7TKN-A"},
    "relay": {"schneider": "RXM2AB2BD", "siemens": "LZX:PT570024", "omron": "MY2N-GS"},
    "latch_relay": {"omron": "MY2K"},
    "timer_relay": {"schneider": "RE22R2AMR", "siemens": "3RP2505-1CW30", "omron": "H3CR-A8"},
    "ssr": {"schneider": "SSP1A110BD", "siemens": "3RF2310-1AA04", "omron": "G3NA-210B"},
    "phase_relay": {"schneider": "RM22TG20", "siemens": "3UG4512-1AR20", "omron": "K8DS-PM2"},
    "breaker": {"mitsubishi": "BH-D6", "schneider": "Acti9 iC60N", "siemens": "5SL6"},
    "safety_relay": {"schneider": "XPSUAF13AP", "siemens": "3SK1111-1AB30", "omron": "G9SE-201"},
    "psu": {"schneider": "ABL8REM24030", "siemens": "SITOP PSU100S", "omron": "S8VK-C06024"},
    # ---- มอเตอร์/ไดรฟ์ ----
    "motor": {"mitsubishi": "SF-JR", "siemens": "SIMOTICS 1LE1"},
    "motor_rev": {"mitsubishi": "SF-JR", "siemens": "SIMOTICS 1LE1"},
    "motor_yd": {"mitsubishi": "SF-JR", "siemens": "SIMOTICS 1LE1"},
    "vfd": {"mitsubishi": "FR-E820", "schneider": "ATV320", "siemens": "SINAMICS G120C", "omron": "3G3MX2"},
    "servo": {"mitsubishi": "MR-J5", "schneider": "Lexium 32", "siemens": "SINAMICS V90", "omron": "1S R88D"},
    "axis": {"mitsubishi": "MR-J5 + HK-KT", "schneider": "Lexium 32", "siemens": "SINAMICS V90", "omron": "1S R88D"},
}


def brands_of(kind: str) -> tuple[str, ...]:
    m = MODELS.get(kind, {})
    return tuple(b for b in ORDER if b in m)


def model_of(kind: str, brand: str) -> str:
    return MODELS.get(kind, {}).get(str(brand or "").lower(), "")


def choices(kind: str) -> tuple[tuple[str, str], ...]:
    """ตัวเลือกสำหรับ SpecField (ไม่รวม "generic")."""
    return tuple((b, f"{NAMES[b]} {MODELS[kind][b]}") for b in brands_of(kind))
