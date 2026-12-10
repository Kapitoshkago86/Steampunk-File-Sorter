# -*- coding: utf-8 -*-
"""
Модуль: steampunk_percent_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет процента выполнения в стиле стимпанк с паровым водомерным
           стеклом и цифровым 7-сегментным индикатором.
Высота: 80px, горизонтальное расположение.
"""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_digital_clock import (
    draw_digital_window,
    draw_glass_sheen,
    draw_pilot_lamp,
    draw_seven_segment_string,
    draw_steampunk_instrument_panel,
)


class SteampunkPercentWidget(QWidget):
    """Стимпанк-панель «ВЫПОЛНЕНО» с водомерной трубкой и 7-сегментным табло."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self.setFixedHeight(80)
        self.setMinimumWidth(186)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_value(self, value: int) -> None:
        self._value = max(0, min(100, int(value)))
        self.update()

    def _active_color(self) -> QColor:
        if self._value >= 100:
            return C.LED_GREEN
        if self._value >= 50:
            return C.BR_SHINE
        if self._value > 0:
            return C.LED_AMBER
        return QColor("#9a7234")

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            val_col = self._active_color()

            draw_steampunk_instrument_panel(p, w, h, "ХОД РЕЙСА", accent=val_col)

            # ── 1. Верхнее водомерное стекло давления (прогресс-трубка) ──
            cap_w = 5.5
            tube = QRectF(18.0, 23.0, max(20.0, w - 36.0), 13.0)
            track_g = QLinearGradient(0, tube.top(), 0, tube.bottom())
            track_g.setColorAt(0.0, QColor("#060402"))
            track_g.setColorAt(0.5, QColor("#150b04"))
            track_g.setColorAt(1.0, QColor("#080502"))
            p.setBrush(QBrush(track_g))
            p.setPen(QPen(QColor("#5a3a12"), 1.0))
            p.drawRoundedRect(tube, 3.0, 3.0)

            if self._value > 0:
                fill_w = max(4.0, (tube.width() - 2.0) * (self._value / 100.0))
                fg = QLinearGradient(0, tube.top(), 0, tube.bottom())
                fg.setColorAt(0.0, val_col.lighter(145))
                fg.setColorAt(0.45, val_col)
                fg.setColorAt(1.0, val_col.darker(155))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(fg))
                p.drawRoundedRect(QRectF(tube.left() + 1.0, tube.top() + 1.5, fill_w, tube.height() - 3.0), 2.0, 2.0)

            # Риски делений 25% / 50% / 75% и блик стеклянной трубки
            p.setPen(QPen(QColor(225, 180, 96, 85), 0.85))
            for frac in (0.25, 0.50, 0.75):
                tx = tube.left() + tube.width() * frac
                p.drawLine(QPointF(tx, tube.top() + 1.5), QPointF(tx, tube.top() + 5.0))
                p.drawLine(QPointF(tx, tube.bottom() - 5.0), QPointF(tx, tube.bottom() - 1.5))

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(255, 245, 220, 42)))
            p.drawRoundedRect(QRectF(tube.left() + 2.0, tube.top() + 1.5, tube.width() - 4.0, 3.2), 1.5, 1.5)

            # Латунные торцевые муфты по краям водомерной трубки
            for cx in (tube.left() - cap_w + 1.0, tube.right() - 1.0):
                cg = QLinearGradient(0, tube.top() - 1.0, 0, tube.bottom() + 1.0)
                cg.setColorAt(0.0, QColor("#2a1605"))
                cg.setColorAt(0.35, QColor("#efc862"))
                cg.setColorAt(1.0, QColor("#3a2008"))
                p.setBrush(QBrush(cg))
                p.setPen(QPen(QColor("#180b02"), 0.8))
                p.drawRoundedRect(QRectF(cx, tube.top() - 1.0, cap_w, tube.height() + 2.0), 1.8, 1.8)

            # ── 2. Нижнее 7-сегментное цифровое табло + контрольный глазок ──
            draw_pilot_lamp(
                p,
                x := 22.0,
                56.5,
                4.3,
                C.LED_GREEN if self._value >= 100 else C.LED_AMBER,
                lit=self._value > 0,
            )

            win_left = x + 12.0
            win_rect = QRectF(win_left, 41.5, max(50.0, w - win_left - 14.0), 30.0)
            draw_digital_window(p, win_rect, accent=val_col)
            txt = f"{self._value:>3d}%"
            draw_seven_segment_string(p, win_rect, txt, val_col)
            draw_glass_sheen(p, win_rect)
        finally:
            if p.isActive():
                p.end()
