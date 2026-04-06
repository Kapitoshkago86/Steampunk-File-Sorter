#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

║  STEAMPUNK ETA DISPLAY — Компактный индикатор времени прибытия            ║
║  Уменьшенная ширина • 3 секции (Ч М С) • Стимпанк-стиль                   ║

"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel

class EtaSegment(QWidget):
    """Один сегмент ETA (часы, минуты или секунды) с 2 цифрами."""

    def __init__(self, value=0, label="Ч", parent=None):
        super().__init__(parent)
        self._value = value
        self._label = label
        self.setFixedSize(55, 48)  # Уменьшено с 70x55
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_value(self, value: int):
        self._value = max(0, min(99, value))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#1e1006"))
        bg.setColorAt(0.5, QColor("#2a1808"))
        bg.setColorAt(1, QColor("#1a0c04"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Рамка
        p.setPen(QPen(QColor("#b08820"), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1.5, 1.5, w - 3, h - 3), 3, 3)

        # Заклёпки
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#c89020")))
        for x, y in [(4, 4), (w - 4, 4), (4, h - 4), (w - 4, h - 4)]:
            p.drawEllipse(QPointF(x, y), 2, 2)

        # Цифры
        s = f"{self._value:02d}"
        p.setFont(QFont("Courier New", 14, QFont.Weight.Bold))

        # Свечение
        glow = QRadialGradient(QPointF(w / 2, h / 2), 20)
        glow.setColorAt(0, QColor(100, 255, 100, 60))
        glow.setColorAt(1, QColor(0, 100, 0, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(w / 2, h / 2), 16, 16)

        # Цифры
        p.setPen(QPen(QColor("#80ff80"), 1.5))
        p.drawText(QRectF(0, 6, w, 24), Qt.AlignmentFlag.AlignCenter, s)

        # Подпись
        p.setFont(QFont("Georgia", 8, QFont.Weight.Bold))
        p.setPen(QPen(QColor("#b09050"), 1))
        p.drawText(QRectF(0, h - 14, w, 12), Qt.AlignmentFlag.AlignCenter, self._label)

        p.end()

class SteampunkEtaDisplay(QWidget):
    """Компактный стимпанк-дисплей ETA."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hours = 0
        self._minutes = 0
        self._seconds = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 3 сегмента
        self.seg_hours = EtaSegment(0, "Ч")
        self.seg_minutes = EtaSegment(0, "М")
        self.seg_seconds = EtaSegment(0, "С")

        layout.addWidget(self.seg_hours)
        layout.addWidget(self.seg_minutes)
        layout.addWidget(self.seg_seconds)

        self.setMinimumWidth(175)  # Уменьшено с 230
        self.setFixedHeight(65)    # Уменьшено с 75
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_eta_seconds(self, seconds: int):
        seconds = max(0, int(seconds))

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        hours = min(hours, 99)

        if self._hours != hours or self._minutes != minutes or self._seconds != secs:
            self._hours = hours
            self._minutes = minutes
            self._seconds = secs

            self.seg_hours.set_value(hours)
            self.seg_minutes.set_value(minutes)
            self.seg_seconds.set_value(secs)

    def reset(self):
        self.set_eta_seconds(0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#150c04"))
        bg.setColorAt(1, QColor("#0d0804"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Рамка
        p.setPen(QPen(QColor("#5a3808"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 4, 4)

        p.end()