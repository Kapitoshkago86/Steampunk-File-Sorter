# -*- coding: utf-8 -*-
"""
Отрисовка ходовой части и кривошипно-шатунного механизма паровоза:
колёса (выровнены по касательной к рельсу), сцепные шатуны по круговой орбите,
паровой цилиндр, золотник, крейцкопф в направляющих и главный шатун.
Слой: presentation.gui.widgets.locomotive.painters
"""
import math
from typing import Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QLinearGradient, QPainter, QPen, QRadialGradient

from src.presentation.gui.widgets.locomotive.config import ANIMATION_CONFIG, Colors, TrainGeometry
from src.presentation.gui.widgets.locomotive.kinematics import LocomotiveState


def _wheel_center_y(base_y: float, radius: float) -> float:
    """Вычисляет центр колеса так, чтобы нижняя точка всегда касалась головки рельса."""
    return base_y + TrainGeometry.RAIL_TOUCH_Y_OFFSET - radius


def draw_wheel_assembly(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует все 4 колеса (на единой касательной рельса) и сцепной шатун ведущих колёс."""
    for idx, (wx_off, radius) in enumerate(zip(TrainGeometry.WHEEL_POSITIONS, TrainGeometry.WHEEL_RADII)):
        wy = _wheel_center_y(y, radius)
        _draw_wheel(painter, x + wx_off, wy, radius, idx, state.wheel_angle)

    # Сцепное дышло соединяет ведущие колёса 1 и 2 и описывает окружность с кривошипом
    _draw_coupling_rods(painter, state, x, y)
    # Тормозные колодки на ведущих колёсах (прижимаются при паузе и остановке)
    _draw_brake_shoes(painter, state, x, y)


def _draw_brake_shoes(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует чугунные тормозные колодки, прижимающиеся к ободам ведущих колёс при торможении."""
    gap = (1.0 - max(0.0, min(1.0, state.braking))) * 3.5
    wy = _wheel_center_y(y, TrainGeometry.WHEEL_RADII[1])
    radius = TrainGeometry.WHEEL_RADII[1]
    painter.setPen(QPen(Colors.FE_SHADOW, 1.4))
    painter.setBrush(QBrush(Colors.FE_DARK))
    for idx in (1, 2):
        wx = x + TrainGeometry.WHEEL_POSITIONS[idx]
        shoe_x = wx - radius - 3.5 - gap
        shoe_rect = QRectF(shoe_x, wy - 7.0, 4.2, 14.0)
        painter.drawRoundedRect(shoe_rect, 1.5, 1.5)


def _draw_wheel(
    painter: QPainter,
    x: float,
    y: float,
    radius: float,
    index: int,
    wheel_angle: float,
) -> None:
    center = QPointF(x, y)
    n_spokes = ANIMATION_CONFIG.WHEEL_SPOKES

    # Реборда (тонкий стальной гребень чуть больше обода на внутренней стороне)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(Colors.FE_SHADOW, 1.5))
    painter.drawEllipse(center, radius + 1.2, radius + 1.2)

    # Внешний обод (тёмное железо)
    rim_g = QRadialGradient(center - QPointF(radius * 0.3, radius * 0.3), radius * 1.4)
    rim_g.setColorAt(0.0, Colors.FE_MID)
    rim_g.setColorAt(0.65, Colors.FE_DARK)
    rim_g.setColorAt(0.85, Colors.FE_MID)
    rim_g.setColorAt(1.0, Colors.FE_SHADOW)
    painter.setBrush(QBrush(rim_g))
    painter.setPen(QPen(Colors.FE_SHADOW, 4))
    painter.drawEllipse(center, radius, radius)

    # Блик обода
    painter.setPen(QPen(Colors.FE_LIGHT, 1.5))
    painter.drawArc(
        QRectF(x - radius, y - radius, radius * 2, radius * 2),
        int(225 * 16),
        int(90 * 16),
    )

    # Внутренний диск
    inner_r = radius * 0.88
    inner_g = QRadialGradient(center, inner_r)
    inner_g.setColorAt(0.0, Colors.FE_MID)
    inner_g.setColorAt(0.7, Colors.FE_DARK)
    inner_g.setColorAt(1.0, Colors.FE_SHADOW)
    painter.setBrush(QBrush(inner_g))
    painter.setPen(QPen(Colors.FE_DARK, 2))
    painter.drawEllipse(center, inner_r, inner_r)

    # Золотые спицы
    spoke_pen = QPen(Colors.BR_BASE, 3.2 if radius >= 22 else 2.6)
    spoke_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(spoke_pen)
    r_in = min(9.0, inner_r * 0.45)
    r_out = inner_r - 3.5
    for sp in range(n_spokes):
        angle = math.radians(wheel_angle + sp * (360.0 / n_spokes))
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        x1 = x + r_in * cos_a
        y1 = y + r_in * sin_a
        x2 = x + r_out * cos_a
        y2 = y + r_out * sin_a
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Блик на конце спицы у обода
        painter.setPen(Qt.PenStyle.NoPen)
        tip_g = QRadialGradient(QPointF(x2, y2), 2.5)
        tip_g.setColorAt(0.0, Colors.BR_SHINE)
        tip_g.setColorAt(1.0, Colors.BR_MID)
        painter.setBrush(QBrush(tip_g))
        painter.drawEllipse(QPointF(x2, y2), 2, 2)
        painter.setPen(spoke_pen)

    # Противовес (только для ведущих колёс 1 и 2)
    if index in (1, 2):
        cw_angle = math.radians(wheel_angle + 180.0)
        cw_dist = inner_r * 0.66
        cwx = x + cw_dist * math.cos(cw_angle)
        cwy = y + cw_dist * math.sin(cw_angle)
        cw_g = QRadialGradient(QPointF(cwx, cwy), 8)
        cw_g.setColorAt(0.0, Colors.FE_MID)
        cw_g.setColorAt(0.5, Colors.FE_DARK)
        cw_g.setColorAt(1.0, Colors.FE_SHADOW)
        painter.setBrush(QBrush(cw_g))
        painter.setPen(QPen(Colors.FE_DARK, 1.8))
        painter.drawEllipse(QPointF(cwx, cwy), 8, 8)

    # Центральная золотая ступица
    hub_r = 9.5 if radius >= 22 else 7.5
    hub_g = QRadialGradient(center - QPointF(3, 3), hub_r + 1)
    hub_g.setColorAt(0.0, Colors.BR_GLOW)
    hub_g.setColorAt(0.35, Colors.BR_SHINE)
    hub_g.setColorAt(0.7, Colors.BR_BASE)
    hub_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(hub_g))
    painter.setPen(QPen(Colors.BR_DARK, 2))
    painter.drawEllipse(center, hub_r, hub_r)

    painter.setPen(QPen(Colors.BR_LIGHT, 1.4))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, hub_r, hub_r)

    # Центральный болт и гайка
    bolt_r = 4.5 if radius >= 22 else 3.5
    bolt_g = QRadialGradient(center, bolt_r + 0.5)
    bolt_g.setColorAt(0.0, Colors.BR_SHINE)
    bolt_g.setColorAt(0.5, Colors.BR_LIGHT)
    bolt_g.setColorAt(1.0, Colors.BR_BASE)
    painter.setBrush(QBrush(bolt_g))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(center, bolt_r, bolt_r)

    painter.setPen(QPen(Colors.BR_DARK, 1.2))
    for ang in (0, 90):
        rad = math.radians(ang + wheel_angle)
        painter.drawLine(
            QPointF(x + 2.5 * math.cos(rad), y + 2.5 * math.sin(rad)),
            QPointF(x - 2.5 * math.cos(rad), y - 2.5 * math.sin(rad)),
        )


