# -*- coding: utf-8 -*-
"""
Модуль: time_controller.py
Слой: presentation.gui.controllers
Назначение: Контроллер времени (MVC Pattern)
"""
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime
from loguru import logger

class TimeController(QObject):
    """Контроллер времени."""

    time_updated = pyqtSignal(datetime)
    minute_changed = pyqtSignal(datetime)

    def __init__(self, time_service, parent=None):
        super().__init__(parent)
        self._service = time_service
        self._last_minute = None

        # Таймер обновления (1 секунда)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)

    def _tick(self):
        """Обновление времени."""
        now = self._service.get_current_datetime()
        self.time_updated.emit(now)

        # Эмитим minute_changed только при смене минуты
        if self._last_minute is None or now.minute != self._last_minute.minute:
            self.minute_changed.emit(now)
            self._last_minute = now

    def get_current_datetime(self) -> datetime:
        """Получить текущее время."""
        return self._service.get_current_datetime()

    def format_datetime(self, dt: datetime) -> str:
        """Форматировать дату и время."""
        return self._service.format_datetime(dt)

    def stop(self):
        """Остановить таймер."""
        self._timer.stop()

    def start(self):
        """Запустить таймер."""
        self._timer.start()