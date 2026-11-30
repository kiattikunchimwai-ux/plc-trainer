"""สร้างโลโก้ Logiq (แบบ F: กล่อง 3 มิติลายวงจร + ลูปควบคุมรูป Q บนหน้าบน + ฐานส้ม)
→ assets/icon.png, icon.ico (หลายขนาด), logo.png / logo_light.png (ไอคอน+ชื่อ) + favicon เว็บ.

    .venv\\Scripts\\python.exe tools\\make_icon.py
"""
import io
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPolygonF, QTransform)

ROOT = Path(__file__).resolve().parents[1]
NAVY, NAVY2, BLUE, BLUE2, CYAN = "#0E2A57", "#123A78", "#1F6FD1", "#2F8CF0", "#35C6F4"
ORANGE, ORANGE2, ORANGE3, WHITE = "#F28C1B", "#D96F0C", "#B85A08", "#FFFFFF"
INK = NAVY
TAGLINE_TH = "ห้องทดลองฝึกตรรกะการควบคุม"


# ---------- เรขาคณิตไอโซเมตริก ----------
def iso(c: QPointF, s: float, h: float):
    """กล่องไอโซเมตริก → (หน้าบน, หน้าซ้าย, หน้าขวา) — s = ครึ่งความกว้าง, h = ความสูง."""
    k = 0.5774
    top = QPolygonF([QPointF(c.x(), c.y() - s * k), QPointF(c.x() + s, c.y()), QPointF(c.x(), c.y() + s * k),
                     QPointF(c.x() - s, c.y())])
    left = QPolygonF([QPointF(c.x() - s, c.y()), QPointF(c.x(), c.y() + s * k), QPointF(c.x(), c.y() + s * k + h),
                      QPointF(c.x() - s, c.y() + h)])
    right = QPolygonF([QPointF(c.x(), c.y() + s * k), QPointF(c.x() + s, c.y()), QPointF(c.x() + s, c.y() + h),
                       QPointF(c.x(), c.y() + s * k + h)])
    return top, left, right


def face_tf(quad: QPolygonF, w=100, h=100) -> QTransform:
    src = QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, h), QPointF(0, h)])
    t = QTransform()
    QTransform.quadToQuad(src, quad, t)
    return t


def _fill(p, poly, c1, c2=None):
    r = poly.boundingRect()
    if c2:
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(c1))
        g.setColorAt(1, QColor(c2))
        p.setBrush(g)
    else:
        p.setBrush(QColor(c1))
    p.setPen(Qt.NoPen)
    p.drawPolygon(poly)


def _circuit(p, tf: QTransform, color, seed: int, n: int):
    """ลายวงจร (เส้นหักมุม + จุดปลาย) บนหน้ากล่อง."""
    p.save()
    p.setTransform(tf, True)
    pen = QPen(QColor(color), 1.0)
    rnd = seed * 9301 + 49297
    for i in range(n):
        rnd = (rnd * 9301 + 49297) % 233280
        y = 8 + (rnd / 233280) * 84
        rnd = (rnd * 9301 + 49297) % 233280
        x1 = 6 + (rnd / 233280) * 45
        x2 = x1 + 12 + (i % 3) * 9
        dy = (-1) ** i * (6 + i % 4 * 3)
        path = QPainterPath(QPointF(x1, y))
        path.lineTo(x2, y)
        path.lineTo(x2 + abs(dy), y + dy)
        path.lineTo(min(94, x2 + abs(dy) + 18), y + dy)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(path.currentPosition(), 1.6, 1.6)
        p.drawEllipse(QPointF(x1, y), 1.3, 1.3)
    p.restore()


def draw_icon(p: QPainter, detail: bool = True):
    """วาดบนพื้นที่ 256×256 — detail=False (ไอคอนเล็ก ≤ 32 px) ตัดลายวงจรออกให้อ่านง่าย."""
    top, left, right = iso(QPointF(128, 92), 104, 100)
    _fill(p, left, BLUE, NAVY2)
    _fill(p, right, NAVY2, NAVY)
    _fill(p, top, BLUE2, BLUE)
    if detail:
        _circuit(p, face_tf(left), CYAN, 4, 7)
        _circuit(p, face_tf(right), "#3E7BD6", 9, 6)
    for poly, c1, c2 in ((left, ORANGE, ORANGE2), (right, ORANGE2, ORANGE3)):      # ฐานส้ม
        _fill(p, QPolygonF([poly[3], poly[2], poly[2] + QPointF(0, 20), poly[3] + QPointF(0, 20)]), c1, c2)
    p.save()
    p.setTransform(face_tf(top), True)                                             # ลูป Q บนหน้าบน
    wd = 13 if detail else 16
    p.setPen(QPen(QColor(WHITE), wd, Qt.SolidLine, Qt.FlatCap))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(22, 22, 56, 56), 75 * 16, 290 * 16)
    p.setPen(QPen(QColor(ORANGE), wd, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(60, 60), QPointF(84, 84))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(CYAN))
    p.drawRoundedRect(QRectF(41, 41, 18, 18), 3, 3)
    p.restore()


def icon_image(size: int = 256) -> QImage:
    """วาดตรงที่ขนาดจริง (คมกว่าย่อภาพ) — ขนาดเล็กใช้แบบไม่มีลายวงจร."""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(size / 256, size / 256)
    draw_icon(p, detail=size > 40)
    p.end()
    return img


def brand_font(px: int, weight=QFont.DemiBold, spacing: float = 0) -> QFont:
    fams = QFontDatabase.families()
    if "Bahnschrift" not in fams:
        fid = QFontDatabase.addApplicationFont("C:/Windows/Fonts/bahnschrift.ttf")
        fam = (QFontDatabase.applicationFontFamilies(fid) or ["Segoe UI"])[0]
    else:
        fam = "Bahnschrift"
    f = QFont(fam)
    f.setPixelSize(px)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def wordmark(height: int = 128, dark_bg: bool = True) -> QImage:
    """ไอคอน + 'Logiq' + 'CONTROL LAB' บนพื้นโปร่งใส."""
    w = int(height * 3.6)
    img = QImage(w, height, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.drawImage(QRectF(0, 0, height, height), icon_image(height))
    x = height * 1.10
    p.setFont(brand_font(int(height * 0.62), QFont.Bold))
    p.setPen(QColor("#F2F5F8" if dark_bg else INK))
    p.drawText(QPointF(x, height * 0.64), "Logiq")
    p.setFont(brand_font(int(height * 0.17), QFont.DemiBold, height * 0.03))
    p.setPen(QColor(ORANGE))
    p.drawText(QPointF(x + height * 0.03, height * 0.90), "CONTROL LAB")
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QBuffer.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def main() -> int:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)  # noqa: F841
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    icon_image().save(str(assets / "icon.png"))
    wordmark(128, True).save(str(assets / "logo.png"))
    wordmark(128, False).save(str(assets / "logo_light.png"))
    from PIL import Image
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    frames = [Image.open(io.BytesIO(png_bytes(icon_image(s)))) for s in sizes]
    frames[-1].save(assets / "icon.ico", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    site = ROOT / "site"
    if site.is_dir():
        icon_image(64).save(str(site / "favicon.png"))
    print("assets/icon.png, icon.ico, logo.png, logo_light.png" + (", site/favicon.png" if site.is_dir() else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
