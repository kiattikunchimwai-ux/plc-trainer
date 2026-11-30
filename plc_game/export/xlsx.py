"""เขียน Excel (openpyxl): หัวตารางสีเข้ม + ความกว้างคอลัมน์อัตโนมัติ + กราฟเส้นสำหรับค่าตอนรัน."""
from __future__ import annotations

from pathlib import Path

from .. import APP_TITLE, __version__
from ..i18n import tr

HEAD_FILL, HEAD_FONT = "1F2937", "FFFFFF"


def write(path, sheets, title: str = "", notes: list[str] | None = None, chart: dict | None = None) -> Path:
    """sheets = [(ชื่อแผ่น, หัวตาราง, แถว)] · chart = {"sheet": 0, "cols": [2, 3], "title": ...} = กราฟเส้นจากคอลัมน์."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    for si, (name, head, rows) in enumerate(sheets):
        ws = wb.create_sheet(_sheet_name(name))
        top = 1
        if title:
            ws.cell(1, 1, title).font = Font(bold=True, size=13)
            ws.cell(2, 1, f"{APP_TITLE} {__version__}").font = Font(italic=True, color="868E96")
            top = 4
            for i, n in enumerate(notes or []):
                ws.cell(top + i, 1, n)
            top += len(notes or []) + (1 if notes else 0)
        for c, h in enumerate(head, 1):
            cell = ws.cell(top, c, h)
            cell.fill = PatternFill("solid", fgColor=HEAD_FILL)
            cell.font = Font(bold=True, color=HEAD_FONT)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for r, row in enumerate(rows, top + 1):
            for c, v in enumerate(row, 1):
                cell = ws.cell(r, c, v)
                if isinstance(v, str) and "\n" in v:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
        for c in range(1, len(head) + 1):
            width = max([len(str(head[c - 1]))] + [max((len(x) for x in str(row[c - 1]).split("\n")), default=0)
                                                   for row in rows[:500] if c - 1 < len(row)])
            ws.column_dimensions[get_column_letter(c)].width = min(60, max(8, width + 2))
        ws.freeze_panes = ws.cell(top + 1, 1)
        if chart and chart.get("sheet", 0) == si and rows:
            _line_chart(ws, chart, top, len(rows), len(head))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    wb.save(p)
    return p


def _sheet_name(name: str) -> str:
    bad = '[]:*?/\\'
    return "".join("_" if ch in bad else ch for ch in name)[:31] or "Sheet"


def _line_chart(ws, chart: dict, top: int, n: int, ncols: int):
    from openpyxl.chart import LineChart, Reference
    from openpyxl.utils import get_column_letter

    ch = LineChart()
    ch.title = chart.get("title", "")
    ch.x_axis.title = tr("เวลา (s)")
    ch.height, ch.width = 9, 22
    for c in chart.get("cols", [])[:8]:
        if c > ncols:
            continue
        data = Reference(ws, min_col=c, min_row=top, max_row=top + n)
        ch.add_data(data, titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=top + 1, max_row=top + n))
    for s in ch.series:
        s.smooth = False
    ws.add_chart(ch, f"{get_column_letter(ncols + 2)}{top}")
