# -*- coding: utf-8 -*-
"""
Модуль: gear_widget.py
Слой: presentation.gui.widgets
Назначение: Кастомный виджет шестерни с анимацией вращения и сигналом clicked.
           Используется в верхней панели как интерактивный элемент.
           УЛУЧШЕНО: визуальная обратная связь при клике и наведении,
           пауза анимации при скрытии виджета.
Зависимости: PyQt6, theme
"""

import math
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QRadialGradient,
    QPainterPath, QColor, QLinearGradient
)
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C


class GearWidget(QWidget):
    """
    Кастомный виджет — шестерня, нарисованная QPainter с анимацией.
    Испускает сигнал clicked при клике левой кнопкой мыши.

    Улучшения:
    - Визуальный эффект нажатия (сдвиг + изменение цвета на 150 мс)
    - Усиление блика при наведении мыши
    - Пауза анимации при скрытии виджета (экономия CPU)
    """
    clicked = pyqtSignal()

    def __init__(
        self,
        size: int = 40,
        num_teeth: int = 8,
        rpm: float = 1.5,
        reverse: bool = False,
        col1: QColor = None,
        col2: QColor = None,
        parent=None,
    ):
        super().__init__(parent)

        # Валидация входных данных
        if size < 10:
            raise ValueError(f"Gear size must be >= 10, got {size}")
        if num_teeth < 4:
            raise ValueError(f"Gear must have >= 4 teeth, got {num_teeth}")

        self.num_teeth = num_teeth
        self.rpm = rpm
        self.reverse = reverse
        self.col1 = col1 or C.BR_BASE
        self.col2 = col2 or C.BR_DARK
        self._angle = 0.0

        # Состояния взаимодействия
        self._is_pressed = False
        self._is_hovered = False

        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        # Анимация ~30 FPS
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def _tick(self):
        """Обновляет угол поворота и запускает перерисовку."""
        delta = self.rpm * 360.0 * 33.0 / 60_000.0
        self._angle = (self._angle + (-delta if self.reverse else delta)) % 360
        self.update()

    def mousePressEvent(self, event):
        """Обработка нажатия с визуальным эффектом вдавливания."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_pressed = True
            self.update()  # Перерисовать в "нажатом" состоянии
            self.clicked.emit()
            # Вернуть в нормальное состояние через 150 мс
            QTimer.singleShot(150, self._release_press)
        super().mousePressEvent(event)

    def _release_press(self):
        """Возвращает шестерню в нормальное состояние после нажатия."""
        self._is_pressed = False
        self.update()

    def enterEvent(self, event):
        """Обработка наведения мыши — усиление блика."""
        self._is_hovered = True
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def leaveEvent(self, event):
        """Обработка ухода мыши — возврат к обычному блику."""
        self._is_hovered = False
        self.update()

    def showEvent(self, event):
        """Запускает анимацию когда виджет становится видимым."""
        super().showEvent(event)
        self._timer.start(33)

    def hideEvent(self, event):
        """Останавливает анимацию когда виджет скрыт (экономия CPU)."""
        super().hideEvent(event)
        self._timer.stop()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        sz = min(self.width(), self.height())
        outer = sz * 0.48
        body = sz * 0.35
        ir = body * 0.58  # радиус внутреннего углубления

        # Смещение при нажатии (эффект "вдавливания")
        if self._is_pressed:
            p.translate(2, 2)

        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(self._angle)

        # ── Тень под шестерней ───────────────────────────
        p.setBrush(QBrush(QColor(0, 0, 0, 80)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(-body + 2, -body + 3, body * 2, body * 2))

        # ── Радиальный градиент тела ─────────────────────
        # При нажатии делаем цвет чуть темнее
        if self._is_pressed:
            base_light = 140
            mid_light = 105
        else:
            base_light = 160
            mid_light = 115

        rg = QRadialGradient(QPointF(-body * 0.3, -body * 0.3), body * 1.6)
        rg.setColorAt(0.0, self.col1.lighter(base_light))
        rg.setColorAt(0.3, self.col1.lighter(mid_light))
        rg.setColorAt(0.7, self.col1)
        rg.setColorAt(0.9, self.col2)
        rg.setColorAt(1.0, self.col2.darker(160))
        brush = QBrush(rg)

        # ── Зубья ────────────────────────────────────────
        tw = math.pi * body / self.num_teeth * 0.78
        p.setPen(QPen(self.col2.darker(140), 0.8))
        for i in range(self.num_teeth):
            ang = i * 2 * math.pi / self.num_teeth
            a1 = ang - tw / body
            a2 = ang + tw / body
            path = QPainterPath()
            path.moveTo(math.cos(a1) * body, math.sin(a1) * body)
            path.lineTo(math.cos(a1 - 0.04) * outer, math.sin(a1 - 0.04) * outer)
            path.lineTo(math.cos(a2 + 0.04) * outer, math.sin(a2 + 0.04) * outer)
            path.lineTo(math.cos(a2) * body, math.sin(a2) * body)
            path.closeSubpath()
            p.fillPath(path, brush)
            p.drawPath(path)

        # ── Основное тело ────────────────────────────────
        p.setBrush(brush)
        p.setPen(QPen(self.col2, 1.0))
        p.drawEllipse(QRectF(-body, -body, body * 2, body * 2))

        # ── Фаска-блик (верхняя дуга) ────────────────────
        # Усиленный блик при наведении
        if self._is_hovered:
            highlight_alpha = 80
        else:
            highlight_alpha = 55

        p.setPen(QPen(QColor(255, 255, 255, highlight_alpha), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(
            QRectF(-body + 1.5, -body + 1.5, body * 2 - 3, body * 2 - 3),
            50 * 16, 170 * 16
        )

        # ── Внутреннее углубление ────────────────────────
        inner_g = QRadialGradient(QPointF(-ir * 0.2, -ir * 0.2), ir * 1.2)
        inner_g.setColorAt(0.0, C.BG_MID)
        inner_g.setColorAt(1.0, C.BG_DARK)
        p.setBrush(QBrush(inner_g))
        p.setPen(QPen(self.col2.darker(160), 1.2))
        p.drawEllipse(QRectF(-ir, -ir, ir * 2, ir * 2))

        # ── Спицы (3 шт, равномерно по 120°) ─────────────
        spoke_len = ir - 2
        for _ in range(3):
            p.setPen(QPen(self.col2.darker(120), 2.2))
            p.drawLine(QPointF(0, -spoke_len), QPointF(0, spoke_len))
            # Блик на спице
            p.setPen(QPen(QColor(255, 255, 255, 35), 0.8))
            p.drawLine(QPointF(-0.8, -spoke_len + 2), QPointF(-0.8, spoke_len - 2))
            p.rotate(120)

        # ── Центральная заклёпка ─────────────────────────
        cr = body * 0.18
        cg = QRadialGradient(QPointF(-cr * 0.4, -cr * 0.4), cr * 1.8)
        cg.setColorAt(0.0, C.BR_SHINE)
        cg.setColorAt(0.5, C.BR_BASE)
        cg.setColorAt(1.0, self.col2.darker(120))
        p.setBrush(QBrush(cg))
        p.setPen(QPen(self.col2.darker(150), 0.5))
        p.drawEllipse(QRectF(-cr, -cr, cr * 2, cr * 2))

        p.end()
