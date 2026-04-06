"""
Модуль: steam_progress_bar.py
Слой: presentation.gui.widgets
Назначение: Кастомный горизонтальный прогресс-бар в стиле стимпанк с металлическим корпусом
           и светящейся заливкой.
Зависимости: PyQt6, theme
"""

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QPainterPath
from PyQt6.QtWidgets import QWidget, QSizePolicy

from src.presentation.gui.theme import C

class SteamProgressBar(QWidget):
    def __init__(self, color=None, h=16, parent=None):
        super().__init__(parent)
        self._v = 0
        self._col = color or C.LED_LIME
        self.setFixedHeight(h)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, v):
        old = self._v
        self._v = max(0, min(100, v))
        if self._v != old:
            self.update()
            self.repaint()  # принудительная перерисовка

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        R = h / 2

        track = QPainterPath()
        track.addRoundedRect(QRectF(0, 0, w, h), R, R)
        tg = QLinearGradient(0, 0, 0, h)
        tg.setColorAt(0, QColor("#0a0604"))
        tg.setColorAt(1, QColor("#1c0e06"))
        p.fillPath(track, QBrush(tg))
        p.setPen(QPen(C.BR_SHADOW, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(track)

        if self._v > 0:
            fw = max(h, (w - 2) * self._v / 100)
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(1, 1, fw, h - 2), R - 1, R - 1)
            fg = QLinearGradient(0, 1, 0, h - 1)
            fg.setColorAt(0, self._col.lighter(140))
            fg.setColorAt(0.4, self._col)
            fg.setColorAt(0.7, self._col.darker(110))
            fg.setColorAt(1, self._col.darker(130))
            p.fillPath(fill, QBrush(fg))

            p.setPen(QPen(QColor(0, 0, 0, 30), 1.2))
            for x in range(0, int(fw), 10):
                p.drawLine(QPointF(x, 1), QPointF(x + 4, h - 1))

            sh = QPainterPath()
            sh.addRoundedRect(QRectF(1, 1, fw * 0.98, (h - 2) * 0.45), R - 1, R - 1)
            shg = QLinearGradient(0, 1, 0, (h - 2) * 0.44)
            shg.setColorAt(0, QColor(255, 255, 255, 50))
            shg.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillPath(sh, QBrush(shg))

        p.setPen(QPen(C.BR_SHADOW, 1))
        for i in range(1, 4):
            x = w * i / 4
            p.drawLine(QPointF(x, h * 0.1), QPointF(x, h * 0.9))
        p.end()