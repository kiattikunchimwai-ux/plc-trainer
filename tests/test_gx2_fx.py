"""เฟส 9: GX Works2 (FX3U/Q) ↔ ladder · MC 1E frame · MX Component · เลือกรุ่น PLC."""
import socket
import struct
import threading

import pytest

from plc_game.ladder import gx2
from plc_game.ladder.csvio import Instr, Program, decode, parse, to_csv
from plc_game.plc import MODELS, PLCError, apply_model, create_client
from plc_game.plc.mc1e import CODES, MC1EClient, frame, pack_bits, unpack_bits
from plc_game.plc.mx_client import MXClient
from test_ladder_ui import win  # noqa: F401

GX2_CSV = "\r\n".join([
    '"MAIN"', '"PLC Information:"\t"FX3U/FX3UC"',
    '"Step No."\t"Line Statement"\t"Instruction"\t"I/O(Device)"\t"Blank"\t"PI Statement"\t"Note"',
    '"0"\t""\t"LD"\t"M8000"\t""\t""\t""',
    '"1"\t""\t"ADD"\t"D0"\t""\t""\t""', '""\t""\t""\t"K1"\t""\t""\t""', '""\t""\t""\t"D2"\t""\t""\t""',
    '"8"\t""\t"LD"\t"X10"\t""\t""\t""',
    '"9"\t""\t"OUT"\t"T200"\t""\t""\t""', '""\t""\t""\t"K50"\t""\t""\t""',
    '"12"\t""\t"LD"\t"M8099"\t""\t""\t""',
    '"13"\t""\t"OUT"\t"Y0"\t""\t""\t""',
    '"14"\t""\t"END"\t""\t""\t""\t""',
])


def prog(*rows, module="FX5UCPU"):
    return Program("t", module, [Instr(k, op, tuple(a)) for k, (op, *a) in enumerate(rows)])


def test_parse_gx2_header_and_convert():
    p = parse(GX2_CSV)
    assert p.module == "FX3U/FX3UC" and p.source == "GX Works2" and gx2.is_fx3(p.module)
    q, notes = gx2.from_gx2(p)
    ops = [(i.op, i.args) for i in q.instrs]
    assert ("LD", ("SM400",)) in ops and ("+", ("D0", "K1", "D2")) in ops
    assert ("OUTH", ("T200", "K50")) in ops                     # T200 ของ FX3 = 10 ms
    assert any("M8099" in n for n in notes)                     # ไม่รู้จัก → บอก ไม่เดา
    assert q.xy_base == 8 and ("LD", ("X10",)) in ops


def test_gx3_csv_unchanged_by_gx2():
    p = prog(("LD", "X0"), ("OUT", "Y0"), ("END",))
    assert gx2.from_gx2(p) == (p, [])


def test_to_fx3u_converts_and_warns():
    p = prog(("LD", "SM400"), ("+P", "D0", "K1", "D2"), ("LD", "X1"), ("OUTH", "T5", "K10"),
             ("BSET", "D0", "K3"), ("LD", "X2"), ("OUT", "ST0", "K10"), ("END",))
    q, notes = gx2.to_gx2(p, "FX3U", app_base=8)
    ops = [(i.op, i.args) for i in q.instrs]
    assert ("LD", ("M8000",)) in ops and ("ADDP", ("D0", "K1", "D2")) in ops and ("OUT", ("T5", "K10")) in ops
    assert any("T200" in n for n in notes) and any("BSET" in n for n in notes) and any("ST" in n for n in notes)
    assert q.module.startswith("FX3U")


def test_to_gx2_rebases_xy():
    p = prog(("LD", "X1F"), ("OUT", "Y10"), ("END",), module="R04CPU")
    fx, _ = gx2.to_gx2(p, "FX3U", app_base=16)
    assert [i.args for i in fx.instrs[:2]] == [("X37",), ("Y20",)]          # 0x1F = 31 = 37 ฐาน 8
    q, _ = gx2.to_gx2(prog(("LD", "X17"), ("END",)), "Q", app_base=8)
    assert q.instrs[0].args == ("XF",) and q.module.startswith("Q")


