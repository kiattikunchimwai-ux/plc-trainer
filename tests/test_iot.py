"""เฟส 10: IoT — hub, Modbus TCP, MQTT (broker จำลอง), แดชบอร์ดมือถือ, หน้าต่างหลัก."""
import json
import socket
import struct
import threading
import time
import urllib.error
import urllib.request

import pytest

from plc_game.iot.hub import IoRow, IoTHub
from plc_game.iot.modbus import ModbusServer, handle_pdu
from plc_game.iot.mqtt import MqttBridge, parse_publish, publish_packet, read_packet, topic_part
from plc_game.iot.web import WebDashboard
from test_ladder_ui import win  # noqa: F401


def make_hub():
    writes = []
    hub = IoTHub(write=lambda a, v, w: writes.append((a, v, w)), xy_base=8)
    hub.update({"X0": 0, "Y0": 1, "M5": 1, "D10": -5, "TN2": 30})
    return hub, writes


def test_hub_rules():
    hub, writes = make_hub()
    assert hub.command("X10", 1, "t") and writes[-1] == ("X10", 1, False)
    assert hub.command("d3", 70, "t") and writes[-1] == ("D3", 70, True)
    assert not hub.command("Y0", 0) and not hub.command("TN0", 1) and not hub.command("junk", 1)
    hub.locked = True
    assert not hub.command("M0", 1)
    assert hub.get("M77") == 0 and "M77" in hub.wanted and hub.wanted_changed
    assert hub.take_wanted() == ["M77"] and not hub.wanted_changed


def test_hub_listener_gets_changes_only():
    hub, _ = make_hub()
    seen = []
    hub.listeners.append(seen.append)
    hub.update({"Y0": 1, "Y1": 1})
    assert seen == [{"Y1": 1}]


# ---------- Modbus ----------
def test_modbus_pdus():
    hub, writes = make_hub()
    assert handle_pdu(hub, bytes([1]) + struct.pack(">HH", 5, 1)) == bytes([1, 1, 1])            # coil 5 = M5
    assert handle_pdu(hub, bytes([1]) + struct.pack(">HH", 8448, 2)) == bytes([1, 1, 1])         # Y0..Y1
    assert handle_pdu(hub, bytes([3]) + struct.pack(">HH", 10, 1)) == bytes([3, 2]) + struct.pack(">h", -5)
    assert handle_pdu(hub, bytes([4]) + struct.pack(">HH", 2, 1)) == bytes([4, 2, 0, 30])         # TN2
    assert handle_pdu(hub, bytes([5]) + struct.pack(">HH", 8192 + 8, 0xFF00))[:1] == b"\x05"     # X10 (ฐาน 8)
    assert writes[-1] == ("X10", 1, False)
    assert handle_pdu(hub, bytes([5]) + struct.pack(">HH", 8448, 0xFF00)) == bytes([0x85, 2])    # Y เขียนไม่ได้
    assert handle_pdu(hub, bytes([6]) + struct.pack(">HH", 7, 0xFFFF))[:1] == b"\x06" and writes[-1] == ("D7", -1, True)
    handle_pdu(hub, bytes([15]) + struct.pack(">HHB", 0, 3, 1) + bytes([0b101]))
    assert writes[-3:] == [("M0", 1, False), ("M1", 0, False), ("M2", 1, False)]
    handle_pdu(hub, bytes([16]) + struct.pack(">HHB", 20, 2, 4) + struct.pack(">hh", 100, -2))
    assert writes[-2:] == [("D20", 100, True), ("D21", -2, True)]
    assert handle_pdu(hub, bytes([43, 0])) == bytes([43 | 0x80, 1])
    assert handle_pdu(hub, bytes([3]) + struct.pack(">HH", 9000, 1)) == bytes([0x83, 2])


