# -*- coding: utf-8 -*-
"""
Модуль: smoke_row_panel.py
Слой: presentation.gui.panels
Назначение: Бесшовный медный паровой коллектор с изогнутыми на 90° коленами,
           латунными фланцами, хомутами, центральным вентилем и двумя соплами пара.
           Активируется при выполнении операций.
"""

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.widgets.smoke_emitter import SmokeEmitter


def _draw_hex_bolt(p: QPainter, cx: float, cy: float, r: float = 2.0) -> None:
    """Рисует миниатюрный шестигранный латунный болт/заклёпку."""
    rg = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.3), r * 1.4)
    rg.setColorAt(0.0, QColor("#fff0a8"))
    rg.setColorAt(0.55, QColor("#c68c2e"))
    rg.setColorAt(1.0, QColor("#3e2208"))
    p.setBrush(QBrush(rg))
    p.setPen(QPen(QColor("#1e0e03"), 0.55))
    p.drawEllipse(QPointF(cx, cy), r, r)


def _draw_brass_collar(
    p: QPainter,
    x_center: float,
    cy: float,
    width: float,
    half_h: float,
    bolts: int = 3,
) -> None:
    """Рисует точёный латунный соединительный фланец/хомут на горизонтальной трубе."""
    left = x_center - width / 2.0
    top = cy - half_h

    # Мягкая тень справа/снизу от фланца на теле трубы
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(10, 4, 1, 130)))
    p.drawRoundedRect(QRectF(left + 1.5, top + 1.5, width, half_h * 2.0), 2.5, 2.5)

    # Точёный цилиндрический градиент латуни
    cg = QLinearGradient(0, top, 0, top + half_h * 2.0)
    cg.setColorAt(0.00, QColor("#241205"))
    cg.setColorAt(0.14, QColor("#8e5e1a"))
    cg.setColorAt(0.32, QColor("#f0cb66"))
    cg.setColorAt(0.50, QColor("#d09a34"))
    cg.setColorAt(0.76, QColor("#845414"))
    cg.setColorAt(1.00, QColor("#1e0e04"))

    p.setBrush(QBrush(cg))
    p.setPen(QPen(QColor("#180b03"), 0.9))
    p.drawRoundedRect(QRectF(left, top, width, half_h * 2.0), 2.2, 2.2)

    # Тонкие проточки по краям кольца
    p.setPen(QPen(QColor("#2c1606"), 0.65))
    p.drawLine(QPointF(left + 2.0, top + 1.0), QPointF(left + 2.0, top + half_h * 2.0 - 1.0))
    p.drawLine(QPointF(left + width - 2.0, top + 1.0), QPointF(left + width - 2.0, top + half_h * 2.0 - 1.0))

    # Шестигранные болты на кольце
    if bolts == 3:
        ys = (cy - half_h * 0.60, cy, cy + half_h * 0.60)
    else:
        ys = (cy - half_h * 0.52, cy + half_h * 0.52)
    for by in ys:
        _draw_hex_bolt(p, x_center, by, 1.55)


