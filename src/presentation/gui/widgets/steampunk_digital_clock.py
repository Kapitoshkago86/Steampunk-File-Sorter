# -*- coding: utf-8 -*-
"""
Модуль: steampunk_digital_clock.py
Слой: presentation.gui.widgets
Назначение: Общий рендерер приборных панелей и цифровых 7-сегментных часов
           в стиле стимпанк (латунно-медный корпус, утопленное дымчатое стекло,
           наклонные светящиеся 7-сегментные цифры с фантомной сеткой «88»).
Зависимости: PyQt6, theme, steampunk_icons, steampunk_chrome
"""

from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_chrome import draw_brass_rivet
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw, draw_victorian_corners

# Маска 7 сегментов: a(верх), b(верх-право), c(низ-право), d(низ), e(низ-лево), f(верх-лево), g(середина)
_SEG_MAP = {
    "0": (True, True, True, True, True, True, False),
    "1": (False, True, True, False, False, False, False),
    "2": (True, True, False, True, True, False, True),
    "3": (True, True, True, True, False, False, True),
    "4": (False, True, True, False, False, True, True),
    "5": (True, False, True, True, False, True, True),
    "6": (True, False, True, True, True, True, True),
    "7": (True, True, True, False, False, False, False),
    "8": (True, True, True, True, True, True, True),
    "9": (True, True, True, True, False, True, True),
    "-": (False, False, False, False, False, False, True),
    " ": (False, False, False, False, False, False, False),
}


def draw_steampunk_instrument_panel(
    p: QPainter,
    w: float,
    h: float,
    title: str,
    accent: Optional[QColor] = None,
) -> None:
    """Рисует латунно-махагоновый приборный корпус с клёпаной шильдой заголовка."""
    acc = accent or C.BR_BASE
    outer = QRectF(1.0, 1.0, max(2.0, w - 2.0), max(2.0, h - 2.0))
    outer_path = QPainterPath()
    outer_path.addRoundedRect(outer, 6.0, 6.0)

    # Глубокий махагоново-чугунный корпус
    bg = QLinearGradient(0, 0, 0, h)
    bg.setColorAt(0.00, QColor("#221307"))
    bg.setColorAt(0.35, QColor("#170c04"))
    bg.setColorAt(0.80, QColor("#120903"))
    bg.setColorAt(1.00, QColor("#0a0501"))
    p.fillPath(outer_path, QBrush(bg))

    # Тонкая фактура брашированного металла + внутреннее затенение по краям
    p.save()
    p.setClipPath(outer_path)
    p.setPen(QPen(QColor(215, 160, 72, 10), 0.6))
    for y in range(4, int(h), 4):
        p.drawLine(QPointF(3.0, float(y)), QPointF(w - 3.0, float(y)))
    top_glow = QLinearGradient(0, 0, 0, 22.0)
    top_glow.setColorAt(0.0, QColor(255, 204, 105, 28))
    top_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.fillRect(QRectF(0, 0, w, 22.0), QBrush(top_glow))
    p.restore()

    # Внешняя объёмная медно-латунная фаска
    frame_g = QLinearGradient(0, 0, 0, h)
    frame_g.setColorAt(0.00, QColor("#e0ac48"))
    frame_g.setColorAt(0.25, QColor("#a46e20"))
    frame_g.setColorAt(0.75, QColor("#5c380c"))
    frame_g.setColorAt(1.00, QColor("#2a1605"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(frame_g), 1.8))
    p.drawPath(outer_path)

    inner = QRectF(3.5, 3.5, max(2.0, w - 7.0), max(2.0, h - 7.0))
    p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 110), 0.9))
    p.drawRoundedRect(inner, 4.0, 4.0)
    draw_victorian_corners(p, inner, size=10.0, color=C.BR_MID, accent=acc)

    # Верхняя клёпаная латунная планка заголовка
    plate = QRectF(18.0, 3.5, max(20.0, w - 36.0), 15.5)
    pg = QLinearGradient(0, plate.top(), 0, plate.bottom())
    pg.setColorAt(0.00, QColor("#361f0a"))
    pg.setColorAt(0.45, QColor("#241305"))
    pg.setColorAt(1.00, QColor("#140a02"))
    p.setBrush(QBrush(pg))
    p.setPen(QPen(QColor("#8c5e1c"), 0.85))
    p.drawRoundedRect(plate, 3.0, 3.0)

    draw_brass_rivet(p, plate.left() + 5.5, plate.center().y(), 1.7)
    draw_brass_rivet(p, plate.right() - 5.5, plate.center().y(), 1.7)

    tf = QFont("Georgia")
    tf.setPixelSize(10)
    tf.setBold(True)
    tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
    p.setFont(tf)
    p.setPen(QPen(QColor(0, 0, 0, 175)))
    p.drawText(plate.translated(0.7, 0.8), Qt.AlignmentFlag.AlignCenter, title)
    p.setPen(QPen(C.TXT_GOLD))
    p.drawText(plate, Qt.AlignmentFlag.AlignCenter, title)

    # Четыре угловых винта со шлицом
    for sx, sy in ((8.5, 8.5), (w - 8.5, 8.5), (8.5, h - 8.5), (w - 8.5, h - 8.5)):
        draw_slotted_screw(p, sx, sy, 2.3)


