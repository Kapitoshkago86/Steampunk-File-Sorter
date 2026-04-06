# -*- coding: utf-8 -*-
"""
Модуль: hardware_controller.py
Слой: presentation.gui.controllers
Назначение: Контроллер мониторинга оборудования (MVC Pattern)
"""
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime
from typing import Optional, Dict, Any
from loguru import logger

class HardwareController(QObject):
    """Контроллер мониторинга оборудования."""

    hardware_updated = pyqtSignal(object)

    def __init__(self, hardware_service, update_interval_ms=5000, parent=None):
        super().__init__(parent)
        self._service = hardware_service
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_hardware)
        self._timer.start(update_interval_ms)
        self._last_update: Optional[datetime] = None

    def _update_hardware(self):
        """Обновление данных об оборудовании."""
        try:
            self._service.refresh()
            self._last_update = datetime.now()
            self.hardware_updated.emit(self._service.get_hardware_info())
        except Exception as e:
            logger.error(f"Hardware update error: {e}")

    def get_cpu_usage(self) -> float:
        """Получить загрузку CPU."""
        return self._service.get_cpu_percent()

    def get_ram_usage(self) -> float:
        """Получить загрузку RAM."""
        return self._service.get_ram_percent()

    def get_disk_usage(self) -> float:
        """Получить загрузку диска."""
        return self._service.get_disk_percent()

    def stop(self):
        """Остановить мониторинг."""
        self._timer.stop()

    def start(self):
        """Запустить мониторинг."""
        self._timer.start()