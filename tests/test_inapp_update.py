"""เฟส 0: ชื่อ Logiq · ย้ายข้อมูลจาก PLCTrainer · อัปเดตในโปรแกรม (โหลด+sha256+ติดตั้ง) · ตัวติดตั้ง Inno (ไม่เรียกเน็ตจริง)."""
import hashlib
import io
import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from plc_game import APP_ID, OLD_APP_ID, __version__, paths, update  # noqa: E402

sys.path.insert(0, str(paths.app_root() / "tools"))

PAYLOAD = b"MZ fake installer " * 1000
SHA = hashlib.sha256(PAYLOAD).hexdigest()


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _asset(**kw):
    d = {"file": "Logiq-9.0.0-setup.exe", "url": "https://github.com/o/r/releases/download/v9.0.0/Logiq-9.0.0-setup.exe",
         "sha256": SHA, "size": len(PAYLOAD)}
    d.update(kw)
    return d


class _Resp(io.BytesIO):
    headers = {}


def _opener(data=PAYLOAD):
    return lambda req: _Resp(data)


# ---------------- ชื่อ + ย้ายข้อมูล ----------------
def test_brand_constants():
    assert APP_ID == "Logiq" and OLD_APP_ID == "PLCTrainer" and paths.APP_NAME == APP_ID


def test_migrate_old_user_dir(tmp_path):
    old, new = tmp_path / "PLCTrainer", tmp_path / "Logiq"
    (old / "panels").mkdir(parents=True)
    (old / "panels" / "scores.json").write_text('{"s": 3}', encoding="utf-8")
    assert paths.migrate_old_user_dir(old, new)
    assert json.loads((new / "panels" / "scores.json").read_text(encoding="utf-8")) == {"s": 3}
    assert (old / "panels" / "scores.json").exists()                 # คัดลอก ไม่ย้าย
    (new / "panels" / "scores.json").write_text("{}", encoding="utf-8")
    assert not paths.migrate_old_user_dir(old, new)                  # มีโฟลเดอร์ใหม่แล้ว → ไม่ทับ
    assert (new / "panels" / "scores.json").read_text(encoding="utf-8") == "{}"
    assert not paths.migrate_old_user_dir(tmp_path / "none", tmp_path / "x")
    assert not (tmp_path / "x").exists()


