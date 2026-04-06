# -*- coding: utf-8 -*-
"""
Модуль: hardware_info_service.py
Слой: infrastructure.hardware
Назначение: QObject-сервис для периодического сбора информации об оборудовании.
            Эмитирует сигнал updated с HardwareInfo и рекомендациями.
            Использует кэширование для снижения нагрузки на систему.

Зависимости: PyQt6, infrastructure.hardware.hardware_provider
"""
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from typing import Optional, Dict, Any
from datetime import datetime
from loguru import logger

from src.infrastructure.hardware.hardware_provider import (
    collect_hardware_info,
    recommend_settings,
    clear_cache
)
from src.domain.interfaces.hardware_info import HardwareInfo

class HardwareInfoService(QObject):
    """
    Сервис информации об оборудовании.

    Периодически собирает данные об оборудовании системы и эмитит сигнал updated.
    Использует кэширование для оптимизации производительности.

    Signals:
        updated: Эмитится при обновлении данных (HardwareInfo, Dict[str, Any])

    Attributes:
        last_hardware_info: Последние данные об оборудовании
        last_recommendations: Последние рекомендации
        is_available: Флаг доступности данных

    Example:
        >>> service = HardwareInfoService()
        >>> service.updated.connect(on_hardware_updated)
        >>> service.refresh()
    """

    updated = pyqtSignal(object, object)  # HardwareInfo, Dict[str, Any]

    def __init__(self, update_interval_ms: int = 30000, parent=None):
        """
        Инициализация сервиса.

        Args:
            update_interval_ms: Интервал обновления в миллисекундах (по умолчанию 30000)
            parent: Родительский QObject
        """
        super().__init__(parent)
        logger.debug("HardwareInfoService initialized")

        self._last_hw: Optional[HardwareInfo] = None
        self._last_rec: Optional[Dict[str, Any]] = None
        self._error_count: int = 0
        self._max_errors: int = 3

        # Таймер обновления
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(update_interval_ms)

        # Первое обновление сразу
        QTimer.singleShot(100, self.refresh)

    def cleanup(self):
        """Останавливает таймер для корректного освобождения ресурсов."""
        if hasattr(self, '_timer') and self._timer is not None:
            self._timer.stop()
            self._timer.deleteLater()
            self._timer = None
            logger.debug("HardwareInfoService timer stopped")

    def deleteLater(self):
        """Переопределён для корректной остановки таймера."""
        self.cleanup()
        super().deleteLater()

    @property
    def last_hardware_info(self) -> Optional[HardwareInfo]:
        """Получить последние данные об оборудовании."""
        return self._last_hw

    @property
    def last_recommendations(self) -> Optional[Dict[str, Any]]:
        """Получить последние рекомендации."""
        return self._last_rec

    @property
    def is_available(self) -> bool:
        """
        Проверить доступность данных об оборудовании.

        Returns:
            bool: True если данные доступны
        """
        return (
            self._last_hw is not None and
            self._last_hw.cpu_model != "Неизвестно"
        )

    def refresh(self, force: bool = False) -> None:
        """
        Принудительное или плановое обновление информации.

        Args:
            force: Принудительное обновление (сброс кэша)
        """
        # Защита: если таймер удалён — сервис остановлен
        if self._timer is None:
            return
        try:
            logger.debug("Refreshing hardware info...")

            # Сбрасываем кэш при принудительном обновлении
            if force:
                clear_cache()

            hw = collect_hardware_info(force_refresh=force)
            rec = recommend_settings(hw)

            self._last_hw = hw
            self._last_rec = rec
            self._error_count = 0  # сброс счётчика ошибок

            self.updated.emit(hw, rec)

        except Exception as e:
            logger.error(f"Hardware info refresh error: {e}")
            self._error_count += 1

            if self._error_count >= self._max_errors:
                logger.warning(f"Hardware monitoring disabled after {self._max_errors} errors")
                self._timer.stop()

    def stop(self) -> None:
        """Остановить мониторинг оборудования."""
        self._timer.stop()
        logger.debug("HardwareInfoService stopped")

    def start(self) -> None:
        """Запустить мониторинг оборудования."""
        self._timer.start()
        logger.debug("HardwareInfoService started")
