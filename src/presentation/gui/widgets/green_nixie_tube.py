#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль: green_nixie_tube.py
Слой: presentation.gui.widgets
Назначение: Nixie-лампа с зелёным свечением для отображения цифр и символов.
"""

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget

class GreenNixieTube(QWidget):
    """Nixie-лампа с зелёным неоновым свечением."""

    def __init__(self, char="0", tube_w=26, parent=None):
        super().__init__(parent)
        self._char = char
        self.setFixedSize(tube_w, int(tube_w * 1.9))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_char(self, c: str):
        if self._char != c:
            self._char = c
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Основание
        base_h = h * 0.15
        p.setBrush(QBrush(QColor("#1e1006")))
        p.setPen(QPen(QColor("#4a3008"), 1))
        p.drawRoundedRect(QRectF(w * 0.1, h - base_h - 2, w * 0.8, base_h), 2, 2)

        # Стеклянная колба
        p.setBrush(QBrush(QColor(20, 15, 10, 150)))
        p.setPen(QPen(QColor(100, 80, 60, 100), 1.2))
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - base_h - 4), 8, 8)

        # Сетка
        p.setPen(QPen(QColor(150, 120, 80, 30), 0.5))
        for x in range(int(w * 0.2), int(w * 0.8), 4):
            p.drawLine(x, int(h * 0.1), x, int(h * 0.7))
        for y in range(int(h * 0.1), int(h * 0.7), 4):
            p.drawLine(int(w * 0.2), y, int(w * 0.8), y)

        # Зелёное свечение
        if self._char.strip():
            # Радиальный градиент зелёного цвета
            glow = QRadialGradient(QPointF(w / 2, h / 2), w * 0.8)
            glow.setColorAt(0, QColor(100, 255, 100, 200))
            glow.setColorAt(0.5, QColor(50, 200, 50, 150))
            glow.setColorAt(1, QColor(0, 100, 0, 0))
            p.setBrush(QBrush(glow))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(0, h * 0.1, w, h * 0.6))

            # Рисуем символ
            f = QFont("Georgia", int(h * 0.45), QFont.Weight.Bold)
            p.setFont(f)

            # Тень
            p.setPen(QPen(QColor(0, 80, 0, 150), 3))
            p.drawText(QRectF(0, h * 0.05, w, h * 0.65),
                       Qt.AlignmentFlag.AlignCenter, self._char)

            # Основная яркая цифра
            p.setPen(QPen(QColor(200, 255, 200)))
            p.drawText(QRectF(0, h * 0.05, w, h * 0.65),
                       Qt.AlignmentFlag.AlignCenter, self._char)

        # Блик
        glare = QLinearGradient(w * 0.2, 0, w * 0.5, 0)
        glare.setColorAt(0, QColor(255, 255, 255, 40))
        glare.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(glare))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(w * 0.15, h * 0.1, w * 0.15, h * 0.5), 4, 4)

        p.end()