def _driving_crank_pins(state: LocomotiveState, x: float, y: float) -> Tuple[QPointF, QPointF]:
    """Возвращает мировые координаты пальцев кривошипов обоих ведущих колёс (1 и 2)."""
    wy = _wheel_center_y(y, TrainGeometry.WHEEL_RADII[1])
    p1 = QPointF(x + TrainGeometry.WHEEL_POSITIONS[1] + state.crank_dx, wy + state.crank_dy)
    p2 = QPointF(x + TrainGeometry.WHEEL_POSITIONS[2] + state.crank_dx, wy + state.crank_dy)
    return p1, p2


def _draw_coupling_rods(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Сцепной шатун, вращающийся строго синхронно с кривошипами ведущих колёс."""
    pin1, pin2 = _driving_crank_pins(state, x, y)

    # Тень и стальной брус сцепного дышла
    painter.setPen(QPen(Colors.FE_SHADOW, 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(pin1 + QPointF(0, 1.2), pin2 + QPointF(0, 1.2))

    rod_g = QLinearGradient(pin1.x(), pin1.y() - 3, pin1.x(), pin1.y() + 3)
    rod_g.setColorAt(0.0, Colors.FE_LIGHT)
    rod_g.setColorAt(0.5, Colors.FE_BASE)
    rod_g.setColorAt(1.0, Colors.FE_DARK)
    painter.setPen(QPen(QBrush(rod_g), 5.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(pin1, pin2)

    # Тонкий золотой кант по центру дышла
    painter.setPen(QPen(Colors.BR_BASE, 1.4))
    painter.drawLine(pin1, pin2)

    # Кривошипные шарниры с бронзовыми втулками
    for pin in (pin1, pin2):
        jg = QRadialGradient(pin - QPointF(1, 1), 6)
        jg.setColorAt(0.0, Colors.BR_SHINE)
        jg.setColorAt(0.55, Colors.BR_BASE)
        jg.setColorAt(1.0, Colors.FE_DARK)
        painter.setBrush(QBrush(jg))
        painter.setPen(QPen(Colors.FE_DARK, 1.8))
        painter.drawEllipse(pin, 5.2, 5.2)


def draw_motion_gear(painter: QPainter, state: LocomotiveState, x: float, y: float) -> None:
    """Рисует паровой цилиндр, золотник, направляющие крейцкопфа и главный шатун к колесу."""
    bx = x + TrainGeometry.BOILER_X_OFFSET
    cyl_x = x + TrainGeometry.CYLINDER_X_OFFSET
    cyl_y = y + TrainGeometry.CYLINDER_Y_OFFSET
    cyl_w = TrainGeometry.CYLINDER_WIDTH
    cyl_h = TrainGeometry.CYLINDER_HEIGHT

    # Направляющие крейцкопфа (от цилиндра влево к колесу 2)
    guide_y_top = cyl_y + 4
    guide_y_bot = cyl_y + cyl_h - 4
    guide_left = x + TrainGeometry.WHEEL_POSITIONS[2] + 10
    guide_right = cyl_x + 2
    painter.setPen(QPen(Colors.FE_MID, 2.0))
    painter.drawLine(QPointF(guide_left, guide_y_top), QPointF(guide_right, guide_y_top))
    painter.drawLine(QPointF(guide_left, guide_y_bot), QPointF(guide_right, guide_y_bot))

    # Крейцкопф (скользит горизонтально синхронно с поршнем)
    crosshead_x = cyl_x - 16 + state.piston_offset
    crosshead_y = cyl_y + cyl_h / 2.0

    # Золотистый шток поршня от цилиндра к крейцкопфу
    painter.setPen(QPen(Colors.BR_BASE, 3.4))
    painter.drawLine(QPointF(crosshead_x, crosshead_y), QPointF(cyl_x + 4, crosshead_y))

    # Главный шатун (соединяет крейцкопф с пальцем кривошипа ведущего колеса 2!)
    _, crank_pin2 = _driving_crank_pins(state, x, y)
    painter.setPen(QPen(Colors.FE_SHADOW, 6.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(crosshead_x, crosshead_y + 1), crank_pin2 + QPointF(0, 1))
    painter.setPen(QPen(Colors.FE_LIGHT, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(crosshead_x, crosshead_y), crank_pin2)

    # Ползун крейцкопфа
    ch_rect = QRectF(crosshead_x - 5, crosshead_y - 5, 10, 10)
    ch_g = QLinearGradient(ch_rect.topLeft(), ch_rect.bottomLeft())
    ch_g.setColorAt(0.0, Colors.FE_LIGHT)
    ch_g.setColorAt(0.5, Colors.FE_BASE)
    ch_g.setColorAt(1.0, Colors.FE_DARK)
    painter.setBrush(QBrush(ch_g))
    painter.setPen(QPen(Colors.FE_SHADOW, 1.8))
    painter.drawRoundedRect(ch_rect, 2, 2)

    # Шарнир крейцкопфа
    painter.setBrush(QBrush(Colors.BR_SHINE))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(QPointF(crosshead_x, crosshead_y), 2.3, 2.3)

    # Паровой цилиндр (установлен перед ведущим колесом под дымовой коробкой)
    cyl_g = QLinearGradient(cyl_x, cyl_y, cyl_x, cyl_y + cyl_h)
    cyl_g.setColorAt(0.0, Colors.FE_LIGHT)
    cyl_g.setColorAt(0.35, Colors.FE_BASE)
    cyl_g.setColorAt(1.0, Colors.FE_DARK)
    painter.setBrush(QBrush(cyl_g))
    painter.setPen(QPen(Colors.FE_DARK, 2.2))
    painter.drawRoundedRect(QRectF(cyl_x, cyl_y, cyl_w, cyl_h), 6, 6)

    # Латунные бандажи цилиндра
    painter.setPen(QPen(Colors.BR_BASE, 2.0))
    painter.drawLine(QPointF(cyl_x + 5, cyl_y + 1), QPointF(cyl_x + 5, cyl_y + cyl_h - 1))
    painter.drawLine(QPointF(cyl_x + cyl_w - 5, cyl_y + 1), QPointF(cyl_x + cyl_w - 5, cyl_y + cyl_h - 1))

    # Болты крышек цилиндра
    painter.setPen(Qt.PenStyle.NoPen)
    for bx_cyl, by_cyl in (
        (cyl_x + 11, cyl_y + 4),
        (cyl_x + 11, cyl_y + cyl_h - 4),
        (cyl_x + cyl_w - 11, cyl_y + 4),
        (cyl_x + cyl_w - 11, cyl_y + cyl_h - 4),
    ):
        bolt_g = QRadialGradient(QPointF(bx_cyl, by_cyl), 2.3)
        bolt_g.setColorAt(0.0, Colors.FE_LIGHT)
        bolt_g.setColorAt(1.0, Colors.FE_DARK)
        painter.setBrush(QBrush(bolt_g))
        painter.drawEllipse(QPointF(bx_cyl, by_cyl), 2.0, 2.0)

    # Золотниковая коробка над цилиндром
    vb_rect = QRectF(cyl_x + 8, cyl_y - 11, 20, 11)
    vb_g = QLinearGradient(vb_rect.topLeft(), vb_rect.bottomLeft())
    vb_g.setColorAt(0.0, Colors.BR_BASE)
    vb_g.setColorAt(1.0, Colors.BR_DARK)
    painter.setBrush(QBrush(vb_g))
    painter.setPen(QPen(Colors.BR_DARK, 1.6))
    painter.drawRoundedRect(vb_rect, 3, 3)

    # Золотниковая тяга (движется в фазе 90° к поршню!)
    valve_x = vb_rect.center().x() + state.valve_offset
    painter.setPen(QPen(Colors.BR_LIGHT, 2.2))
    painter.drawLine(QPointF(valve_x, vb_rect.top() + 1), QPointF(valve_x, vb_rect.top() - 6))

    # Медные паровые трубки от котла к цилиндру
    painter.setPen(QPen(Colors.CU_BASE, 3.0))
    painter.drawLine(QPointF(bx + 92, y + 66), QPointF(cyl_x + 15, cyl_y - 9))
    painter.drawLine(QPointF(bx + 104, y + 66), QPointF(cyl_x + 22, cyl_y - 9))
