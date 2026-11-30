from ..i18n import tr
from .base import PLCClient, PLCError
from .device import Device, parse_device, device_range


# รุ่น PLC → ค่าการเชื่อมต่อ (เลือกในหน้าเชื่อมต่อแล้วตั้งให้อัตโนมัติ)
MODELS = {
    "iQ-R": dict(label="iQ-R / GX Simulator3 (RCPU)", plc_type="iQ-R", frame="3E", port=5511, xy_base=16),
    "FX5U": dict(label="FX5U (Ethernet, SLMP)", plc_type="Q", frame="3E", port=5562, xy_base=8),
    "Q": dict(label="Q series (MC 3E)", plc_type="Q", frame="3E", port=5000, xy_base=16),
    "FX3U": dict(label="FX3U-ENET / FX3GE (MC 1E)", plc_type="Q", frame="1E", port=5551, xy_base=8),
}


def apply_model(cfg: dict, model: str) -> dict:
    """คืน cfg ใหม่ที่ตั้ง plc_type / frame / port / xy_base ตามรุ่น (host ไม่แตะ)."""
    m = MODELS[model]
    return {**cfg, "plc_model": model, "plc_type": m["plc_type"], "frame": m["frame"],
            "port": m["port"], "xy_base": m["xy_base"]}


def create_client(cfg: dict) -> PLCClient:
    """สร้าง PLC client ตาม config (backend: mock | soft | slmp | gxsim2 | mx)."""
    backend = cfg.get("backend", "mock")
    if backend == "mock":
        from .mock_client import MockPLC
        return MockPLC(xy_base=int(cfg.get("xy_base", 8)))
    if backend == "soft":
        from .soft_plc import SoftPLC
        return SoftPLC(xy_base=int(cfg.get("xy_base", 8)))
    if backend == "gxsim2":                         # GX Simulator2 (GX Works2) ต่อตรง ไม่ต้องมีโปรแกรมเสริม
        from .gxsim2 import GXSim2Client
        return GXSim2Client(xy_base=int(cfg.get("xy_base", 8)))
    if backend == "mx":
        from .mx_client import MXClient
        return MXClient(station=int(cfg.get("mx_station", 1)), xy_base=int(cfg.get("xy_base", 8)))
    if backend == "slmp" and str(cfg.get("frame", "3E")).upper() == "1E":
        from .mc1e import MC1EClient
        return MC1EClient(host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("port", 5551)),
                          xy_base=int(cfg.get("xy_base", 8)), timeout=float(cfg.get("timeout_s", 2.0)))
    if backend == "slmp":
        from .slmp_client import SLMPClient
        return SLMPClient(
            host=cfg.get("host", "127.0.0.1"),
            port=int(cfg.get("port", 5511)),
            plc_type=cfg.get("plc_type", "iQ-R"),
            xy_base=int(cfg.get("xy_base", 8)),
            timeout=float(cfg.get("timeout_s", 2.0)),
        )
    raise ValueError(tr("ไม่รู้จัก backend: {0}", backend))


__all__ = ["PLCClient", "PLCError", "Device", "parse_device", "device_range", "create_client", "MODELS", "apply_model"]
