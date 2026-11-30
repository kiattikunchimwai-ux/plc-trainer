"""เฟส 7: ชั้นสายไฟบนผัง — วาดสาย, เครื่องมือลากสายจากขั้วถึงขั้ว, มัลติมิเตอร์, ส่งผลตัวแก้วงจรไปอุปกรณ์.

ผังที่ไม่มีสาย (wires ว่าง) ทำงานแบบ address เหมือนเดิมทุกอย่าง
ผังที่มีสาย: อุปกรณ์ที่มีขั้ว (panel/terminals.py) ไม่ส่ง/รับบิตตาม address อีก — ตัว PLC บนผังเป็นคนเขียนขา X
และโหลดทำงานตามไฟที่ไปถึงขั้วจริง
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath, QPainterPathStroker, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem

from ...i18n import tr
from ...panel import circuit
from ...panel.terminals import (BRK_LINE, BRK_LOAD, MAIN_LINE, MAIN_LOAD, MOTOR3_KINDS, has_terminals, label_of, node,
                                split, terminals)
from .items import InputItem

WIRE_COLORS = {"red": "#E5484D", "blue": "#3B82F6", "brown": "#A0622D", "black": "#9AA3AE",
               "orange": "#F59E0B", "white": "#F1F3F5", "grey": "#6B7280"}
PH1 = {"L1", "1/L1", "2/T1", "U", "1", "2", "L"}        # สีสายไฟกำลังตาม IEC 60446: L1 น้ำตาล · L2 ดำ · L3 เทา
PH2 = {"L2", "3/L2", "4/T2", "V", "3", "4"}
PH3 = {"L3", "5/L3", "6/T3", "W", "5", "6"}
POWER_KINDS = {"supply3", "breaker", "overload", "motor", "motor_rev", "contactor"}
PLUS = {"+V", "24V", "BN"}
MINUS = {"-V", "0V", "BU", "N", "3P|N"}
HIT = 9.0                         # ระยะคลิกโดนขั้ว (หน่วยผัง)
PASSIVE = {"plc", "psu", "busbar", "supply3", "supply1", "supply_dc", "breaker"}  # ไม่ใช่อินพุต/โหลดที่ทำตาม address


def auto_color(a: str, b: str) -> str:
    ts = {split(a)[1], split(b)[1]}
    power = [t for t in ts if t not in {"95", "96", "97", "98", "13", "14", "A1", "A2"}]
    if power and all(t in PH1 | PH2 | PH3 for t in power):
        t = power[0]
        return "brown" if t in PH1 else "black" if t in PH2 else "grey"
    if ts & PLUS:
        return "red"
    if ts & MINUS:
        return "blue"
    return "orange"


def terminal_points(item) -> dict[str, QPointF]:
    """ตำแหน่งขั้ว (พิกัดของอุปกรณ์เอง): อุปกรณ์กำหนดเองได้ ไม่งั้นเรียงที่ขอบล่าง."""
    f = getattr(item, "terminal_points", None)
    if f is not None:
        return f()
    ts = terminals(item.spec.kind)
    r = item.body_rect()
    if not ts:
        return {}
    out: dict[str, QPointF] = {}
    k = item.spec.kind
    if k in ("contactor", "overload", "breaker"):            # ขั้วเมน: ไฟเข้าแถวบนของตัว · ไฟออกแถวล่าง (เหมือนของจริง)
        line, load = (BRK_LINE, BRK_LOAD) if k == "breaker" else (MAIN_LINE, MAIN_LOAD)
        dx = min(18.0, r.width() * 0.28)
        for i, (a, b) in enumerate(zip(line, load)):
            x = r.center().x() + (i - 1) * dx
            out[a] = QPointF(x, r.top() + 9.5)
            out[b] = QPointF(x, r.bottom() - 9.5)
        ts = [t for t in ts if t not in out]
    if ts:
        step = max(r.width() / (len(ts) + 1), 13.0)            # เหนืออุปกรณ์ (ใต้ตัวมีชื่อ/address)
        c = r.center().x()
        out.update({t: QPointF(c + (i - (len(ts) - 1) / 2) * step, r.top() - 7) for i, t in enumerate(ts)})
    return out


class WireItem(QGraphicsPathItem):
    Z = 50

    def __init__(self, data: dict, lane: int = 0):
        super().__init__()
        self.data = data
        self.lane = lane                   # แยกแนวนอนของแต่ละสายไม่ให้ทับกัน
        self.live = False
        self.setZValue(self.Z)
        self.setAcceptHoverEvents(True)

    @property
    def color(self) -> QColor:
        return QColor(WIRE_COLORS.get(self.data.get("color") or "", WIRE_COLORS["orange"]))

    def set_route(self, pa: QPointF, pb: QPointF, up: bool = False):
        """สายหักมุม: ออกจากขั้วลง/ขึ้นตามด้านของขั้ว แล้ววิ่งแนวนอน · up = ขั้วทั้งสองอยู่ด้านบนของอุปกรณ์ → อ้อมด้านบน."""
        off = ((self.lane % 9) - 4) * 5.0
        if abs(pa.y() - pb.y()) < 30 and up:
            mid_y = min(pa.y(), pb.y()) - 18 - abs(off) * 1.2
        elif abs(pa.y() - pb.y()) < 30:
            mid_y = max(pa.y(), pb.y()) + 18 + abs(off) * 1.2
        else:
            mid_y = (pa.y() + pb.y()) / 2 + off
        d = self.data                                   # ผู้ใช้ลากปรับ: y1 = แนวนอนแรก, mx = แนวตั้งกลาง, y2 = แนวนอนหลัง
        y1 = d.get("y1", mid_y)
        mx = d.get("mx", pb.x())
        y2 = d.get("y2", y1)
        self.pts = [pa, QPointF(pa.x(), y1), QPointF(mx, y1), QPointF(mx, y2), QPointF(pb.x(), y2), pb]
        path = QPainterPath(pa)
        for pt in self.pts[1:]:
            path.lineTo(pt)
        self.setPath(path)

    def segment_at(self, sp: QPointF, tol: float = 6.0) -> str | None:
        """ส่วนของสายที่ลากปรับได้ใต้ตำแหน่ง sp: "y1" / "mx" / "y2" (ขาที่ต่อขั้วลากไม่ได้)."""
        pts = getattr(self, "pts", None)
        if not pts:
            return None
        for i, key in ((1, "y1"), (2, "mx"), (3, "y2")):
            a, b = pts[i], pts[i + 1]
            if (a - b).manhattanLength() < 1:
                continue
            if key == "mx":
                hit = abs(sp.x() - a.x()) <= tol and min(a.y(), b.y()) - tol <= sp.y() <= max(a.y(), b.y()) + tol
            else:
                hit = abs(sp.y() - a.y()) <= tol and min(a.x(), b.x()) - tol <= sp.x() <= max(a.x(), b.x()) + tol
            if hit:
                return key
        return None

    def add_step(self):
        """แตกแนวนอนเป็นขั้นบันได (มีแนวตั้งกลางให้ลากซ้าย/ขวาได้)."""
        pa, pb = self.pts[0], self.pts[-1]
        self.data["y1"] = self.pts[1].y()
        self.data["mx"] = round((pa.x() + pb.x()) / 2)
        self.data["y2"] = self.pts[1].y()

    def reset_route(self):
        for k in ("y1", "mx", "y2"):
            self.data.pop(k, None)

    def shape(self):
        s = QPainterPathStroker()
        s.setWidth(8)
        return s.createStroke(self.path())

    def boundingRect(self):
        return super().boundingRect().adjusted(-4, -4, 4, 4)

    def paint(self, p, opt, widget=None):
        c = self.color
        if self.live:
            glow = QColor(c)
            glow.setAlpha(90)
            p.setPen(QPen(glow, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(self.path())
        if self.isSelected():
            p.setPen(QPen(QColor("#FFFFFF"), 5, Qt.DashLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(self.path())
        p.setPen(QPen(c if self.live else c.darker(135), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(self.path())


class WireTools:
    """mixin ของ PanelView (ต้องมี items_by_id, sc, status, commit, changed, request_write)."""

    def _init_wires(self):
        self.wires: list[dict] = []
        self.wire_items: list[WireItem] = []
        self.wire_mode = False
        self.meter_mode = False
        self.meter: list[str] = []          # ขั้วที่โพรบแตะ (สูงสุด 2)
        self.solution: circuit.Solution | None = None
        self._energized: dict = {}
        self._wire_from: str | None = None
        self._wire_cursor: QPointF | None = None
        self._hover_term: str | None = None
        self._was_short = False
        self._wire_drag: tuple | None = None        # (WireItem, "y1"|"mx"|"y2") ระหว่างลากปรับแนวสาย

    # ---------- ข้อมูล ----------
    @property
    def wired(self) -> bool:
        """ผังมีสาย หรือมีตัว PLC วางอยู่ (ด่านเดินสายเริ่มจากยังไม่มีสาย) = ทำงานตามสาย."""
        return bool(self.wires) or any(it.spec.kind == "plc" for it in self.items_by_id.values())

    def set_wires(self, wires: list[dict]):
        for w in self.wire_items:
            self.sc.removeItem(w)
        self.wire_items = []
        self.wires = [dict(w) for w in wires]
        for i, d in enumerate(self.wires):
            w = WireItem(d, i)
            w.setFlag(QGraphicsItem.ItemIsSelectable, self.wire_mode)
            self.sc.addItem(w)
            self.wire_items.append(w)
        self._energized = {}
        self._apply_wired_flags()
        self.refresh_wire_routes()

    def _apply_wired_flags(self):
        on = self.wired
        for it in self.items_by_id.values():
            it.wired = on and has_terminals(it.spec.kind) and it.spec.kind not in PASSIVE
            if it.spec.kind == "plc":
                it.active = on

    def term_scene_pos(self, n: str) -> QPointF | None:
        dev, t = split(n)
        it = self.items_by_id.get(dev)
        if it is None:
            return None
        pt = terminal_points(it).get(t)
        return it.mapToScene(pt) if pt is not None else None

    def refresh_wire_routes(self):
        for w in self.wire_items:
            pa, pb = self.term_scene_pos(w.data["a"]), self.term_scene_pos(w.data["b"])
            if pa is not None and pb is not None:
                w.set_route(pa, pb, self._term_on_top(w.data["a"]) and self._term_on_top(w.data["b"]))

    def _term_on_top(self, n: str) -> bool:
        """ขั้วอยู่ครึ่งบนของตัวอุปกรณ์ (สายควรอ้อมด้านบน ไม่ผ่ากลางตัว)."""
        dev, t = split(n)
        it = self.items_by_id.get(dev)
        pt = terminal_points(it).get(t) if it is not None else None
        return pt is not None and pt.y() < it.body_rect().center().y()

    def prune_wires(self):
        """ลบสายที่ปลายข้างใดข้างหนึ่งไม่มีอุปกรณ์แล้ว (หลังลบอุปกรณ์)."""
        keep = [w for w in self.wires if split(w["a"])[0] in self.items_by_id and split(w["b"])[0] in self.items_by_id]
        if len(keep) != len(self.wires):
            self.set_wires(keep)

    def terminal_at(self, sp: QPointF) -> str | None:
        best, dist = None, HIT
        for it in self.items_by_id.values():
            if not has_terminals(it.spec.kind):
                continue
            for t, pt in terminal_points(it).items():
                d = (it.mapToScene(pt) - sp).manhattanLength()
                if d < dist:
                    best, dist = node(it.spec.id, t), d
        return best

    def add_wire(self, a: str, b: str, color: str = "") -> bool:
        if a == b or split(a)[0] not in self.items_by_id or split(b)[0] not in self.items_by_id:
            return False
        if any({w["a"], w["b"]} == {a, b} for w in self.wires):
            self.status.emit(tr("มีสายเส้นนี้อยู่แล้ว"))
            return False
        n_ends = sum((w["a"] in (a, b)) + (w["b"] in (a, b)) for w in self.wires)
        self.set_wires(self.wires + [{"a": a, "b": b, "color": color or auto_color(a, b)}])
        self.commit(tr("ต่อสาย"))
        self.changed.emit()
        msg = tr("ต่อสาย {0} → {1}", self.term_label(a), self.term_label(b))
        if any(self._ends_at(t) > 2 for t in (a, b)):
            msg += tr(" · ⚠ ขั้วนี้มีสายเกิน 2 เส้น (ของจริงขันไม่แน่น ใช้บัสบาร์แทน)")
        del n_ends
        self.status.emit(msg)
        return True

    def _ends_at(self, t: str) -> int:
        return sum((w["a"] == t) + (w["b"] == t) for w in self.wires)

    def remove_wires(self, items: list[WireItem]):
        gone = {id(w.data) for w in items}
        if not gone:
            return
        self.set_wires([w for w in self.wires if id(w) not in gone and not any(w is wi.data for wi in items)])
        self.commit(tr("ลบสาย {0} เส้น", len(items)))
        self.changed.emit()

    def set_wire_color(self, items: list[WireItem], color: str):
        for w in items:
            w.data["color"] = color
            w.update()
        self.wires = [w.data for w in self.wire_items]
        self.commit(tr("เปลี่ยนสีสาย"))

    def _reroute(self, items: list[WireItem], how: str):
        for w in items:
            w.add_step() if how == "step" else w.reset_route()
        self.refresh_wire_routes()
        self.wires = [w.data for w in self.wire_items]
        self.commit(tr("ปรับแนวสาย"))
        self.changed.emit()

    def term_label(self, n: str) -> str:
        dev, t = split(n)
        it = self.items_by_id.get(dev)
        return f"{it.shown_label if it is not None else dev}:{label_of(t)}"

    # ---------- โหมด ----------
    def set_wire_mode(self, on: bool):
        if on and self.sc.run_mode:
            self.set_run_mode(False)
        self.wire_mode = on
        self.meter_mode = False if on else self.meter_mode
        self._wire_from = None
        for it in self.items_by_id.values():
            it.setFlag(it.GraphicsItemFlag.ItemIsMovable, not on and not self.sc.run_mode)
            it.setFlag(it.GraphicsItemFlag.ItemIsSelectable, not on and not self.sc.run_mode)
        for w in self.wire_items:
            w.setFlag(QGraphicsItem.ItemIsSelectable, on)
        self.sc.clearSelection()
        self.viewport().setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)
        if on:
            self.status.emit(tr("🔌 โหมดเดินสาย: ลากจากขั้วหนึ่งไปอีกขั้ว · คลิกสายแล้วกด Delete เพื่อลบ · คลิกขวาที่สายเปลี่ยนสี"))
        self.viewport().update()

    def set_meter_mode(self, on: bool):
        self.meter_mode = on
        self.meter = []
        if on:
            self.wire_mode = False
            self.status.emit(tr("📟 มัลติมิเตอร์: คลิกขั้วแรก (โพรบแดง) แล้วคลิกขั้วที่สอง (โพรบดำ)"))
        self.viewport().update()

    def meter_reading(self) -> str:
        if len(self.meter) < 2:
            return ""
        s = self.solution
        if s is None:
            return tr("ยังไม่มีไฟ (ผังไม่มีสาย)")
        if s.short:
            return tr("⚡ ลัดวงจร — ซัพพลายตัด อ่านค่าไม่ได้")
        v = s.volts(*self.meter)
        if v is None:
            cont = tr("ต่อถึงกัน (0 Ω)") if s.connected(*self.meter) else tr("ไม่ต่อถึงกัน / ลอย")
            return tr("0 V · {0}", cont)
        return f"{v:+.1f} V"

    # ---------- เมาส์ (เรียกจาก PanelView ก่อน handler ปกติ — คืน True = จัดการแล้ว) ----------
    def wire_press(self, e) -> bool:
        if e.button() != Qt.LeftButton or not (self.wire_mode or self.meter_mode):
            return False
        sp = self.mapToScene(e.position().toPoint())
        t = self.terminal_at(sp)
        if self.meter_mode:
            if not t:
                return False                  # คลิกที่อื่น = กดอุปกรณ์ตามปกติ
            if t:
                self.meter = (self.meter + [t])[-2:] if len(self.meter) < 2 else [t]
                r = self.meter_reading()
                self.status.emit(tr("📟 {0} ↔ {1}: {2}", *[self.term_label(x) for x in self.meter], r)
                                 if len(self.meter) == 2 else tr("📟 โพรบแดงที่ {0}", self.term_label(t)))
                self.viewport().update()
            return True
        if t:
            self._wire_from = t
            self._wire_cursor = sp
            return True
        hit = self.wire_segment_at(sp)
        if hit is not None:                   # จับส่วนกลางของสาย → ลากปรับแนว
            self._wire_drag = hit
            self.sc.clearSelection()
            hit[0].setSelected(True)
            return True
        return False                          # ไม่โดนขั้ว → เลือกสายตามปกติ

    def wire_segment_at(self, sp: QPointF):
        tol = max(4.0, 6.0 / max(self.transform().m11(), 0.1))
        for w in reversed(self.wire_items):
            key = w.segment_at(sp, tol)
            if key:
                return w, key
        return None

    def wire_move(self, e) -> None:
        if not (self.wire_mode or self.meter_mode):
            return
        sp = self.mapToScene(e.position().toPoint())
        if self._wire_drag is not None:
            w, key = self._wire_drag
            if key == "mx":
                w.data["mx"] = round(sp.x())
            else:
                if "mx" not in w.data:        # ยังเป็นสายแบบง่าย: แนวนอนเดียว → ย้ายทั้งเส้น
                    w.data.pop("y2", None)
                w.data[key] = round(sp.y())
            self.refresh_wire_routes()
            return
        if self.wire_mode and not self._wire_from:
            hit = None if self.terminal_at(sp) else self.wire_segment_at(sp)
            if hit is None:
                self.viewport().setCursor(Qt.CrossCursor)
            else:
                self.viewport().setCursor(Qt.SizeHorCursor if hit[1] == "mx" else Qt.SizeVerCursor)
        t = self.terminal_at(sp)
        if t != self._hover_term or self._wire_from:
            self._hover_term = t
            self._wire_cursor = sp
            self.viewport().update()

    def wire_release(self, e) -> bool:
        if self._wire_drag is not None and e.button() == Qt.LeftButton:
            self._wire_drag = None
            self.wires = [w.data for w in self.wire_items]
            self.commit(tr("ปรับแนวสาย"))
            self.changed.emit()
            self.status.emit(tr("ปรับแนวสายแล้ว · คลิกขวาที่สาย = เพิ่มมุมหัก / จัดแนวอัตโนมัติ"))
            return True
        if self._wire_from is None or e.button() != Qt.LeftButton:
            return False
        t = self.terminal_at(self.mapToScene(e.position().toPoint()))
        a, self._wire_from = self._wire_from, None
        if t and t != a:
            self.add_wire(a, t)
        self.viewport().update()
        return True

    def wire_context(self, e) -> bool:
        if not self.wire_mode:
            return False
        it = self.itemAt(e.pos())
        if not isinstance(it, WireItem):
            return False
        from PySide6.QtWidgets import QMenu
        if not it.isSelected():
            self.sc.clearSelection()
            it.setSelected(True)
        sel = [w for w in self.wire_items if w.isSelected()]
        m = QMenu(self)
        names = {"red": tr("แดง (+24V)"), "blue": tr("ฟ้า (0V)"), "brown": tr("น้ำตาล"), "black": tr("ดำ/เทา"),
                 "orange": tr("ส้ม (สัญญาณ)"), "white": tr("ขาว")}
        for k, label in names.items():
            m.addAction(label, lambda k=k: self.set_wire_color(sel, k))
        m.addSeparator()
        m.addAction(tr("เพิ่มมุมหัก (ลากแนวตั้งกลางได้)"), lambda: self._reroute(sel, "step"))
        m.addAction(tr("จัดแนวสายอัตโนมัติ"), lambda: self._reroute(sel, "reset"))
        m.addSeparator()
        m.addAction(tr("ลบสาย"), lambda: self.remove_wires(sel))
        m.exec(e.globalPos())
        return True

    # ---------- วาด (เรียกจาก PanelScene.drawForeground) ----------
    def draw_wire_overlay(self, p, rect: QRectF):
        show_all = self.wire_mode or self.meter_mode
        used = {w[k] for w in self.wires for k in ("a", "b")}
        font = QFont("Segoe UI", 6, QFont.Bold)
        for it in self.items_by_id.values():
            if not has_terminals(it.spec.kind):
                continue
            own = it.spec.kind in ("plc", "busbar")          # วาดสกรูขั้วเอง: ไฮไลต์เฉพาะขั้วที่ชี้
            for t, pt in terminal_points(it).items():
                n = node(it.spec.id, t)
                if (own and n != self._hover_term) or (not show_all and n not in used):
                    continue
                sp = it.mapToScene(pt)
                hot = n == self._hover_term
                p.setPen(QPen(QColor("#111418"), 1))
                p.setBrush(QColor("#FFD43B" if hot else ("#E5E7EB" if n in used else "#8C96A3")))
                p.drawEllipse(sp, 3.6 if hot else 2.8, 3.6 if hot else 2.8)
                if show_all:
                    p.setFont(font)
                    p.setPen(QColor("#FFD43B" if hot else "#C7CED8"))
                    p.drawText(QRectF(sp.x() - 14, sp.y() + 3, 28, 9), Qt.AlignCenter, label_of(t))
        if self._wire_from and self._wire_cursor is not None:
            a = self.term_scene_pos(self._wire_from)
            if a is not None:
                p.setPen(QPen(QColor("#FFD43B"), 1.6, Qt.DashLine))
                p.drawLine(a, self._wire_cursor)
        for i, n in enumerate(self.meter):
            sp = self.term_scene_pos(n)
            if sp is None:
                continue
            p.setPen(QPen(QColor("#111418"), 1))
            p.setBrush(QColor("#E5484D" if i == 0 else "#1F2328"))
            p.drawEllipse(sp, 5, 5)
        if len(self.meter) == 2 and (sp := self.term_scene_pos(self.meter[1])) is not None:
            txt = self.meter_reading()
            box = QRectF(sp.x() + 8, sp.y() - 26, 150, 20)
            p.setPen(QPen(QColor("#FFD43B"), 1))
            p.setBrush(QColor(20, 24, 30, 230))
            p.drawRoundedRect(box, 4, 4)
            p.setFont(QFont("Consolas", 9, QFont.Bold))
            p.drawText(box, Qt.AlignCenter, "📟 " + txt)

    # ---------- จำลอง ----------
    def solve_wires(self):
        """สร้างสถานะชิ้นส่วน → ตัวแก้วงจร → ส่งผลให้ PLC (ขา X) และโหลด."""
        if not self.wired:
            self.solution = None
            return
        self._apply_wired_flags()
        parts = []
        for it in self.items_by_id.values():
            k = it.spec.kind
            if not has_terminals(k):
                continue
            ps = circuit.PartState(it.spec.id, k, model=str(it.spec.props.get("model", "")))
            if isinstance(it, InputItem):
                f = getattr(it, "fault", "")
                ps.actuated = (it.actuated or f in ("trip", "stuck_on")) and f != "wire_break"
                ps.output = str(it.spec.props.get("output", "npn"))
            elif k == "psu":
                ps.source_ok = it.volts() > 0
            elif k == "plc":
                ps.y = dict(it.y)
            elif k == "breaker":
                ps.actuated = bool(it.closed)
            elif k == "supply1":
                ps.source_ok = bool(it.phases_ok())
            elif k == "supply_dc":
                ps.source_ok = it.volts() > 0
                ps.model = f"{it.volts():g}"
            elif k == "supply3":
                ph = it.phases_ok()
                ps.source_ok = bool(ph)
                if ph and len(ph) < 3:                       # ขาดเฟส: ส่งเฉพาะเฟสที่มีไฟ
                    ps.model = ",".join(ph)
            parts.append(ps)
        sol = circuit.solve(parts, [(w["a"], w["b"]) for w in self.wires], self._energized)
        self.solution = sol
        self._energized = sol.energized
        if sol.short and not self._was_short:
            self.status.emit(tr("⚡ ลัดวงจร! +24V ต่อชน 0V — แหล่งจ่ายตัดไฟ ตรวจสายที่เพิ่งต่อ"))
        self._was_short = sol.short
        if sol.short3:
            self._trip_on_phase_short(sol)
        else:
            self._was_short3 = False
        bad = sol.ac_on_dc - getattr(self, "_warned_acdc", set())
        if bad:
            names = ", ".join(self.items_by_id[i].shown_label for i in sorted(bad) if i in self.items_by_id)
            self.status.emit(tr("⚡ ต่อไฟ AC 220 V เข้าอุปกรณ์ 24 VDC ({0}) — ของจริงพังทันที! ใช้แหล่งจ่าย DC แทน", names))
        self._warned_acdc = set(sol.ac_on_dc)
        lost = sol.single_phase - getattr(self, "_warned_1ph", set())
        if lost:
            names = ", ".join(self.items_by_id[i].shown_label for i in sorted(lost) if i in self.items_by_id)
            self.status.emit(tr("⚠ {0} ได้ไฟไม่ครบ 3 เฟส (ขาดเฟส) — มอเตอร์ครางไม่หมุน ตรวจสาย U V W", names))
        self._warned_1ph = set(sol.single_phase)
        for it in self.items_by_id.values():
            if it.spec.kind == "plc":
                it.set_inputs(sol.x_in)
            elif getattr(it, "wired", False) and not isinstance(it, InputItem):
                on = bool(sol.energized.get(it.spec.id))
                if getattr(it, "_wired_on", None) != on:
                    it._wired_on = on
                    it.apply_snapshot(self._wired_snap(it, getattr(self, "_last_snap", {})))
        for w in self.wire_items:
            net = sol.net_of.get(w.data["a"])
            pot = sol.potential.get(net, "")
            live = (pot == "P" and not sol.short) or (pot in ("L1", "L2", "L3") and not sol.short3)
            if live != w.live:
                w.live = live
                w.update()

    def _wired_snap(self, it, snap: dict) -> dict:
        """snapshot ที่อุปกรณ์เห็น: address หลักแทนด้วยไฟที่ถึงขั้วจริง (มอเตอร์ 3 เฟส: ทิศตามลำดับเฟส)."""
        s = dict(snap)
        sol = getattr(self, "solution", None)
        if it.spec.kind in MOTOR3_KINDS and sol is not None:
            d = sol.motor_dir.get(it.spec.id, 0)
            s[it.addr] = int(d > 0 or (d < 0 and it.spec.kind == "motor"))
            rev = it.addr_of("addr_rev") if it.spec.kind == "motor_rev" else ""
            if rev:
                s[rev] = int(d < 0)
            return s
        s[it.addr] = int(bool(getattr(it, "_wired_on", False)))
        return s

    def _trip_on_phase_short(self, sol):
        """เฟสชนเฟส: เบรกเกอร์ที่ขั้วออกอยู่ใน net ที่ลัด → ทริป (ไม่มีเบรกเกอร์ = ไฟเข้าตู้ตัดเอง)."""
        tripped = []
        for it in self.items_by_id.values():
            if it.spec.kind != "breaker" or not it.closed:
                continue
            nets = {sol.net_of.get(node(it.spec.id, t)) for t in BRK_LOAD}
            if any(sol.potential.get(n_, "") == "S" for n_ in nets if n_ is not None):
                it.current = it.peak = 20 * max(it.rating(), 1.0)
                it.trip("short")
                tripped.append(it.shown_label)
        if tripped and sol.short_ln:
            self.status.emit(tr("⚡ ลัดวงจร! สาย L ชน N — เบรกเกอร์ {0} ทริป ตรวจสายที่เพิ่งต่อ", ", ".join(tripped)))
            self.solve_wires()
        elif tripped:
            self.status.emit(tr("⚡ เฟสชนเฟส! เบรกเกอร์ {0} ทริป — ตรวจ interlock ของคอนแทคเตอร์เดินหน้า/ถอยหลัง",
                                ", ".join(tripped)))
            self.solve_wires()
        elif not getattr(self, "_was_short3", False) and sol.short_ln:
            self.status.emit(tr("⚡ ลัดวงจร! สาย L ชน N และไม่มีเบรกเกอร์ป้องกัน — ไฟเข้าตู้ตัด ใส่เบรกเกอร์หลังแหล่งจ่าย"))
        elif not getattr(self, "_was_short3", False):
            self.status.emit(tr("⚡ เฟสชนเฟส! ไม่มีเบรกเกอร์ป้องกัน — ไฟเข้าตู้ตัด ใส่เบรกเกอร์ระหว่างแหล่งจ่ายกับคอนแทคเตอร์"))
        self._was_short3 = not tripped
