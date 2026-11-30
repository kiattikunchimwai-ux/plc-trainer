"""เช็กเวอร์ชันใหม่และอัปเดตในโปรแกรม (ไม่ใช้ Qt): อ่าน version.json จาก URL ที่ตั้งใน config.yaml (`update_url`).

รูปแบบ version.json (สร้างโดย tools/make_release.py):
    {"version": "1.2.0", "url": "https://github.com/<owner>/<repo>/releases/tag/v1.2.0",
     "notes": "มีอะไรใหม่", "notes_en": "What's new", "date": "2026-12-01",
     "file": "Logiq-1.2.0-win64.zip", "sha256": "...", "size": 74745485,
     "installer": {"file": "Logiq-1.2.0-setup.exe", "url": "https://github.com/.../Logiq-1.2.0-setup.exe",
                   "sha256": "...", "size": 0},
     "portable": {"file": "Logiq-1.2.0-portable.exe", "url": "...", "sha256": "...", "size": 0}}
"file"/"sha256"/"size" ชั้นบน = zip (รุ่นเก่าอ่านช่องเหล่านี้) · "installer"/"portable" = อัปเดตในโปรแกรม ตั้งแต่ 1.2
เช็กเมื่อผู้ใช้กดปุ่ม หรือเช็กเงียบ ๆ วันละครั้งตอนเปิด (ปิดได้: config auto_update_check: false) — GET เปล่า ๆ ไม่ส่งข้อมูลผู้ใช้
GitHub: update_url = https://github.com/<owner>/<repo>/releases/latest/download/version.json (redirect ไปรุ่นล่าสุดเอง)

อัปเดตในโปรแกรม: download() โหลดไฟล์ + ตรวจ sha256 → apply_installer() (รัน Setup.exe แบบ /SILENT แล้วเปิดใหม่ให้)
หรือ apply_portable() (สลับไฟล์ .exe หลังโปรแกรมปิด) · ติดตั้งแบบ zip/ซอร์ส → เปิดหน้าโหลดเหมือนเดิม
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import APP_ID, __version__
from .i18n import pick, tr

GITHUB_LATEST = "https://github.com/{0}/releases/latest/download/version.json"
REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")
UA = {"User-Agent": f"{APP_ID}/{__version__}"}


def github_update_url(repo: str) -> str:
    """'owner/repo' → ลิงก์ version.json ของรุ่นล่าสุดบน GitHub Releases."""
    repo = repo.strip().strip("/")
    if not REPO_RE.match(repo):
        raise ValueError(tr("ชื่อ repo ต้องเป็นรูปแบบ owner/repo: {0}", repo))
    return GITHUB_LATEST.format(repo)


def parse_version(v: str) -> tuple[int, ...]:
    """'1.2.10' → (1, 2, 10) · ส่วนที่ไม่ใช่ตัวเลขตัดทิ้ง ('v1.2.0-beta' → (1, 2, 0))."""
    nums = re.findall(r"\d+", str(v).split("-")[0].split("+")[0])
    return tuple(int(n) for n in nums[:4]) or (0,)


def is_newer(latest: str, current: str = __version__) -> bool:
    a, b = parse_version(latest), parse_version(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


@dataclass
class Asset:
    """ไฟล์ที่โหลดมาติดตั้งเองได้ (installer / portable)."""
    file: str
    url: str
    sha256: str
    size: int = 0


@dataclass
class UpdateInfo:
    version: str
    url: str = ""
    notes: str = ""          # ตามภาษาที่เลือกแล้ว
    date: str = ""
    size: int = 0            # ไบต์ของไฟล์ zip (0 = ไม่รู้)
    assets: dict = field(default_factory=dict)      # "installer" / "portable" → Asset

    @property
    def newer(self) -> bool:
        return is_newer(self.version)

    def asset_for(self, kind: str) -> Asset | None:
        return self.assets.get(kind)


_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_FILE_RE = re.compile(r"^[A-Za-z0-9._-]{1,120}\.exe$")


def _parse_asset(d) -> Asset | None:
    """ไฟล์ต้องเป็น .exe ชื่อปกติ, ลิงก์ https, มี sha256 — ไม่ครบ = ไม่ให้อัปเดตอัตโนมัติ."""
    if not isinstance(d, dict):
        return None
    file, url = str(d.get("file", "") or ""), str(d.get("url", "") or "")
    sha = str(d.get("sha256", "") or "").lower()
    if not (_FILE_RE.match(file) and url.startswith("https://") and _SHA_RE.match(sha)):
        return None
    try:
        size = max(0, int(d.get("size", 0) or 0))
    except (TypeError, ValueError):
        size = 0
    return Asset(file, url, sha, size)


def parse_info(data) -> UpdateInfo:
    if not isinstance(data, dict) or not str(data.get("version", "")).strip():
        raise ValueError(tr("version.json ไม่มีช่อง version"))
    url = str(data.get("url", "") or "")
    if url and not url.startswith("https://"):
        url = ""                                         # เปิดเฉพาะลิงก์ https
    notes = pick(str(data.get("notes", "") or ""), str(data.get("notes_en", "") or ""))
    try:
        size = max(0, int(data.get("size", 0) or 0))
    except (TypeError, ValueError):
        size = 0
    assets = {k: a for k in ("installer", "portable") if (a := _parse_asset(data.get(k)))}
    return UpdateInfo(str(data["version"]).strip(), url, notes[:500], str(data.get("date", "") or "")[:20], size, assets)


def fetch(url: str, timeout: float = 6.0) -> UpdateInfo:
    """ดึง version.json — ยก ValueError พร้อมข้อความที่แสดงผู้ใช้ได้."""
    if not url:
        raise ValueError(tr("ยังไม่ได้ตั้ง update_url ใน config.yaml"))
    if not url.startswith("https://"):
        raise ValueError(tr("update_url ต้องเป็น https://"))
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:       # noqa: S310 (https เท่านั้น)
            raw = r.read(64 * 1024)
    except OSError as e:
        raise ValueError(tr("เช็กเวอร์ชันไม่ได้ (ไม่มีอินเทอร์เน็ต?): {0}", e)) from None
    try:
        return parse_info(json.loads(raw.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError(tr("version.json อ่านไม่ได้")) from None


# ---------------- อัปเดตในโปรแกรม ----------------
def install_kind(exe: Path | None = None, frozen: bool | None = None, meipass: str | None = None) -> str:
    """โปรแกรมนี้ติดตั้งแบบไหน: installer (มีตัวถอนการติดตั้งของ Inno) / portable (exe ไฟล์เดียว) / zip / source."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if not frozen:
        return "source"
    exe = Path(sys.executable) if exe is None else Path(exe)
    meipass = getattr(sys, "_MEIPASS", "") if meipass is None else meipass
    if any(exe.parent.glob("unins*.exe")):
        return "installer"
    if meipass and Path(meipass).resolve() not in (exe.parent.resolve(), (exe.parent / "_internal").resolve()):
        return "portable"                     # onefile: แตกไฟล์ไปโฟลเดอร์ชั่วคราว
    return "zip"