def test_user_root_migrates_when_frozen(monkeypatch, tmp_path):
    (tmp_path / "PLCTrainer" / "levels").mkdir(parents=True)
    (tmp_path / "PLCTrainer" / "levels" / "01_a.yaml").write_text("id: mine", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delenv("LOGIQ_HOME", raising=False)
    monkeypatch.delenv("PLCTRAINER_HOME", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert paths.user_root() == tmp_path / "Logiq"
    assert (tmp_path / "Logiq" / "levels" / "01_a.yaml").read_text(encoding="utf-8") == "id: mine"


# ---------------- version.json ----------------
def test_parse_assets_and_guards():
    i = update.parse_info({"version": "9.0.0", "installer": _asset(),
                           "portable": _asset(file="Logiq-9.0.0-portable.exe")})
    assert i.asset_for("installer").sha256 == SHA and i.asset_for("portable").file.endswith("portable.exe")
    assert i.asset_for("zip") is None
    for bad in (_asset(url="http://x/y.exe"), _asset(sha256="abc"), _asset(file="..\\evil.exe"),
                _asset(file="x.bat"), "nope"):
        assert update.parse_info({"version": "9", "installer": bad}).asset_for("installer") is None
    old = update.parse_info({"version": "1.1.0", "file": "PLCTrainer-1.1.0-win64.zip", "sha256": "x", "size": 5})
    assert old.assets == {} and old.size == 5                       # version.json รุ่นเก่ายังอ่านได้


def test_install_kind(tmp_path):
    exe = tmp_path / "Logiq.exe"
    assert update.install_kind(frozen=False) == "source"
    assert update.install_kind(exe, True, str(tmp_path / "_internal")) == "zip"
    assert update.install_kind(exe, True, str(tmp_path / "Temp" / "_MEI123")) == "portable"
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert update.install_kind(exe, True, str(tmp_path / "_internal")) == "installer"


# ---------------- โหลด + ตรวจ ----------------
def test_download_ok(tmp_path):
    a = update.parse_info({"version": "9", "installer": _asset()}).asset_for("installer")
    seen = []
    f = update.download(a, tmp_path, progress=lambda d, t: seen.append((d, t)), opener=_opener())
    assert f.read_bytes() == PAYLOAD and seen[-1] == (len(PAYLOAD), len(PAYLOAD))
    assert not list(tmp_path.glob("*.part"))


def test_download_rejects_bad_hash_and_cancel(tmp_path):
    a = update.parse_info({"version": "9", "installer": _asset()}).asset_for("installer")
    with pytest.raises(ValueError):
        update.download(a, tmp_path, opener=_opener(PAYLOAD + b"tampered"))
    with pytest.raises(ValueError):
        update.download(a, tmp_path, cancelled=lambda: True, opener=_opener())

    def offline(req):
        raise OSError("no net")
    with pytest.raises(ValueError):
        update.download(a, tmp_path, opener=offline)
    assert list(tmp_path.iterdir()) == []                           # ไม่มีไฟล์ค้าง


def test_apply_commands(tmp_path):
    calls = []
    update.apply_installer(tmp_path / "s.exe", popen=lambda args: calls.append(args))
    assert calls[0][0].endswith("s.exe") and "/SILENT" in calls[0] and "/RELAUNCH=1" in calls[0]
    new, cur = tmp_path / "new.exe", tmp_path / "โปรแกรม" / "Logiq.exe"
    txt = update.portable_script(new, cur, 4242)
    assert "PID eq 4242" in txt and f'"{cur}"' in txt and str(cur) + ".old" in txt and txt.endswith("\r\n")
    assert "timeout" not in txt                                   # timeout ใช้ไม่ได้ใน process ที่ไม่มีคอนโซล
    assert r"%SystemRoot%\System32\find.exe" in txt and "\t" not in txt   # find ของ Windows ไม่ใช่ของ Git
    two = update.portable_script(new, cur, [11, 22])               # exe ไฟล์เดียว: ตัวโปรแกรม + ตัวเปิด
    assert "PID eq 11" in two and "PID eq 22" in two and "if %n% GEQ 30 goto fail" in two
    update.apply_portable(new, cur, 4242, popen=lambda args: calls.append(args))
    assert calls[1][:2] == ["cmd.exe", "/c"] and (tmp_path / "logiq_swap.cmd").exists()
    raw = (tmp_path / "logiq_swap.cmd").read_bytes()
    assert b"\r\r" not in raw and b":move\r\n" in raw                # ขึ้นบรรทัด CRLF ครั้งเดียว (ไม่งั้น goto พัง)


# ---------------- หน้าจอ ----------------
def _wait(app, cond, sec=3.0):
    end = time.monotonic() + sec
    while not cond() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_about_update_flow(app, tmp_path):
    from plc_game.ui.about_dlg import AboutDialog
    info = update.parse_info({"version": "99.0.0", "url": "https://github.com/o/r", "installer": _asset()})
    d = AboutDialog(None, "https://example.com/version.json")
    d.kind = "installer"
    d._on_checked(info)
    assert not d.btn_update.isHidden() and d.btn_download.isHidden()
    got = []
    d.install_ready.connect(lambda p, k: got.append((p, k)))
    d.start_update(opener=_opener(), dest=tmp_path)
    _wait(app, lambda: got)
    assert got and got[0][1] == "installer" and open(got[0][0], "rb").read() == PAYLOAD

    d.kind = "zip"                                                   # zip อัปเดตเองไม่ได้ → ปุ่มโหลดหน้าเว็บ
    d._on_checked(info)
    assert d.btn_update.isHidden() and not d.btn_download.isHidden()

    got.clear()
    d.kind = "installer"
    d._on_checked(info)
    d.start_update(opener=_opener(b"bad"), dest=tmp_path / "b")
    _wait(app, lambda: "sha256" in d.lbl_update.text())
    assert not got and d.btn_update.isEnabled()
    d.deleteLater()


def test_auto_check_rules(monkeypatch):
    from plc_game.ui import update_ctl
    url = {"update_url": "https://x/version.json"}
    assert update_ctl.should_auto_check(url, "2026-12-01", "2026-11-30")
    assert not update_ctl.should_auto_check(url, "2026-12-01", "2026-12-01")       # วันละครั้ง
    assert not update_ctl.should_auto_check({**url, "auto_update_check": False}, "2026-12-01", "")
    assert not update_ctl.should_auto_check({}, "2026-12-01", "")
    monkeypatch.setattr(update_ctl.state, "update", lambda **kw: {})
    c = update_ctl.UpdateChecker("u", fetch=lambda u: update.UpdateInfo("99.0.0"))
    found = []
    c.found.connect(found.append)
    c.start(background=False)
    assert found and found[0].version == "99.0.0"
    c2 = update_ctl.UpdateChecker("u", fetch=lambda u: update.UpdateInfo(__version__))
    c2.found.connect(found.append)
    c2.start(background=False)
    assert len(found) == 1                                           # รุ่นเดียวกัน → เงียบ
    calls = []
    assert update_ctl.launch_installer("a.exe", "installer", apply_installer=calls.append)
    assert update_ctl.launch_installer("a.exe", "portable", apply_portable=calls.append)
    assert not update_ctl.launch_installer("a.exe", "zip") and len(calls) == 2


# ---------------- build / release ----------------
def test_iss_text():
    import build_exe
    t = build_exe.iss_text("1.2.0", paths.app_root() / "dist" / "Logiq", paths.app_root() / "dist",
                           paths.app_root() / "assets" / "icon.ico")
    assert "AppId={{1CE4BB42-27B4-4B9B-89F9-F0B64C07FFFA}" in t and "PrivilegesRequired=lowest" in t
    assert "OutputBaseFilename=Logiq-1.2.0-setup" in t and "Check: Relaunch" in t and "Thai.isl" in t
    assert "{param:RELAUNCH|0}" in t and "skipifsilent" in t
    assert "Thai.isl" not in build_exe.iss_text("1", paths.app_root(), paths.app_root(), paths.app_root(), False)


def test_version_json_assets():
    import make_release as mr
    vj = mr.version_json("1.2.0", "o/plc-trainer", "2026-12-01", "- ไทย", "- en", "Logiq-1.2.0-win64.zip", "z", 9,
                         {"installer": ("Logiq-1.2.0-setup.exe", SHA, 5)})
    assert vj["file"] == "Logiq-1.2.0-win64.zip"                     # ช่องเดิมยังอยู่ให้รุ่นเก่าอ่าน
    i = update.parse_info(vj).asset_for("installer")
    assert i.url == "https://github.com/o/plc-trainer/releases/download/v1.2.0/Logiq-1.2.0-setup.exe"
    notes = mr.release_notes("1.2.0", "o/r", "- ไทย", "- en", "z.zip", "f" * 64,
                             {"installer": "Logiq-1.2.0-setup.exe", "portable": "Logiq-1.2.0-portable.exe"})
    assert "Logiq-1.2.0-setup.exe" in notes and "Logiq-1.2.0-portable.exe" in notes and "z.zip" in notes
