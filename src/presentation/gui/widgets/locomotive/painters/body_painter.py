# -*- coding: utf-8 -*-
"""
Отрисовка корпуса паровоза: рама, кабина машиниста, тендер с топкой,
котёл с заклёпками и обручами, купола, колокол, свисток, манометры,
balloon-stack труба и путеочиститель.
Статическая часть рисуется в кэш QPixmap; живые детали (огонь, колокол,
стрелки манометров) рисуются поверх каждый кадр.
Слой: presentation.gui.widgets.locomotive.painters
"""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from src.presentation.gui.widgets.locomotive.config import Colors, TrainGeometry
from src.presentation.gui.widgets.locomotive.kinematics import LocomotiveState


def draw_static_hull(painter: QPainter, x: float, y: float) -> None:
    """Рисует статичные элементы корпуса (рама, кабина, тендер, котёл, купола, труба, отвал)."""
    _draw_running_board(painter, x, y)
    _draw_cab(painter, x, y)
    _draw_tender_hull(painter, x, y)
    _draw_boiler(painter, x, y)
    _draw_top_fittings_static(painter, x, y)
    _draw_chimney(painter, x, y)
    _draw_cowcatcher(painter, x, y)


def draw_dynamic_body_details(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует живые элементы корпуса: тёплый отсвет в кабине, пламя топки, качающийся колокол и стрелки манометров."""
    _draw_cab_interior_glow(painter, state, x, y)
    _draw_firebox_flame(painter, state, x, y)
    _draw_swinging_bell(painter, state, x, y)
    _draw_gauge_needles(painter, state, x, y)


def _draw_running_board(painter: QPainter, x: float, y: float) -> None:
    bx = x + TrainGeometry.BOILER_X_OFFSET
    frame_y = y + 88
    frame_w = TrainGeometry.BOILER_WIDTH + 30

    fg = QLinearGradient(bx, frame_y, bx, frame_y + 8)
    fg.setColorAt(0.0, Colors.WD_BASE)
    fg.setColorAt(0.5, Colors.WD_MID)
    fg.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(fg))
    painter.setPen(QPen(Colors.WD_DARK, 2))
    painter.drawRect(QRectF(bx - 10, frame_y, frame_w, 8))

    # Золотой кант рамы
    painter.setPen(QPen(Colors.BR_BASE, 1.5))
    painter.drawLine(QPointF(bx - 10, frame_y), QPointF(bx - 10 + frame_w, frame_y))
    painter.drawLine(QPointF(bx - 10, frame_y + 8), QPointF(bx - 10 + frame_w, frame_y + 8))


def _draw_cab(painter: QPainter, x: float, y: float) -> None:
    cx, cw, ch = x, TrainGeometry.CAB_WIDTH, TrainGeometry.CAB_HEIGHT

    # Основная стена кабины (красное дерево)
    body_g = QLinearGradient(cx, y, cx + cw, y)
    body_g.setColorAt(0.00, Colors.WD_DARK)
    body_g.setColorAt(0.12, Colors.WD_MID)
    body_g.setColorAt(0.50, Colors.WD_BASE)
    body_g.setColorAt(0.88, Colors.WD_MID)
    body_g.setColorAt(1.00, Colors.WD_DARK)
    painter.setBrush(QBrush(body_g))
    painter.setPen(QPen(Colors.WD_DEEP, 2.5))
    painter.drawRect(QRectF(cx, y, cw, ch))

    # Горизонтальные линии зёрен дерева
    painter.setPen(QPen(QColor(30, 12, 4, 25), 0.7))
    for gy in range(int(y) + 3, int(y + ch), 5):
        painter.drawLine(QPointF(cx + 1, gy), QPointF(cx + cw - 1, gy))

    # Кровля с широким карнизом
    ovh = 6
    roof_h = 11
    roof_g = QLinearGradient(cx - ovh, y - roof_h, cx - ovh, y)
    roof_g.setColorAt(0.0, Colors.BR_BASE)
    roof_g.setColorAt(0.5, Colors.BR_MID)
    roof_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(roof_g))
    painter.setPen(QPen(Colors.BR_DARK, 2))
    painter.drawRect(QRectF(cx - ovh, y - roof_h, cw + ovh * 2, roof_h))

    painter.setPen(QPen(Colors.BR_SHINE, 2.5))
    painter.drawLine(QPointF(cx - ovh, y - roof_h), QPointF(cx + cw + ovh, y - roof_h))
    painter.setPen(QPen(Colors.BR_LIGHT, 1.2))
    painter.drawLine(QPointF(cx - ovh, y - roof_h + 1), QPointF(cx + cw + ovh, y - roof_h + 1))
    painter.setPen(QPen(Colors.BR_BASE, 2))
    painter.drawLine(QPointF(cx - ovh, y), QPointF(cx + cw + ovh, y))

    # Золотой кант и переплёты кабины
    painter.setPen(QPen(Colors.BR_BASE, 2.2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(QRectF(cx + 1, y + 1, cw - 2, ch - 2))

    painter.setPen(QPen(Colors.BR_MID, 2))
    painter.drawLine(QPointF(cx + cw / 2, y + 2), QPointF(cx + cw / 2, y + ch - 2))

    for band_off in (8, 36, 63):
        painter.setPen(QPen(Colors.BR_BASE, 1.8))
        painter.drawLine(QPointF(cx + 2, y + band_off), QPointF(cx + cw - 2, y + band_off))

    # Окна (2 шт., с отражением)
    ww, wh = 22, 24
    for wx in (cx + 4, cx + 33):
        wy = y + 10
        win_g = QLinearGradient(wx, wy, wx, wy + wh)
        win_g.setColorAt(0.0, QColor(155, 200, 240, 165))
        win_g.setColorAt(0.5, QColor(110, 155, 205, 175))
        win_g.setColorAt(1.0, QColor(80, 125, 180, 185))
        painter.setBrush(QBrush(win_g))
        painter.setPen(QPen(Colors.BR_BASE, 2.5))
        painter.drawRect(QRectF(wx, wy, ww, wh))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 35)))
        painter.drawRect(QRectF(wx + 2, wy + 2, ww // 2 - 2, 5))

        painter.setPen(QPen(Colors.BR_MID, 1.5))
        painter.drawLine(QPointF(wx + ww / 2, wy + 2), QPointF(wx + ww / 2, wy + wh - 2))
        painter.drawLine(QPointF(wx + 2, wy + wh / 2), QPointF(wx + ww - 2, wy + wh / 2))

    # Декоративные панели с розеттами (под окнами)
    for px in (cx + 4, cx + 33):
        pr = QRectF(px, y + 38, 22, 22)
        pg = QLinearGradient(px, y + 38, px, y + 60)
        pg.setColorAt(0.0, QColor("#3a1a08"))
        pg.setColorAt(1.0, QColor("#210f04"))
        painter.setBrush(QBrush(pg))
        painter.setPen(QPen(Colors.BR_BASE, 1.5))
        painter.drawRect(pr)

        rc = QPointF(px + 11, y + 49)
        painter.setPen(QPen(Colors.BR_BASE, 0.8))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(rc, 9, 9)

        mg = QRadialGradient(rc - QPointF(2, 2), 7)
        mg.setColorAt(0.0, Colors.BR_SHINE)
        mg.setColorAt(0.5, Colors.BR_BASE)
        mg.setColorAt(1.0, Colors.BR_DARK)
        painter.setBrush(QBrush(mg))
        painter.setPen(QPen(Colors.BR_SHADOW, 1))
        painter.drawEllipse(rc, 7, 7)

        painter.setPen(QPen(Colors.BR_MID, 0.8))
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            painter.drawLine(
                QPointF(rc.x() + 2.5 * math.cos(rad), rc.y() + 2.5 * math.sin(rad)),
                QPointF(rc.x() + 6.0 * math.cos(rad), rc.y() + 6.0 * math.sin(rad)),
            )
        painter.setBrush(QBrush(Colors.BR_LIGHT))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(rc, 2, 2)

    # Нижняя дверь кабины
    dr = QRectF(cx + 2, y + 63, cw - 4, ch - 63)
    dg = QLinearGradient(cx + 2, y + 63, cx + 2, y + ch)
    dg.setColorAt(0.0, QColor("#3a1a08"))
    dg.setColorAt(0.5, QColor("#261008"))
    dg.setColorAt(1.0, QColor("#180a04"))
    painter.setBrush(QBrush(dg))
    painter.setPen(QPen(Colors.WD_DEEP, 2))
    painter.drawRect(dr)

    painter.setPen(QPen(Colors.BR_BASE, 1.5))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(QRectF(cx + 4, y + 65, cw - 8, ch - 68))

    # Ручка двери
    hg = QRadialGradient(QPointF(cx + cw - 10, y + 74), 4)
    hg.setColorAt(0.0, Colors.BR_SHINE)
    hg.setColorAt(1.0, Colors.BR_BASE)
    painter.setBrush(QBrush(hg))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(cx + cw - 10, y + 74), 3.5, 3.5)

    # Ступеньки
    for i, sy in enumerate((y + ch - 8, y + ch - 18, y + ch - 28)):
        sw = 14 - i * 2
        step_g = QLinearGradient(cx - 3, sy - 1.5, cx - 3, sy + 1.5)
        step_g.setColorAt(0.0, Colors.FE_MID)
        step_g.setColorAt(1.0, Colors.FE_DARK)
        painter.setBrush(QBrush(step_g))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawRoundedRect(QRectF(cx - 3, sy - 1.5, sw, 3), 1, 1)

    # Номерная табличка "427"
    num_r = QRectF(cx + 8, y + ch - 14, 44, 12)
    ng = QLinearGradient(cx + 8, y + ch - 14, cx + 8, y + ch - 2)
    ng.setColorAt(0.0, Colors.BR_MID)
    ng.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(ng))
    painter.setPen(QPen(Colors.BR_BASE, 1.5))
    painter.drawRect(num_r)
    painter.setPen(QPen(Colors.BR_SHINE, 1))
    painter.setFont(QFont("Georgia", 7, QFont.Weight.Bold))
    painter.drawText(num_r, Qt.AlignmentFlag.AlignCenter, "427")


def _draw_cab_interior_glow(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Тёплый отблеск из топки внутри кабины сквозь оба окна (погашен в COLD)."""
    if state.fire_intensity <= 0.02:
        return
    f = max(0.0, min(1.0, state.fire_intensity))
    # Правое окно (ближе к топке) светится ярче, левое — мягким отражением
    for wx, mult in ((x + 33, 1.0), (x + 4, 0.45)):
        wy, ww, wh = y + 10, 22, 24
        glow_alpha = max(0, min(255, int(95 * f * mult)))
        wg = QRadialGradient(QPointF(wx + ww * 0.72, wy + wh * 0.85), 20)
        wg.setColorAt(0.0, QColor(255, 195, 95, glow_alpha))
        wg.setColorAt(0.55, QColor(255, 125, 35, int(glow_alpha * 0.55)))
        wg.setColorAt(1.0, QColor(220, 70, 15, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(wg))
        painter.drawRect(QRectF(wx + 2, wy + 2, ww - 4, wh - 4))


def _draw_tender_hull(painter: QPainter, x: float, y: float) -> None:
    cx = x + TrainGeometry.TENDER_X_OFFSET
    tw, th = TrainGeometry.TENDER_WIDTH, TrainGeometry.CAB_HEIGHT

    tg = QLinearGradient(cx, y + 6, cx + tw, y + 6)
    tg.setColorAt(0.0, Colors.WD_DARK)
    tg.setColorAt(0.2, Colors.WD_MID)
    tg.setColorAt(0.8, Colors.WD_MID)
    tg.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(tg))
    painter.setPen(QPen(Colors.WD_DEEP, 2.8))
    painter.drawRoundedRect(QRectF(cx, y + 6, tw, th - 6), 8, 8)

    for band_y_off in (6, 30, 58, 78):
        painter.setPen(QPen(Colors.BR_BASE, 2.5))
        painter.drawLine(QPointF(cx + 3, y + band_y_off), QPointF(cx + tw - 3, y + band_y_off))

    painter.setPen(QPen(Colors.BR_MID, 1.8))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(cx + 2, y + 7, tw - 4, th - 9), 6, 6)

    # Заклёпки
    painter.setPen(Qt.PenStyle.NoPen)
    for ri in range(3):
        for rj in range(6):
            rvx = cx + 9 + ri * 14
            rvy = y + 14 + rj * 11
            rvg = QRadialGradient(QPointF(rvx, rvy), 2.5)
            rvg.setColorAt(0.0, Colors.BR_SHINE)
            rvg.setColorAt(0.6, Colors.BR_BASE)
            rvg.setColorAt(1.0, Colors.BR_DARK)
            painter.setBrush(QBrush(rvg))
            painter.drawEllipse(QPointF(rvx, rvy), 2, 2)


