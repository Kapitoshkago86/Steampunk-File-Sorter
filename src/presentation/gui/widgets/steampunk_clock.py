#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

║  STEAMPUNK CLOCK — Старинные аналоговые часы                               ║
║  ИСПРАВЛЕНИЯ: римские цифры, плавные стрелки, стимпанк-дизайн             ║

"""
import math
from datetime import datetime
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSlot
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget, QSizePolicy

class SteampunkClock(QWidget):
    """Старинные аналоговые часы в стиле стимпанк."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(100, 100)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._current_time = datetime.now()

    @pyqtSlot(datetime)
    def set_time(self, dt: datetime):
        """Устанавливает отображаемое время."""
        self._current_time = dt
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        h = self.height()
        center = QPointF(w / 2, h / 2)
        radius = min(w, h) * 0.42

        # ════════════════════════════════════════════════════════════════
        # КОРПУС (медный с градиентом)
        # ════════════════════════════════════════════════════════════════
        outer_g = QRadialGradient(center - QPointF(4, 4), radius * 1.2)
        outer_g.setColorAt(0, QColor("#e8c030"))
        outer_g.setColorAt(0.5, QColor("#b07820"))
        outer_g.setColorAt(1, QColor("#704010"))
        p.setBrush(QBrush(outer_g))
        p.setPen(QPen(QColor("#5a3a10"), 2))
        p.drawEllipse(center, radius + 8, radius + 8)

        # ════════════════════════════════════════════════════════════════
        # ЦИФЕРБЛАТ (пергамент)
        # ════════════════════════════════════════════════════════════════
        inner_g = QRadialGradient(center, radius)
        inner_g.setColorAt(0, QColor("#f0e8c0"))
        inner_g.setColorAt(0.8, QColor("#d0b880"))
        inner_g.setColorAt(1, QColor("#a07840"))
        p.setBrush(QBrush(inner_g))
        p.setPen(QPen(QColor("#8a6010"), 1.5))
        p.drawEllipse(center, radius, radius)

        # Металлическая окантовка
        p.setPen(QPen(QColor("#c09030"), 2))
        p.drawEllipse(center, radius - 2, radius - 2)

        # ════════════════════════════════════════════════════════════════
        # ЗАКЛЁПКИ ПО КРАЯМ
        # ════════════════════════════════════════════════════════════════
        p.setPen(Qt.PenStyle.NoPen)
        rivet_brush = QRadialGradient(center - QPointF(1, 1), 6)
        rivet_brush.setColorAt(0, QColor("#f0d880"))
        rivet_brush.setColorAt(1, QColor("#a86820"))
        p.setBrush(QBrush(rivet_brush))
        for angle in range(0, 360, 30):
            rad = math.radians(angle)
            x = center.x() + (radius - 4) * math.cos(rad)
            y = center.y() + (radius - 4) * math.sin(rad)
            p.drawEllipse(QPointF(x, y), 3, 3)

        # ════════════════════════════════════════════════════════════════
        # РИМСКИЕ ЦИФРЫ
        # ════════════════════════════════════════════════════════════════
        p.setFont(QFont("Times New Roman", 11, QFont.Weight.Bold))
        p.setPen(QPen(QColor("#402810"), 1.5))
        numbers = [
            (12, "XII"), (1, "I"), (2, "II"), (3, "III"),
            (4, "IV"), (5, "V"), (6, "VI"), (7, "VII"),
            (8, "VIII"), (9, "IX"), (10, "X"), (11, "XI")
        ]
        for hour, roman in numbers:
            angle = 90 - hour * 30
            rad = math.radians(angle)
            r = radius - 14
            x = center.x() + r * math.cos(rad) - 6
            y = center.y() - r * math.sin(rad) - 6
            p.drawText(QRectF(x, y, 18, 14), Qt.AlignmentFlag.AlignCenter, roman)

        # ════════════════════════════════════════════════════════════════
        # МИНУТНЫЕ ДЕЛЕНИЯ
        # ════════════════════════════════════════════════════════════════
        p.setPen(QPen(QColor("#5a3a18"), 1))
        for i in range(60):
            angle = 90 - i * 6
            rad = math.radians(angle)
            r1 = radius - 5
            r2 = radius - 2 if i % 5 == 0 else radius - 3
            x1 = center.x() + r1 * math.cos(rad)
            y1 = center.y() - r1 * math.sin(rad)
            x2 = center.x() + r2 * math.cos(rad)
            y2 = center.y() - r2 * math.sin(rad)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # ════════════════════════════════════════════════════════════════
        # ЧАСОВАЯ СТРЕЛКА (короткая, медная)
        # ════════════════════════════════════════════════════════════════
        hour_angle = 90 - (self._current_time.hour % 12) * 30 - self._current_time.minute * 0.5
        rad_h = math.radians(hour_angle)
        hour_len = radius * 0.45
        hour_x = center.x() + hour_len * math.cos(rad_h)
        hour_y = center.y() - hour_len * math.sin(rad_h)
        p.setPen(QPen(QColor("#b04810"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(center, QPointF(hour_x, hour_y))

        # ════════════════════════════════════════════════════════════════
        # МИНУТНАЯ СТРЕЛКА (длинная, стальная)
        # ════════════════════════════════════════════════════════════════
        min_angle = 90 - self._current_time.minute * 6
        rad_m = math.radians(min_angle)
        min_len = radius * 0.65
        min_x = center.x() + min_len * math.cos(rad_m)
        min_y = center.y() - min_len * math.sin(rad_m)
        p.setPen(QPen(QColor("#505050"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(center, QPointF(min_x, min_y))

        # ════════════════════════════════════════════════════════════════
        # ЦЕНТРАЛЬНАЯ ЗАКЛЁПКА
        # ════════════════════════════════════════════════════════════════
        p.setBrush(QBrush(QColor("#f0b040")))
        p.setPen(QPen(QColor("#a05010"), 1))
        p.drawEllipse(center, 5, 5)
        p.setBrush(QBrush(QColor("#804010")))
        p.drawEllipse(center, 2.5, 2.5)

        p.end()