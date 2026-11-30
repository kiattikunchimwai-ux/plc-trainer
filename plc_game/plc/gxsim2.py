"""ต่อ GX Simulator2 (GX Works2) โดยตรง — ไม่ต้องมี MX Component หรือโปรแกรมตัวกลาง.

GX Simulator2 ไม่มีพอร์ตสื่อสาร จึงอ่าน/เขียนหน่วยความจำของ process จำลอง CPU (FXSimRun2.exe) ตรง ๆ
ผ่าน ReadProcessMemory / WriteProcessMemory ของ Windows

ตำแหน่งหน่วยความจำ (pointer หลัก + offset ของแต่ละอุปกรณ์) ดัดแปลงจาก NetToGXSim2
(https://github.com/ismaillowkey/Mitsubishi-NetToGXSim2, MIT License, © Ismail Lowkey) —
ใช้ได้กับโปรเจกต์ FX3U / FX3G / FX3S ใน GX Works2 (FXSimRun2.exe)
"""
from __future__ import annotations

import struct
import sys

from ..i18n import tr
from .base import PLCClient, PLCError
from .device import parse_device

PROCESS_NAMES = ("FXSimRun2.exe",)
MASTER_PTR_VA = 0x0051DFAC          # pointer ไปยังก้อนหน่วยความจำอุปกรณ์ของ CPU จำลอง

# offset (หน่วย word 16 บิต) จาก pointer หลัก
BIT_AREA = {"X": 0x0000, "Y": 0x0010, "M": 0x0030, "SM": 0x03F0, "S": 0x0430, "TS": 0x0540, "TC": 0x0570,
            "CS": 0x0B00, "CC": 0x0B10, "B": 0x4700}
WORD_AREA = {"D": 0x1000, "SD": 0x3000, "TN": 0x05A0, "CN": 0x0B20, "W": 0x4800}
CN32_AREA = 0x0BE8                   # C200–C255 เก็บเป็น 32 บิต (2 word ต่อตัว)
FX_SPECIAL = 8000                    # FX: M8000– อยู่ในพื้นที่ SM, D8000– อยู่ในพื้นที่ SD (ทดสอบกับ GX Simulator2 จริงแล้ว)


def _special(kind: str, number: int) -> tuple[str, int]:
    if kind == "M" and number >= FX_SPECIAL:
        return "SM", number - FX_SPECIAL
    if kind == "D" and number >= FX_SPECIAL:
        return "SD", number - FX_SPECIAL
    return kind, number


def help_text() -> str:
    return tr("ไม่เจอ GX Simulator2 — เปิดโปรเจกต์ FX3U/FX3G ใน GX Works2 แล้วกด Debug → Start/Stop Simulation "
              "และเขียนโปรแกรมลง Simulator ก่อน แล้วกดเชื่อมต่ออีกครั้ง")


class _WinMemory:
    """อ่าน/เขียนหน่วยความจำ process อื่นบน Windows (ctypes) — แยกออกมาเพื่อให้เทสต์ใช้ตัวจำลองแทนได้."""
    PROCESS_VM_READ, PROCESS_VM_WRITE, PROCESS_VM_OPERATION, PROCESS_QUERY = 0x10, 0x20, 0x08, 0x400

    def __init__(self, names=PROCESS_NAMES):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k32.OpenProcess.restype = wintypes.HANDLE
        self.k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        self.k32.WriteProcessMemory.argtypes = self.k32.ReadProcessMemory.argtypes
        self.k32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.pid = self._find(names)
        if not self.pid:
            raise PLCError(help_text())
        access = self.PROCESS_VM_READ | self.PROCESS_VM_WRITE | self.PROCESS_VM_OPERATION | self.PROCESS_QUERY
        self.h = self.k32.OpenProcess(access, False, self.pid)
        if not self.h:
            raise PLCError(tr("เปิด GX Simulator2 ไม่ได้ (สิทธิ์ไม่พอ รหัส {0}) — ลองเปิด Logiq แบบ Run as administrator",
                              self.ct.get_last_error()))

    def _find(self, names) -> int:
        ct, wt = self.ct, self.wt

        class PE(ct.Structure):
            _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                        ("th32DefaultHeapID", ct.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                        ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ct.c_long), ("dwFlags", wt.DWORD),
                        ("szExeFile", ct.c_wchar * 260)]
        self.k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
        snap = self.k32.CreateToolhelp32Snapshot(0x2, 0)
        pe = PE()
        pe.dwSize = ct.sizeof(PE)
        found = 0
        want = {n.lower() for n in names}
        ok = self.k32.Process32FirstW(snap, ct.byref(pe))
        while ok:
            if pe.szExeFile.lower() in want:
                found = pe.th32ProcessID           # ตัวท้ายสุด = มักเป็นตัวที่เปิดล่าสุด
            ok = self.k32.Process32NextW(snap, ct.byref(pe))
        self.k32.CloseHandle(snap)
        return found

    def alive(self) -> bool:
        code = self.wt.DWORD()
        return bool(self.k32.GetExitCodeProcess(self.h, self.ct.byref(code))) and code.value == 259   # STILL_ACTIVE

    def read(self, addr: int, n: int) -> bytes:
        buf = self.ct.create_string_buffer(n)
        got = self.ct.c_size_t()
        if not self.k32.ReadProcessMemory(self.h, addr, buf, n, self.ct.byref(got)) or got.value != n:
            raise PLCError(tr("อ่านหน่วยความจำ GX Simulator2 ไม่ได้ — Simulator ปิดไปแล้วหรือยัง?"))
        return buf.raw

    def write(self, addr: int, data: bytes) -> None:
        got = self.ct.c_size_t()
        if not self.k32.WriteProcessMemory(self.h, addr, data, len(data), self.ct.byref(got)) or got.value != len(data):
            raise PLCError(tr("เขียนหน่วยความจำ GX Simulator2 ไม่ได้"))

    def close(self) -> None:
        if self.h:
            self.k32.CloseHandle(self.h)
            self.h = None