def draw_digital_window(
    p: QPainter,
    rect: QRectF,
    accent: Optional[QColor] = None,
) -> None:
    """Рисует утопленное окно электронных стимпанк-часов в медной оправе."""
    acc = accent or C.BR_BASE
    bezel = rect.adjusted(-1.5, -1.5, 1.5, 1.5)
    bg_bezel = QLinearGradient(0, bezel.top(), 0, bezel.bottom())
    bg_bezel.setColorAt(0.0, QColor("#3a1e08"))
    bg_bezel.setColorAt(0.5, QColor("#9a6522"))
    bg_bezel.setColorAt(1.0, QColor("#e0aa46"))
    p.setBrush(QBrush(bg_bezel))
    p.setPen(QPen(QColor("#1a0c03"), 0.9))
    p.drawRoundedRect(bezel, 4.5, 4.5)

    # Тёмное дымчатое стекло дисплея
    glass_g = QLinearGradient(0, rect.top(), 0, rect.bottom())
    glass_g.setColorAt(0.00, QColor("#060402"))
    glass_g.setColorAt(0.45, QColor("#100904"))
    glass_g.setColorAt(1.00, QColor("#090502"))
    p.setBrush(QBrush(glass_g))
    p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 85), 0.8))
    p.drawRoundedRect(rect, 3.2, 3.2)

    # Едва заметная латунная сетка и падающая сверху внутренняя тень рамки
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), 2.5, 2.5)
    p.setClipPath(clip)

    sh_top = QLinearGradient(0, rect.top(), 0, rect.top() + 7.0)
    sh_top.setColorAt(0.0, QColor(0, 0, 0, 170))
    sh_top.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.fillRect(QRectF(rect.left(), rect.top(), rect.width(), 7.0), QBrush(sh_top))

    p.setPen(QPen(QColor(180, 120, 42, 14), 0.6))
    y = rect.top() + 3.0
    while y < rect.bottom() - 2.0:
        p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        y += 3.0
    p.restore()


def draw_glass_sheen(p: QPainter, rect: QRectF) -> None:
    """Наносит лёгкий оптический блик стекла поверх цифр табло."""
    sheen = QLinearGradient(rect.left(), rect.top(), rect.left() + rect.width() * 0.35, rect.bottom() * 0.72)
    sheen.setColorAt(0.00, QColor(255, 244, 214, 34))
    sheen.setColorAt(0.55, QColor(255, 240, 200, 10))
    sheen.setColorAt(1.00, QColor(255, 240, 200, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(sheen))
    p.drawRoundedRect(
        QRectF(rect.left() + 1.0, rect.top() + 1.0, max(1.0, rect.width() - 2.0), max(1.0, rect.height() * 0.44)),
        2.5,
        2.5,
    )


def draw_pilot_lamp(p: QPainter, cx: float, cy: float, r: float, color: QColor, lit: bool = True) -> None:
    """Рисует миниатюрный латунный контрольный глазок-индикатор."""
    ring = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.3), r * 1.4)
    ring.setColorAt(0.0, QColor("#f4d06a"))
    ring.setColorAt(0.6, QColor("#8e5e18"))
    ring.setColorAt(1.0, QColor("#2a1604"))
    p.setBrush(QBrush(ring))
    p.setPen(QPen(QColor("#140902"), 0.7))
    p.drawEllipse(QPointF(cx, cy), r + 1.4, r + 1.4)

    if lit:
        halo = QRadialGradient(QPointF(cx, cy), r * 2.4)
        c0 = QColor(color)
        c0.setAlpha(95)
        c1 = QColor(color)
        c1.setAlpha(0)
        halo.setColorAt(0.0, c0)
        halo.setColorAt(1.0, c1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(cx, cy), r * 2.4, r * 2.4)

        jg = QRadialGradient(QPointF(cx - r * 0.25, cy - r * 0.25), r * 1.2)
        jg.setColorAt(0.0, QColor("#fff7dc"))
        jg.setColorAt(0.45, color.lighter(120))
        jg.setColorAt(1.0, color.darker(150))
    else:
        jg = QRadialGradient(QPointF(cx - r * 0.25, cy - r * 0.25), r * 1.2)
        jg.setColorAt(0.0, QColor("#4d3318"))
        jg.setColorAt(1.0, QColor("#180d04"))

    p.setBrush(QBrush(jg))
    p.setPen(QPen(QColor("#1d0d04"), 0.6))
    p.drawEllipse(QPointF(cx, cy), r, r)


