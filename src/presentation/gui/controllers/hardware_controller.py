# -*- coding: utf-8 -*-
"""
Модуль: hardware_controller.py
Слой: presentation.gui.controllers
Назначение: Контроллер мониторинга оборудования (MVC Pattern)
"""
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime
from typing import Optional
from loguru import logger

class HardwareController(QObject):
    """Контроллер мониторинга оборудования."""

    hardware_updated = pyqtSignal(object)
    updated = pyqtSignal(object, object)

    def __init__(self, hardware_service, update_interval_ms=5000, parent=None):
        super().__init__(parent)
        self._service = hardware_service
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_hardware)
        self._timer.start(update_interval_ms)
        self._last_update: Optional[datetime] = None

    @property
    def last_hardware_info(self):
        return getattr(self._service, 'last_hardware_info', None)

    @property
    def last_recommendations(self):
        return getattr(self._service, 'last_recommendations', None)

    def refresh(self, force: bool = False):
        self._update_hardware(force=force)

    def _update_hardware(self, force: bool = False):
        """Обновление данных об оборудовании."""
        try:
            self._service.refresh(force=force)
            self._last_update = datetime.now()
            hw = self.last_hardware_info
            self.hardware_updated.emit(hw)
            self.updated.emit(hw, self.last_recommendations)
        except Exception as e:
            logger.error(f"Hardware update error: {e}")

    def get_cpu_usage(self) -> float:
        """Получить загрузку CPU."""
        return float(self._service.get_cpu_usage())

    def get_ram_usage(self) -> float:
        """Получить загрузку RAM."""
        return float(self._service.get_ram_usage())

    def get_disk_usage(self, drive: str = "") -> float:
        """Получить загрузку диска."""
        val = self._service.get_disk_usage(drive)
        return float(val) if val is not None else 0.0

    def stop(self):
        """Остановить мониторинг."""
        self._timer.stop()

    def start(self):
        """Запустить мониторинг."""
        self._timer.start()