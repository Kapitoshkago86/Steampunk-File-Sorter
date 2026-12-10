# -*- coding: utf-8 -*-
"""
Отрисовка световых и атмосферных эффектов паровоза:
прожектор, луч света с пятном на рельсах, пылинки в луче, угольный дым,
струи белого пара, блики (lens flare) и рамка фокуса.
Слой: presentation.gui.widgets.locomotive.painters
"""
import math

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QRadialGradient

from src.presentation.gui.widgets.locomotive.config import Colors, LightIntensity, TrainGeometry
from src.presentation.gui.widgets.locomotive.kinematics import LocomotiveState


def draw_light_beam(painter: QPainter, state: LocomotiveState, logical_width: float, rail_y: float) -> None:
    """Рисует конус света прожектора и его отблеск на полотне впереди паровоза."""
    headlamp = state.headlamp
    if not headlamp.enabled or headlamp.intensity <= 0.01:
        return

    y = state.train_y + state.bounce_y
    lamp_x = state.current_x + TrainGeometry.HEADLAMP_LENS_X_OFFSET
    lamp_y = y + TrainGeometry.HEADLAMP_Y_OFFSET
    beam_length = min(headlamp.beam_length, logical_width - lamp_x - 10)
    if beam_length <= 0:
        return

    intensity = headlamp.intensity
    lc = headlamp.color

    # Конус света от передней линзы
    light_path = QPainterPath()
    light_path.moveTo(lamp_x, lamp_y - headlamp.beam_width_start / 2)
    light_path.lineTo(lamp_x + beam_length, lamp_y - headlamp.beam_width_end / 2)
    light_path.lineTo(lamp_x + beam_length, lamp_y + headlamp.beam_width_end / 2)
    light_path.lineTo(lamp_x, lamp_y + headlamp.beam_width_start / 2)
    light_path.closeSubpath()

    lg = QLinearGradient(lamp_x, lamp_y, lamp_x + beam_length, lamp_y)
    lg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(195 * intensity))))
    lg.setColorAt(0.2, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(95 * intensity))))
    lg.setColorAt(0.5, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(40 * intensity))))
    lg.setColorAt(0.8, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(10 * intensity))))
    lg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
    painter.setBrush(QBrush(lg))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(light_path)

    # Мягкий световой конус на рельсах впереди локомотива
    rail_spot_x = lamp_x + beam_length * 0.45
    rail_spot_rx = max(25.0, beam_length * 0.45)
    rg = QRadialGradient(QPointF(rail_spot_x, rail_y + 4), rail_spot_rx)
    rg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(45 * intensity))))
    rg.setColorAt(0.6, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(18 * intensity))))
    rg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
    painter.setBrush(QBrush(rg))
    painter.drawEllipse(QPointF(rail_spot_x, rail_y + 4), rail_spot_rx, 16)

    # Ореол у самой линзы
    glow_r = 30 * intensity
    gg = QRadialGradient(QPointF(lamp_x, lamp_y), glow_r)
    gg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), max(0, min(255, int(120 * intensity)))))
    gg.setColorAt(0.4, QColor(lc.red(), lc.green(), lc.blue(), max(0, min(255, int(60 * intensity)))))
    gg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
    painter.setBrush(QBrush(gg))
    painter.drawEllipse(QPointF(lamp_x, lamp_y), glow_r, glow_r)

    if state.light_intensity_level == LightIntensity.MAXIMUM:
        _draw_celebration_glow(painter, lamp_x, lamp_y, intensity, state.elapsed_time)


def _draw_celebration_glow(
    painter: QPainter,
    lamp_x: float,
    lamp_y: float,
    intensity: float,
    elapsed_time: float,
) -> None:
    pulse = (math.sin(elapsed_time * 5.0) + 1.0) / 2.0
    pulse_radius = 40.0 + pulse * 20.0
    pulse_alpha = int(50 * intensity * (1.0 - pulse * 0.5))
    cg = QRadialGradient(QPointF(lamp_x, lamp_y), pulse_radius)
    cg.setColorAt(0.0, QColor(255, 255, 200, 0))
    cg.setColorAt(0.5, QColor(255, 255, 180, pulse_alpha))
    cg.setColorAt(1.0, QColor(255, 255, 150, 0))
    painter.setBrush(QBrush(cg))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(lamp_x, lamp_y), pulse_radius, pulse_radius)


