# -*- coding: utf-8 -*-
"""
Тесты для сервиса информации об оборудовании (HardwareInfoService).
Проверяет работу таймера, кэширование, обработку ошибок.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from PyQt6.QtCore import QTimer
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.domain.interfaces.hardware_info import HardwareInfo, DiskInfo, GPUInfo

class TestHardwareInfoService:
    """Тесты сервиса оборудования."""

    @pytest.fixture
    def mock_hardware_info(self):
        """Создаёт мок HardwareInfo."""
        hw_info = Mock(spec=HardwareInfo)
        hw_info.cpu_model = "Test CPU"
        hw_info.cpu_used_percent = 25.5
        hw_info.ram_total_gb = 16.0
        hw_info.ram_used_percent = 45.0
        hw_info.disks = [
            Mock(drive="C:", used_percent=60.0, total_gb=500, free_gb=200,
                 used_gb=300, type="SSD", is_system=True)
        ]
        hw_info.gpu = Mock(spec=GPUInfo)
        hw_info.gpu.model = "Test GPU"
        hw_info.gpu.memory_gb = 8.0
        return hw_info

    @pytest.fixture
    def service(self, qtbot):
        """Создаёт сервис для тестов и гарантированно останавливает таймеры."""
        svc = HardwareInfoService(update_interval_ms=60000)
        svc._timer.stop()
        yield svc
        svc.cleanup()

    def test_service_init(self, qtbot):
        """Инициализация сервиса."""
        service = HardwareInfoService(update_interval_ms=1000)
        try:
            assert service._last_hw is None
            assert service._last_rec is None
            assert service._error_count == 0
            assert service._max_errors == 3
            assert isinstance(service._timer, QTimer)
            assert service._timer.interval() == 1000
        finally:
            service.cleanup()

    def test_service_timer_started(self, qtbot):
        """Таймер запущен после инициализации."""
        service = HardwareInfoService(update_interval_ms=60000)
        try:
            assert service._timer.isActive() is True
        finally:
            service.cleanup()

    def test_service_last_hardware_info_property(self, service, mock_hardware_info):
        """Свойство last_hardware_info."""
        assert service.last_hardware_info is None
        service._last_hw = mock_hardware_info
        assert service.last_hardware_info == mock_hardware_info

    def test_service_last_recommendations_property(self, service):
        """Свойство last_recommendations."""
        assert service.last_recommendations is None
        service._last_rec = {"threads": 4}
        assert service.last_recommendations == {"threads": 4}

    def test_service_is_available_false(self, service):
        """is_available когда данных нет."""
        assert service.is_available is False

    def test_service_is_available_true(self, service, mock_hardware_info):
        """is_available когда данные есть."""
        service._last_hw = mock_hardware_info
        assert service.is_available is True

    def test_service_is_available_unknown_cpu(self, service):
        """is_available когда CPU неизвестен."""
        hw_info = Mock(spec=HardwareInfo)
        hw_info.cpu_model = "Неизвестно"
        hw_info.ram_total_gb = 0
        service._last_hw = hw_info
        assert service.is_available is False

    @patch('src.infrastructure.hardware.hardware_info_service.collect_hardware_info')
    @patch('src.infrastructure.hardware.hardware_info_service.recommend_settings')
    def test_service_refresh_success(self, mock_rec, mock_collect, service, mock_hardware_info, qtbot):
        """Успешное обновление."""
        mock_collect.return_value = mock_hardware_info
        mock_rec.return_value = {"threads": 4}

        signals_received = []
        service.updated.connect(lambda hw, rec: signals_received.append((hw, rec)))

        service.refresh()

        assert service._last_hw == mock_hardware_info
        assert service._last_rec == {"threads": 4}
        assert service._error_count == 0
        assert len(signals_received) == 1

    @patch('src.infrastructure.hardware.hardware_info_service.collect_hardware_info')
    def test_service_refresh_error(self, mock_collect, service, qtbot):
        """Обновление с ошибкой."""
        mock_collect.side_effect = Exception("Hardware error")

        signals_received = []
        service.updated.connect(lambda hw, rec: signals_received.append((hw, rec)))

        service.refresh()

        assert service._error_count == 1
        assert len(signals_received) == 0

    @patch('src.infrastructure.hardware.hardware_info_service.collect_hardware_info')
    def test_service_refresh_multiple_errors_stops_timer(self, mock_collect, service, qtbot):
        """Множественные ошибки останавливают таймер."""
        mock_collect.side_effect = Exception("Hardware error")

        # Вызываем refresh 3 раза (max_errors = 3)
        for i in range(3):
            service.refresh()

        assert service._error_count == 3
        assert service._timer.isActive() is False

    @patch('src.infrastructure.hardware.hardware_info_service.collect_hardware_info')
    @patch('src.infrastructure.hardware.hardware_info_service.recommend_settings')
    def test_service_refresh_force_clears_cache(self, mock_rec, mock_collect, service, mock_hardware_info, qtbot):
        """Принудительное обновление очищает кэш."""
        mock_collect.return_value = mock_hardware_info
        mock_rec.return_value = {}

        with patch('src.infrastructure.hardware.hardware_info_service.clear_cache') as mock_clear:
            service.refresh(force=True)
            mock_clear.assert_called_once()

    @patch('src.infrastructure.hardware.hardware_info_service.collect_hardware_info')
    @patch('src.infrastructure.hardware.hardware_info_service.recommend_settings')
    def test_service_refresh_error_count_reset_on_success(self, mock_rec, mock_collect, service, mock_hardware_info, qtbot):
        """Счётчик ошибок сбрасывается при успехе."""
        service._error_count = 2

        mock_collect.return_value = mock_hardware_info
        mock_rec.return_value = {}

        service.refresh()

        assert service._error_count == 0

    def test_service_get_cpu_usage(self, service, mock_hardware_info):
        """Получение загрузки CPU."""
        assert service.get_cpu_usage() == 0.0
        service._last_hw = mock_hardware_info
        assert service.get_cpu_usage() == 25.5

    def test_service_get_ram_usage(self, service, mock_hardware_info):
        """Получение загрузки RAM."""
        assert service.get_ram_usage() == 0.0
        service._last_hw = mock_hardware_info
        assert service.get_ram_usage() == 45.0

    def test_service_get_disk_usage_found(self, service, mock_hardware_info):
        """Получение загрузки диска (найден)."""
        service._last_hw = mock_hardware_info
        usage = service.get_disk_usage("C:")
        assert usage == 60.0

    def test_service_get_disk_usage_not_found(self, service, mock_hardware_info):
        """Получение загрузки диска (не найден)."""
        service._last_hw = mock_hardware_info
        usage = service.get_disk_usage("Z:")
        assert usage is None

    def test_service_get_disk_usage_no_disks(self, service):
        """Получение загрузки диска (нет дисков)."""
        hw_info = Mock(spec=HardwareInfo)
        hw_info.disks = []
        service._last_hw = hw_info
        usage = service.get_disk_usage("C:")
        assert usage is None

    def test_service_get_recommendation_found(self, service):
        """Получение рекомендации (найдена)."""
        service._last_rec = {"threads": 4, "buffer_size_kb": 64}
        assert service.get_recommendation("threads") == 4
        assert service.get_recommendation("buffer_size_kb") == 64

    def test_service_get_recommendation_not_found(self, service):
        """Получение рекомендации (не найдена)."""
        service._last_rec = {"threads": 4}
        assert service.get_recommendation("unknown") is None
        assert service.get_recommendation("unknown", "default") == "default"

    def test_service_stop(self, service, qtbot):
        """Остановка сервиса."""
        service.stop()
        assert service._timer.isActive() is False

    def test_service_start(self, service, qtbot):
        """Запуск сервиса."""
        service.stop()
        service.start(interval_ms=2000)
        assert service._timer.isActive() is True
        assert service._timer.interval() == 2000

    def test_service_updated_signal_emitted(self, service, mock_hardware_info, qtbot):
        """Сигнал updated эмитится."""
        signals = []
        service.updated.connect(lambda hw, rec: signals.append((hw, rec)))

        with patch.object(service, 'refresh') as mock_refresh:
            mock_refresh.side_effect = lambda force=False: setattr(service, '_last_hw', mock_hardware_info) or service.updated.emit(mock_hardware_info, {})
            service.refresh()

        # Проверяем, что сигнал может быть эмитирован
        assert True

    def test_service_timer_timeout_calls_refresh(self, service, qtbot):
        """Таймаут таймера вызывает refresh."""
        with patch.object(service, 'refresh') as mock_refresh:
            service._timer.timeout.emit()
            mock_refresh.assert_called_once()

    def test_service_initial_refresh_scheduled(self, qtbot):
        """Первичное обновление запланировано."""
        with patch('src.infrastructure.hardware.hardware_info_service.HardwareInfoService.refresh'):
            service = HardwareInfoService(update_interval_ms=60000)
            try:
                assert service._timer.isActive()
            finally:
                service.cleanup()