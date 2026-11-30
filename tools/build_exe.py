"""สร้างโปรแกรม Windows พร้อมแจก 3 แบบ.

รัน:  .venv\\Scripts\\pip install -r requirements-build.txt
      .venv\\Scripts\\python.exe tools\\build_exe.py
        → dist\\Logiq\\Logiq.exe (โฟลเดอร์) + dist\\Logiq-<ver>-win64.zip
        → dist\\Logiq-<ver>-setup.exe      ตัวติดตั้ง (Inno Setup 6 — ไม่มี ISCC = ข้าม)
        → dist\\Logiq-<ver>-portable.exe   exe ไฟล์เดียว
      ตัวเลือก: --no-zip --no-setup --no-portable

ใส่ไปด้วย: levels/ (ด่าน+ผัง), ผังตัวอย่างใน panels/ (เฉพาะที่ make_example_panels สร้าง + default) — ไม่เอาคะแนน/ui_state ของเครื่องนี้,
assets/icon.* + logo.png, i18n/*.json, plc_game/config.yaml, plc_game/support.json, คู่มือ PDF
แบบโฟลเดอร์/ตัวติดตั้ง (one-folder): เปิดเร็ว และไฟล์ Qt แยกอยู่ ตรงตามเงื่อนไข LGPL ของ Qt/PySide6
แบบไฟล์เดียว (portable): สะดวกพกพา แต่เปิดช้ากว่า (แตกไฟล์ไปโฟลเดอร์ชั่วคราวทุกครั้ง)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from plc_game import APP_ID, APP_TAGLINE, APP_TITLE, __version__  # noqa: E402

NAME = APP_ID
APP_GUID = "{{1CE4BB42-27B4-4B9B-89F9-F0B64C07FFFA}"   # ห้ามเปลี่ยน — Windows ใช้ระบุว่าเป็นโปรแกรมเดิม (อัปเดตทับ)
REPO_URL = "https://github.com/kiattikunchimwai-ux/plc-trainer"
DIST, WORK = ROOT / "dist", ROOT / "build"
EXCLUDES = ["tkinter", "pytest", "_pytest", "PyQt5", "PyQt6", "PySide2", "matplotlib", "IPython",
            "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick3D",
            "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtBluetooth"]
HIDDEN = ["pymcprotocol", "openpyxl", "qrcode", "yaml"]


def data_files() -> list[tuple[Path, str]]:
    """(ไฟล์ต้นทาง, โฟลเดอร์ปลายทางในโปรแกรม)."""
    import i18n_extract
    out = []
    for f in sorted((ROOT / "levels").glob("*")):
        if f.suffix in (".yaml", ".plcpanel"):
            out.append((f, "levels"))
    examples = {p.name for p in i18n_extract.example_panels() if p.parent.name == "panels"} | {"default.plcpanel"}
    out += [(ROOT / "panels" / n, "panels") for n in sorted(examples) if (ROOT / "panels" / n).exists()]
    out += [(f, "assets") for f in (ROOT / "assets").glob("icon.*")]
    out += [(f, "assets") for f in (ROOT / "assets").glob("logo*.png")]
    out += [(f, "assets") for f in (ROOT / "assets").glob("arrow_*.png")]
    out += [(f, "i18n") for f in (ROOT / "i18n").glob("*.json")]
    out += [(ROOT / "plc_game" / n, "plc_game") for n in ("config.yaml", "support.json", "shipped_hashes.json")]
    out += [(f, "docs") for f in (ROOT / "docs").glob("คู่มือ*.pdf")]
    return out


def pyinstaller_args(onefile: bool = False) -> list[str]:
    dist, work = (DIST / "portable", WORK / "portable") if onefile else (DIST, WORK)
    args = [str(ROOT / "tools" / "launch_plctrainer.py"), "--name", NAME, "--noconfirm", "--clean", "--windowed",
            "--onefile" if onefile else "--onedir", "--icon", str(ROOT / "assets" / "icon.ico"), "--paths", str(ROOT),
            "--distpath", str(dist), "--workpath", str(work), "--specpath", str(work),
            "--collect-submodules", "plc_game"]
    for src, dst in data_files():
        args += ["--add-data", f"{src}{';'}{dst}"]
    for m in HIDDEN:
        args += ["--hidden-import", m]
    for m in EXCLUDES:
        args += ["--exclude-module", m]
    return args


def build(make_zip: bool = True) -> Path:
    import PyInstaller.__main__
    PyInstaller.__main__.run(pyinstaller_args())
    app = DIST / NAME
    exe = app / f"{NAME}.exe"
    if not exe.exists():
        raise SystemExit(f"build ไม่สำเร็จ: ไม่พบ {exe}")
    (app / "README.txt").write_text(
        f"{APP_TITLE} — {APP_TAGLINE} v{__version__}\r\n\r\n"
        f"เปิดโปรแกรม: ดับเบิลคลิก {NAME}.exe (ห้ามย้าย .exe ออกจากโฟลเดอร์นี้)\r\n"
        f"ข้อมูลของผู้ใช้ (คะแนน/ผัง/การตั้งค่า/ด่านที่ครูแก้): %APPDATA%\\{NAME}\r\n"
        f"เอาด่านต้นฉบับที่ลบไปกลับมา: ปิดโปรแกรม ลบไฟล์ %APPDATA%\\{NAME}\\seeded.json แล้วเปิดใหม่\r\n"
        f"ตั้งค่าการเชื่อมต่อ: คัดลอก _internal\\plc_game\\config.yaml ไปที่ %APPDATA%\\{NAME}\\config.yaml แล้วแก้\r\n\r\n"
        f"Run: double-click {NAME}.exe (keep it inside this folder)\r\n"
        f"Your data: %APPDATA%\\{NAME}\r\n"
        f"Restore deleted built-in levels: close the app, delete %APPDATA%\\{NAME}\\seeded.json, reopen\r\n\r\n"
        "Not affiliated with Mitsubishi Electric. GX Works3 / GX Simulator3 are trademarks of Mitsubishi Electric Corporation.\r\n",
        encoding="utf-8")
    # version.json จริงสร้างโดย tools/make_release.py (ลบตัวอย่างเก่าที่เคยวางไว้ใน dist)
    (DIST / "version.json").unlink(missing_ok=True)
    if make_zip:
        z = DIST / f"{NAME}-{__version__}-win64.zip"
        z.unlink(missing_ok=True)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for f in sorted(app.rglob("*")):
                if f.is_file():
                    zf.write(f, Path(NAME) / f.relative_to(app))
        print(f"zip: {z} ({z.stat().st_size / 1e6:.1f} MB)")
    size = sum(f.stat().st_size for f in app.rglob("*") if f.is_file())
    print(f"exe: {exe}  (โฟลเดอร์ {size / 1e6:.0f} MB)")
    return exe


def build_portable() -> Path:
    """exe ไฟล์เดียว."""
    import PyInstaller.__main__
    PyInstaller.__main__.run(pyinstaller_args(onefile=True))
    src = DIST / "portable" / f"{NAME}.exe"
    if not src.exists():
        raise SystemExit(f"build portable ไม่สำเร็จ: ไม่พบ {src}")
    out = DIST / f"{NAME}-{__version__}-portable.exe"
    out.unlink(missing_ok=True)
    shutil.move(str(src), out)
    shutil.rmtree(DIST / "portable", ignore_errors=True)
    print(f"portable: {out} ({out.stat().st_size / 1e6:.1f} MB)")
    return out


# ---------------- ตัวติดตั้ง (Inno Setup 6) ----------------
def find_iscc() -> Path | None:
    cands = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
             Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
             Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Inno Setup 6" / "ISCC.exe"]
    found = shutil.which("ISCC") or shutil.which("iscc")
    if found:
        cands.insert(0, Path(found))
    return next((c for c in cands if c.is_file()), None)


def iss_text(version: str, app_dir: Path, out_dir: Path, icon: Path, thai_isl: bool = True) -> str:
    """สคริปต์ Inno Setup: ติดตั้งต่อผู้ใช้ (ไม่ต้องเป็นแอดมิน) · ไอคอน Start/Desktop · ถอนการติดตั้งได้ ·
    /SILENT /RELAUNCH=1 = อัปเดตจากในโปรแกรม (ปิดโปรแกรมเดิม ติดตั้ง แล้วเปิดใหม่)."""
    langs = ['Name: "en"; MessagesFile: "compiler:Default.isl"']
    if thai_isl:
        langs.append('Name: "th"; MessagesFile: "compiler:Languages\\Thai.isl"')
    exe = f"{{app}}\\{NAME}.exe"
    lines = [
        "; สร้างโดย tools/build_exe.py — ห้ามแก้มือ",
        "[Setup]",
        f"AppId={APP_GUID}",
        f"AppName={APP_TITLE}",
        f"AppVersion={version}",
        f"AppVerName={APP_TITLE} {version}",
        f"AppPublisher={APP_TITLE} {APP_TAGLINE}",
        f"AppPublisherURL={REPO_URL}",
        f"AppSupportURL={REPO_URL}/issues",
        f"DefaultDirName={{autopf}}\\{NAME}",
        f"DefaultGroupName={APP_TITLE}",
        "DisableProgramGroupPage=yes",
        "DisableDirPage=auto",
        "PrivilegesRequired=lowest",
        f"OutputDir={out_dir}",
        f"OutputBaseFilename={NAME}-{version}-setup",
        f"SetupIconFile={icon}",
        f"UninstallDisplayIcon={exe}",
        f"UninstallDisplayName={APP_TITLE} - {APP_TAGLINE}",
        "Compression=lzma2/max",
        "SolidCompression=yes",
        "WizardStyle=modern",
        "ArchitecturesAllowed=x64compatible",
        "ArchitecturesInstallIn64BitMode=x64compatible",
        "CloseApplications=force",
        "RestartApplications=no",
        "ShowLanguageDialog=auto",
        "",
        "[Languages]",
        *langs,
        "",
        "[Tasks]",
        'Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"',
        "",
        "[InstallDelete]",
        'Type: filesandordirs; Name: "{app}\\_internal"',
        "",
        "[Files]",
        f'Source: "{app_dir}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs',
        "",
        "[Icons]",
        f'Name: "{{autoprograms}}\\{APP_TITLE}"; Filename: "{exe}"',
        f'Name: "{{autoprograms}}\\{APP_TITLE} (Demo)"; Filename: "{exe}"; Parameters: "--demo"',
        f'Name: "{{autodesktop}}\\{APP_TITLE}"; Filename: "{exe}"; Tasks: desktopicon',
        "",
        "[Run]",
        f'Filename: "{exe}"; Description: "{{cm:LaunchProgram,{APP_TITLE}}}"; Flags: nowait postinstall skipifsilent',
        f'Filename: "{exe}"; Flags: nowait; Check: Relaunch',
        "",
        "[Code]",
        "function Relaunch: Boolean;",
        "begin",
        "  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';",
        "end;",
    ]
    return "\n".join(lines) + "\n"


def build_setup(app_dir: Path | None = None) -> Path | None:
    iscc = find_iscc()
    if iscc is None:
        print("⚠ ไม่พบ Inno Setup 6 (ISCC.exe) — ข้ามตัวติดตั้ง · ติดตั้ง: winget install JRSoftware.InnoSetup")
        return None
    app_dir = app_dir or DIST / NAME
    thai = (iscc.parent / "Languages" / "Thai.isl").exists()
    WORK.mkdir(exist_ok=True)
    iss = WORK / f"{NAME}.iss"
    iss.write_text(iss_text(__version__, app_dir, DIST, ROOT / "assets" / "icon.ico", thai), encoding="utf-8-sig")
    subprocess.run([str(iscc), "/Q", str(iss)], check=True)
    out = DIST / f"{NAME}-{__version__}-setup.exe"
    if not out.exists():
        raise SystemExit(f"สร้างตัวติดตั้งไม่สำเร็จ: ไม่พบ {out}")
    print(f"setup: {out} ({out.stat().st_size / 1e6:.1f} MB)")
    return out


def build_all(make_zip: bool = True, setup: bool = True, portable: bool = True) -> Path:
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    exe = build(make_zip)
    if setup:
        build_setup()
    if portable:
        build_portable()
    return exe


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--no-setup", action="store_true")
    ap.add_argument("--no-portable", action="store_true")
    a = ap.parse_args()
    build_all(not a.no_zip, not a.no_setup, not a.no_portable)