class GXSim2Client(PLCClient):
    name = "GX Simulator2"

    def __init__(self, xy_base: int = 8, memory_factory=None):
        self.xy_base = xy_base
        self._factory = memory_factory or _WinMemory
        self._mem = None
        self._base = 0

    def connect(self) -> None:
        if self._factory is _WinMemory and sys.platform != "win32":
            raise PLCError(help_text())
        mem = self._factory()
        try:
            base = struct.unpack("<I", mem.read(MASTER_PTR_VA, 4))[0]
        except PLCError:
            mem.close()
            raise
        if not base:
            mem.close()
            raise PLCError(tr("GX Simulator2 ยังไม่พร้อม — เขียนโปรแกรมลง Simulator แล้วกดเชื่อมต่ออีกครั้ง"))
        self._mem, self._base = mem, base

    def close(self) -> None:
        if self._mem is not None:
            self._mem.close()
        self._mem = None

    @property
    def is_connected(self) -> bool:
        return self._mem is not None

    def _need(self):
        if self._mem is None:
            raise PLCError(tr("ยังไม่ได้เชื่อมต่อ GX Simulator2"))
        return self._mem

    def _io(self, fn, *a):
        try:
            return fn(*a)
        except PLCError:
            self.close()
            raise

    # ---------- บิต ----------
    def _bit_span(self, head: str, count: int):
        d = parse_device(head, self.xy_base)
        kind, number = _special(d.kind, d.number)
        if kind not in BIT_AREA:
            raise PLCError(tr("GX Simulator2 ไม่รองรับอุปกรณ์ {0}", d.kind))
        w0, w1 = number // 16, (number + count - 1) // 16
        addr = self._base + (BIT_AREA[kind] + w0) * 2
        return number, w0, w1 - w0 + 1, addr

    def read_bits(self, head: str, count: int) -> list[int]:
        mem = self._need()
        n0, w0, nw, addr = self._bit_span(head, count)
        words = struct.unpack(f"<{nw}H", self._io(mem.read, addr, nw * 2))
        return [(words[(n0 + i) // 16 - w0] >> ((n0 + i) % 16)) & 1 for i in range(count)]

    def write_bits(self, head: str, values: list[int]) -> None:
        mem = self._need()
        n0, w0, nw, addr = self._bit_span(head, len(values))
        words = list(struct.unpack(f"<{nw}H", self._io(mem.read, addr, nw * 2)))
        for i, v in enumerate(values):
            n = n0 + i
            if v:
                words[n // 16 - w0] |= 1 << (n % 16)
            else:
                words[n // 16 - w0] &= ~(1 << (n % 16)) & 0xFFFF
        self._io(mem.write, addr, struct.pack(f"<{nw}H", *words))

    # ---------- word ----------
    def _word_addr(self, head: str):
        d = parse_device(head, self.xy_base)
        kind, number = _special(d.kind, d.number)
        if kind == "CN" and number >= 200:
            return d, self._base + (CN32_AREA + (number - 200) * 2) * 2, 2
        if kind not in WORD_AREA:
            raise PLCError(tr("GX Simulator2 ไม่รองรับอุปกรณ์ {0}", d.kind))
        return d, self._base + (WORD_AREA[kind] + number) * 2, 1

    def read_words(self, head: str, count: int) -> list[int]:
        mem = self._need()
        d, addr, stride = self._word_addr(head)
        raw = struct.unpack(f"<{count * stride}H", self._io(mem.read, addr, count * stride * 2))
        return list(raw[::stride])

    def write_words(self, head: str, values: list[int]) -> None:
        mem = self._need()
        d, addr, stride = self._word_addr(head)
        if stride == 1:
            self._io(mem.write, addr, struct.pack(f"<{len(values)}H", *[v & 0xFFFF for v in values]))
        else:
            for i, v in enumerate(values):
                self._io(mem.write, addr + i * 4, struct.pack("<I", v & 0xFFFFFFFF))
