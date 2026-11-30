"""MX Component (ActUtlType ผ่าน COM) — ใช้กับ GX Simulator2 / GX Simulator3 แบบ FX5 ที่ไม่ตอบ SLMP.

ต้องติดตั้ง MX Component (Mitsubishi) + pywin32 และตั้ง Logical Station Number ใน Communication Setup Utility ก่อน
"""
from __future__ import annotations

from ..i18n import tr
from .base import PLCClient, PLCError
from .device import parse_device


def help_text() -> str:
    return tr("ใช้ GX Simulator2 / FX5 ต้องติดตั้ง MX Component (Mitsubishi) และ pywin32 (pip install pywin32) "
              "แล้วตั้ง Logical Station Number ใน Communication Setup Utility")


def available() -> bool:
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        return False
    return True


# โปรแกรมเป็น 64 บิต: MX Component 4.x/5.x มีตัว 64 บิตชื่อ ActUtlType64 (ตัว ActUtlType เดิมเป็น 32 บิต เรียกจาก 64 บิตไม่ได้)
PROG_IDS_64 = ("ActUtlType64.ActUtlType64", "ActUtlType.ActUtlType")
PROG_IDS_32 = ("ActUtlType.ActUtlType",)


def _dispatch(prog_ids=None):
    import struct
    import win32com.client
    ids = prog_ids or (PROG_IDS_64 if struct.calcsize("P") == 8 else PROG_IDS_32)
    last = None
    for pid in ids:
        try:
            return win32com.client.Dispatch(pid)
        except Exception as e:         # ไม่ได้ลงทะเบียน → ลองชื่อถัดไป
            last = e
    raise last or RuntimeError("no MX Component")


class MXClient(PLCClient):
    name = "MX Component"

    def __init__(self, station: int = 1, xy_base: int = 8, factory=None):
        self.station, self.xy_base = station, xy_base
        self._factory = factory          # เทสต์ส่งตัวจำลอง COM เข้ามาได้
        self._act = None

    def connect(self) -> None:
        try:
            if self._factory is None:
                act = _dispatch()
            else:
                act = self._factory()
        except Exception:        # ไม่มี pywin32 หรือ COM ไม่ได้ลงทะเบียน (ไม่มี MX Component)
            raise PLCError(help_text()) from None
        act.ActLogicalStationNumber = self.station
        rc = act.Open()
        if rc != 0:
            raise PLCError(tr("MX Component เปิด station {0} ไม่ได้ (รหัส {1:#x}) — เปิด GX Simulator แล้วหรือยัง?",
                              self.station, rc & 0xFFFFFFFF))
        self._act = act

    def close(self) -> None:
        if self._act is not None:
            try:
                self._act.Close()
            except Exception:
                pass
        self._act = None

    @property
    def is_connected(self) -> bool:
        return self._act is not None

    def _names(self, head: str, count: int) -> list[str]:
        if self._act is None:
            raise PLCError(tr("ยังไม่ได้เชื่อมต่อ PLC"))
        d = parse_device(head, self.xy_base)
        return [d.offset(i).name for i in range(count)]      # MX ใช้ชื่อตามที่แสดง (FX ฐาน 8, Q/R ฐาน 16)

    def _get(self, name: str) -> int:
        rc, val = self._act.GetDevice(name, 0)
        if rc != 0:
            self.close()
            raise PLCError(tr("อ่าน {0} ไม่ได้ (รหัส {1:#x})", name, rc & 0xFFFFFFFF))
        return int(val)

    def _set(self, name: str, val: int) -> None:
        rc = self._act.SetDevice(name, int(val))
        if rc != 0:
            self.close()
            raise PLCError(tr("เขียน {0} ไม่ได้ (รหัส {1:#x})", name, rc & 0xFFFFFFFF))

    def read_bits(self, head: str, count: int) -> list[int]:
        return [1 if self._get(n) else 0 for n in self._names(head, count)]

    def read_words(self, head: str, count: int) -> list[int]:
        return [self._get(n) & 0xFFFF for n in self._names(head, count)]

    def write_bits(self, head: str, values: list[int]) -> None:
        for n, v in zip(self._names(head, len(values)), values):
            self._set(n, 1 if v else 0)

    def write_words(self, head: str, values: list[int]) -> None:
        for n, v in zip(self._names(head, len(values)), values):
            self._set(n, v & 0xFFFF)