def _draw_firebox_flame(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    cx = x + TrainGeometry.TENDER_X_OFFSET
    fire_rect = QRectF(cx + 10, y + 34, 28, 26)
    f = max(0.0, min(1.0, state.fire_intensity))

    # Холодная тёмная топка (база)
    cold_g = QLinearGradient(fire_rect.left(), fire_rect.top(), fire_rect.left(), fire_rect.bottom())
    cold_g.setColorAt(0.0, QColor("#180c06"))
    cold_g.setColorAt(1.0, QColor("#0d0603"))
    painter.setBrush(QBrush(cold_g))
    painter.setPen(QPen(Colors.WD_DEEP, 2))
    painter.drawRoundedRect(fire_rect, 6, 6)

    if f > 0.02:
        # Внешний ореол жара вокруг дверцы топки
        halo_alpha = max(0, min(255, int(68 * f)))
        halo = QRadialGradient(fire_rect.center(), 24)
        halo.setColorAt(0.0, QColor(255, 145, 40, halo_alpha))
        halo.setColorAt(1.0, QColor(255, 80, 10, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(fire_rect.center(), 24, 20)

        # Раскалённые угли и сердце пламени
        g_col = max(0, min(255, int(245 * f)))
        a_core = max(0, min(255, int(245 * f)))
        a_mid = max(0, min(255, int(220 * f)))
        a_edge = max(0, min(255, int(190 * f)))
        fire_g = QRadialGradient(
            QPointF(fire_rect.center().x(), fire_rect.bottom() - 7),
            19,
        )
        fire_g.setColorAt(0.0, QColor(255, g_col, min(255, int(170 * f)), a_core))
        fire_g.setColorAt(0.45, QColor(255, max(0, min(255, int(155 * f))), 35, a_mid))
        fire_g.setColorAt(1.0, QColor(195, 45, 10, a_edge))
        painter.setBrush(QBrush(fire_g))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(fire_rect.adjusted(1, 1, -1, -1), 5, 5)

        # Живые языки пламени, танцующие в такт времени
        if f > 0.25:
            t = state.elapsed_time
            painter.setBrush(QBrush(QColor(255, 235, 130, max(0, min(255, int(165 * f))))))
            for i in range(3):
                fx = fire_rect.left() + 7 + i * 7
                sway = math.sin(t * (9.0 + i * 2.3) + i) * 2.2
                fh = (8.0 + 5.0 * math.sin(t * (11.5 + i * 1.7) + i * 2.0)) * f
                flame = QPainterPath()
                flame.moveTo(fx - 3.2, fire_rect.bottom() - 2)
                flame.quadTo(fx + sway, fire_rect.bottom() - 2 - fh, fx + 3.2, fire_rect.bottom() - 2)
                flame.closeSubpath()
                painter.drawPath(flame)

    # Чугунная решётка топки
    painter.setPen(QPen(QColor(48, 22, 8, 210), 1.6))
    for gi in range(5):
        gx_line = fire_rect.left() + 5 + gi * 5
        painter.drawLine(QPointF(gx_line, fire_rect.top() + 3), QPointF(gx_line, fire_rect.bottom() - 3))

    # Латунная рамка дверцы и ручка
    painter.setPen(QPen(Colors.BR_MID, 1.4))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(fire_rect, 6, 6)
    hbg = QRadialGradient(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3.5)
    hbg.setColorAt(0.0, Colors.BR_SHINE)
    hbg.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(hbg))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3, 3)


def _draw_boiler(painter: QPainter, x: float, y: float) -> None:
    bx = x + TrainGeometry.BOILER_X_OFFSET
    bw, bh = TrainGeometry.BOILER_WIDTH, TrainGeometry.BOILER_HEIGHT
    boiler_rect = QRectF(bx, y + 24, bw, bh)

    bg = QLinearGradient(bx, y + 24, bx, y + 24 + bh)
    bg.setColorAt(0.00, Colors.WD_BASE)
    bg.setColorAt(0.12, Colors.WD_MID)
    bg.setColorAt(0.50, Colors.WD_DARK)
    bg.setColorAt(0.88, Colors.WD_MID)
    bg.setColorAt(1.00, Colors.WD_DARK)
    painter.setBrush(QBrush(bg))
    painter.setPen(QPen(Colors.WD_DEEP, 3.5))
    painter.drawRoundedRect(boiler_rect, 26, 26)

    painter.setPen(QPen(QColor(120, 60, 20, 40), 0.8))
    for lx in range(int(bx + 10), int(bx + bw - 10), 8):
        painter.drawLine(QPointF(lx, y + 26), QPointF(lx, y + 22 + bh))

    # Золотые обручи котла
    band_ratios = (0.06, 0.20, 0.38, 0.58, 0.76, 0.92)
    for ratio in band_ratios:
        band_x = bx + bw * ratio
        painter.setPen(QPen(Colors.BR_BASE, 5))
        painter.drawLine(QPointF(band_x, y + 27), QPointF(band_x, y + 22 + bh))
        painter.setPen(QPen(Colors.BR_SHINE, 1.5))
        painter.drawLine(QPointF(band_x - 1, y + 27), QPointF(band_x - 1, y + 22 + bh))
        painter.setPen(QPen(Colors.BR_DARK, 1))
        painter.drawLine(QPointF(band_x + 2.5, y + 27), QPointF(band_x + 2.5, y + 22 + bh))

    # Заклёпки между обручами
    painter.setPen(Qt.PenStyle.NoPen)
    for row in range(3):
        rvy = y + 32 + row * 14
        for col in range(int(bw / 9)):
            rvx = bx + 9 + col * 9
            if any(abs(rvx - (bx + bw * ratio)) < 7 for ratio in band_ratios):
                continue
            rvg = QRadialGradient(QPointF(rvx, rvy), 2.8)
            rvg.setColorAt(0.0, Colors.BR_LIGHT)
            rvg.setColorAt(0.5, Colors.BR_BASE)
            rvg.setColorAt(1.0, Colors.BR_DARK)
            painter.setBrush(QBrush(rvg))
            painter.drawEllipse(QPointF(rvx, rvy), 2.2, 2.2)

    # Задняя крышка котла
    back_rect = QRectF(bx - 6, y + 26, 8, bh - 2)
    bcg = QRadialGradient(back_rect.center(), bh / 2)
    bcg.setColorAt(0.0, Colors.WD_BASE)
    bcg.setColorAt(0.7, Colors.WD_MID)
    bcg.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(bcg))
    painter.setPen(QPen(Colors.BR_BASE, 2.5))
    painter.drawRoundedRect(back_rect, 3, 14)

    # Передняя дымовая камера (smokebox)
    smoke_box_w = 18
    sbr = QRectF(bx + bw - smoke_box_w, y + 25, smoke_box_w + 4, bh - 2)
    sbg = QLinearGradient(sbr.left(), sbr.top(), sbr.right(), sbr.top())
    sbg.setColorAt(0.0, Colors.WD_DARK)
    sbg.setColorAt(0.5, Colors.WD_DEEP)
    sbg.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(sbg))
    painter.setPen(QPen(Colors.BR_BASE, 3))
    painter.drawRoundedRect(sbr, 12, 26)

    # Передний торец котла / конус
    front_path = QPainterPath()
    front_path.moveTo(bx + bw, y + 28)
    front_path.lineTo(bx + bw + 12, y + 36)
    front_path.lineTo(bx + bw + 12, y + 71)
    front_path.lineTo(bx + bw, y + 77)
    front_path.closeSubpath()
    fcg = QLinearGradient(bx + bw, y + 36, bx + bw + 12, y + 60)
    fcg.setColorAt(0.0, Colors.WD_BASE)
    fcg.setColorAt(0.5, Colors.WD_MID)
    fcg.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(fcg))
    painter.setPen(QPen(Colors.BR_BASE, 2.5))
    painter.drawPath(front_path)


