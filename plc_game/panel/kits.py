"""กลุ่มอุปกรณ์สำเร็จ (ลากวางทีเดียวได้ทั้งชุด) — ไม่ใช้ Qt.

แต่ละชุดคืนรายการ DeviceSpec ที่ตำแหน่งสัมพัทธ์ (0,0) และ address ตัวอย่าง
ตอนวางจริง PanelView.add_kit เลื่อน address ไปเลขที่ว่าง (Y ที่ใช้ร่วมกันในชุดเลื่อนไปด้วยกัน) และแก้ลิงก์ให้ชี้ตัวใหม่
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..i18n import tr
from .model import DeviceSpec

D = DeviceSpec.new


@dataclass(frozen=True)
class Kit:
    key: str
    name: str
    desc: str
    build: Callable[[], list[DeviceSpec]]
    aliases: str = ""


def _starter() -> list[DeviceSpec]:
    return [
        D("pushbutton", 0, 0, label="Start", address="X0", color="green"),
        D("pushbutton", 100, 0, label="Stop", address="X1", color="red", contact="NC"),
        D("overload", 200, 0, label="OL1", address="X2", addr_motor="Y0", ir_a=1.9, hardwire="on"),
        D("contactor", 0, 150, label="KM1", address="Y0"),
        D("motor", 140, 150, label=tr("มอเตอร์"), address="Y0", fla=1.9, kw=0.75, rpm=1400, accel_s=0.8),
        D("lamp", 280, 150, label="RUN", address="Y0", color="green"),
    ]


def _reversing() -> list[DeviceSpec]:
    return [
        D("pushbutton", 0, 0, label="FWD", address="X0", color="green"),
        D("pushbutton", 100, 0, label="REV", address="X1", color="yellow"),
        D("pushbutton", 200, 0, label="Stop", address="X2", color="red", contact="NC"),
        D("breaker", 300, 0, label="Q1", address="X3", addr_motor="Y0", brk_type="mpcb", rating_a=2.0),
        D("motor_rev", 120, 170, label=tr("มอเตอร์"), address="Y0", addr_rev="Y1", fla=1.9, accel_s=0.8),
    ]


def _cylinder() -> list[DeviceSpec]:
    return [
        D("compressor", 0, 0, label=tr("ปั๊มลม"), address="Y7", bar0=7.0),   # ถังมีลมพร้อมใช้
        D("frl", 140, 0, label="FRL", set_bar=6.0),
        D("pvalve", 240, 0, label="V1", addr_sol_a="Y5", ways="5_2", act_a="sol", ret="spring"),
        D("cylinder", 120, 150, label="Cyl A", address="M100", addr_ret="X10", addr_ext="X11", stroke_s=1.0),
    ]


def _pneu_two_hand() -> list[DeviceSpec]:
    return [
        D("pvalve", 0, 0, label="S1", ways="3_2", act_a="push", ret="spring"),
        D("pvalve", 140, 0, label="S2", ways="3_2", act_a="push", ret="spring"),
        D("logic_valve", 80, 100, label="AND", mode="and"),
        D("pvalve", 220, 100, label="V1", ways="5_2", act_a="pilot", ret="spring"),
        D("cylinder", 120, 220, label="Cyl A", address="M101", addr_ret="X12", addr_ext="X13", stroke_s=1.0),
    ]


def _signal_tower() -> list[DeviceSpec]:
    return [
        D("lamp", 0, 0, label=tr("ทำงาน"), address="Y10", color="green"),
        D("lamp", 90, 0, label=tr("เตือน"), address="Y11", color="orange"),
        D("lamp", 180, 0, label=tr("หยุด/ขัดข้อง"), address="Y12", color="red"),
        D("buzzer", 270, 0, label=tr("ออด"), address="Y13"),
    ]


KITS: dict[str, Kit] = {k.key: k for k in (
    Kit("starter", tr("ชุดสตาร์ทมอเตอร์ (DOL)"), tr("Start / Stop (NC) / OL ต่อ 95-96 / คอนแทคเตอร์ / มอเตอร์ / ไฟ RUN"),
        _starter, "starter dol motor kit start stop overload contactor"),
    Kit("reversing", tr("ชุดกลับทางหมุน + เบรกเกอร์"), tr("FWD / REV / Stop / MPCB / มอเตอร์กลับทาง — ลองลัดวงจรได้"),
        _reversing, "reversing forward reverse breaker kit"),
    Kit("cylinder", tr("ชุดกระบอกสูบ + วาล์ว"), tr("ปั๊มลม → FRL → วาล์ว 5/2 โซลินอยด์ → กระบอกสูบพร้อมรีดสวิตช์ (ต่อท่อแล้ว)"),
        _cylinder, "pneumatic cylinder valve frl compressor kit"),
    Kit("two_hand", tr("ชุดวงจรลมสองมือ (ไม่ใช้ PLC)"), tr("ปุ่มลม 3/2 สองตัว → AND → วาล์ว 5/2 ลมสั่ง → กระบอกสูบ"),
        _pneu_two_hand, "two hand pneumatic and logic kit"),
    Kit("tower", tr("ชุดไฟสถานะ 3 สี + ออด"), tr("ไฟเขียว/ส้ม/แดง + ออด ตามมาตรฐานสีหน้าตู้"),
        _signal_tower, "signal lamp tower status kit"),
)}

# ลิงก์ระหว่างอุปกรณ์ในชุด: (ลำดับตัวที่มี prop, prop, ลำดับตัวที่ถูกชี้)
LINKS: dict[str, list[tuple[int, str, int]]] = {
    "cylinder": [(1, "link_air", 0), (2, "link_air", 1), (3, "link_valve", 2), (3, "link_air", 1)],
    "two_hand": [(2, "link_in1", 0), (2, "link_in2", 1), (3, "link_pilot_a", 2), (4, "link_valve", 3)],
}


def build(key: str) -> list[DeviceSpec]:
    """อุปกรณ์ของชุด พร้อมลิงก์ (id ใหม่ทุกครั้ง)."""
    specs = KITS[key].build()
    for src, prop, dst in LINKS.get(key, []):
        specs[src].props[prop] = specs[dst].id
    return specs


def search_text(kit: Kit) -> str:
    return " ".join((kit.key, kit.name, kit.desc, kit.aliases)).lower()