def draw_dust_particles(painter: QPainter, state: LocomotiveState, logical_width: float) -> None:
    """Рисует светящиеся пылинки строго внутри конуса света прожектора."""
    headlamp = state.headlamp
    if not headlamp.enabled or not headlamp.dust_enabled or headlamp.intensity <= 0.1:
        return

    y = state.train_y + state.bounce_y
    lamp_x = state.current_x + TrainGeometry.HEADLAMP_LENS_X_OFFSET
    lamp_y = y + TrainGeometry.HEADLAMP_Y_OFFSET
    beam_length = min(headlamp.beam_length, logical_width - lamp_x - 10)
    if beam_length <= 0:
        return

    intensity = headlamp.intensity
    lc = headlamp.color
    painter.setPen(Qt.PenStyle.NoPen)
    for p in state.dust_particles:
        px = lamp_x + beam_length * p.beam_t
        local_w = headlamp.beam_width_start + (headlamp.beam_width_end - headlamp.beam_width_start) * p.beam_t
        py = lamp_y + p.lateral_ratio * local_w
        alpha = int(130 * intensity * p.life)
        painter.setBrush(QColor(lc.red(), lc.green(), lc.blue(), alpha))
        painter.drawEllipse(QPointF(px, py), p.size, p.size)


def draw_headlamp(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует корпус и светящуюся линзу классического прожектора."""
    chx = x + TrainGeometry.CHIMNEY_X_OFFSET
    lx = x + TrainGeometry.HEADLAMP_X_OFFSET
    ly = y + TrainGeometry.HEADLAMP_Y_OFFSET

    # Кронштейн крепления
    painter.setPen(QPen(Colors.BR_MID, 2.5))
    painter.drawLine(QPointF(chx + 10, ly - 4), QPointF(lx - 8, ly - 2))

    # Трапециевидный корпус фонаря
    lamp_path = QPainterPath()
    lamp_path.moveTo(lx - 9, ly + 8)
    lamp_path.lineTo(lx - 6, ly - 8)
    lamp_path.lineTo(lx + 6, ly - 8)
    lamp_path.lineTo(lx + 9, ly + 8)
    lamp_path.closeSubpath()

    lamp_g = QRadialGradient(QPointF(lx - 3, ly - 3), 14)
    lamp_g.setColorAt(0.0, Colors.BR_SHINE)
    lamp_g.setColorAt(0.5, Colors.BR_BASE)
    lamp_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(lamp_g))
    painter.setPen(QPen(Colors.WD_DEEP, 2.5))
    painter.drawPath(lamp_path)

    # Крышка фонаря
    painter.setPen(QPen(Colors.BR_BASE, 2))
    painter.setBrush(QBrush(Colors.BR_MID))
    painter.drawRect(QRectF(lx - 8, ly - 11, 16, 4))

    lens_rect = QRectF(lx - 6, ly - 7, 12, 14)
    headlamp = state.headlamp
    if headlamp.enabled and headlamp.intensity > 0.01:
        intensity = headlamp.intensity
        lc = headlamp.color

        ig = QRadialGradient(lens_rect.center(), 8)
        ig.setColorAt(0.0, QColor(255, 255, 255, min(255, int(255 * intensity))))
        ig.setColorAt(0.4, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(210 * intensity))))
        ig.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(100 * intensity))))
        painter.setBrush(QBrush(ig))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(lens_rect.center(), 7, 7)

        og = QRadialGradient(lens_rect.center(), 14)
        og.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), min(255, int(100 * intensity))))
        og.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        painter.setBrush(QBrush(og))
        painter.drawEllipse(lens_rect.center(), 14, 14)

        painter.setBrush(QBrush(QColor(200, 220, 255, 110)))
        painter.setPen(QPen(Colors.BR_MID, 1.8))
        painter.drawEllipse(lens_rect)

        if intensity > 0.3:
            painter.setPen(Qt.PenStyle.NoPen)
            glare_g = QRadialGradient(QPointF(lx - 2, ly - 3), 3)
            glare_g.setColorAt(0.0, QColor(255, 255, 255, min(255, int(200 * intensity))))
            glare_g.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(QBrush(glare_g))
            painter.drawEllipse(QPointF(lx - 2, ly - 3), 3, 3)
    else:
        painter.setBrush(QBrush(QColor(60, 50, 40, 200)))
        painter.setPen(QPen(Colors.BR_MID, 1.8))
        painter.drawEllipse(lens_rect)

    # Декоративный крест на стекле
    painter.setPen(QPen(QColor(180, 160, 120, 100), 1))
    painter.drawLine(QPointF(lx - 5, ly), QPointF(lx + 5, ly))
    painter.drawLine(QPointF(lx, ly - 6), QPointF(lx, ly + 6))

    # Подвес фонаря снизу
    painter.setPen(QPen(Colors.BR_MID, 2))
    painter.drawLine(QPointF(lx, ly + 8), QPointF(lx, ly + 14))
    painter.setBrush(QBrush(Colors.BR_BASE))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(lx, ly + 14), 2, 2)


def draw_steam(painter: QPainter, state: LocomotiveState) -> None:
    """Рисует светлые клубы пара из цилиндров и предохранительного клапана."""
    if not state.steam_particles:
        return
    painter.setPen(Qt.PenStyle.NoPen)
    core = Colors.STEAM_CORE
    edge = Colors.STEAM_EDGE
    for sp in state.steam_particles:
        alpha = min(200, int(sp.life * 175))
        sg = QRadialGradient(QPointF(sp.x, sp.y), sp.size)
        sg.setColorAt(0.0, QColor(core.red(), core.green(), core.blue(), alpha))
        sg.setColorAt(0.55, QColor(edge.red(), edge.green(), edge.blue(), int(alpha * 0.55)))
        sg.setColorAt(1.0, QColor(edge.red(), edge.green(), edge.blue(), 0))
        painter.setBrush(QBrush(sg))
        painter.drawEllipse(QPointF(sp.x, sp.y), sp.size, sp.size)


def draw_smoke(painter: QPainter, state: LocomotiveState) -> None:
    """Рисует объёмный угольный дым с лёгким тёплым отблеском топки в основании клуба."""
    if not state.smoke_particles:
        return
    painter.setPen(Qt.PenStyle.NoPen)
    particles = sorted(state.smoke_particles, key=lambda p: p.y, reverse=True)
    for p in particles:
        age = 1.0 - p.life
        warm = p.ember_glow * 48.0
        r = min(255, int(60 + age * 120 + warm))
        g = min(255, int(55 + age * 110 + warm * 0.35))
        b = min(255, int(50 + age * 105))
        alpha = int(p.life * 185)
        sg = QRadialGradient(QPointF(p.x, p.y), p.size)
        sg.setColorAt(0.0, QColor(r, g, b, alpha))
        sg.setColorAt(0.45, QColor(max(0, r - 10), max(0, g - 10), max(0, b - 10), int(alpha * 0.6)))
        sg.setColorAt(1.0, QColor(max(0, r - 20), max(0, g - 20), max(0, b - 20), 0))
        painter.setBrush(QBrush(sg))
        painter.drawEllipse(QPointF(p.x, p.y), p.size, p.size)


def draw_sparks(painter: QPainter, state: LocomotiveState) -> None:
    """Рисует раскалённые искры из трубы (при разгоне) и из-под колёс (при торможении)."""
    if not state.spark_particles:
        return
    for sk in state.spark_particles:
        alpha = max(0, min(255, int(sk.life * 245)))
        # Хвост искры вдоль вектора скорости
        tail_x = sk.x - sk.vx * 2.2
        tail_y = sk.y - sk.vy * 2.2
        painter.setPen(QPen(QColor(255, 165, 45, int(alpha * 0.75)), max(1.0, sk.size * 0.75)))
        painter.drawLine(QPointF(tail_x, tail_y), QPointF(sk.x, sk.y))
        # Яркое ядро искры
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 240, 175, alpha)))
        painter.drawEllipse(QPointF(sk.x, sk.y), sk.size, sk.size)


def draw_lens_flare(painter: QPainter, state: LocomotiveState, logical_width: float) -> None:
    """Рисует оптические блики вдоль оси луча фонаря."""
    headlamp = state.headlamp
    if not headlamp.enabled or not headlamp.lens_flare_enabled or headlamp.intensity <= 0.3:
        return

    y = state.train_y + state.bounce_y
    lamp_x = state.current_x + TrainGeometry.HEADLAMP_LENS_X_OFFSET
    lamp_y = y + TrainGeometry.HEADLAMP_Y_OFFSET
    beam_length = min(headlamp.beam_length, logical_width - lamp_x - 10)
    if beam_length <= 0:
        return

    intensity = headlamp.intensity
    lc = headlamp.color
    painter.setPen(Qt.PenStyle.NoPen)
    for position, size_mult, alpha_mult in headlamp.flare_positions:
        fx = lamp_x + beam_length * position
        fy = lamp_y
        fs = TrainGeometry.LIGHT_BEAM_WIDTH_END * size_mult * 0.3
        fa = min(255, int(75 * intensity * alpha_mult))
        fg = QRadialGradient(QPointF(fx, fy), fs)
        fg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), fa))
        fg.setColorAt(0.5, QColor(lc.red(), lc.green(), lc.blue(), fa // 2))
        fg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        painter.setBrush(QBrush(fg))
        painter.drawEllipse(QPointF(fx, fy), fs, fs)


def draw_focus_indicator(painter: QPainter, widget_rect: QRect, palette: QPalette) -> None:
    """Рисует латунную рамку фокуса строго в экранных координатах виджета."""
    painter.save()
    painter.setPen(QPen(QColor("#f8e040"), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(widget_rect.adjusted(2, 2, -2, -2), 4, 4)
    painter.restore()
