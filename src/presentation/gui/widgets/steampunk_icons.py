# -*- coding: utf-8 -*-
"""
Модуль: steampunk_icons.py
Слой: presentation.gui.widgets
Назначение: Векторные стимпанк-пиктограммы (QPainter) взамен плоских системных эмодзи,
            викторианские кованые уголки (филигрань) и винты со шлицом.
"""
import math
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QRadialGradient

from src.presentation.gui.theme import C


# Сопоставление символов-иконок кнопок с векторными ключами
_ICON_ALIAS = {
    "🔍": "magnifier",
    "🔎": "dedup",
    "⚙": "gear",
    "🔧": "wrench",
    "📜": "scroll",
    "⊞": "folder",
    "↗": "folder_out",
    "📂": "folder_open",
    "💿": "disk",
    "⏸": "pause",
    "▶": "play",
    "✕": "stop",
    "↩": "undo",
    "👁": "eye",
    "↻": "refresh",
    "🔄": "refresh",
    "↺": "reset",
    "⚡": "bolt",
    "✓": "check",
    "★": "star",
    "📊": "gauge",
    "i": "seal_info",
    "ℹ": "seal_info",
    "!": "seal_warn",
    "⚠": "seal_warn",
    "?": "seal_question",
    "✖": "seal_error",
}


def has_vector_icon(icon_key: str) -> bool:
    """Возвращает True, если для данного символа/ключа есть векторная стимпанк-иконка."""
    k = (icon_key or "").strip()
    return k in _ICON_ALIAS or k in _ICON_ALIAS.values()