class SmokeRowPanel(QWidget):
    """Панель бесшовного медного парового коллектора между шапкой и корпусом."""

    HEIGHT = 44

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active = False
        self._animations_enabled = True
        self.setFixedHeight(self.HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Совместимость со старым атрибутом pipe_widget
        self.pipe_widget = self

        self.smoke_left = SmokeEmitter(pipe_x=22.0, parent=self, spawn_y=9.0)
        self.smoke_right = SmokeEmitter(pipe_x=26.0, parent=self, spawn_y=9.0)
        self._position_emitters()

    def _position_emitters(self) -> None:
        w = max(96, self.width())
        self.smoke_left.setGeometry(0, 0, 48, self.HEIGHT)
        self.smoke_right.setGeometry(w - 48, 0, 48, self.HEIGHT)
        self.smoke_left.raise_()
        self.smoke_right.raise_()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_emitters()

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self.smoke_left.set_active(self._active)
        self.smoke_right.set_active(self._active)
        self.update()

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        for emitter in (self.smoke_left, self.smoke_right):
            if hasattr(emitter, "set_animations_enabled"):
                emitter.set_animations_enabled(self._animations_enabled)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w = float(self.width())
            h = float(self.height())
            if w < 120:
                return

            self._draw_recessed_bay(p, w, h)

            cy = 24.0
            r = 7.5
            inner_start = 40.0
            inner_end = w - 40.0

            # Тень под горизонтальным коллектором
            shadow_g = QLinearGradient(0, cy + r - 1.0, 0, cy + r + 7.0)
            shadow_g.setColorAt(0.0, QColor(0, 0, 0, 145))
            shadow_g.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.fillRect(QRectF(12.0, cy + r - 1.0, w - 24.0, 8.0), QBrush(shadow_g))

            # Монтажные кронштейны/хомуты (задняя лапка крепления к стенке канала)
            clamp_xs = self._compute_clamp_positions(w, inner_start, inner_end)
            for cx_clamp in clamp_xs:
                self._draw_wall_strap(p, cx_clamp, cy, r, h)

            # Боковые изогнутые медные колена 90° + фланцы основания + сопла сброса пара
            self._draw_elbow_assembly(p, x_leg=22.0, cy=cy, r=r, h=h, is_right=False)
            self._draw_elbow_assembly(p, x_leg=w - 22.0, cy=cy, r=r, h=h, is_right=True)

            # Главная горизонтальная медная магистраль
            self._draw_horizontal_pipe(p, inner_start, inner_end, cy, r)

            # Переходные муфты стыка колена и прямой трубы
            _draw_brass_collar(p, inner_start, cy, 11.0, r + 3.0, bolts=3)
            _draw_brass_collar(p, inner_end, cy, 11.0, r + 3.0, bolts=3)

            # Передние части хомутов крепления
            for cx_clamp in clamp_xs:
                _draw_brass_collar(p, cx_clamp, cy, 9.5, r + 2.4, bolts=2)

            # Центральный Т-образный узел с миниатюрным маховиком вентиля
            self._draw_center_valve(p, w / 2.0, cy, r)
        finally:
            if p.isActive():
                p.end()

    def _draw_recessed_bay(self, p: QPainter, w: float, h: float) -> None:
        """Рисует углублённый чугунно-махагоновый жёлоб под коллектор."""
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.00, QColor("#0d0602"))
        bg.setColorAt(0.22, QColor("#180c04"))
        bg.setColorAt(0.55, QColor("#1d0f06"))
        bg.setColorAt(0.85, QColor("#140903"))
        bg.setColorAt(1.00, QColor("#0a0501"))
        p.fillRect(QRectF(0, 0, w, h), QBrush(bg))

        # Тёплый отсвет сверху
        rim_top = QLinearGradient(0, 0, 0, 8.0)
        rim_top.setColorAt(0.0, QColor(0, 0, 0, 150))
        rim_top.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(0, 0, w, 8.0), QBrush(rim_top))

        # Латунные микро-направляющие сверху и снизу ниши
        p.setPen(QPen(QColor(138, 92, 28, 125), 1.0))
        p.drawLine(QPointF(0, 0.5), QPointF(w, 0.5))
        p.setPen(QPen(QColor(168, 114, 36, 150), 1.0))
        p.drawLine(QPointF(0, h - 0.5), QPointF(w, h - 0.5))

        # Неброские клёпаные швы по стенке ниши
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(130, 88, 30, 65)))
        for rx in range(62, int(w) - 52, 72):
            p.drawEllipse(QPointF(float(rx), 6.0), 1.2, 1.2)
            p.drawEllipse(QPointF(float(rx), h - 6.0), 1.2, 1.2)

    @staticmethod
    def _compute_clamp_positions(w: float, x0: float, x1: float) -> list[float]:
        """Симметрично расставляет крепления по обе стороны от центрального вентиля."""
        cx = w / 2.0
        half_span = (x1 - x0) / 2.0
        positions: list[float] = []
        offset = 128.0
        while offset < half_span - 42.0:
            positions.append(cx - offset)
            positions.append(cx + offset)
            offset += 132.0
        return sorted(positions)

    @staticmethod
    def _draw_wall_strap(p: QPainter, x: float, cy: float, r: float, h: float) -> None:
        strap_g = QLinearGradient(x - 3.5, 0, x + 3.5, 0)
        strap_g.setColorAt(0.0, QColor("#2a1606"))
        strap_g.setColorAt(0.5, QColor("#7c5016"))
        strap_g.setColorAt(1.0, QColor("#241204"))
        p.setBrush(QBrush(strap_g))
        p.setPen(QPen(QColor("#140902"), 0.7))
        p.drawRect(QRectF(x - 3.2, 3.0, 6.4, h - 6.0))
        _draw_hex_bolt(p, x, 6.5, 1.35)
        _draw_hex_bolt(p, x, h - 6.5, 1.35)

    def _draw_horizontal_pipe(self, p: QPainter, x0: float, x1: float, cy: float, r: float) -> None:
        """Рисует полированную медную магистраль с цилиндрическим бликом."""
        shine_boost = 18 if self._active else 0
        g = QLinearGradient(0, cy - r, 0, cy + r)
        g.setColorAt(0.00, QColor("#180802"))
        g.setColorAt(0.12, QColor("#66280d"))
        g.setColorAt(0.24, QColor("#b85620"))
        g.setColorAt(0.35, QColor(min(255, 245 + shine_boost // 2), min(255, 198 + shine_boost), 124))
        g.setColorAt(0.50, QColor("#d67434"))
        g.setColorAt(0.72, QColor("#8c3c14"))
        g.setColorAt(0.90, QColor("#451b07"))
        g.setColorAt(1.00, QColor("#140702"))

        p.setBrush(QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(x0, cy - r, max(1.0, x1 - x0), r * 2.0))

        # Верхняя и нижняя чёткие грани трубы
        p.setPen(QPen(QColor("#120702"), 1.0))
        p.drawLine(QPointF(x0, cy - r), QPointF(x1, cy - r))
        p.drawLine(QPointF(x0, cy + r), QPointF(x1, cy + r))

        # Тонкий непрерывный зеркальный блик вдоль верхней трети
        p.setPen(QPen(QColor(255, 226, 168, 120 if self._active else 88), 0.9))
        p.drawLine(QPointF(x0, cy - r * 0.34), QPointF(x1, cy - r * 0.34))

    def _draw_elbow_assembly(
        self,
        p: QPainter,
        x_leg: float,
        cy: float,
        r: float,
        h: float,
        is_right: bool,
    ) -> None:
        """Рисует бесшовное медное колено 90°, нижний опорный фланец и клапан сброса пара."""
        dir_sign = -1.0 if is_right else 1.0
        x_inner = x_leg + dir_sign * 18.0  # центр-граница стыка с прямой трубой

        # Формируем плавный силуэт 90° колена от горизонтальной трубы вниз в панель
        elbow = QPainterPath()
        if not is_right:
            # Внешняя дуга (верх/лево): от (x_inner, cy - r) -> дуга к (x_leg - r, cy + r + 2) -> вниз к h
            elbow.moveTo(x_inner, cy - r)
            elbow.quadTo(x_leg - r, cy - r, x_leg - r, cy + 4.0)
            elbow.lineTo(x_leg - r, h)
            elbow.lineTo(x_leg + r, h)
            elbow.lineTo(x_leg + r, cy + r + 3.0)
            elbow.quadTo(x_leg + r, cy + r, x_inner, cy + r)
            elbow.closeSubpath()
        else:
            elbow.moveTo(x_inner, cy - r)
            elbow.quadTo(x_leg + r, cy - r, x_leg + r, cy + 4.0)
            elbow.lineTo(x_leg + r, h)
            elbow.lineTo(x_leg - r, h)
            elbow.lineTo(x_leg - r, cy + r + 3.0)
            elbow.quadTo(x_leg - r, cy + r, x_inner, cy + r)
            elbow.closeSubpath()

        # Тень под коленом
        p.save()
        p.translate(1.5, 2.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(0, 0, 0, 110)))
        p.drawPath(elbow)
        p.restore()

        # Заливка колена радиально-диагональной медью под единым верхне-левым светом
        gx0 = x_leg - r * 1.1 if not is_right else x_leg + r * 1.1
        gx1 = x_inner if not is_right else x_leg - r * 1.2
        eg = QLinearGradient(gx0, cy - r * 1.1, gx1, h)
        eg.setColorAt(0.00, QColor("#8f3f16"))
        eg.setColorAt(0.28, QColor("#efa258"))
        eg.setColorAt(0.45, QColor("#ffd68e"))
        eg.setColorAt(0.68, QColor("#b4541e"))
        eg.setColorAt(1.00, QColor("#361506"))

        p.setBrush(QBrush(eg))
        p.setPen(QPen(QColor("#140702"), 1.0))
        p.drawPath(elbow)

        # Вертикальный цилиндрический отсвет на опускной ножке колена
        leg_g = QLinearGradient(x_leg - r, 0, x_leg + r, 0)
        leg_g.setColorAt(0.00, QColor(20, 8, 2, 165))
        leg_g.setColorAt(0.32, QColor(255, 210, 140, 85))
        leg_g.setColorAt(0.55, QColor(210, 105, 42, 35))
        leg_g.setColorAt(1.00, QColor(14, 5, 1, 175))
        p.save()
        p.setClipPath(elbow)
        p.fillRect(QRectF(x_leg - r, cy + 2.0, r * 2.0, h - cy), QBrush(leg_g))
        p.restore()

        # Нижний опорный латунный фланец, привинчивающий трубу к боковым панелям
        shoe_w = r * 2.0 + 7.0
        shoe_rect = QRectF(x_leg - shoe_w / 2.0, h - 7.0, shoe_w, 7.0)
        sg = QLinearGradient(shoe_rect.left(), 0, shoe_rect.right(), 0)
        sg.setColorAt(0.0, QColor("#2a1605"))
        sg.setColorAt(0.28, QColor("#b88028"))
        sg.setColorAt(0.48, QColor("#f4d06c"))
        sg.setColorAt(0.75, QColor("#8e5c16"))
        sg.setColorAt(1.0, QColor("#221004"))
        p.setBrush(QBrush(sg))
        p.setPen(QPen(QColor("#160a02"), 0.85))
        p.drawRoundedRect(shoe_rect, 1.8, 1.8)
        for bx in (x_leg - 6.0, x_leg, x_leg + 6.0):
            _draw_hex_bolt(p, bx, h - 3.5, 1.4)

        # Компактный викторианский паровой клапан сброса на плече колена (сопло для SmokeEmitter)
        self._draw_relief_valve(p, x_leg, cy - r)

    def _draw_relief_valve(self, p: QPainter, cx: float, shoulder_y: float) -> None:
        """Рисует компактный латунный паровой клапан сброса поверх колена."""
        # Основание-штуцер
        neck = QRectF(cx - 5.5, shoulder_y - 4.0, 11.0, 5.0)
        ng = QLinearGradient(neck.left(), 0, neck.right(), 0)
        ng.setColorAt(0.0, QColor("#2e1806"))
        ng.setColorAt(0.38, QColor("#e8b84e"))
        ng.setColorAt(0.70, QColor("#9a681c"))
        ng.setColorAt(1.0, QColor("#261204"))
        p.setBrush(QBrush(ng))
        p.setPen(QPen(QColor("#180a02"), 0.75))
        p.drawRoundedRect(neck, 1.4, 1.4)

        # Шестигранная гайка
        nut = QRectF(cx - 7.5, shoulder_y - 7.5, 15.0, 4.0)
        p.drawRoundedRect(nut, 1.4, 1.4)
        p.setPen(QPen(QColor("#3a2008"), 0.65))
        p.drawLine(QPointF(cx - 2.8, nut.top() + 0.5), QPointF(cx - 2.8, nut.bottom() - 0.5))
        p.drawLine(QPointF(cx + 2.8, nut.top() + 0.5), QPointF(cx + 2.8, nut.bottom() - 0.5))

        # Корона-раструб сопла
        lip = QRectF(cx - 6.5, shoulder_y - 10.0, 13.0, 3.0)
        p.setBrush(QBrush(ng))
        p.setPen(QPen(QColor("#1a0c03"), 0.7))
        p.drawRoundedRect(lip, 1.2, 1.2)

        # Тёмное выпускное отверстие + лёгкое тёплое свечение при активном паре
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#140903")))
        p.drawEllipse(QPointF(cx, lip.top() + 0.4), 4.0, 1.2)
        if self._active:
            p.setBrush(QBrush(QColor(255, 200, 120, 75)))
            p.drawEllipse(QPointF(cx, lip.top() - 0.5), 5.2, 2.2)

    @staticmethod
    def _draw_center_valve(p: QPainter, cx: float, cy: float, r: float) -> None:
        """Рисует центральную латунную муфту с мини-штурвалом вентиля."""
        _draw_brass_collar(p, cx, cy, 18.0, r + 3.2, bolts=0)

        wheel_r = 6.2
        # Тень маховика
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(0, 0, 0, 115)))
        p.drawEllipse(QPointF(cx + 1.0, cy + 1.2), wheel_r, wheel_r)

        # Обод вентиля (глубокий викторианский бордо с латунной окантовкой)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#52100a"), 2.6))
        p.drawEllipse(QPointF(cx, cy), wheel_r - 0.6, wheel_r - 0.6)
        p.setPen(QPen(QColor("#a82c1e"), 1.3))
        p.drawEllipse(QPointF(cx, cy), wheel_r - 0.8, wheel_r - 0.8)

        # Латунные спицы вентиля
        p.setPen(QPen(QColor("#d4a038"), 1.0))
        for k in range(4):
            ang = k * math.pi / 4.0
            dx = math.cos(ang) * (wheel_r - 1.5)
            dy = math.sin(ang) * (wheel_r - 1.5)
            p.drawLine(QPointF(cx - dx, cy - dy), QPointF(cx + dx, cy + dy))

        # Центральная гайка вентиля
        _draw_hex_bolt(p, cx, cy, 2.1)