def test_modbus_tcp():
    hub, writes = make_hub()
    srv = ModbusServer(hub, host="127.0.0.1", port=0)
    port = srv.start()
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=3) as s:
            pdu = bytes([3]) + struct.pack(">HH", 10, 1)
            s.sendall(struct.pack(">HHHB", 7, 0, len(pdu) + 1, 1) + pdu)
            resp = s.recv(64)
            assert struct.unpack(">HHHB", resp[:7]) == (7, 0, 5, 1) and resp[7:] == bytes([3, 2]) + struct.pack(">h", -5)
    finally:
        srv.stop()


# ---------- MQTT ----------
class FakeBroker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        self.port = self.srv.getsockname()[1]
        self.published = {}
        self.subscribed = []
        self.conn = None

    def run(self):
        c, _ = self.srv.accept()
        c.settimeout(5)
        self.conn = c
        while True:
            try:
                r = read_packet(c)
            except OSError:
                return
            if r is None:
                return
            kind, flags, body = r
            if kind == 1:
                c.sendall(bytes([0x20, 2, 0, 0]))
            elif kind == 8:
                self.subscribed.append(body[4:-1].decode())
                c.sendall(bytes([0x90, 3]) + body[:2] + b"\x00")
            elif kind == 3:
                t, p = parse_publish(flags, body)
                self.published[t] = p


def wait(cond, s=3.0):
    end = time.monotonic() + s
    while not cond() and time.monotonic() < end:
        time.sleep(0.02)
    return cond()


def test_mqtt_bridge():
    hub, writes = make_hub()
    b = FakeBroker()
    b.start()
    m = MqttBridge(hub, "127.0.0.1", b.port, prefix="logiq/" + topic_part("สายพาน 1"))
    m.start()
    try:
        assert wait(lambda: m.connected) and wait(lambda: b.subscribed == ["logiq/สายพาน_1/set/+"])
        assert wait(lambda: b.published.get("logiq/สายพาน_1/Y0") == "1")      # ค่าเริ่มส่งทันที
        hub.update({"Y0": 0})
        assert wait(lambda: b.published.get("logiq/สายพาน_1/Y0") == "0")
        b.conn.sendall(publish_packet("logiq/สายพาน_1/set/x3", "1", retain=False))
        b.conn.sendall(publish_packet("logiq/สายพาน_1/set/Y3", "1", retain=False))     # Y ห้ามเขียน
        assert wait(lambda: ("X3", 1, False) in writes)
        time.sleep(0.2)
        assert not any(a == "Y3" for a, _, _ in writes)
    finally:
        m.stop()


