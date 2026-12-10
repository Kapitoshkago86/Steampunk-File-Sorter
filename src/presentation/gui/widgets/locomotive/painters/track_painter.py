# -*- coding: utf-8 -*-
"""
Отрисовка железнодорожного полотна (шпалы, рельсы, болты) и теней/бликов под поездом.
Слой: presentation.gui.widgets.locomotive.painters
"""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QRadialGradient

from src.presentation.gui.widgets.locomotive.config import Colors, TrainGeometry
from src.presentation.gui.widgets.locomotive.kinematics import LocomotiveState


def draw_rails(painter: QPainter, width: float, rail_y: float) -> None:
    """Рисует статичное железнодорожное полотно (кэшируется в QPixmap)."""
    if width <= 20:
        return

    # Балластная насыпь (лёгкая тень под шпалами)
    ballast_g = QLinearGradient(0, rail_y - 12, 0, rail_y + 22)
    ballast_g.setColorAt(0.0, QColor(12, 8, 5, 0))
    ballast_g.setColorAt(0.3, QColor(18, 12, 8, 85))
    ballast_g.setColorAt(0.7, QColor(18, 12, 8, 85))
    ballast_g.setColorAt(1.0, QColor(12, 8, 5, 0))
    painter.fillRect(QRectF(8, rail_y - 12, width - 16, 34), QBrush(ballast_g))

    # Шпалы
    for sx in range(25, int(width), TrainGeometry.SLEEPER_SPACING):
        _draw_sleeper(painter, sx, rail_y)

    # Два стальных рельса
    for offset in (-14, 14):
        ry = rail_y + offset
        rg = QLinearGradient(0, ry - 3.5, 0, ry + 3.5)
        rg.setColorAt(0.0, Colors.FE_DARK)
        rg.setColorAt(0.15, Colors.FE_MID)
        rg.setColorAt(0.85, Colors.FE_MID)
        rg.setColorAt(1.0, Colors.FE_DARK)
        painter.setPen(QPen(QBrush(rg), TrainGeometry.RAIL_THICKNESS))
        painter.drawLine(QPointF(10, ry), QPointF(width - 10, ry))

        # Блик на головке рельса
        painter.setPen(QPen(Colors.FE_LIGHT, 1.8))
        painter.drawLine(QPointF(10, ry - 3), QPointF(width - 10, ry - 3))


def _draw_sleeper(painter: QPainter, x: float, y: float) -> None:
    sg = QLinearGradient(x - 20, y - 8, x + 20, y + 8)
    sg.setColorAt(0.0, QColor("#3a1808"))
    sg.setColorAt(0.3, QColor("#5a3418"))
    sg.setColorAt(0.7, QColor("#4a2810"))
    sg.setColorAt(1.0, QColor("#2a1008"))
    painter.setBrush(QBrush(sg))
    painter.setPen(QPen(QColor("#1a0808"), 1))
    painter.drawRoundedRect(
        QRectF(x - 20, y - 8, TrainGeometry.SLEEPER_WIDTH, TrainGeometry.SLEEPER_HEIGHT),
        3, 3,
    )

    # Латунные костыли/болты крепления
    for bx_off in (-12, 12):
        bg = QRadialGradient(QPointF(x + bx_off, y), 2.8)
        bg.setColorAt(0.0, Colors.BR_LIGHT)
        bg.setColorAt(0.7, Colors.BR_BASE)
        bg.setColorAt(1.0, Colors.BR_DARK)
        painter.setBrush(QBrush(bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(x + bx_off, y), 2.6, 2.6)
        painter.setPen(QPen(Colors.BR_DARK, 1.2))
        painter.drawLine(QPointF(x + bx_off - 2, y), QPointF(x + bx_off + 2, y))


def draw_train_ground_effects(painter: QPainter, state: LocomotiveState, rail_y: float) -> None:
    """Рисует мягкую тень под паровозом и тёплый отблеск топки на шпалах."""
    x = state.current_x
    shadow_rect = QRectF(x + 12, rail_y + 2, TrainGeometry.TRAIN_LENGTH - 26, 22)
    sg = QLinearGradient(shadow_rect.left(), shadow_rect.top(), shadow_rect.left(), shadow_rect.bottom())
    sg.setColorAt(0.0, QColor(0, 0, 0, 95))
    sg.setColorAt(0.6, QColor(0, 0, 0, 60))
    sg.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(sg))
    painter.drawRoundedRect(shadow_rect, 10, 10)

    # Тёплый оранжевый отсвет топки на полотне под тендером (погашен в COLD)
    if state.fire_intensity > 0.02:
        fire_center = QPointF(x + TrainGeometry.TENDER_X_OFFSET + TrainGeometry.TENDER_WIDTH * 0.5, rail_y + 10)
        fg = QRadialGradient(fire_center, 40)
        alpha = max(0, min(255, int(72 * state.fire_intensity)))
        fg.setColorAt(0.0, QColor(255, 125, 30, alpha))
        fg.setColorAt(0.5, QColor(220, 65, 10, alpha // 2))
        fg.setColorAt(1.0, QColor(180, 30, 0, 0))
        painter.setBrush(QBrush(fg))
        painter.drawEllipse(fire_center, 40, 18)