def _draw_top_fittings_static(painter: QPainter, x: float, y: float) -> None:
    bx = x + TrainGeometry.BOILER_X_OFFSET

    # Паровой купол
    dome_cx, dome_cy = bx + 55, y + 22
    dome_w, dome_h = 36, 30
    dm_path = QPainterPath()
    dm_path.moveTo(dome_cx - dome_w / 2, y + 24)
    dm_path.quadTo(dome_cx - dome_w / 2 - 4, dome_cy - dome_h / 2, dome_cx, dome_cy - dome_h / 2)
    dm_path.quadTo(dome_cx + dome_w / 2 + 4, dome_cy - dome_h / 2, dome_cx + dome_w / 2, y + 24)
    dm_path.closeSubpath()

    dmg = QRadialGradient(QPointF(dome_cx - 8, dome_cy - 8), dome_h)
    dmg.setColorAt(0.0, Colors.BR_SHINE)
    dmg.setColorAt(0.35, Colors.BR_BASE)
    dmg.setColorAt(0.75, Colors.BR_MID)
    dmg.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(dmg))
    painter.setPen(QPen(Colors.BR_DARK, 2.5))
    painter.drawPath(dm_path)

    painter.setPen(QPen(Colors.BR_MID, 2))
    for ry_off in (4, 10, 16):
        painter.drawArc(
            QRectF(dome_cx - dome_w / 2 + 2, dome_cy - dome_h / 2 + ry_off, dome_w - 4, dome_h // 2),
            0, 180 * 16,
        )

    cap_g = QRadialGradient(QPointF(dome_cx, dome_cy - dome_h / 2 - 3), 5)
    cap_g.setColorAt(0.0, Colors.BR_SHINE)
    cap_g.setColorAt(1.0, Colors.BR_BASE)
    painter.setBrush(QBrush(cap_g))
    painter.setPen(QPen(Colors.BR_DARK, 1.5))
    painter.drawEllipse(QPointF(dome_cx, dome_cy - dome_h / 2 - 1), 5, 5)
    painter.setPen(QPen(Colors.BR_BASE, 2))
    painter.drawLine(QPointF(dome_cx, dome_cy - dome_h / 2 - 6), QPointF(dome_cx, dome_cy - dome_h / 2 - 2))

    # Песочница
    sb_cx, sb_cy = bx + 90, y + 20
    sb_w, sb_h = 26, 22
    sb_path = QPainterPath()
    sb_path.moveTo(sb_cx - sb_w / 2, y + 24)
    sb_path.quadTo(sb_cx - sb_w / 2 - 3, sb_cy - sb_h / 2, sb_cx, sb_cy - sb_h / 2)
    sb_path.quadTo(sb_cx + sb_w / 2 + 3, sb_cy - sb_h / 2, sb_cx + sb_w / 2, y + 24)
    sb_path.closeSubpath()

    sbg = QRadialGradient(QPointF(sb_cx - 5, sb_cy - 5), sb_h)
    sbg.setColorAt(0.0, Colors.BR_LIGHT)
    sbg.setColorAt(0.5, Colors.BR_BASE)
    sbg.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(sbg))
    painter.setPen(QPen(Colors.BR_DARK, 2))
    painter.drawPath(sb_path)

    painter.setPen(QPen(Colors.BR_MID, 1.8))
    for ry_off in (4, 10):
        painter.drawArc(
            QRectF(sb_cx - sb_w / 2 + 2, sb_cy - sb_h / 2 + ry_off, sb_w - 4, sb_h // 2),
            0, 180 * 16,
        )

    # Стойка колокола (изогнутая дуга)
    bell_base_x, bell_base_y = bx + 30, y + 22
    yoke_path = QPainterPath()
    yoke_path.moveTo(bell_base_x - 6, y + 22)
    yoke_path.quadTo(bell_base_x - 10, bell_base_y - 16, bell_base_x, bell_base_y - 18)
    yoke_path.quadTo(bell_base_x + 10, bell_base_y - 16, bell_base_x + 6, y + 22)
    painter.setPen(QPen(Colors.BR_BASE, 3))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(yoke_path)

    # Свисток
    wh_x, wh_y = dome_cx + dome_w / 2 + 4, y + 12
    painter.setBrush(QBrush(Colors.BR_MID))
    painter.setPen(QPen(Colors.BR_DARK, 1.8))
    painter.drawRect(QRectF(wh_x - 3, wh_y, 6, 14))
    wg = QRadialGradient(QPointF(wh_x, wh_y), 5)
    wg.setColorAt(0.0, Colors.BR_SHINE)
    wg.setColorAt(1.0, Colors.BR_BASE)
    painter.setBrush(QBrush(wg))
    painter.drawEllipse(QPointF(wh_x, wh_y), 4, 4)

    # Предохранительный клапан
    prv_x, prv_y = x + TrainGeometry.VALVE_X_OFFSET, y + 14
    painter.setPen(QPen(Colors.BR_BASE, 2))
    painter.drawLine(QPointF(prv_x, y + 24), QPointF(prv_x, prv_y + 8))
    prg = QRadialGradient(QPointF(prv_x, prv_y + 4), 5)
    prg.setColorAt(0.0, Colors.BR_SHINE)
    prg.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(prg))
    painter.setPen(QPen(Colors.BR_DARK, 1.5))
    painter.drawEllipse(QPointF(prv_x, prv_y + 4), 5, 5)
    painter.setBrush(QBrush(Colors.BR_BASE))
    painter.drawEllipse(QPointF(prv_x, prv_y - 1), 3, 3)

    # Вертикальные медные трубки
    painter.setPen(QPen(Colors.CU_BASE, 3.5))
    for pipe_x in (bx + 20, bx + 75):
        painter.drawLine(QPointF(pipe_x, y + 78), QPointF(pipe_x, y + 90))
        drip_g = QRadialGradient(QPointF(pipe_x, y + 90), 3.5)
        drip_g.setColorAt(0.0, Colors.CU_LIGHT)
        drip_g.setColorAt(1.0, Colors.CU_DARK)
        painter.setBrush(QBrush(drip_g))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(pipe_x, y + 90), 3, 3)

    # Циферблаты манометров (корпуса)
    for gauge_x in (bx + 43, bx + 97):
        go = QRadialGradient(QPointF(gauge_x, y + 38), 10)
        go.setColorAt(0.0, Colors.BR_SHINE)
        go.setColorAt(0.5, Colors.BR_BASE)
        go.setColorAt(1.0, Colors.BR_DARK)
        painter.setBrush(QBrush(go))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawEllipse(QPointF(gauge_x, y + 38), 9, 9)
        painter.setBrush(QBrush(QColor("#f5eedd")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(gauge_x, y + 38), 7, 7)


def _draw_swinging_bell(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует латунный колокол с реалистичным покачиванием на стойке."""
    bx = x + TrainGeometry.BOILER_X_OFFSET
    pivot = QPointF(bx + 30, y + 6)
    bell_r = 9

    painter.save()
    painter.translate(pivot)
    painter.rotate(state.bell_swing_deg)

    bc = QPointF(0, 6)
    bell_path = QPainterPath()
    bell_path.moveTo(bc.x() - bell_r, bc.y() + bell_r)
    bell_path.quadTo(bc.x() - bell_r - 3, bc.y(), bc.x(), bc.y() - bell_r)
    bell_path.quadTo(bc.x() + bell_r + 3, bc.y(), bc.x() + bell_r, bc.y() + bell_r)
    bell_path.closeSubpath()

    bell_g = QLinearGradient(bc.x() - bell_r, bc.y() - bell_r, bc.x() + bell_r, bc.y() + bell_r)
    bell_g.setColorAt(0.0, Colors.BR_SHINE)
    bell_g.setColorAt(0.4, Colors.BR_LIGHT)
    bell_g.setColorAt(0.8, Colors.BR_BASE)
    bell_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(bell_g))
    painter.setPen(QPen(Colors.BR_DARK, 1.8))
    painter.drawPath(bell_path)

    # Язык колокола (слегка отстаёт от качания)
    clapper_x = -state.bell_swing_deg * 0.15
    painter.setPen(QPen(Colors.BR_DARK, 2))
    painter.drawLine(QPointF(0, bc.y()), QPointF(clapper_x, bc.y() + bell_r - 2))
    painter.setBrush(QBrush(Colors.BR_MID))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(clapper_x, bc.y() + bell_r - 2), 2, 2)
    painter.restore()


def _draw_gauge_needles(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует тёплую подсветку циферблатов и стрелки манометров (живая дрожь давления)."""
    bx = x + TrainGeometry.BOILER_X_OFFSET
    # Стрелка показывает рабочее давление: прогрев котла + прогресс рейса + лёгкая пульсация
    effective_pressure = max(state.pressure_ratio, state.boiler_heat * 0.28)
    jitter = math.sin(state.elapsed_time * 14.0) * 0.015 * state.boiler_heat
    p_val = max(0.0, min(1.0, effective_pressure + jitter))
    needle_angle = math.radians(-135.0 + p_val * 270.0)
    dx = 5.5 * math.cos(needle_angle)
    dy = 5.5 * math.sin(needle_angle)
    glow_alpha = max(0, min(255, int(75 * state.boiler_heat)))
    for gauge_x in (bx + 43, bx + 97):
        center = QPointF(gauge_x, y + 38)
        if glow_alpha > 4:
            gg = QRadialGradient(center, 7.5)
            gg.setColorAt(0.0, QColor(255, 225, 130, glow_alpha))
            gg.setColorAt(1.0, QColor(255, 180, 60, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(gg))
            painter.drawEllipse(center, 7.0, 7.0)
        painter.setPen(QPen(QColor("#c02010"), 1.5))
        painter.drawLine(center, center + QPointF(dx, dy))
        painter.setBrush(QBrush(Colors.BR_BASE))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, 1.5, 1.5)


def _draw_chimney(painter: QPainter, x: float, y: float) -> None:
    chx = x + TrainGeometry.CHIMNEY_X_OFFSET
    base_w, neck_w, top_w = 14, 10, 28
    base_y, neck_y, top_y = y + 24, y + 4, y - 20

    pipe_path = QPainterPath()
    pipe_path.moveTo(chx - base_w / 2, base_y)
    pipe_path.lineTo(chx - neck_w / 2, neck_y)
    pipe_path.quadTo(chx - neck_w / 2 - 4, top_y + 8, chx - top_w / 2, top_y + 2)
    pipe_path.lineTo(chx - top_w / 2, top_y)
    pipe_path.lineTo(chx + top_w / 2, top_y)
    pipe_path.lineTo(chx + top_w / 2, top_y + 2)
    pipe_path.quadTo(chx + neck_w / 2 + 4, top_y + 8, chx + neck_w / 2, neck_y)
    pipe_path.lineTo(chx + base_w / 2, base_y)
    pipe_path.closeSubpath()

    ch_g = QLinearGradient(chx - top_w / 2, y, chx + top_w / 2, y)
    ch_g.setColorAt(0.0, Colors.WD_DARK)
    ch_g.setColorAt(0.18, Colors.BR_BASE)
    ch_g.setColorAt(0.50, Colors.WD_MID)
    ch_g.setColorAt(0.82, Colors.BR_BASE)
    ch_g.setColorAt(1.0, Colors.WD_DARK)
    painter.setBrush(QBrush(ch_g))
    painter.setPen(QPen(Colors.WD_DEEP, 2.5))
    painter.drawPath(pipe_path)

    for ring_y, ring_w in ((neck_y + 2, neck_w / 2 + 1), (top_y + 6, top_w / 2 - 2)):
        painter.setPen(QPen(Colors.BR_BASE, 3))
        painter.drawLine(QPointF(chx - ring_w, ring_y), QPointF(chx + ring_w, ring_y))
        painter.setPen(QPen(Colors.BR_SHINE, 1))
        painter.drawLine(QPointF(chx - ring_w, ring_y - 1), QPointF(chx + ring_w, ring_y - 1))

    # Искрогаситель (spark arrester)
    cap_rect = QRectF(chx - top_w / 2 - 3, top_y - 6, top_w + 6, 8)
    cap_g = QLinearGradient(cap_rect.left(), cap_rect.top(), cap_rect.right(), cap_rect.top())
    cap_g.setColorAt(0.0, Colors.BR_DARK)
    cap_g.setColorAt(0.5, Colors.BR_BASE)
    cap_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(cap_g))
    painter.setPen(QPen(Colors.BR_DARK, 2))
    painter.drawRoundedRect(cap_rect, 3, 3)

    painter.setPen(QPen(Colors.BR_LIGHT, 2))
    painter.drawLine(cap_rect.topLeft(), cap_rect.topRight())
    painter.drawLine(cap_rect.bottomLeft(), cap_rect.bottomRight())

    painter.setPen(QPen(Colors.WD_DEEP, 0.8))
    for gi in range(7):
        gx = chx - top_w / 2 + 2 + gi * 4
        painter.drawLine(QPointF(gx, top_y - 5), QPointF(gx, top_y + 1))
    for gy_line in (top_y - 4, top_y - 2):
        painter.drawLine(QPointF(chx - top_w / 2 + 2, gy_line), QPointF(chx + top_w / 2 - 2, gy_line))

    painter.setPen(QPen(Colors.BR_BASE, 1.5))
    painter.drawLine(QPointF(chx, top_y - 6), QPointF(chx, top_y - 14))
    painter.setBrush(QBrush(Colors.BR_LIGHT))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(chx, top_y - 14), 2, 2)