# ---------- เว็บ ----------
def _get(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.status, r.read().decode("utf-8")


def test_web_dashboard():
    hub, writes = make_hub()
    hub.set_rows([IoRow("X0", "in", "Start", "pushbutton"), IoRow("Y0", "out", "Lamp", "lamp"),
                  IoRow("D10", "wordin", "Speed", "numeric_input")], "conveyor")
    web = WebDashboard(hub, host="127.0.0.1", port=0)
    web.start()
    base = f"http://127.0.0.1:{web.port}"
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            _get(base + "/api/state?t=wrong")
        assert e.value.code == 403
        url = web.url("127.0.0.1")
        code, body = _get(url)
        assert code == 200 and "conveyor" in body and "Logiq" in body
        _, st = _get(url.replace("/?", "/api/state?"))
        st = json.loads(st)
        assert st["title"] == "conveyor" and [r["a"] for r in st["rows"]] == ["X0", "Y0", "D10"]
        assert st["rows"][0]["mom"] and st["rows"][1]["v"] == 1 and st["rows"][2]["v"] == -5
        code, _ = _get(url.replace("/?", "/api/set?"), {"a": "X0", "v": 1})
        assert code == 200 and writes[-1] == ("X0", 1, False)
        with pytest.raises(urllib.error.HTTPError) as e:
            _get(url.replace("/?", "/api/set?"), {"a": "Y0", "v": 1})
        assert e.value.code == 403
    finally:
        web.stop()


# ---------- หน้าต่างหลัก ----------
def test_main_window_iot(win, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QApplication

    from plc_game.ui.iot_dlg import IoTServices
    monkeypatch.setattr(IoTServices, "HOST", "127.0.0.1")      # ไม่เปิดพอร์ตสู่ LAN ระหว่างเทสต์ (กัน Firewall ถาม)
    win.connect_plc()
    assert wait_qt(lambda: win.online)
    dlg = win.show_iot()
    dlg.sp_web.setValue(free_port())
    dlg.cb_web.setChecked(True)
    assert win.iot_svc.web is not None and dlg.lbl_url.text().startswith("http://")
    url = win.iot_svc.web.url("127.0.0.1")
    rows = win.iot.rows
    assert rows and any(r.io == "in" for r in rows)
    addr = next(r.address for r in rows if r.io == "in" and r.address.startswith("X"))
    threading.Thread(target=_get, args=(url.replace("/?", "/api/set?"), {"a": addr, "v": 1}), daemon=True).start()
    assert wait_qt(lambda: win._history and win._history[-1][1].get(addr) == 1)
    win.stop_iot()
    assert not win.iot_svc.any_running
    dlg.close()
    QApplication.processEvents()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_qt(cond, s=5.0):
    from PySide6.QtWidgets import QApplication
    end = time.monotonic() + s
    while not cond() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    return bool(cond())


# ---------- อุปกรณ์ IoT บนผัง ----------
def _item(kind, **props):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from plc_game.panel.catalog import CATALOG
    from plc_game.panel.model import DeviceSpec, PanelDoc
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    v.load_doc(PanelDoc(devices=[DeviceSpec(kind=kind, x=0, y=0, props={**CATALOG[kind].defaults, **props})]))
    v.set_run_mode(True)
    words, bits = [], []
    v.request_write_word.connect(lambda a, x: words.append((a, x)))
    v.request_write.connect(lambda a, x: bits.append((a, x)))
    it = next(iter(v.items_by_id.values()))
    return v, it, words, bits


def _paints(item):
    from PySide6.QtGui import QImage, QPainter
    img = QImage(300, 200, QImage.Format_ARGB32)
    p = QPainter(img)
    p.translate(150, 100)
    item.paint_body(p)
    p.end()


def test_iot_sensor_reports_in_steps():
    v, it, words, bits = _item("iot_sensor", base_c=20.0, swing_c=0.0, interval_s=1.0, hum_pct=60)
    assert set(it.input_signals()) == {("D60", 200, True), ("D61", 60, True), ("X20", 1, False)}
    it.tick(0.05)
    it.on_press(None)                                  # อุ่นด้วยมือ
    it.tick(0.5)
    assert words == []                                 # ยังไม่ถึงรอบส่ง → ค่าใน D ไม่เปลี่ยน
    it.tick(0.6)
    assert words[0][0] == "D60" and words[0][1] > 200 and words[1][0] == "D61" and words[1][1] < 60
    _paints(it)
    it.fault = "offline"
    it.tick(0.1)
    assert bits[-1] == ("X20", 0) and not it.link
    n = len(words)
    it.tick(3.0)
    assert len(words) == n                             # หลุด = ค่าค้าง
    _paints(it)


def test_iot_node_latency_and_feedback():
    v, it, _, bits = _item("iot_node", latency_ms=200)
    it.apply_snapshot({"Y20": 1})
    it.tick(0.1)
    assert not it.relay
    _paints(it)                                        # มีคำสั่งกำลังเดินทาง
    it.tick(0.15)
    assert it.relay and bits[-1] == ("X21", 1)
    it.on_press(None)
    assert bits[-1] == ("X22", 1)
    it.on_release(None)
    it.fault = "wifi_drop"
    it.tick(0.01)
    assert bits[-1] == ("X23", 0)
    it.apply_snapshot({"Y20": 0})
    it.tick(1.0)
    assert it.relay                                    # Wi-Fi หลุด: สั่งไม่ได้
    it.fault = "relay_weld"
    it.tick(0.01)
    it.tick(0.3)
    assert not it.relay and it.contact()               # สั่งปิดแล้ว แต่หน้าสัมผัสติดค้าง
    _paints(it)