def _segment_polygon(
    idx: int,
    x: float,
    y: float,
    dw: float,
    dh: float,
    t: float,
    slant: float,
) -> QPolygonF:
    """Строит геометрию одного скошенного 7-сегментного штриха (0..6 -> a..g)."""
    g = max(0.7, t * 0.28)
    half_h = dh * 0.5
    ht = t * 0.5

    def pt(px: float, py: float) -> QPointF:
        # Лёгкий классический наклон цифровых часов (~6°)
        lean = (1.0 - (py - y) / max(1.0, dh)) * slant
        return QPointF(px + lean, py)

    if idx == 0:  # верх (a)
        pts = [(x + g, y + ht), (x + g + ht, y), (x + dw - g - ht, y), (x + dw - g, y + ht), (x + dw - g - ht, y + t), (x + g + ht, y + t)]
    elif idx == 3:  # низ (d)
        pts = [(x + g, y + dh - ht), (x + g + ht, y + dh - t), (x + dw - g - ht, y + dh - t), (x + dw - g, y + dh - ht), (x + dw - g - ht, y + dh), (x + g + ht, y + dh)]
    elif idx == 6:  # середина (g)
        my = y + half_h
        pts = [(x + g + ht * 0.5, my), (x + g + t * 0.75, my - ht), (x + dw - g - t * 0.75, my - ht), (x + dw - g - ht * 0.5, my), (x + dw - g - t * 0.75, my + ht), (x + g + t * 0.75, my + ht)]
    elif idx == 5:  # верх-лево (f)
        pts = [(x + ht, y + g), (x + t, y + g + ht), (x + t, y + half_h - g - ht * 0.4), (x + ht, y + half_h - g * 0.4), (x, y + half_h - g - ht * 0.4), (x, y + g + ht)]
    elif idx == 4:  # низ-лево (e)
        pts = [(x + ht, y + half_h + g * 0.4), (x + t, y + half_h + g + ht * 0.4), (x + t, y + dh - g - ht), (x + ht, y + dh - g), (x, y + dh - g - ht), (x, y + half_h + g + ht * 0.4)]
    elif idx == 1:  # верх-право (b)
        pts = [(x + dw - ht, y + g), (x + dw, y + g + ht), (x + dw, y + half_h - g - ht * 0.4), (x + dw - ht, y + half_h - g * 0.4), (x + dw - t, y + half_h - g - ht * 0.4), (x + dw - t, y + g + ht)]
    else:  # низ-право (c)
        pts = [(x + dw - ht, y + half_h + g * 0.4), (x + dw, y + half_h + g + ht * 0.4), (x + dw, y + dh - g - ht), (x + dw - ht, y + dh - g), (x + dw - t, y + dh - g - ht), (x + dw - t, y + half_h + g + ht * 0.4)]

    return QPolygonF([pt(px, py) for px, py in pts])


