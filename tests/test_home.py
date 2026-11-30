"""เฟส 6: หน้าแรก — การ์ดใหญ่ทำงานจริงบนหน้าต่างหลัก."""
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from test_ladder_ui import win  # noqa: F401


def home(action, backend=None):
    return SimpleNamespace(action=action, path=None, backend=backend)


def test_home_actions(win):  # noqa: F811
    win.apply_home(home("ladder"))
    QApplication.processEvents()
    assert win.cb_backend.currentData() == "soft"
    win.apply_home(home("levels"))
    assert win.levelp.level is not None and win.d_level.isVisible()
    win.apply_home(home("wiring"))
    assert win._wiring_dlg.isVisible()
    win._wiring_dlg.close()
