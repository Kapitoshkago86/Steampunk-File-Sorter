"""
Модуль: steam_button.py
Слой: presentation.gui.widgets
Назначение: Кастомная кнопка в стиле стимпанк с металлическим градиентом,
           эффектами наведения и нажатия. Поддерживает иконку (символ) и текст.
Зависимости: PyQt6, theme
"""

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QLinearGradient, QPainterPath
from PyQt6.QtWidgets import QPushButton

from src.presentation.gui.theme import C

class SteamButton(QPushButton):
    BRASS = "b"
    GREEN = "g"
    RED = "r"
    DARK = "d"
    TEAL = "t"
    ORANGE = "o"

    def __init__(self, text="", style=BRASS, icon_char="", min_h=38, parent=None):
        super().__init__(parent)
        self.setText(text)
        self._sty = style
        self._ico = icon_char
        self._hover = False
        self._press = False
        self.setMinimumHeight(min_h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        self._press = True
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._press = False
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        R = min(h / 2, 12)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), R, R)

        if not self.isEnabled():
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0, QColor("#2a1608"))
            g.setColorAt(1, QColor("#1a0c04"))
            p.fillPath(path, QBrush(g))
            p.setPen(QPen(QColor("#3a2208"), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setPen(QPen(QColor("#4a3020")))
            p.setFont(QFont("Georgia", 9, QFont.Weight.Bold))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, self.text())
            p.end()
            return

        ofs = 1 if self._press else 0
        g = QLinearGradient(0, ofs, 0, h)
        SCHEMES = {
            self.BRASS:  ((C.BR_GLOW, C.BR_LIGHT, C.BR_BASE, C.BR_MID),
                          C.BR_GLOW if self._hover else C.BR_BASE, C.TXT_GOLD),
            self.GREEN:  ((QColor("#50c020"), QColor("#38901a"), QColor("#206010"), QColor("#103408")),
                          QColor("#70e030"), QColor("#c0ff80")),
            self.RED:    ((QColor("#d03010"), QColor("#901808"), QColor("#601008"), QColor("#380806")),
                          QColor("#e04020"), QColor("#ff9060")),
            self.TEAL:   ((QColor("#20b890"), QColor("#107860"), QColor("#085040"), QColor("#043028")),
                          QColor("#30d0a8"), QColor("#80f0d0")),
            self.ORANGE: ((QColor("#f06820"), QColor("#b84018"), QColor("#7a2810"), QColor("#401808")),
                          QColor("#ff8030"), QColor("#ffc080")),
            self.DARK:   ((QColor("#4a2a10"), QColor("#3a1e08"), QColor("#2a1408"), QColor("#1a0c04")),
                          C.BR_DARK, C.TXT_CREAM),
        }
        stops, border, tc = SCHEMES.get(self._sty, SCHEMES[self.BRASS])
        if self._hover:
            g.setColorAt(0, stops[0])
            g.setColorAt(0.3, stops[1])
            g.setColorAt(0.7, stops[2])
            g.setColorAt(1, stops[3])
        else:
            g.setColorAt(0, stops[1] if not self._press else stops[3])
            g.setColorAt(0.4, stops[2])
            g.setColorAt(1, stops[3])

        p.fillPath(path, QBrush(g))
        p.setPen(QPen(border, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        p.setPen(QPen(border.darker(120), 0.8))
        for y in [h * 0.28, h * 0.5, h * 0.72]:
            p.drawLine(QPointF(4, y), QPointF(8, y))
            p.drawLine(QPointF(w-8, y), QPointF(w-4, y))

        hl = QPainterPath()
        hl.addRoundedRect(QRectF(3, 3, w - 6, h * 0.42), R - 2, R - 2)
        hg = QLinearGradient(0, 3, 0, h * 0.44)
        hg.setColorAt(0, QColor(255, 255, 255, 50 if not self._press else 10))
        hg.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(hl, QBrush(hg))

        txt = (self._ico + "  " if self._ico else "") + self.text()
        p.setFont(QFont("Georgia", 10, QFont.Weight.Bold))
        p.setPen(QPen(QColor(0, 0, 0, 110)))
        p.drawText(QRectF(1, 1, w, h), Qt.AlignmentFlag.AlignCenter, txt)
        p.setPen(QPen(tc.darker(115) if self._press else tc))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, txt)
        p.end()