def download(asset: Asset, dest_dir: Path, progress=None, cancelled=None, opener=None) -> Path:
    """โหลด asset ไป dest_dir — ตรวจขนาดและ sha256 ก่อนคืนไฟล์ (ไม่ตรง = ลบทิ้ง แล้วยก ValueError).

    progress(done, total) เรียกระหว่างโหลด · cancelled() คืน True = หยุด · opener ใช้แทน urlopen ตอนทดสอบ
    """
    if not asset.url.startswith("https://"):
        raise ValueError(tr("ลิงก์อัปเดตต้องเป็น https://"))
    dest_dir.mkdir(parents=True, exist_ok=True)
    final = dest_dir / asset.file
    part = final.with_name(final.name + ".part")
    req = urllib.request.Request(asset.url, headers=UA)
    opener = opener or (lambda r: urllib.request.urlopen(r, timeout=30))       # noqa: S310 (https เท่านั้น)
    h, done = hashlib.sha256(), 0
    try:
        with opener(req) as r, open(part, "wb") as f:
            total = asset.size
            if not total and getattr(r, "headers", None) is not None:
                total = int(r.headers.get("Content-Length") or 0)
            while True:
                if cancelled and cancelled():
                    raise ValueError(tr("ยกเลิกการอัปเดต"))
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except OSError as e:
        part.unlink(missing_ok=True)
        raise ValueError(tr("โหลดไฟล์อัปเดตไม่สำเร็จ: {0}", e)) from None
    except ValueError:
        part.unlink(missing_ok=True)
        raise
    if (asset.size and done != asset.size) or h.hexdigest() != asset.sha256:
        part.unlink(missing_ok=True)
        raise ValueError(tr("ไฟล์อัปเดตไม่ตรงกับที่ประกาศ (sha256) — ไม่ติดตั้ง"))
    os.replace(part, final)
    return final


def update_dir() -> Path:
    return Path(tempfile.gettempdir()) / f"{APP_ID}-update"


