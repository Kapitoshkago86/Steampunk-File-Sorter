# -*- coding: utf-8 -*-
"""
Модуль: ticker_tape.py
Слой: presentation.gui.widgets
Назначение: Бегущая строка (перфолента) для отображения текущего обрабатываемого файла.
           Запускает прокрутку только во время активной операции.
Зависимости: PyQt6
"""

from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget


class TickerTape(QWidget):
    DEFAULT_TEXT = "Подайте перфокарты со Склада отправления для запуска машины"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)
        self._raw_text = self.DEFAULT_TEXT
        self._text = f"  ·  {self.DEFAULT_TEXT}  ·  "
        self._offset = 0.0
        self._active = False
        self._animations_enabled = True
        self._font = QFont("Courier New", 10, QFont.Weight.Bold)
        self._text_px_width = max(1, QFontMetrics(self._font).horizontalAdvance(self._text))

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._scroll)

    def set_text(self, txt: str):
        clean = txt or self.DEFAULT_TEXT
        if clean == self._raw_text:
            return
        self._raw_text = clean
        self._text = f"  ·  {clean}  ·  "
        self._text_px_width = max(1, QFontMetrics(self._font).horizontalAdvance(self._text))
        self._offset = self._offset % self._text_px_width
        self.update()

    def reset_text(self):
        self.set_text(self.DEFAULT_TEXT)
        self._offset = 0.0
        self.update()

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if not self._animations_enabled:
            self._timer.stop()
            self._offset = 0.0
            self.update()
        elif self._active and self.isVisible() and not self._timer.isActive():
            self._timer.start(40)

    def set_active(self, active: bool):
        self._active = bool(active)
        if self._active and self._animations_enabled and self.isVisible():
            if not self._timer.isActive():
                self._timer.start(40)
        else:
            self._timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._active and self._animations_enabled and not self._timer.isActive():
            self._timer.start(40)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def _scroll(self):
        if self._active:
            self._offset = (self._offset + 1.5) % self._text_px_width
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#3a2808"))
        bg.setColorAt(0.3, QColor("#c8a060"))
        bg.setColorAt(0.7, QColor("#d8b070"))
        bg.setColorAt(1, QColor("#2a1c04"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Перфорация ленты
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#1a0c04")))
        for x in range(0, w, 14):
            p.drawEllipse(QRectF(x, 2, 6, 5))
            p.drawEllipse(QRectF(x, h - 7, 6, 5))

        p.setFont(self._font)
        p.setPen(QPen(QColor("#1a0a02")))
        step = self._text_px_width
        offset = int(self._offset) % step
        repeats = max(2, int(w / step) + 3)
        txt_rep = self._text * repeats
        p.drawText(
            QRectF(-offset, 4, w + offset + step, h - 8),
            Qt.AlignmentFlag.AlignVCenter,
            txt_rep,
        )

        # Механические прорези-щёчки и тень подачи перфоленты по краям
        for sx, reverse in ((0, False), (w - 18, True)):
            vg = QLinearGradient(sx, 0, sx + 18, 0)
            vg.setColorAt(0.0 if not reverse else 1.0, QColor(18, 10, 4, 210))
            vg.setColorAt(1.0 if not reverse else 0.0, QColor(18, 10, 4, 0))
            p.fillRect(sx, 0, 18, h, QBrush(vg))

        # Внешняя латунная окантовка канала ленты
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#7a5010"), 1.5))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 3, 3)
        p.end()
