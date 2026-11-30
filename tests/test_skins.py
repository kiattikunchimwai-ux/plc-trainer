"""หน้าตาอุปกรณ์ตามยี่ห้อ (ui/panel/skins.py): ทุกยี่ห้อวาดได้ ขนาดตัวไม่เปลี่ยน และมีในตัวเลือกสเปก."""
import pytest
from PySide6.QtGui import QImage, QPainter

from plc_game.panel.catalog import CATALOG
from plc_game.panel.model import DeviceSpec
from plc_game.panel.specs import SPECS
from plc_game.ui.panel import skins
from PySide6.QtWidgets import QApplication
from plc_game.ui.panel.items import make_item


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


KIND_GROUP = {"pushbutton": "pilot", "lamp": "pilot", "contactor": "contactor", "sensor": "sensor"}


def _item(app, kind, brand, **extra):
    spec = DeviceSpec(kind=kind, x=0, y=0, props={**CATALOG[kind].defaults, **extra, "brand": brand}, id="d")
    return make_item(spec)


@pytest.mark.parametrize("kind", sorted(KIND_GROUP))
def test_brand_choices_match_skins(kind):
    field = next(f for f in SPECS[kind] if f.prop == "brand")
    keys = [k for k, _ in field.choices]
    assert keys[0] == "generic" and field.default == "generic"
    assert set(keys[1:]) == set(skins.BRANDS[KIND_GROUP[kind]])


@pytest.mark.parametrize("kind", sorted(KIND_GROUP))
def test_every_brand_paints_same_size(app, kind):
    base = _item(app, kind, "generic").body_rect()
    for b in skins.BRANDS[KIND_GROUP[kind]]:
        for extra in ({"sense": "photo"}, {"sense": "inductive"}) if kind == "sensor" else ({},):
            it = _item(app, kind, b, **extra)
            assert it.body_rect() == base
            img = QImage(200, 200, QImage.Format_ARGB32)
            p = QPainter(img)
            p.translate(100, 100)
            it.paint_body(p)
            p.end()


def test_generic_falls_back(app):
    it = _item(app, "contactor", "generic")
    img = QImage(10, 10, QImage.Format_ARGB32)
    p = QPainter(img)
    assert skins.paint_contactor(it, p) is False
    p.end()


ALL_KINDS = sorted(__import__("plc_game.panel.brands", fromlist=["MODELS"]).MODELS)


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_all_branded_kinds_paint(app, kind):
    """ทุกชนิดที่มีรุ่นจริง: มีช่อง brand ในสเปก, วาดทุกยี่ห้อได้, ขนาดตัวเท่าเดิม."""
    from plc_game.panel import brands
    field = next(f for f in SPECS[kind] if f.prop == "brand")
    assert [k for k, _ in field.choices] == ["generic", *brands.brands_of(kind)]
    base = _item(app, kind, "generic").body_rect()
    for b in brands.brands_of(kind):
        it = _item(app, kind, b)
        assert skins.brand(it) == b and it.body_rect() == base
        img = QImage(400, 300, QImage.Format_ARGB32)
        p = QPainter(img)
        p.translate(200, 150)
        it.paint(p, None)
        p.end()


def test_unknown_brand_is_generic(app):
    it = _item(app, "motor", "omron")          # Omron ไม่มีมอเตอร์ → แบบทั่วไป
    assert skins.brand(it) == "generic"
