"""หน้าต่าง IoT: เปิด/ปิด แดชบอร์ดมือถือ (QR) · Modbus TCP · MQTT — ปิดทั้งหมดตอนสอบ."""
from __future__ import annotations

import io

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSpinBox, QVBoxLayout)

from ..i18n import tr
from ..iot.modbus import ModbusServer
from ..iot.mqtt import MqttBridge, topic_part
from ..iot.web import WebDashboard
from . import state, theme


def qr_pixmap(text: str, size: int = 220) -> QPixmap:
    pm = QPixmap()
    try:
        import qrcode
        img = qrcode.make(text, border=2)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        pm.loadFromData(buf.getvalue(), "PNG")
    except Exception:              # ไม่มี qrcode/PIL → แสดงแค่ลิงก์
        return QPixmap()
    return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class IoTServices:
    """บริการทั้งสามของหน้าต่างหลัก (อยู่ได้แม้ปิดหน้าต่าง IoT)."""

    HOST = "0.0.0.0"           # ทุกการ์ดเครือข่าย (มือถือ/HMI ใน LAN) — เทสต์ตั้งเป็น 127.0.0.1

    def __init__(self, hub, online=lambda: True):
        self.hub = hub
        self.online = online
        self.web: WebDashboard | None = None
        self.modbus: ModbusServer | None = None
        self.mqtt: MqttBridge | None = None

    @property
    def any_running(self) -> bool:
        return bool(self.web or self.modbus or self.mqtt)

    def start_web(self, port: int) -> str:
        self.stop_web()
        self.web = WebDashboard(self.hub, host=self.HOST, port=port, online=self.online)
        self.web.start()
        return self.web.url()

    def stop_web(self):
        if self.web:
            self.web.stop()
        self.web = None

    def start_modbus(self, port: int) -> int:
        self.stop_modbus()
        self.modbus = ModbusServer(self.hub, host=self.HOST, port=port)
        return self.modbus.start()

    def stop_modbus(self):
        if self.modbus:
            self.modbus.stop()
        self.modbus = None

    def start_mqtt(self, host: str, port: int, prefix: str):
        self.stop_mqtt()
        self.mqtt = MqttBridge(self.hub, host, port, prefix)
        self.mqtt.start()

    def stop_mqtt(self):
        if self.mqtt:
            self.mqtt.stop()
        self.mqtt = None

    def stop_all(self):
        self.stop_web()
        self.stop_modbus()
        self.stop_mqtt()