def test_gx2_csv_round_trip():
    p = prog(("LD", "SM400"), ("MOV", "K5", "D0"), ("LD", "X0"), ("OUT", "Y0"), ("END",))
    fx, _ = gx2.to_gx2(p, "FX3U", app_base=8)
    text = decode(to_csv(fx, gx2=True))
    assert "I/O(Device)" in text and "PLC Information:" in text
    back, _ = gx2.from_gx2(parse(text))
    assert [(i.op, i.args) for i in back.instrs] == [(i.op, i.args) for i in p.instrs]


def test_imported_fx3_program_runs_on_soft_plc():
    from plc_game.ladder.model import Ladder
    from plc_game.ladder.runtime import Runtime
    q, _ = gx2.from_gx2(parse(GX2_CSV))
    rt = Runtime(Ladder(q, 8))
    rt.scan(0.01)
    rt.scan(0.01)
    assert rt.get("D2") == 1          # LD M8000 → SM400 ทำงานทุกรอบ: ADD D0 K1 D2


# ---------- MC 1E frame ----------
class Fake1E(threading.Thread):
    """server 1E แบบง่าย: เก็บบิต/เวิร์ดใน dict, ตอบรหัส error ถ้าอ่าน D9000 ขึ้นไป."""

    def __init__(self):
        super().__init__(daemon=True)
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        self.port = self.srv.getsockname()[1]
        self.bits, self.words = {}, {}

    def run(self):
        c, _ = self.srv.accept()
        names = {v: k for k, v in CODES.items()}
        while True:
            head = c.recv(12)
            if len(head) < 12:
                return
            cmd, _pc, _t, num, code, pts, _ = struct.unpack("<BBHIHBB", head)
            pts = pts or 256
            kind = names[code]
            if kind == "D" and num >= 9000:
                c.sendall(bytes([cmd | 0x80, 0x5B, 0x10]))
                continue
            if cmd == 0:
                c.sendall(bytes([0x80, 0]) + pack_bits([self.bits.get((kind, num + i), 0) for i in range(pts)]))
            elif cmd == 1:
                c.sendall(bytes([0x81, 0]) + struct.pack(f"<{pts}H", *[self.words.get((kind, num + i), 0) for i in range(pts)]))
            elif cmd == 2:
                data = c.recv((pts + 1) // 2)
                for i, v in enumerate(unpack_bits(data, pts)):
                    self.bits[(kind, num + i)] = v
                c.sendall(bytes([0x82, 0]))
            elif cmd == 3:
                data = c.recv(2 * pts)
                for i, v in enumerate(struct.unpack(f"<{pts}H", data)):
                    self.words[(kind, num + i)] = v
                c.sendall(bytes([0x83, 0]))


def test_1e_frame_layout():
    f = frame(0x00, "X", 8, 16)
    assert f == bytes([0x00, 0xFF, 10, 0, 8, 0, 0, 0, 0x20, 0x58, 16, 0])
    assert pack_bits([1, 0, 1]) == bytes([0x10, 0x10]) and unpack_bits(b"\x10\x01", 4) == [1, 0, 0, 1]


def test_1e_client_round_trip():
    srv = Fake1E()
    srv.start()
    c = create_client({"backend": "slmp", "frame": "1E", "host": "127.0.0.1", "port": srv.port, "xy_base": 8})
    assert isinstance(c, MC1EClient)
    c.connect()
    c.write_bits("Y10", [1, 0, 1])
    assert srv.bits[("Y", 8)] == 1 and srv.bits[("Y", 10)] == 1             # Y10 ฐาน 8 = 8
    assert c.read_bits("Y10", 3) == [1, 0, 1]
    c.write_words("D100", list(range(70)))                                  # เกิน 64 → แบ่งสองก้อน
    assert c.read_words("D100", 70) == list(range(70))
    with pytest.raises(PLCError):
        c.read_words("D9000", 1)
    assert not c.is_connected


# ---------- MX Component ----------
class FakeAct:
    def __init__(self):
        self.ActLogicalStationNumber = 0
        self.mem = {}

    def Open(self):
        return 0 if self.ActLogicalStationNumber == 3 else 0xF0000003

    def Close(self):
        return 0

    def GetDevice(self, name, _):
        return 0, self.mem.get(name, 0)

    def SetDevice(self, name, v):
        self.mem[name] = v
        return 0


def test_mx_client():
    act = FakeAct()
    c = MXClient(station=3, xy_base=8, factory=lambda: act)
    c.connect()
    c.write_bits("X6", [1, 1, 1])
    assert act.mem == {"X6": 1, "X7": 1, "X10": 1}                          # ชื่อแบบ FX ฐาน 8
    assert c.read_bits("X7", 2) == [1, 1]
    c.write_words("D0", [70000])
    assert c.read_words("D0", 1) == [70000 & 0xFFFF]
    bad = MXClient(station=1, factory=lambda: FakeAct())
    with pytest.raises(PLCError, match="station 1"):
        bad.connect()


def test_mx_missing_gives_help(monkeypatch):
    def boom():
        raise OSError("class not registered")
    with pytest.raises(PLCError, match="MX Component"):
        MXClient(factory=boom).connect()


def test_models():
    cfg = apply_model({"host": "10.0.0.5", "port": 1}, "FX5U")
    assert cfg["host"] == "10.0.0.5" and cfg["xy_base"] == 8 and cfg["frame"] == "3E" and cfg["port"] == MODELS["FX5U"]["port"]
    assert apply_model(cfg, "Q")["xy_base"] == 16
    assert create_client({"backend": "mx"}).name == "MX Component"


def test_main_window_model(win):  # noqa: F811
    from plc_game.ui import state
    win.cb_model.setCurrentIndex(win.cb_model.findData("FX3U"))
    assert win.sp_port.value() == 5551 and win.cfg["frame"] == "1E" and state.load()["plc_model"] == "FX3U"
    assert win.cb_backend.findData("mx") >= 0


def test_mx_dispatch_prefers_64bit_progid(monkeypatch):
    """โปรแกรม 64 บิตต้องเรียก ActUtlType64 ก่อน (ActUtlType เดิมเป็น 32 บิต) แล้วค่อยลองชื่อเดิม."""
    import sys
    import types
    from plc_game.plc import mx_client
    tried = []

    def dispatch(pid):
        tried.append(pid)
        if pid != "ActUtlType.ActUtlType":
            raise OSError("not registered")
        return "ok"
    fake = types.ModuleType("win32com.client")
    fake.Dispatch = dispatch
    pkg = types.ModuleType("win32com")
    pkg.client = fake
    monkeypatch.setitem(sys.modules, "win32com", pkg)
    monkeypatch.setitem(sys.modules, "win32com.client", fake)
    assert mx_client._dispatch(mx_client.PROG_IDS_64) == "ok"
    assert tried == ["ActUtlType64.ActUtlType64", "ActUtlType.ActUtlType"]
    tried.clear()
    with pytest.raises(OSError):
        mx_client._dispatch(("ActUtlType64.ActUtlType64",))


def test_mx_not_installed_gives_help(monkeypatch):
    from plc_game.plc import mx_client
    from plc_game.plc.base import PLCError
    monkeypatch.setattr(mx_client, "_dispatch", lambda *a: (_ for _ in ()).throw(OSError("x")))
    with pytest.raises(PLCError) as e:
        mx_client.MXClient().connect()
    assert "MX Component" in str(e.value)



class _FakeSimMem:
    """หน่วยความจำจำลองของ FXSimRun2: pointer หลักที่ MASTER_PTR_VA ชี้ไปก้อนอุปกรณ์."""
    BASE = 0x02000000

    def __init__(self):
        import struct
        from plc_game.plc import gxsim2
        self.bytes = bytearray(0x10000)
        self.mem = {gxsim2.MASTER_PTR_VA: struct.pack("<I", self.BASE)}
        self.closed = False

    def read(self, addr, n):
        if addr in self.mem:
            return self.mem[addr][:n]
        o = addr - self.BASE
        return bytes(self.bytes[o:o + n])

    def write(self, addr, data):
        o = addr - self.BASE
        self.bytes[o:o + len(data)] = data

    def close(self):
        self.closed = True


def test_gxsim2_bits_words_octal():
    import struct
    from plc_game.plc import gxsim2
    fake = _FakeSimMem()
    c = gxsim2.GXSim2Client(xy_base=8, memory_factory=lambda: fake)
    c.connect()
    assert c.is_connected
    c.write_bits("X10", [1, 0, 1])                       # X10 (ฐาน 8) = บิต 8 ของ word X
    w = struct.unpack("<H", fake.bytes[0:2])[0]
    assert w == (1 << 8) | (1 << 10)
    assert c.read_bits("X7", 4) == [0, 1, 0, 1]
    fake.bytes[0x20:0x22] = struct.pack("<H", 0b101)    # Y0, Y2 ON (word Y ที่ offset 0x10 word)
    assert c.read_bits("Y0", 3) == [1, 0, 1]
    c.write_words("D5", [1234, 65535])
    assert c.read_words("D5", 2) == [1234, 65535]
    assert struct.unpack("<H", fake.bytes[(0x1000 + 5) * 2:(0x1000 + 6) * 2])[0] == 1234
    c.write_bits("M17", [1])                              # M ข้าม word: M16..M31 อยู่ word ที่ 2
    assert c.read_bits("M15", 3) == [0, 0, 1]
    fake.bytes[(0x05A0 + 3) * 2:(0x05A0 + 4) * 2] = struct.pack("<H", 42)
    assert c.read_words("TN3", 1) == [42]
    c.write_words("CN200", [70000])
    assert c.read_words("CN200", 1) == [70000 & 0xFFFF]
    c.close()
    assert fake.closed and not c.is_connected


def test_gxsim2_not_running_or_not_ready():
    from plc_game.plc import gxsim2
    def none():
        raise PLCError(gxsim2.help_text())
    with pytest.raises(PLCError) as e:
        gxsim2.GXSim2Client(memory_factory=none).connect()
    assert "GX Works2" in str(e.value)
    fake = _FakeSimMem()
    fake.mem[gxsim2.MASTER_PTR_VA] = bytes(4)          # Simulator ยังไม่ได้เขียนโปรแกรม
    with pytest.raises(PLCError):
        gxsim2.GXSim2Client(memory_factory=lambda: fake).connect()
    assert fake.closed


def test_gxsim2_backend_factory_and_unsupported_device():
    from plc_game.plc import gxsim2
    assert isinstance(create_client({"backend": "gxsim2", "xy_base": 8}), gxsim2.GXSim2Client)
    c = gxsim2.GXSim2Client(memory_factory=_FakeSimMem)
    c.connect()
    with pytest.raises(PLCError):
        c.read_bits("L0", 1)


def test_gxsim2_fx_special_devices_map_to_sm_sd():
    """FX: M8000– อยู่พื้นที่ SM และ D8000– อยู่พื้นที่ SD (ยืนยันกับ GX Simulator2 จริง: M8000=1, D8000=200)."""
    import struct
    from plc_game.plc import gxsim2
    fake = _FakeSimMem()
    c = gxsim2.GXSim2Client(memory_factory=lambda: fake)
    c.connect()
    fake.bytes[0x03F0 * 2:0x03F0 * 2 + 2] = struct.pack("<H", 1)        # SM0
    fake.bytes[0x3000 * 2:0x3000 * 2 + 2] = struct.pack("<H", 200)      # SD0
    assert c.read_bits("M8000", 1) == [1] and c.read_words("D8000", 1) == [200]
    assert c.read_bits("M7999", 1) == [0]
