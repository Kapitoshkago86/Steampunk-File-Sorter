# -*- coding: utf-8 -*-
"""
Модуль: steampunk_eta_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет оставшегося времени (ETA) в стиле стимпанк с цифровыми
           7-сегментными часами обратного отсчёта (ЧЧ:ММ:СС).
Высота: 80px, горизонтальное расположение.
"""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_digital_clock import (
    draw_digital_window,
    draw_glass_sheen,
    draw_pilot_lamp,
    draw_seven_segment_string,
    draw_steampunk_instrument_panel,
)


class SteampunkEtaWidget(QWidget):
    """Стимпанк-панель «ОСТАЛОСЬ» с 7-сегментным цифровым таймером ЧЧ:ММ:СС."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._seconds = 0
        self.setFixedHeight(80)
        self.setMinimumWidth(220)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_eta_seconds(self, seconds: int) -> None:
        self._seconds = max(0, int(seconds))
        self.update()

    def _format_eta(self, total_seconds: int) -> str:
        """Форматирует секунды в читаемый текстовый формат (совместимый API)."""
        if total_seconds <= 0:
            return "—"
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        secs = total_seconds % 60
        if hours > 0:
            return f"{hours} ч {minutes} м {secs} с"
        if minutes > 0:
            return f"{minutes} м {secs} с"
        return f"{secs} с"

    def _clock_digits(self) -> str:
        """Возвращает 8-символьную строку цифровых часов HH:MM:SS или '--:--:--'."""
        if self._seconds <= 0:
            return "--:--:--"
        capped = min(self._seconds, 99 * 3600 + 59 * 60 + 59)
        hours = capped // 3600
        minutes = (capped % 3600) // 60
        secs = capped % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            active = self._seconds > 0
            accent = C.LED_AMBER if active else QColor("#9a7234")

            draw_steampunk_instrument_panel(p, w, h, "ДО СТАНЦИИ", accent=accent)

            # Контрольный глазок слева от табло часов
            draw_pilot_lamp(p, 21.0, 41.0, 4.2, C.LED_AMBER, lit=active)

            # Главное окно 7-сегментных цифровых часов HH:MM:SS
            clock_rect = QRectF(33.0, 23.0, max(90.0, w - 47.0), 36.0)
            draw_digital_window(p, clock_rect, accent=accent)
            draw_seven_segment_string(
                p,
                clock_rect,
                self._clock_digits(),
                accent,
                colon_bright=True,
            )
            draw_glass_sheen(p, clock_rect)

            # Нижняя гравированная шкала подписей разрядов
            scale_rect = QRectF(clock_rect.left(), 61.5, clock_rect.width(), 12.0)
            sf = QFont("Courier New")
            sf.setPixelSize(8)
            sf.setBold(True)
            sf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
            p.setFont(sf)
            p.setPen(QPen(QColor("#b88e46" if active else "#785a2c")))
            p.drawText(scale_rect, Qt.AlignmentFlag.AlignCenter, "ЧАС  ·  МИН  ·  СЕК")
        finally:
            if p.isActive():
                p.end()