class IoTDialog(QDialog):
    def __init__(self, services: IoTServices, panel_name: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("IoT — มือถือ / Modbus / MQTT"))
        self.svc = services
        self.setMinimumWidth(600)
        cfg = state.load().get("iot", {}) or {}
        root = QVBoxLayout(self)
        root.addWidget(self._dim(tr("ใช้ใน LAN เดียวกันเท่านั้น · Windows อาจถามเรื่อง Firewall ครั้งแรก — อนุญาตเฉพาะเครือข่ายส่วนตัว")))

        # ----- แดชบอร์ดมือถือ -----
        g = QGroupBox(tr("📱 แดชบอร์ดมือถือ"))
        h = QHBoxLayout(g)
        left = QFormLayout()
        self.cb_web = QCheckBox(tr("เปิด"))
        self.sp_web = QSpinBox()
        self.sp_web.setRange(1024, 65535)
        self.sp_web.setValue(int(cfg.get("web_port", 8765)))
        self.lbl_url = QLabel()
        self.lbl_url.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_url.setWordWrap(True)
        self.btn_copy = QPushButton(tr("คัดลอกลิงก์"))
        self.btn_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.lbl_url.text()))
        left.addRow(self.cb_web)
        left.addRow(tr("พอร์ต"), self.sp_web)
        left.addRow(self.lbl_url)
        left.addRow(self.btn_copy)
        h.addLayout(left, 1)
        self.lbl_qr = QLabel()
        self.lbl_qr.setFixedSize(220, 220)
        self.lbl_qr.setAlignment(Qt.AlignCenter)
        self.lbl_qr.setStyleSheet(f"border:1px solid {theme.BORDER}; border-radius:6px;")
        h.addWidget(self.lbl_qr)
        root.addWidget(g)

        # ----- Modbus -----
        g = QGroupBox(tr("🏭 Modbus TCP server (HMI / SCADA)"))
        f = QFormLayout(g)
        self.cb_mb = QCheckBox(tr("เปิด"))
        self.sp_mb = QSpinBox()
        self.sp_mb.setRange(1, 65535)
        self.sp_mb.setValue(int(cfg.get("modbus_port", 5020)))
        f.addRow(self.cb_mb)
        f.addRow(tr("พอร์ต"), self.sp_mb)
        f.addRow(self._dim(tr("Coil 0– = M · 8192– = X · 8448– = Y (อ่าน) · Holding 0– = D · Input reg 0– = TN, 256– = CN")))
        root.addWidget(g)

        # ----- MQTT -----
        g = QGroupBox(tr("☁ MQTT (Node-RED / broker)"))
        f = QFormLayout(g)
        self.cb_mq = QCheckBox(tr("เปิด"))
        self.ed_host = QLineEdit(str(cfg.get("mqtt_host", "127.0.0.1")))
        self.sp_mq = QSpinBox()
        self.sp_mq.setRange(1, 65535)
        self.sp_mq.setValue(int(cfg.get("mqtt_port", 1883)))
        self.ed_prefix = QLineEdit(str(cfg.get("mqtt_prefix", "")) or f"logiq/{topic_part(panel_name)}")
        self.lbl_mq = QLabel()
        f.addRow(self.cb_mq)
        f.addRow("Broker", self.ed_host)
        f.addRow(tr("พอร์ต"), self.sp_mq)
        f.addRow("Topic", self.ed_prefix)
        f.addRow(self._dim(tr("ส่งค่า <topic>/Y0 เมื่อเปลี่ยน · เขียนค่าที่ <topic>/set/X0 (เฉพาะ X, M, D)")))
        f.addRow(self.lbl_mq)
        root.addWidget(g)

        self.cb_web.setChecked(self.svc.web is not None)
        self.cb_mb.setChecked(self.svc.modbus is not None)
        self.cb_mq.setChecked(self.svc.mqtt is not None)
        self.cb_web.toggled.connect(self.toggle_web)
        self.cb_mb.toggled.connect(self.toggle_modbus)
        self.cb_mq.toggled.connect(self.toggle_mqtt)
        close = QPushButton(tr("ปิด"))
        close.clicked.connect(self.accept)
        root.addWidget(close, 0, Qt.AlignRight)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(500)
        self.refresh()

    @staticmethod
    def _dim(text):
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setStyleSheet(f"color:{theme.TEXT_DIM};")
        return lb

    def _save(self):
        state.update(iot={"web_port": self.sp_web.value(), "modbus_port": self.sp_mb.value(),
                          "mqtt_host": self.ed_host.text().strip(), "mqtt_port": self.sp_mq.value(),
                          "mqtt_prefix": self.ed_prefix.text().strip()})

    def _fail(self, cb, e):
        cb.blockSignals(True)
        cb.setChecked(False)
        cb.blockSignals(False)
        self.lbl_url.setText(tr("✖ เปิดไม่ได้: {0}", e))

    def toggle_web(self, on: bool):
        self._save()
        if on:
            try:
                self.svc.start_web(self.sp_web.value())
            except OSError as e:
                return self._fail(self.cb_web, e)
        else:
            self.svc.stop_web()
        self.refresh()

    def toggle_modbus(self, on: bool):
        self._save()
        if on:
            try:
                self.svc.start_modbus(self.sp_mb.value())
            except OSError as e:
                return self._fail(self.cb_mb, e)
        else:
            self.svc.stop_modbus()
        self.refresh()

    def toggle_mqtt(self, on: bool):
        self._save()
        if on:
            self.svc.start_mqtt(self.ed_host.text().strip() or "127.0.0.1", self.sp_mq.value(), self.ed_prefix.text())
        else:
            self.svc.stop_mqtt()
        self.refresh()

    def refresh(self):
        web = self.svc.web
        self.sp_web.setEnabled(web is None)
        self.btn_copy.setEnabled(web is not None)
        if web is not None:
            url = web.url()
            if self.lbl_url.text() != url:
                self.lbl_url.setText(url)
                self.lbl_qr.setPixmap(qr_pixmap(url))
        elif not self.lbl_url.text().startswith("✖"):
            self.lbl_url.setText(tr("ปิดอยู่ — เปิดแล้วสแกน QR ด้วยมือถือที่ต่อ Wi-Fi เดียวกัน"))
            self.lbl_qr.clear()
        self.sp_mb.setEnabled(self.svc.modbus is None)
        for w in (self.ed_host, self.sp_mq, self.ed_prefix):
            w.setEnabled(self.svc.mqtt is None)
        m = self.svc.mqtt
        if m is None:
            self.lbl_mq.setText("")
        elif m.connected:
            self.lbl_mq.setText(tr("● เชื่อม broker แล้ว · ส่งไป {0} ข้อความ", m.sent))
        else:
            self.lbl_mq.setText(tr("○ กำลังเชื่อม broker… {0}", m.error))
