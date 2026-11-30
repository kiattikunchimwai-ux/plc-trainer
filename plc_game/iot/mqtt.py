"""MQTT 3.1.1 แบบเล็ก (QoS 0) สำหรับต่อ Node-RED / broker ใน LAN — ไม่ต้องลงไลบรารีเพิ่ม.

ส่ง:  <prefix>/<address>      ค่าเมื่อเปลี่ยน (retain) เช่น logiq/conveyor/Y0 = "1"
รับ:  <prefix>/set/<address>  เขียนค่า (เฉพาะ X/M/D ตามกฎของ hub)
"""
from __future__ import annotations

import queue
import re
import select
import socket
import struct
import threading
import time

KEEPALIVE = 30


def topic_part(text: str) -> str:
    """ชื่อผังเป็นส่วนหนึ่งของ topic: ตัด / + # และช่องว่าง."""
    return re.sub(r"[/+#\s]+", "_", text.strip()) or "panel"


def _len(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def packet(kind: int, body: bytes, flags: int = 0) -> bytes:
    return bytes([kind << 4 | flags]) + _len(len(body)) + body


def connect_packet(client_id: str, keepalive: int = KEEPALIVE, user: str = "", password: str = "") -> bytes:
    flags = 0x02 | (0x80 if user else 0) | (0x40 if password else 0)
    body = _str("MQTT") + bytes([4, flags]) + struct.pack(">H", keepalive) + _str(client_id)
    if user:
        body += _str(user)
    if password:
        body += _str(password)
    return packet(1, body)


def publish_packet(topic: str, payload: str, retain: bool = True) -> bytes:
    return packet(3, _str(topic) + payload.encode("utf-8"), 1 if retain else 0)


def subscribe_packet(topic: str, pid: int = 1) -> bytes:
    return packet(8, struct.pack(">H", pid) + _str(topic) + b"\x00", 2)


def read_packet(sock) -> tuple[int, int, bytes] | None:
    h = sock.recv(1)
    if not h:
        return None
    mult, n = 1, 0
    while True:
        b = sock.recv(1)
        if not b:
            return None
        n += (b[0] & 0x7F) * mult
        if not b[0] & 0x80:
            break
        mult *= 128
    body = b""
    while len(body) < n:
        chunk = sock.recv(n - len(body))
        if not chunk:
            return None
        body += chunk
    return h[0] >> 4, h[0] & 0x0F, body


def parse_publish(flags: int, body: bytes) -> tuple[str, str]:
    tl = struct.unpack(">H", body[:2])[0]
    topic = body[2:2 + tl].decode("utf-8", "replace")
    rest = body[2 + tl:]
    if flags >> 1 & 3:            # QoS > 0 มี packet id
        rest = rest[2:]
    return topic, rest.decode("utf-8", "replace")


class MqttBridge:
    """เชื่อม hub ↔ broker ใน thread แยก — หลุดแล้วต่อใหม่เองทุก 5 วินาที."""

    def __init__(self, hub, host: str = "127.0.0.1", port: int = 1883, prefix: str = "logiq/panel",
                 user: str = "", password: str = ""):
        self.hub, self.host, self.port = hub, host, port
        self.prefix = prefix.strip("/")
        self.user, self.password = user, password
        self.connected = False
        self.error = ""
        self.sent = 0
        self._out: queue.Queue = queue.Queue(maxsize=5000)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self.hub.listeners.append(self._on_change)
        for k, v in self.hub.snapshot().items():
            self._on_change({k: v})
        self._thread = threading.Thread(target=self._run, daemon=True, name="mqtt")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._on_change in self.hub.listeners:
            self.hub.listeners.remove(self._on_change)
        if self._thread:
            self._thread.join(2)
        self.connected = False

    def _on_change(self, changed: dict) -> None:
        for k, v in changed.items():
            try:
                self._out.put_nowait((f"{self.prefix}/{k}", str(v)))
            except queue.Full:
                return

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._session()
            except (OSError, ValueError) as e:
                self.error = str(e)
            self.connected = False
            self._stop.wait(5)

    def _session(self) -> None:
        with socket.create_connection((self.host, self.port), timeout=5) as s:
            s.sendall(connect_packet(f"logiq-{id(self) & 0xFFFF:x}", KEEPALIVE, self.user, self.password))
            r = read_packet(s)
            if not r or r[0] != 2 or len(r[2]) < 2 or r[2][1] != 0:
                raise ValueError(f"CONNACK refused {r[2][1] if r and len(r[2]) > 1 else '?'}")
            s.sendall(subscribe_packet(f"{self.prefix}/set/+"))
            self.connected, self.error = True, ""
            last_tx = time.monotonic()
            while not self._stop.is_set():
                while True:
                    try:
                        topic, payload = self._out.get_nowait()
                    except queue.Empty:
                        break
                    s.sendall(publish_packet(topic, payload))
                    self.sent += 1
                    last_tx = time.monotonic()
                if time.monotonic() - last_tx > KEEPALIVE / 2:
                    s.sendall(packet(12, b""))         # PINGREQ
                    last_tx = time.monotonic()
                ready, _, _ = select.select([s], [], [], 0.05)
                if ready:
                    r = read_packet(s)
                    if r is None:
                        raise OSError("broker closed")
                    kind, flags, body = r
                    if kind == 3:
                        topic, payload = parse_publish(flags, body)
                        self._on_set(topic, payload)

    def _on_set(self, topic: str, payload: str) -> None:
        head = f"{self.prefix}/set/"
        if not topic.startswith(head):
            return
        try:
            val = int(float(payload.strip()))
        except ValueError:
            val = 1 if payload.strip().lower() in ("on", "true") else 0
        self.hub.command(topic[len(head):].upper(), val, "mqtt")
