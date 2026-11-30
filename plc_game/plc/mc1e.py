"""MC Protocol 1E frame (binary) — FX3U-ENET / FX3U-ENET-ADP / FX3GE (เขียนตามคู่มือ MELSEC Communication Protocol).

คำสั่งที่ใช้: 00 อ่านบิต · 01 อ่านเวิร์ด · 02 เขียนบิต · 03 เขียนเวิร์ด (สูงสุด 256 บิต / 64 เวิร์ดต่อครั้ง แบ่งเป็นก้อน)
"""
from __future__ import annotations

import socket
import struct

from ..i18n import tr
from .base import PLCClient, PLCError
from .device import parse_device

# รหัสอุปกรณ์ 1E (ASCII 2 ตัว เก็บแบบ little-endian ในเฟรม binary)
CODES = {"X": 0x5820, "Y": 0x5920, "M": 0x4D20, "D": 0x4420, "S": 0x5320, "R": 0x5220,
         "TS": 0x5453, "TC": 0x5443, "TN": 0x544E, "CS": 0x4353, "CC": 0x4343, "CN": 0x434E}
MAX_BITS, MAX_WORDS = 256, 64
PC_NO = 0xFF


def frame(cmd: int, kind: str, number: int, points: int, data: bytes = b"", timer: int = 10) -> bytes:
    if kind not in CODES:
        raise PLCError(tr("1E frame ไม่รองรับอุปกรณ์ {0}", kind))
    return struct.pack("<BBHIHBB", cmd, PC_NO, timer, number, CODES[kind], points % 256, 0) + data


def pack_bits(values) -> bytes:
    """บิตละครึ่งไบต์ (ตัวแรกอยู่ nibble บน)."""
    v = [1 if x else 0 for x in values]
    return bytes((v[i] << 4) | (v[i + 1] if i + 1 < len(v) else 0) for i in range(0, len(v), 2))


def unpack_bits(data: bytes, count: int) -> list[int]:
    out = []
    for b in data:
        out += [b >> 4 & 1, b & 1]
    return out[:count]


class MC1EClient(PLCClient):
    name = "MC 1E"

    def __init__(self, host="192.168.3.250", port=5551, xy_base=8, timeout=2.0):
        self.host, self.port, self.xy_base, self.timeout = host, port, xy_base, timeout
        self._sock: socket.socket | None = None

    def connect(self) -> None:
        try:
            self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as e:
            raise PLCError(tr("เชื่อมต่อ {0}:{1} ไม่ได้ — ตรวจ IP/พอร์ตของ FX3U-ENET (ตั้ง MC protocol แบบ binary)",
                              self.host, self.port)) from e

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        self._sock = None

    @property
    def is_connected(self) -> bool:
        return self._sock is not None

    def _recv(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self._sock.recv(n - len(buf))
            if not chunk:
                raise OSError("connection closed")
            buf += chunk
        return buf

    def _req(self, cmd: int, kind: str, number: int, points: int, data: bytes = b"", reply: int = 0) -> bytes:
        if self._sock is None:
            raise PLCError(tr("ยังไม่ได้เชื่อมต่อ PLC"))
        try:
            self._sock.sendall(frame(cmd, kind, number, points, data))
            sub, code = self._recv(2)
            if sub != (cmd | 0x80):
                raise OSError(f"bad subheader {sub:#x}")
            if code != 0:
                extra = self._recv(1)[0] if code == 0x5B else 0
                self.close()
                raise PLCError(tr("PLC ตอบรหัสผิดพลาด {0:#04x} {1:#04x}", code, extra))
            return self._recv(reply)
        except OSError as e:
            self.close()
            raise PLCError(tr("สื่อสารกับ PLC ล้มเหลว: {0}", e)) from e

    def read_bits(self, head: str, count: int) -> list[int]:
        d, out = parse_device(head, self.xy_base), []
        while len(out) < count:
            n = min(MAX_BITS, count - len(out))
            out += unpack_bits(self._req(0x00, d.kind, d.number + len(out), n, reply=(n + 1) // 2), n)
        return out

    def read_words(self, head: str, count: int) -> list[int]:
        d, out = parse_device(head, self.xy_base), []
        while len(out) < count:
            n = min(MAX_WORDS, count - len(out))
            out += list(struct.unpack(f"<{n}H", self._req(0x01, d.kind, d.number + len(out), n, reply=2 * n)))
        return out

    def write_bits(self, head: str, values: list[int]) -> None:
        d = parse_device(head, self.xy_base)
        for i in range(0, len(values), MAX_BITS):
            part = values[i:i + MAX_BITS]
            self._req(0x02, d.kind, d.number + i, len(part), pack_bits(part))

    def write_words(self, head: str, values: list[int]) -> None:
        d = parse_device(head, self.xy_base)
        for i in range(0, len(values), MAX_WORDS):
            part = [v & 0xFFFF for v in values[i:i + MAX_WORDS]]
            self._req(0x03, d.kind, d.number + i, len(part), struct.pack(f"<{len(part)}H", *part))
