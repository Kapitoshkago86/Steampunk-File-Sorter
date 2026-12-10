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
from loguru import logger
import psutil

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
    cpu_updated = pyqtSignal(float)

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
        self._last_cpu_percent: float = 0.0
        self._error_count: int = 0
        self._max_errors: int = 3

        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

        # Таймер обновления
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: self.refresh())
        self._timer.start(update_interval_ms)

        # Лёгкий неблокирующий таймер живого манометра CPU (раз в 1.5 сек)
        self._cpu_timer: Optional[QTimer] = QTimer(self)
        self._cpu_timer.timeout.connect(self._poll_cpu_usage)
        self._cpu_timer.start(1500)

        # Первое обновление сразу
        QTimer.singleShot(100, self.refresh)

    def _poll_cpu_usage(self) -> None:
        """Считывает мгновенную загрузку CPU без блокировки и уведомляет GUI."""
        if self._cpu_timer is None:
            return
        try:
            cpu_pct = float(psutil.cpu_percent(interval=None))
            cpu_pct = max(0.0, min(100.0, cpu_pct))
            self._last_cpu_percent = cpu_pct
            if self._last_hw is not None:
                try:
                    self._last_hw.cpu_used_percent = cpu_pct
                except Exception:
                    pass
            self.cpu_updated.emit(cpu_pct)
        except Exception as e:
            logger.debug(f"CPU poll error: {e}")

    def cleanup(self):
        """Останавливает таймеры для корректного освобождения ресурсов."""
        if hasattr(self, '_timer') and self._timer is not None:
            self._timer.stop()
            self._timer.deleteLater()
            self._timer = None
            logger.debug("HardwareInfoService timer stopped")
        if hasattr(self, '_cpu_timer') and self._cpu_timer is not None:
            self._cpu_timer.stop()
            self._cpu_timer.deleteLater()
            self._cpu_timer = None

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
        if self._timer is not None:
            self._timer.stop()
        logger.debug("HardwareInfoService stopped")

    def start(self, interval_ms: Optional[int] = None) -> None:
        """Запустить мониторинг оборудования."""
        if self._timer is None:
            return
        if interval_ms is not None and interval_ms > 0:
            self._timer.setInterval(interval_ms)
        self._timer.start()
        logger.debug("HardwareInfoService started")

    def get_cpu_usage(self) -> float:
        """Возвращает текущую загрузку CPU в процентах или 0.0."""
        if self._last_hw is None:
            return float(getattr(self, "_last_cpu_percent", 0.0) or 0.0)
        return float(getattr(self._last_hw, "cpu_used_percent", self._last_cpu_percent) or 0.0)

    def get_ram_usage(self) -> float:
        """Возвращает текущую загрузку RAM в процентах или 0.0."""
        if self._last_hw is None:
            return 0.0
        return float(getattr(self._last_hw, "ram_used_percent", 0.0) or 0.0)

    def get_disk_usage(self, drive: str) -> Optional[float]:
        """Возвращает процент заполнения указанного диска или None."""
        if self._last_hw is None or not getattr(self._last_hw, "disks", None):
            return None
        target = drive.rstrip("\\/").upper()
        for disk in self._last_hw.disks:
            disk_drive = str(getattr(disk, "drive", "")).rstrip("\\/").upper()
            if disk_drive == target:
                return float(getattr(disk, "used_percent", 0.0))
        return None

    def get_recommendation(self, key: str, default: Any = None) -> Any:
        """Возвращает рекомендованное значение по ключу или default."""
        if not self._last_rec:
            return default
        return self._last_rec.get(key, default)