def draw_slotted_screw(p: QPainter, cx: float, cy: float, r: float, angle_deg: float = 35.0) -> None:
    """Рисует объёмный латунный винт со шлицом и микро-тенью."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(0, 0, 0, 120)))
    p.drawEllipse(QPointF(cx + 0.7, cy + 0.9), r + 0.4, r + 0.4)

    rg = QRadialGradient(QPointF(cx - r * 0.35, cy - r * 0.35), r * 1.45)
    rg.setColorAt(0.0, QColor("#fff0a0"))
    rg.setColorAt(0.45, QColor("#c89028"))
    rg.setColorAt(0.85, QColor("#6b4410"))
    rg.setColorAt(1.0, QColor("#2a1604"))
    p.setBrush(QBrush(rg))
    p.setPen(QPen(QColor("#3a2006"), 0.7))
    p.drawEllipse(QPointF(cx, cy), r, r)

    # Шлиц винта
    rad = math.radians(angle_deg)
    dx, dy = math.cos(rad) * (r * 0.68), math.sin(rad) * (r * 0.68)
    p.setPen(QPen(QColor("#1e0e04"), max(0.8, r * 0.28), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))
    p.restore()


def draw_victorian_corners(
    p: QPainter,
    rect: QRectF,
    size: float = 14.0,
    color: QColor = C.BR_BASE,
    accent: QColor = C.BR_SHINE,
) -> None:
    """Рисует кованые викторианские уголки-филигрань по четырём углам прямоугольника."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    s = min(size, rect.width() * 0.25, rect.height() * 0.25)
    if s < 5.0:
        return

    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    corners = (
        (x0, y0, 1, 1),
        (x1, y0, -1, 1),
        (x0, y1, 1, -1),
        (x1, y1, -1, -1),
    )
    for cx, cy, sx, sy in corners:
        # Внешняя кованая дуга-уголок
        path = QPainterPath()
        path.moveTo(cx + sx * s, cy)
        path.lineTo(cx + sx * 3.0, cy)
        path.quadTo(cx, cy, cx, cy + sy * 3.0)
        path.lineTo(cx, cy + sy * s)
        p.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)

        # Внутренний филигранный завиток
        curl = QPainterPath()
        curl.moveTo(cx + sx * (s * 0.72), cy + sy * 2.5)
        curl.quadTo(cx + sx * 2.5, cy + sy * 2.5, cx + sx * 2.5, cy + sy * (s * 0.72))
        p.setPen(QPen(accent, 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(curl)

        # Декоративная капля-заклёпка в сгибе
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QPointF(cx + sx * 4.2, cy + sy * 4.2), 1.3, 1.3)
        p.setBrush(Qt.BrushStyle.NoBrush)
    p.restore()


def draw_steampunk_icon(p: QPainter, icon_key: str, cx: float, cy: float, size: float, color: QColor) -> bool:
    """
    Рисует чёткую векторную стимпанк-иконку с центром (cx, cy) и размером size.
    Возвращает True, если иконка отрисована.
    """
    name = _ICON_ALIAS.get((icon_key or "").strip(), (icon_key or "").strip())
    if not name:
        return False

    r = size * 0.44
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, max(1.3, size * 0.10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name in ("magnifier", "dedup"):
        # Латунная лупа-монокль
        lens_c = QPointF(cx - r * 0.18, cy - r * 0.18)
        lens_r = r * 0.62
        p.drawEllipse(lens_c, lens_r, lens_r)
        # Блик на линзе
        p.setPen(QPen(color.lighter(145), max(0.8, size * 0.06)))
        p.drawArc(QRectF(lens_c.x() - lens_r * 0.65, lens_c.y() - lens_r * 0.65, lens_r * 1.3, lens_r * 1.3), 120 * 16, 60 * 16)
        # Рукоять
        p.setPen(QPen(color, max(1.8, size * 0.14), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(lens_c.x() + lens_r * 0.72, lens_c.y() + lens_r * 0.72), QPointF(cx + r * 0.92, cy + r * 0.92))
        if name == "dedup":
            # Вторая сдвоенная точка-дубль внутри линзы
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(color))
            p.drawEllipse(QPointF(lens_c.x() - 1.6, lens_c.y()), 1.4, 1.4)
            p.drawEllipse(QPointF(lens_c.x() + 1.8, lens_c.y()), 1.4, 1.4)
    elif name == "gear":
        # Шестерёнка с 8 зубьями
        p.drawEllipse(QPointF(cx, cy), r * 0.56, r * 0.56)
        p.drawEllipse(QPointF(cx, cy), r * 0.22, r * 0.22)
        for i in range(8):
            a = math.radians(i * 45.0)
            p.drawLine(
                QPointF(cx + math.cos(a) * r * 0.58, cy + math.sin(a) * r * 0.58),
                QPointF(cx + math.cos(a) * r * 0.95, cy + math.sin(a) * r * 0.95),
            )
    elif name == "wrench":
        # Разводной ключ по диагонали
        p.drawLine(QPointF(cx - r * 0.72, cy + r * 0.72), QPointF(cx + r * 0.35, cy - r * 0.35))
        p.drawArc(QRectF(cx + r * 0.12, cy - r * 0.92, r * 0.85, r * 0.85), 40 * 16, 260 * 16)
        p.drawEllipse(QPointF(cx - r * 0.72, cy + r * 0.72), r * 0.20, r * 0.20)
    elif name == "scroll":
        # Пергаментный свиток
        p.drawRoundedRect(QRectF(cx - r * 0.65, cy - r * 0.78, r * 1.3, r * 1.56), 2, 2)
        p.drawLine(QPointF(cx - r * 0.38, cy - r * 0.30), QPointF(cx + r * 0.38, cy - r * 0.30))
        p.drawLine(QPointF(cx - r * 0.38, cy + r * 0.05), QPointF(cx + r * 0.38, cy + r * 0.05))
        p.drawLine(QPointF(cx - r * 0.38, cy + r * 0.40), QPointF(cx + r * 0.18, cy + r * 0.40))
    elif name in ("folder", "folder_out", "folder_open"):
        # Латунная папка-архив
        path = QPainterPath()
        path.moveTo(cx - r * 0.85, cy - r * 0.55)
        path.lineTo(cx - r * 0.25, cy - r * 0.55)
        path.lineTo(cx - r * 0.05, cy - r * 0.32)
        path.lineTo(cx + r * 0.85, cy - r * 0.32)
        path.lineTo(cx + r * 0.85, cy + r * 0.65)
        path.lineTo(cx - r * 0.85, cy + r * 0.65)
        path.closeSubpath()
        p.drawPath(path)
        if name == "folder_out":
            p.drawLine(QPointF(cx - r * 0.15, cy + r * 0.32), QPointF(cx + r * 0.38, cy - r * 0.05))
    elif name == "disk":
        # Медный накопитель / диск
        p.drawEllipse(QPointF(cx, cy), r * 0.85, r * 0.85)
        p.drawEllipse(QPointF(cx, cy), r * 0.26, r * 0.26)
        p.setPen(QPen(color.lighter(135), max(0.8, size * 0.06)))
        p.drawArc(QRectF(cx - r * 0.58, cy - r * 0.58, r * 1.16, r * 1.16), 30 * 16, 85 * 16)
    elif name == "pause":
        p.setBrush(QBrush(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(cx - r * 0.55, cy - r * 0.7, r * 0.36, r * 1.4), 1, 1)
        p.drawRoundedRect(QRectF(cx + r * 0.19, cy - r * 0.7, r * 0.36, r * 1.4), 1, 1)
    elif name == "play":
        tri = QPainterPath()
        tri.moveTo(cx - r * 0.45, cy - r * 0.72)
        tri.lineTo(cx + r * 0.72, cy)
        tri.lineTo(cx - r * 0.45, cy + r * 0.72)
        tri.closeSubpath()
        p.setBrush(QBrush(color))
        p.drawPath(tri)
    elif name == "stop":
        p.drawLine(QPointF(cx - r * 0.65, cy - r * 0.65), QPointF(cx + r * 0.65, cy + r * 0.65))
        p.drawLine(QPointF(cx + r * 0.65, cy - r * 0.65), QPointF(cx - r * 0.65, cy + r * 0.65))
    elif name == "undo":
        p.drawArc(QRectF(cx - r * 0.65, cy - r * 0.45, r * 1.3, r * 1.1), -60 * 16, 210 * 16)
        p.drawLine(QPointF(cx - r * 0.68, cy - r * 0.15), QPointF(cx - r * 0.35, cy - r * 0.52))
        p.drawLine(QPointF(cx - r * 0.68, cy - r * 0.15), QPointF(cx - r * 0.28, cy + r * 0.05))
    elif name == "eye":
        eye = QPainterPath()
        eye.moveTo(cx - r * 0.9, cy)
        eye.quadTo(cx, cy - r * 0.85, cx + r * 0.9, cy)
        eye.quadTo(cx, cy + r * 0.85, cx - r * 0.9, cy)
        p.drawPath(eye)
        p.drawEllipse(QPointF(cx, cy), r * 0.32, r * 0.32)
    elif name == "refresh":
        # Две симметричные встречные дуги с заполненными треугольными наконечниками
        arc_r = r * 0.78
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
        p.drawArc(arc_rect, 25 * 16, 135 * 16)
        p.drawArc(arc_rect, 205 * 16, 135 * 16)
        p.setBrush(QBrush(color))
        # Наконечник верхней дуги (справа, угол 25 deg -> касательная вниз-вправо)
        a1 = math.radians(25.0)
        tip1 = QPointF(cx + math.cos(a1) * arc_r, cy - math.sin(a1) * arc_r)
        tri1 = QPainterPath()
        tri1.moveTo(tip1.x() + r * 0.22, tip1.y() + r * 0.14)
        tri1.lineTo(tip1.x() - r * 0.08, tip1.y() - r * 0.28)
        tri1.lineTo(tip1.x() - r * 0.34, tip1.y() + r * 0.12)
        tri1.closeSubpath()
        p.drawPath(tri1)
        # Наконечник нижней дуги (слева, угол 205 deg -> касательная вверх-влево)
        a2 = math.radians(205.0)
        tip2 = QPointF(cx + math.cos(a2) * arc_r, cy - math.sin(a2) * arc_r)
        tri2 = QPainterPath()
        tri2.moveTo(tip2.x() - r * 0.22, tip2.y() - r * 0.14)
        tri2.lineTo(tip2.x() + r * 0.08, tip2.y() + r * 0.28)
        tri2.lineTo(tip2.x() + r * 0.34, tip2.y() - r * 0.12)
        tri2.closeSubpath()
        p.drawPath(tri2)
    elif name == "reset":
        # Круговая стрелка возврата против часовой стрелки с осью в центре
        arc_r = r * 0.78
        p.drawArc(QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0), -35 * 16, 250 * 16)
        a = math.radians(215.0)
        tip = QPointF(cx + math.cos(a) * arc_r, cy - math.sin(a) * arc_r)
        p.setBrush(QBrush(color))
        tri = QPainterPath()
        tri.moveTo(tip.x() - r * 0.10, tip.y() + r * 0.30)
        tri.lineTo(tip.x() - r * 0.28, tip.y() - r * 0.22)
        tri.lineTo(tip.x() + r * 0.26, tip.y() - r * 0.04)
        tri.closeSubpath()
        p.drawPath(tri)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r * 0.18, r * 0.18)
    elif name == "bolt":
        # Стимпанк-молния / турбо-импульс
        bolt = QPainterPath()
        bolt.moveTo(cx + r * 0.15, cy - r * 0.92)
        bolt.lineTo(cx - r * 0.62, cy + r * 0.06)
        bolt.lineTo(cx - r * 0.04, cy + r * 0.06)
        bolt.lineTo(cx - r * 0.18, cy + r * 0.92)
        bolt.lineTo(cx + r * 0.62, cy - r * 0.08)
        bolt.lineTo(cx + r * 0.04, cy - r * 0.08)
        bolt.closeSubpath()
        p.setBrush(QBrush(color))
        p.drawPath(bolt)
    elif name == "check":
        # Чёткая галочка подтверждения
        p.setPen(QPen(color, max(1.8, size * 0.15), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chk = QPainterPath()
        chk.moveTo(cx - r * 0.68, cy + r * 0.04)
        chk.lineTo(cx - r * 0.16, cy + r * 0.58)
        chk.lineTo(cx + r * 0.74, cy - r * 0.52)
        p.drawPath(chk)
    elif name == "star":
        # 5-конечная латунная звезда
        star = QPainterPath()
        for i in range(10):
            ang = math.radians(-90.0 + i * 36.0)
            rad = r * (0.92 if i % 2 == 0 else 0.40)
            pt = QPointF(cx + math.cos(ang) * rad, cy + math.sin(ang) * rad)
            if i == 0:
                star.moveTo(pt)
            else:
                star.lineTo(pt)
        star.closeSubpath()
        p.setBrush(QBrush(color))
        p.drawPath(star)
    elif name == "gauge":
        p.drawArc(QRectF(cx - r * 0.85, cy - r * 0.75, r * 1.7, r * 1.7), 0, 180 * 16)
        p.drawLine(QPointF(cx, cy + r * 0.25), QPointF(cx + r * 0.48, cy - r * 0.45))
        p.setBrush(QBrush(color))
        p.drawEllipse(QPointF(cx, cy + r * 0.25), r * 0.16, r * 0.16)
    else:
        p.restore()
        return False

    p.restore()
    return True
