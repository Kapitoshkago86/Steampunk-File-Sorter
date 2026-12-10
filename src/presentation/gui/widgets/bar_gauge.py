"""
Модуль: bar_gauge.py
Слой: presentation.gui.widgets
Назначение: Горизонтальный манометр с латунным корпусом и светящимся индикатором.
           Используется внутри SystemCard для отображения давления пара (загрузки).
Зависимости: PyQt6, theme
"""

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QLinearGradient, QRadialGradient
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C

class BarGauge(QWidget):
    """Горизонтальный манометр с латунным корпусом и светящимся индикатором."""

    def __init__(self, value=35.0, max_v=100.0, lbl_l="", lbl_r="",
                 color="green", parent=None):
        super().__init__(parent)
        self.value = value
        self.max_v = max_v
        self.lbl_l = lbl_l
        self.lbl_r = lbl_r
        self.color = color
        self.setMinimumHeight(32)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def _fill_colors(self):
        if self.color == "green":
            return QColor("#2ecc71"), QColor("#27ae60")
        if self.color == "amber":
            return QColor("#f39c12"), QColor("#d35400")
        return QColor("#3498db"), QColor("#2980b9")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Метки (пергаментные) — сначала задаём шрифт, затем измеряем метрики
        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        fm = p.fontMetrics()
        lh = fm.height()
        by = lh - 4
        bh = max(8, h - by - 4)

        p.setPen(QPen(C.TXT_DIM))
        if self.lbl_l:
            p.drawText(4, lh - 2, self.lbl_l)
        if self.lbl_r:
            tw = p.fontMetrics().horizontalAdvance(self.lbl_r)
            p.drawText(w - tw - 4, lh - 2, self.lbl_r)

        # ── Корпус (Латунь) ──
        rect = QRectF(0, by, w, bh)
        bg_g = QLinearGradient(0, by, 0, by + bh)
        bg_g.setColorAt(0, C.BR_DARK)
        bg_g.setColorAt(0.5, C.BR_MID)
        bg_g.setColorAt(1, C.BR_SHADOW)
        p.setBrush(QBrush(bg_g))
        p.setPen(QPen(C.BR_DARK.darker(150), 1.2))
        p.drawRoundedRect(rect, 4, 4)

        # ── Внутренний пропил ──
        inner_rect = QRectF(3, by + 3, w - 6, bh - 6)
        p.setBrush(QBrush(C.BG_DARK))
        p.setPen(QPen(C.BR_SHADOW, 1))
        p.drawRoundedRect(inner_rect, 2, 2)

        # ── Заливка (Индикатор) ──
        ratio = max(0.0, min(1.0, self.value / self.max_v)) if self.max_v > 0 else 0.0
        val_w = ratio * max(0.0, w - 10)
        if val_w > 0:
            c_main, c_dark = self._fill_colors()
            ig = QLinearGradient(0, by + 5, 0, by + bh - 5)
            ig.setColorAt(0, c_main.lighter(130))
            ig.setColorAt(0.5, c_main)
            ig.setColorAt(1, c_dark)

            p.setBrush(QBrush(ig))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(5, by + 5, val_w, bh - 10), 1, 1)

            # Эффект свечения (Bloom)
            glow = QRadialGradient(QPointF(5 + val_w, by + bh / 2), 15)
            glow.setColorAt(0, QColor(c_main.red(), c_main.green(), c_main.blue(), 150))
            glow.setColorAt(1, QColor(c_main.red(), c_main.green(), c_main.blue(), 0))
            p.setBrush(QBrush(glow))
            p.drawEllipse(QRectF(5 + val_w - 10, by + bh / 2 - 10, 20, 20))

        # ── Стеклянная трубка (Блик) ──
        glare = QLinearGradient(0, by + 3, 0, by + bh - 3)
        glare.setColorAt(0, QColor(255, 255, 255, 40))
        glare.setColorAt(0.3, QColor(255, 255, 255, 10))
        glare.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(glare))
        p.drawRoundedRect(inner_rect, 2, 2)

        # Деления (на корпусе)
        p.setPen(QPen(C.BR_DARK.darker(120), 1))
        for i in range(1, 10):
            x = (i / 10.0) * w
            p.drawLine(int(x), int(by + 1), int(x), int(by + 3))
            p.drawLine(int(x), int(by + bh - 3), int(x), int(by + bh - 1))

        p.end()