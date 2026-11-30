"""เฟส 2: สร้างด่านให้ง่าย — วิซาร์ดหน้าเดียว 3 วิธี, อัดด่านจากการกด, คลิกเลือกอุปกรณ์บนผัง, address ถัดไปอัตโนมัติ."""
import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from plc_game import classroom  # noqa: E402
from plc_game.levels import rooms, scores  # noqa: E402
from plc_game.levels.engine import LEVEL_DIR  # noqa: E402
from plc_game.panel import DeviceSpec, PanelDoc  # noqa: E402
from plc_game.ui import state  # noqa: E402
from plc_game.ui.shell import sidebar  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def lvdir(tmp_path):
    d = tmp_path / "levels"
    shutil.copytree(LEVEL_DIR, d, ignore=shutil.ignore_patterns("rooms", "_trash"))
    return d


@pytest.fixture
def win(app, tmp_path, lvdir, monkeypatch):
    from plc_game.ui.level_dock import LevelPanel
    monkeypatch.setattr(classroom, "STUDENT_FILE", tmp_path / "students.json")
    monkeypatch.setattr(scores, "SCORE_FILE", tmp_path / "scores.json")
    monkeypatch.setattr(state, "PANEL_DIR", tmp_path)
    monkeypatch.setattr(state, "STATE_FILE", tmp_path / "ui_state.json")
    monkeypatch.setattr(state, "_OLD_LAST", tmp_path / "last.txt")
    monkeypatch.setattr(sidebar, "ANIMATE", False)
    monkeypatch.setattr(LevelPanel, "folder", lvdir)
    from plc_game.ui.main_window import MainWindow
    w = MainWindow({"backend": "mock", "xy_base": 8})
    w.show()
    app.processEvents()
    yield w
    w.dirty = False
    ed = getattr(w, "_level_editor", None)
    if ed is not None:
        ed.dirty = False
        ed.close()
    w.close()


# ---------------- วิซาร์ด ----------------
def test_wizard_methods_on_one_page(app, lvdir):
    from plc_game.ui.level_wizard import LevelWizard
    room = rooms.create("ห้องวิซาร์ด", lvdir)
    w = LevelWizard(room.path, [], 8, "levels/01_self_hold.plcpanel")
    w.show()
    assert w.method == "template" and w.g_tpl.isVisible()
    w.set_method("blank")
    assert not w.g_tpl.isVisible() and w.ed_title.text()          # ตั้งชื่อให้อัตโนมัติ
    w.finish()
    assert w.result() == QDialog.Accepted and w.draft is not None and w.draft.title == w.ed_title.text()
    assert w.draft.panel == "levels/01_self_hold.plcpanel"
    w2 = LevelWizard(room.path, [], 8, "levels/01_self_hold.plcpanel")
    w2.set_method("record")
    assert "เริ่มอัด" in w2.b_ok.text()
    w2.ed_title.setText("")
    w2.finish()
    assert w2.result() == QDialog.Accepted and w2.draft is None and w2.ed_title.text()
    w3 = LevelWizard(room.path, [], 8, "levels/01_self_hold.plcpanel")
    w3.set_method("blank")
    w3.set_method("template")                                    # กลับมาแม่แบบ = ชื่อตามแม่แบบ
    assert w3.g_tpl.isVisibleTo(w3) and w3.ed_title.text() == w3.tpl.name