def _draw_cowcatcher(painter: QPainter, x: float, y: float) -> None:
    front_x = x + TrainGeometry.FRONT_X_OFFSET
    base_y, tip_y = y + 86, y + 95

    cc_path = QPainterPath()
    cc_path.moveTo(front_x - 6, base_y)
    cc_path.lineTo(front_x + 26, tip_y)
    cc_path.lineTo(front_x + 26, tip_y - 3)
    cc_path.lineTo(front_x - 4, base_y - 6)
    cc_path.closeSubpath()

    cc_g = QLinearGradient(front_x - 6, base_y, front_x + 26, tip_y)
    cc_g.setColorAt(0.0, Colors.FE_LIGHT)
    cc_g.setColorAt(0.4, Colors.FE_BASE)
    cc_g.setColorAt(1.0, Colors.FE_DARK)
    painter.setBrush(QBrush(cc_g))
    painter.setPen(QPen(Colors.FE_DARK, 2.5))
    painter.drawPath(cc_path)

    n_bars = 6
    for i in range(n_bars):
        t = (i + 1) / (n_bars + 1)
        bar_x1 = front_x - 4 + t * 30
        bar_y1 = base_y - 6 + t * (tip_y - 3 - base_y + 6)
        bar_x2 = front_x - 6 + t * 32
        bar_y2 = base_y + t * (tip_y - base_y)
        painter.setPen(QPen(Colors.FE_MID, 1.8))
        painter.drawLine(QPointF(bar_x1, bar_y1), QPointF(bar_x2, bar_y2))

    # Буфера (2 шт.)
    buff_y = y + 54
    for offset in (0, 18):
        bp = QPointF(front_x + 34, buff_y + offset)
        buff_g = QRadialGradient(bp - QPointF(3, 3), 11)
        buff_g.setColorAt(0.0, Colors.FE_LIGHT)
        buff_g.setColorAt(0.5, Colors.FE_BASE)
        buff_g.setColorAt(1.0, Colors.FE_DARK)
        painter.setBrush(QBrush(buff_g))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawEllipse(bp, 9, 9)
        painter.setPen(QPen(Colors.FE_MID, 4))
        painter.drawLine(QPointF(front_x + 24, bp.y()), QPointF(bp.x() - 2, bp.y()))

    # Передняя сцепка
    coup_x, coup_y = front_x + 32, y + 76
    coup_path = QPainterPath()
    coup_path.moveTo(coup_x, coup_y - 4)
    coup_path.lineTo(coup_x + 8, coup_y - 4)
    coup_path.lineTo(coup_x + 12, coup_y)
    coup_path.lineTo(coup_x + 8, coup_y + 4)
    coup_path.lineTo(coup_x, coup_y + 4)
    coup_path.closeSubpath()
    painter.setBrush(QBrush(Colors.FE_DARK))
    painter.setPen(QPen(Colors.FE_SHADOW, 2.5))
    painter.drawPath(coup_path)
    painter.setBrush(QBrush(Colors.WD_DEEP))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(coup_x + 7, coup_y), 2.5, 2.5)
