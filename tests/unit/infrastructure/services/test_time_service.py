# -*- coding: utf-8 -*-
"""
Тесты для сервиса времени (TimeService).
Проверяет работу таймера, эмитирование сигналов.
"""
import pytest
from datetime import datetime
from unittest.mock import Mock, patch
from PyQt6.QtCore import QTimer
from src.infrastructure.services.time_service import TimeService

class TestTimeService:
    """Тесты сервиса времени."""

    @pytest.fixture
    def service(self, qtbot):
        """Создаёт сервис для тестов."""
        return TimeService()

    def test_service_init(self, service):
        """Инициализация сервиса."""
        assert isinstance(service._timer, QTimer)
        assert service._timer.interval() == 60000  # 1 минута
        assert service._timer.isActive() is True

    def test_service_timer_started(self, service):
        """Таймер запущен."""
        assert service._timer.isActive() is True

    def test_service_minute_changed_signal(self, service, qtbot):
        """Сигнал minute_changed эмитится."""
        signals_received = []
        service.minute_changed.connect(lambda dt: signals_received.append(dt))

        # Эмитируем сигнал вручную
        service._tick()

        assert len(signals_received) == 1
        assert isinstance(signals_received[0], datetime)

    def test_service_get_current_datetime(self, service):
        """Получение текущего времени."""
        dt = service.get_current_datetime()
        assert isinstance(dt, datetime)
        # Время должно быть близким к текущему
        now = datetime.now()
        time_diff = abs((now - dt).total_seconds())
        assert time_diff < 1  # Разница не более 1 секунды

    def test_service_format_datetime(self, service):
        """Форматирование даты и времени."""
        dt = datetime(2024, 12, 25, 15, 30, 45)
        formatted = service.format_datetime(dt)
        assert formatted == "25.12.2024 · 15:30"

    def test_service_format_datetime_single_digit(self, service):
        """Форматирование с однозначными числами."""
        dt = datetime(2024, 1, 5, 9, 5, 5)
        formatted = service.format_datetime(dt)
        assert formatted == "05.01.2024 · 09:05"

    def test_service_tick_updates_time(self, service, qtbot):
        """_tick обновляет время."""
        signals = []
        service.minute_changed.connect(lambda dt: signals.append(dt))

        service._tick()

        assert len(signals) == 1
        assert isinstance(signals[0], datetime)

    def test_service_timer_timeout_calls_tick(self, service, qtbot):
        """Таймаут таймера вызывает _tick и эмитит minute_changed."""
        emitted = []
        service.minute_changed.connect(lambda dt: emitted.append(dt))
        service._timer.timeout.emit()
        assert len(emitted) == 1

    def test_service_inherits_from_qobject(self, service):
        """Наследование от QObject."""
        from PyQt6.QtCore import QObject
        assert isinstance(service, QObject)

    def test_service_inherits_from_time_service_interface(self, service):
        """Наследование от TimeServiceInterface."""
        from src.domain.interfaces.time_service import TimeService as TimeServiceInterface
        assert isinstance(service, TimeServiceInterface)

    def test_service_metaclass_compatibility(self):
        """Совместимость метакласса."""
        # Проверяем, что класс может быть создан
        service = TimeService()
        assert service is not None

    def test_service_format_datetime_midnight(self, service):
        """Форматирование полуночи."""
        dt = datetime(2024, 1, 1, 0, 0, 0)
        formatted = service.format_datetime(dt)
        assert formatted == "01.01.2024 · 00:00"

    def test_service_format_datetime_end_of_day(self, service):
        """Форматирование конца дня."""
        dt = datetime(2024, 12, 31, 23, 59, 59)
        formatted = service.format_datetime(dt)
        assert formatted == "31.12.2024 · 23:59"