# ---------------- อัดด่านจากการกด ----------------
def test_record_level_one_button(win, app, lvdir):
    win.open_level(0)                                            # ด่าน 1 self-hold: X0 Start, X1 Stop, Y0
    rooms.create("ห้องอัด", win.levelp.root)
    assert win.record_level("อัดเอง")
    assert win.macro.state == "rec" and win.b_reclevel.isChecked() and "จบการอัด" in win.b_reclevel.text()
    x0 = win.panel.items_at("X0")[0]
    win.macro.on_snapshot({"Y0": 0})
    win.macro.on_write("X0", 1)
    QTest.qWait(60)
    win.macro.on_snapshot({"Y0": 1})
    win.macro.on_write("X0", 0)
    QTest.qWait(60)
    assert x0 is not None
    win.b_reclevel.setChecked(False)                             # จบการอัด → ด่านใหม่ในตัวแก้ไข
    QTest.qWait(50)
    ed = win._level_editor
    assert win.macro.state == "idle" and not win.b_reclevel.isChecked()
    assert ed is not None and ed.cur is not None and ed.cur.title == "อัดเอง" and ed.cur.cases
    ops = [s.op for s in ed.cur.cases[0].steps]
    assert "set" in ops and "expect" in ops


def test_record_level_refuses_when_busy(win):
    win.macro.start_record("")
    assert not win.record_level() and not win.b_reclevel.isChecked()
    win.macro.stop_record()


def test_wizard_record_hands_off_to_main_window(win, app, monkeypatch):
    from plc_game.ui import level_editor
    win.open_level(0)
    rooms.create("ห้องส่งต่อ", win.levelp.root)
    dlg = win.open_level_editor()
    dlg._need_room()

    class Fake(level_editor.LevelWizard):
        def exec(self):
            self.set_method("record")
            self.ed_title.setText("ด่านอัด")
            self.finish()
            return QDialog.Accepted
    monkeypatch.setattr(level_editor, "LevelWizard", Fake)
    assert dlg.create_level() is None
    app.processEvents()
    assert win.macro.state == "rec" and win._rec_level == "ด่านอัด" and not dlg.isVisible()
    win.macro.stop_record()                                      # ไม่มีการกด → ไม่สร้างด่าน
    QTest.qWait(50)
    assert win._rec_level is None


# ---------------- คลิกเลือกอุปกรณ์บนผัง ----------------
def test_pick_device_on_panel(win, app):
    from plc_game.ui import cond_builder
    win.open_level(0)
    assert cond_builder.PICKER == win.pick_on_panel
    box = cond_builder.AddrBox("X0", [("X0", "Start"), ("Y0", "Motor")], 8)
    assert box.findData("__pick__") >= 0
    got = []
    box.picked.connect(got.append)
    box._chosen(box.findData("__pick__"))                        # เริ่มเลือก → รอคลิกบนผัง
    assert win.panel._pick_cb is not None
    item = win.panel.items_at("Y0")[0]
    pos = win.panel.mapFromScene(item.sceneBoundingRect().center())
    QTest.mouseClick(win.panel.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    app.processEvents()
    assert got == ["Y0"] and box.currentData() == "Y0" and win.panel._pick_cb is None
    box._chosen(box.findData("__pick__"))
    win.activateWindow()
    QTest.keyClick(win.panel, Qt.Key_Escape)
    assert win.panel._pick_cb is None and got == ["Y0"]


def test_pick_item_without_address(app):
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    v.load_doc(PanelDoc(devices=[DeviceSpec.new("note", text="hi")]))
    got = []
    v.begin_pick(got.append)
    it = next(iter(v.items_by_id.values()))
    assert v.pick_item(it) == "" and v._pick_cb is not None and not got
    v.cancel_pick()


# ---------------- address ถัดไปอัตโนมัติ ----------------
def test_next_free_output_address(app):
    from plc_game.ui.panel.view import PanelView
    v = PanelView(xy_base=8)
    v.load_doc(PanelDoc(devices=[]))
    a = v.add_device("lamp", QPointF(0, 0))
    b = v.add_device("lamp", QPointF(100, 0))
    m = v.add_device("motor", QPointF(200, 0))
    assert a.spec.address == "Y0" and b.spec.address == "Y1" and m.spec.address not in ("Y0", "Y1")
    s1 = v.add_device("pushbutton", QPointF(0, 100))
    s2 = v.add_device("pushbutton", QPointF(100, 100))
    assert s1.spec.address != s2.spec.address
