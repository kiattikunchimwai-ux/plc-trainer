"""เฟส 11: ส่งออก Excel / PDF — ตาราง, ไฟล์ xlsx เปิดกลับได้, PDF มีหน้า, ทุกเมนูบนหน้าต่างหลัก."""
import re

from openpyxl import load_workbook

from plc_game.export import tables, xlsx
from plc_game.panel.model import DeviceSpec
from test_ladder_ui import win  # noqa: F401


def pdf_pages(path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", open(path, "rb").read()))


def test_recorder_and_table():
    r = tables.Recorder()
    r.feed(0.0, {"X0": 1})                       # ยังไม่เริ่ม → ไม่เก็บ
    r.start()
    r.feed(10.0, {"X0": 0, "D0": 5})
    r.feed(10.1, {"X0": 0, "D0": 5})            # ซ้ำ → ไม่เก็บ
    r.feed(10.5, {"X0": 1, "D0": 5})
    r.feed(11.0, {"X0": 1, "D0": 9})
    r.stop()
    r.feed(12.0, {"X0": 0, "D0": 0})
    assert [t for t, _ in r.samples] == [0.0, 0.5, 1.0]
    head, rows = tables.recording_table(r.samples, ["X0", "D0"])
    assert head[1:] == ["X0", "D0"] and rows == [[0.0, 0, 5], [0.5, 1, 5], [1.0, 1, 9]]


def test_bom_groups_same_spec():
    devs = [DeviceSpec(kind="pushbutton", x=0, y=0, props={"label": "Start", "address": "X0"}),
            DeviceSpec(kind="pushbutton", x=0, y=0, props={"label": "Stop", "address": "X1"}),
            DeviceSpec(kind="lamp", x=0, y=0, props={"label": "Run", "address": "Y0"}),
            DeviceSpec(kind="note", x=0, y=0, props={"text": "x"})]
    head, rows = tables.bom_table(devs)
    assert len(rows) == 2                         # ข้อความไม่นับ, ปุ่ม 2 ตัวรวมแถวเดียว
    btn = next(r for r in rows if "X0" in r[5])
    assert btn[3] == 2 and "Start" in btn[4] and "X1" in btn[5]


def test_student_table():
    class L:
        def __init__(self, i, t):
            self.id, self.title = i, t
    data = {"s1": {"a": {"attempts": 2, "best_stars": 3, "last_stars": 2, "last_time": "2026-11-30 10:00:00",
                         "last_detail": [{"case": "c1", "msg": "ไฟติด", "passed": True},
                                         {"case": "c2", "msg": "หยุด", "passed": False}]}}}
    head, rows, summary = tables.student_table("s1", [L("a", "A"), L("b", "B")], data)
    assert rows[0][1] == 3 and rows[0][2] == 2 and rows[0][5] == "c2: หยุด"
    assert rows[1][1:3] == [0, 0] and "1/2" in summary[0]


def test_xlsx_with_chart(tmp_path):
    p = xlsx.write(tmp_path / "r.xlsx", [("Data", ["t", "D0"], [[0, 1], [1, 3], [2, 2]])], "Title", ["note"],
                   chart={"sheet": 0, "cols": [2]})
    ws = load_workbook(p).active
    assert ws["A1"].value == "Title" and ws["A4"].value == "note" and ws["B6"].value == "D0"
    assert ws["B9"].value == 2 and len(ws._charts) == 1


def test_main_window_exports(win, tmp_path):  # noqa: F811
    from PySide6.QtWidgets import QApplication
    win.toggle_recording()
    assert win.recorder.active
    for i in range(6):
        win._on_snapshot({"X0": i % 2, "Y0": i % 2, "TN0": i * 3}, 0.1 * i)
    win.toggle_recording()
    assert len(win.recorder.samples) == 6
    QApplication.processEvents()
    out = {}
    for kind, (ext, _) in win.EXPORTS.items():
        out[kind] = win.export_report(kind, str(tmp_path / f"{kind}.{ext}"))
        assert out[kind], kind
    wb = load_workbook(out["rec_xlsx"])
    assert len(wb.active._charts) == 1
    assert load_workbook(out["io_xlsx"]).active.max_row > 4
    assert load_workbook(out["bom_xlsx"]).active.max_row > 4
    for kind in ("rec_pdf", "ladder_pdf", "student_pdf", "bom_pdf"):
        assert open(out[kind], "rb").read(5) == b"%PDF-" and pdf_pages(out[kind]) >= 1, kind