def _popen(args, **kw):
    """เริ่ม process ที่อยู่ต่อหลังโปรแกรมปิด — หลุดจาก job object ของโปรแกรมด้วย (ไม่งั้นถูกปิดตามกัน)
    ถ้าระบบไม่ยอมให้หลุด (job ห้าม breakaway) ลองแบบปกติ.
    CREATE_NO_WINDOW (คอนโซลซ่อน) ไม่ใช่ DETACHED_PROCESS: แบบไม่มีคอนโซลเลย tasklist/ping ใน .cmd คืนค่าทันที
    → สคริปต์ไม่รอโปรแกรมปิดจริง."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    try:
        return subprocess.Popen(args, creationflags=flags | breakaway, close_fds=True, **kw)     # noqa: S603
    except OSError:
        return subprocess.Popen(args, creationflags=flags, close_fds=True, **kw)                 # noqa: S603


def apply_installer(setup: Path, popen=_popen):
    """รัน Setup.exe เงียบ ๆ (เห็นแค่แถบคืบหน้า) — ตัวติดตั้งรอโปรแกรมปิด แล้วเปิดใหม่ให้ (/RELAUNCH=1).
    ผู้เรียกต้องปิดโปรแกรมทันทีหลังเรียก."""
    return popen([str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RELAUNCH=1"])


SYS = r"%SystemRoot%\System32"
TASKLIST, FIND = SYS + r"\tasklist.exe", SYS + r"\find.exe"
PING = SYS + r"\PING.EXE -n 2 127.0.0.1 >NUL"


def portable_script(new_exe: Path, cur_exe: Path, pid: int | list[int]) -> str:
    """สคริปต์ .cmd: รอโปรแกรมเดิมปิด → สลับไฟล์ (ของเดิมเก็บเป็น .old) → เปิดตัวใหม่ → ลบตัวเอง.

    exe ไฟล์เดียวของ PyInstaller มี 2 process (ตัวเปิด + ตัวโปรแกรม) — รอทุก pid ที่ให้มา และลองย้ายไฟล์ซ้ำ
    ได้ถึง 30 วินาที (ตัวเปิดยังล็อกไฟล์อยู่ครู่หนึ่งตอนลบโฟลเดอร์ชั่วคราว) — ไม่สำเร็จ = เปิดตัวเดิมกลับมา.
    """
    pids = [pid] if isinstance(pid, int) else [p for p in pid if p]
    # ใช้คำสั่งของ Windows แบบเต็มพาธ (PATH อาจมี find/ping ของโปรแกรมอื่น เช่น Git ขึ้นก่อน)
    old = cur_exe.with_name(cur_exe.name + ".old")
    lines = ["@echo off", "set n=0"]
    for i, p in enumerate(pids):
        lines += [f":wait{i}",
                  f'{TASKLIST} /FI "PID eq {p}" 2>NUL | {FIND} "{p}" >NUL && ({PING} & goto wait{i})']
    lines += [
        f'del /f /q "{old}" 2>NUL',
        ":move",
        f'move /y "{cur_exe}" "{old}" >NUL && goto swap',
        "set /a n+=1",
        "if %n% GEQ 30 goto fail",
        PING,
        "goto move",
        ":swap",
        f'move /y "{new_exe}" "{cur_exe}" >NUL || (move /y "{old}" "{cur_exe}" >NUL & goto fail)',
        f'start "" "{cur_exe}"',
        'del "%~f0" & exit /b 0',
        ":fail",
        f'start "" "{cur_exe}"',
        'del "%~f0" & exit /b 1',
    ]
    return "\r\n".join(lines) + "\r\n"


def apply_portable(new_exe: Path, cur_exe: Path | None = None, pid: int | None = None, popen=_popen):
    """สลับ exe ไฟล์เดียวหลังโปรแกรมปิด (ไฟล์ที่กำลังรันเขียนทับไม่ได้) — ผู้เรียกต้องปิดโปรแกรมทันทีหลังเรียก."""
    cur_exe = Path(sys.executable) if cur_exe is None else cur_exe
    if pid is None:                       # ตัวโปรแกรม + ตัวเปิด (parent) ของ exe ไฟล์เดียว
        pid = [os.getpid(), os.getppid()] if install_kind() == "portable" else os.getpid()
    script = new_exe.with_name(f"{APP_ID.lower()}_swap.cmd")
    # write_bytes: write_text บน Windows แปลง \n ซ้ำเป็น \r\r\n → cmd หา label ไม่เจอ
    script.write_bytes(portable_script(new_exe, cur_exe, pid).encode("mbcs" if os.name == "nt" else "utf-8"))
    return popen(["cmd.exe", "/c", str(script)])