def _draw_percent_glyph(p: QPainter, x: float, y: float, w: float, h: float, active_color: QColor, slant: float) -> None:
    """Рисует геометрический знак «%» в единой стилистике с 7-сегментными цифрами."""
    r = max(1.6, min(w, h) * 0.145)
    c1 = QPointF(x + w * 0.28 + slant * 0.8, y + h * 0.24)
    c2 = QPointF(x + w * 0.72 + slant * 0.2, y + h * 0.76)

    glow = QColor(active_color)
    glow.setAlpha(75)
    p.setPen(QPen(glow, max(2.2, r * 1.4), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(x + w * 0.76 + slant, y + h * 0.14), QPointF(x + w * 0.20, y + h * 0.86))
    p.setPen(QPen(active_color.lighter(115), max(1.2, r * 0.75), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(x + w * 0.76 + slant, y + h * 0.14), QPointF(x + w * 0.20, y + h * 0.86))

    for center in (c1, c2):
        p.setPen(QPen(glow, max(1.8, r * 0.7)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(center, r, r)
        p.setPen(QPen(active_color.lighter(120), max(1.0, r * 0.45)))
        p.drawEllipse(center, r, r)


def draw_seven_segment_string(
    p: QPainter,
    rect: QRectF,
    text: str,
    active_color: QColor,
    *,
    ghost_color: Optional[QColor] = None,
    colon_bright: bool = True,
    draw_ghosts: bool = True,
) -> None:
    """Отрисовывает строку классических цифровых часов в 7-сегментном стиле."""
    if not text:
        return

    weights = [0.36 if ch == ":" else (0.92 if ch == "%" else 1.0) for ch in text]
    gap_weight = 0.24
    total_units = sum(weights) + gap_weight * max(0, len(text) - 1)
    pad_x = max(5.0, rect.width() * 0.045)
    pad_y = max(3.5, rect.height() * 0.15)
    avail_w = max(12.0, rect.width() - pad_x * 2.0)
    dh = max(10.0, rect.height() - pad_y * 2.0)
    unit_w = min(avail_w / max(1.0, total_units), dh * 0.64)

    rendered_w = unit_w * total_units
    cur_x = rect.left() + (rect.width() - rendered_w) * 0.5
    top_y = rect.top() + (rect.height() - dh) * 0.5
    slant = max(1.2, dh * 0.095)
    t = max(1.6, min(unit_w * 0.20, dh * 0.125))

    ghost = ghost_color or QColor(58, 36, 14, 72)
    halo_col = QColor(active_color)
    halo_col.setAlpha(72)
    core_col = active_color.lighter(135)

    p.save()
    for idx, ch in enumerate(text):
        cw = unit_w * weights[idx]
        if ch == ":":
            dot_r = max(1.1, t * 0.56)
            mid_x = cur_x + cw * 0.5
            alpha_scale = 1.0 if colon_bright else 0.34
            dc_glow = QColor(active_color)
            dc_glow.setAlpha(int(85 * alpha_scale))
            dc_main = QColor(core_col)
            dc_main.setAlpha(int(245 * alpha_scale))
            for py in (top_y + dh * 0.32, top_y + dh * 0.68):
                cx_dot = mid_x + (1.0 - (py - top_y) / dh) * slant
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(dc_glow))
                p.drawEllipse(QPointF(cx_dot, py), dot_r * 1.9, dot_r * 1.9)
                p.setBrush(QBrush(dc_main))
                p.drawEllipse(QPointF(cx_dot, py), dot_r, dot_r)
        elif ch == "%":
            _draw_percent_glyph(p, cur_x, top_y, cw, dh, active_color, slant)
        else:
            mask = _SEG_MAP.get(ch, _SEG_MAP[" "])
            # Сначала фантомная подложка всех 7 сегментов
            if draw_ghosts:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(ghost))
                for s_idx in range(7):
                    if not mask[s_idx]:
                        p.drawPolygon(_segment_polygon(s_idx, cur_x, top_y, cw, dh, t, slant))

            # Затем светящиеся активные сегменты (мягкий ореол + яркое тело)
            for s_idx in range(7):
                if not mask[s_idx]:
                    continue
                poly = _segment_polygon(s_idx, cur_x, top_y, cw, dh, t, slant)
                p.setBrush(QBrush(halo_col))
                p.setPen(QPen(halo_col, max(1.2, t * 0.55)))
                p.drawPolygon(poly)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(core_col))
                p.drawPolygon(poly)

        cur_x += cw + unit_w * gap_weight
    p.restore()
