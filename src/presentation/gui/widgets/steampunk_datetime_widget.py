# -*- coding: utf-8 -*-
"""
Модуль: steampunk_datetime_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет хронометра в стиле стимпанк с большими 7-сегментными
           цифровыми часами (ЧЧ:ММ:СС) и барабанной строкой даты.
Высота: 80px, горизонтальное расположение.
"""

from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSlot
from PyQt6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_digital_clock import (
    draw_digital_window,
    draw_glass_sheen,
    draw_pilot_lamp,
    draw_seven_segment_string,
    draw_steampunk_instrument_panel,
)


class SteampunkDateTimeWidget(QWidget):
    """Стимпанк-панель «ХРОНОМЕТР» с цифровыми часами и механической датой."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_time = datetime.now()
        self.setFixedHeight(80)
        self.setMinimumWidth(226)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @pyqtSlot(datetime)
    def set_time(self, dt: datetime) -> None:
        self._current_time = dt
        self.update()

    def _draw_drum_calendar(self, p: QPainter, rect: QRectF) -> None:
        """Рисует нижнюю механическую планку даты с 3 окошками: ДД | ММ | ГГГГ."""
        bg = QLinearGradient(0, rect.top(), 0, rect.bottom())
        bg.setColorAt(0.0, QColor("#0d0703"))
        bg.setColorAt(0.5, QColor("#180e06"))
        bg.setColorAt(1.0, QColor("#0b0602"))
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor("#78521a"), 0.9))
        p.drawRoundedRect(rect, 3.0, 3.0)

        parts = (
            (self._current_time.strftime("%d"), 0.25),
            (self._current_time.strftime("%m"), 0.25),
            (self._current_time.strftime("%Y"), 0.50),
        )
        df = QFont("Courier New")
        df.setPixelSize(10)
        df.setBold(True)
        p.setFont(df)

        cur_x = rect.left()
        for idx, (text, share) in enumerate(parts):
            cw = rect.width() * share
            cell = QRectF(cur_x, rect.top(), cw, rect.height())
            if idx > 0:
                p.setPen(QPen(QColor("#6d4916"), 0.9))
                p.drawLine(QPointF(cur_x, rect.top() + 2.0), QPointF(cur_x, rect.bottom() - 2.0))
            p.setPen(QPen(QColor(0, 0, 0, 175)))
            p.drawText(cell.translated(0.6, 0.6), Qt.AlignmentFlag.AlignCenter, text)
            p.setPen(QPen(QColor("#ebd08a")))
            p.drawText(cell, Qt.AlignmentFlag.AlignCenter, text)
            cur_x += cw

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            clock_col = QColor("#ffbe3b")

            draw_steampunk_instrument_panel(p, w, h, "ХРОНОМЕТР", accent=C.BR_SHINE)

            # Мигающий изумрудный глазок живого хода хронометра
            pulse_on = (self._current_time.second % 2) == 0
            draw_pilot_lamp(p, 21.0, 40.0, 4.0, C.LED_TEAL, lit=pulse_on)

            # Большое окно 7-сегментных цифровых часов HH:MM:SS
            clock_rect = QRectF(33.0, 22.5, max(90.0, w - 47.0), 34.0)
            draw_digital_window(p, clock_rect, accent=clock_col)
            time_str = self._current_time.strftime("%H:%M:%S")
            draw_seven_segment_string(
                p,
                clock_rect,
                time_str,
                clock_col,
                colon_bright=pulse_on,
            )
            draw_glass_sheen(p, clock_rect)

            # Нижняя барабанная планка даты
            cal_rect = QRectF(clock_rect.left(), 59.5, clock_rect.width(), 14.5)
            self._draw_drum_calendar(p, cal_rect)
        finally:
            if p.isActive():
                p.end()
