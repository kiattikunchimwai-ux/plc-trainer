"""ลากปรับแนวสายในโหมดเดินสาย: จับแนวนอนลากขึ้น/ลง, เพิ่มมุมหักแล้วลากแนวตั้ง, บันทึกลงไฟล์, Undo."""
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication

from plc_game.panel.catalog import CATALOG
from plc_game.panel.model import DeviceSpec, PanelDoc


class _Ev:
    def __init__(self, view, sp, button=Qt.LeftButton):
        self._p = QPointF(view.mapFromScene(sp))
        self._b = button

    def position(self):
        return self._p

    def button(self):
        return self._b


@pytest.fixture
def view():
    QApplication.instance() or QApplication([])
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    v.resize(900, 600)
    yield v
    v.deleteLater()


def _doc():
    d = lambda k, i, x, y, **p: DeviceSpec(kind=k, x=x, y=y, props={**CATALOG[k].defaults, **p}, id=i)  # noqa: E731
    return PanelDoc(name="r", devices=[d("supply_dc", "dc", 0, 0), d("lamp", "h1", 300, 250, address="")],
                    wires=[{"a": "dc:+V", "b": "h1:X1", "color": ""}])


def drag(view, a, b):
    assert view.wire_press(_Ev(view, a))
    view.wire_move(_Ev(view, b))
    assert view.wire_release(_Ev(view, b))


def test_drag_horizontal_segment_and_step(view):
    view.load_doc(_doc())
    view.set_run_mode(False)
    view.set_wire_mode(True)
    w = view.wire_items[0]
    p1, p2 = w.pts[1], w.pts[2]
    grab = QPointF((p1.x() + p2.x()) / 2, p1.y())
    assert w.segment_at(grab) == "y1"
    drag(view, grab, grab + QPointF(0, 60))
    assert w.data["y1"] == pytest.approx(grab.y() + 60, abs=2)
    assert w.pts[1].y() == pytest.approx(w.data["y1"])
    # เพิ่มมุมหัก → มีแนวตั้งกลาง ลากซ้าย/ขวาได้
    view._reroute([w], "step")
    w.data["y2"] = w.data["y1"] + 40
    view.refresh_wire_routes()
    mid = QPointF(w.data["mx"], (w.pts[2].y() + w.pts[3].y()) / 2)
    assert w.segment_at(mid) == "mx"
    drag(view, mid, mid + QPointF(-50, 0))
    assert w.pts[2].x() == pytest.approx(mid.x() - 50, abs=2)
    # บันทึกไฟล์แล้วโหลดกลับ แนวสายต้องอยู่ครบ
    back = PanelDoc.from_json(view.to_doc().to_json())
    assert {k: back.wires[0][k] for k in ("y1", "mx", "y2")} == {k: w.data[k] for k in ("y1", "mx", "y2")}
    # Undo กลับไปแนวก่อนลากแนวตั้ง
    view.undo.undo()
    assert view.wires[0]["mx"] != pytest.approx(mid.x() - 50, abs=2)


def test_reset_route_and_terminal_drag_still_wires(view):
    view.load_doc(_doc())
    view.set_run_mode(False)
    view.set_wire_mode(True)
    w = view.wire_items[0]
    view._reroute([w], "step")
    view._reroute([view.wire_items[0]], "reset")
    assert not {"y1", "mx", "y2"} & set(view.wires[0])
    # จับที่ขั้ว = ต่อสายใหม่ ไม่ใช่ลากปรับสาย
    pt = view.term_scene_pos("dc:-V")
    assert view.wire_press(_Ev(view, pt)) and view._wire_drag is None and view._wire_from == "dc:-V"
    view.wire_release(_Ev(view, view.term_scene_pos("h1:X2")))
    assert len(view.wires) == 2


def test_no_drag_outside_wire_mode(view):
    view.load_doc(_doc())
    view.set_run_mode(False)
    w = view.wire_items[0]
    grab = QPointF((w.pts[1].x() + w.pts[2].x()) / 2, w.pts[1].y())
    assert not view.wire_press(_Ev(view, grab))
