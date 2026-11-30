"""Modbus TCP server ให้ HMI/SCADA ภายนอกอ่าน/เขียน PLC จำลอง (ฟังก์ชัน 1, 2, 3, 4, 5, 6, 15, 16).

แผนที่ address (เลข Modbus เริ่ม 0):
  Coil 0–7999          = M0–M7999 (อ่าน/เขียน)
  Coil 8192–8447       = X ลำดับ 0–255 (อ่าน/เขียน — กดปุ่มจำลอง)
  Coil 8448–8703       = Y ลำดับ 0–255 (อ่านอย่างเดียว)
  Discrete input 0–255 = X ลำดับ 0–255
  Holding 0–7999       = D0–D7999 (อ่าน/เขียน, 16 บิตมีเครื่องหมาย)
  Input reg 0–255      = TN0–TN255 · 256–511 = CN0–CN255
"""
from __future__ import annotations

import socketserver
import struct
import threading

from ..plc.device import Device

X_BASE, Y_BASE = 8192, 8448
MAX_READ_BITS, MAX_READ_REGS = 2000, 125


class ModbusError(Exception):
    def __init__(self, code: int):
        super().__init__(code)
        self.code = code


def coil_name(n: int, xy_base: int) -> tuple[str, bool]:
    """เลข coil → (ชื่ออุปกรณ์, เขียนได้)."""
    if 0 <= n < 8000:
        return f"M{n}", True
    if X_BASE <= n < X_BASE + 256:
        return Device("X", n - X_BASE, xy_base).name, True
    if Y_BASE <= n < Y_BASE + 256:
        return Device("Y", n - Y_BASE, xy_base).name, False
    raise ModbusError(2)


def input_name(n: int, xy_base: int) -> str:
    if 0 <= n < 256:
        return Device("X", n, xy_base).name
    raise ModbusError(2)


def holding_name(n: int) -> str:
    if 0 <= n < 8000:
        return f"D{n}"
    raise ModbusError(2)


def inreg_name(n: int) -> str:
    if 0 <= n < 256:
        return f"TN{n}"
    if 256 <= n < 512:
        return f"CN{n - 256}"
    raise ModbusError(2)


def _bits(vals) -> bytes:
    out = bytearray((len(vals) + 7) // 8)
    for i, v in enumerate(vals):
        if v:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def handle_pdu(hub, pdu: bytes) -> bytes:
    """PDU คำขอ → PDU คำตอบ (exception = fc|0x80 + code)."""
    fc = pdu[0] if pdu else 0
    xb = hub.xy_base
    try:
        if fc in (1, 2, 3, 4):
            start, count = struct.unpack(">HH", pdu[1:5])
            if not 1 <= count <= (MAX_READ_BITS if fc <= 2 else MAX_READ_REGS):
                raise ModbusError(3)
            if fc == 1:
                vals = [hub.get(coil_name(start + i, xb)[0]) for i in range(count)]
            elif fc == 2:
                vals = [hub.get(input_name(start + i, xb)) for i in range(count)]
            else:
                name = holding_name if fc == 3 else inreg_name
                regs = [hub.get(name(start + i)) & 0xFFFF for i in range(count)]
                return bytes([fc, 2 * count]) + struct.pack(f">{count}H", *regs)
            data = _bits(vals)
            return bytes([fc, len(data)]) + data
        if fc == 5:
            addr, val = struct.unpack(">HH", pdu[1:5])
            if val not in (0, 0xFF00):
                raise ModbusError(3)
            name, ok = coil_name(addr, xb)
            if not ok or not hub.command(name, 1 if val else 0, "modbus"):
                raise ModbusError(2)
            return pdu[:5]
        if fc == 6:
            addr, val = struct.unpack(">HH", pdu[1:5])
            if not hub.command(holding_name(addr), struct.unpack(">h", struct.pack(">H", val))[0], "modbus"):
                raise ModbusError(2)
            return pdu[:5]
        if fc == 15:
            start, count, nbytes = struct.unpack(">HHB", pdu[1:6])
            data = pdu[6:6 + nbytes]
            names = [coil_name(start + i, xb) for i in range(count)]
            if not all(ok for _, ok in names):
                raise ModbusError(2)
            for i, (name, _) in enumerate(names):
                if not hub.command(name, data[i // 8] >> (i % 8) & 1, "modbus"):
                    raise ModbusError(2)
            return bytes([fc]) + struct.pack(">HH", start, count)
        if fc == 16:
            start, count, _n = struct.unpack(">HHB", pdu[1:6])
            vals = struct.unpack(f">{count}h", pdu[6:6 + 2 * count])
            for i, v in enumerate(vals):
                if not hub.command(holding_name(start + i), v, "modbus"):
                    raise ModbusError(2)
            return bytes([fc]) + struct.pack(">HH", start, count)
        raise ModbusError(1)
    except ModbusError as e:
        return bytes([fc | 0x80, e.code])
    except struct.error:
        return bytes([fc | 0x80, 3])


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        sock = self.request
        sock.settimeout(60)
        try:
            while True:
                head = _recv(sock, 7)
                if not head:
                    return
                tid, proto, length, unit = struct.unpack(">HHHB", head)
                if proto != 0 or not 2 <= length <= 260:
                    return
                pdu = _recv(sock, length - 1)
                if pdu is None:
                    return
                resp = handle_pdu(self.server.hub, pdu)
                sock.sendall(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)
        except OSError:
            return


def _recv(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


class ModbusServer:
    def __init__(self, hub, host: str = "0.0.0.0", port: int = 5020):
        self.hub, self.host, self.port = hub, host, port
        self._srv: _Server | None = None

    def start(self) -> int:
        self._srv = _Server((self.host, self.port), _Handler)
        self._srv.hub = self.hub
        self.port = self._srv.server_address[1]
        threading.Thread(target=self._srv.serve_forever, daemon=True, name="modbus").start()
        return self.port

    def stop(self) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None

    @property
    def running(self) -> bool:
        return self._srv is not None
