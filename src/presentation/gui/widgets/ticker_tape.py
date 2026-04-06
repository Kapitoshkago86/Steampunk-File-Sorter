"""
Модуль: ticker_tape.py
Слой: presentation.gui.widgets
Назначение: Бегущая строка для отображения текущего обрабатываемого файла.
           Активируется при выполнении операций.
Зависимости: PyQt6
"""

from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QFont
from PyQt6.QtWidgets import QWidget

class TickerTape(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)
        self._text = "  ·  Выберите папку для начала работы  ·  "
        self._offset = 0
        self._active = False
        t = QTimer(self)
        t.timeout.connect(self._scroll)
        t.start(40)

    def set_text(self, txt: str):
        self._text = f"  ·  {txt}  ·  "

    def set_active(self, active: bool):
        self._active = active

    def _scroll(self):
        if self._active:
            self._offset = (self._offset + 1.5) % (len(self._text) * 9)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#3a2808"))
        bg.setColorAt(0.3, QColor("#c8a060"))
        bg.setColorAt(0.7, QColor("#d8b070"))
        bg.setColorAt(1, QColor("#2a1c04"))
        p.fillRect(0, 0, w, h, QBrush(bg))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#1a0c04")))
        for x in range(0, w, 14):
            p.drawEllipse(QRectF(x, 2, 6, 5))
            p.drawEllipse(QRectF(x, h - 7, 6, 5))
        f = QFont("Courier New", 10, QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QPen(QColor("#1a0a02")))
        txt_rep = self._text * 5
        offset = int(self._offset) % (len(self._text) * 9)
        p.drawText(QRectF(-offset, 4, w + offset + 500, h - 8),
                   Qt.AlignmentFlag.AlignVCenter, txt_rep)
        p.end()