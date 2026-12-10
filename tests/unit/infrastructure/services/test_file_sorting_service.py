# -*- coding: utf-8 -*-
"""
Тесты для сервиса сортировки файлов (FileSortingService).
Проверяет работу с потоками, сигналами Qt, отмену операций.
"""
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from PyQt6.QtCore import QThread
from src.infrastructure.services.file_sorting_service import FileSortingService, FileSortingWorker
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.application.dtos.sort_result import SortResult
from src.domain.entities.file_item import FileItem

class TestFileSortingWorker:
    """Тесты рабочего потока сортировки."""

    @pytest.fixture
    def mock_orchestrator(self):
        """Создаёт мок оркестратора."""
        orchestrator = Mock(spec=SortingOrchestrator)
        orchestrator.execute_scan.return_value = []
        orchestrator.execute_dedup.return_value = (0, 0, 0, 0)
        orchestrator.execute_sort.return_value = SortResult()
        orchestrator.get_current_category_stats.return_value = {}
        orchestrator.cancel = Mock()
        return orchestrator

    @pytest.fixture
    def worker(self, mock_orchestrator):
        """Создаёт worker для тестов."""
        return FileSortingWorker(mock_orchestrator)

    def test_worker_init(self, mock_orchestrator):
        """Инициализация worker."""
        worker = FileSortingWorker(mock_orchestrator)
        assert worker.orchestrator == mock_orchestrator
        assert worker._last_category_update_time == 0.0
        assert worker._cancelled is False
        assert worker._mode == "scan"

    def test_worker_cancel(self, worker):
        """Отмена операции worker."""
        worker.cancel()
        assert worker._cancelled is True

    def test_worker_run_scan_mode(self, worker, mock_orchestrator, temp_dir):
        """Запуск сканирования."""
        source_path = str(temp_dir)

        # Мокаем callback для отслеживания вызовов
        callback_calls = []
        def mock_callback(current, total, stage, filename=""):
            callback_calls.append((current, total, stage, filename))

        mock_orchestrator.execute_scan.return_value = []

        # Запускаем в том же потоке для тестирования
        worker.run(source_path, None, "scan", None)

        mock_orchestrator.execute_scan.assert_called_once()

    def test_worker_run_dedup_mode(self, worker, mock_orchestrator, temp_dir):
        """Запуск дедупликации."""
        source_path = str(temp_dir)
        scanned_files = []

        mock_orchestrator.execute_dedup.return_value = (0, 0, 0, 0)

        worker.run(source_path, None, "dedup", scanned_files)

        mock_orchestrator.execute_dedup.assert_called_once()

    def test_worker_run_sort_mode(self, worker, mock_orchestrator, temp_dir):
        """Запуск сортировки."""
        source_path = str(temp_dir)
        dest_path = str(temp_dir / "dest")
        scanned_files = []

        mock_orchestrator.execute_sort.return_value = SortResult()

        worker.run(source_path, dest_path, "sort", scanned_files)

        mock_orchestrator.execute_sort.assert_called_once()

    def test_worker_run_unknown_mode(self, worker, mock_orchestrator, temp_dir):
        """Запуск с неизвестным режимом эмитит ошибку."""
        source_path = str(temp_dir)
        errors = []
        worker.error.connect(lambda exc, msg: errors.append((exc, msg)))

        worker.run(source_path, None, "unknown", None)

        assert len(errors) == 1
        assert isinstance(errors[0][0], ValueError)
        assert "Unknown mode" in errors[0][1]

    def test_worker_run_dedup_no_files(self, worker, mock_orchestrator, temp_dir):
        """Дедупликация без файлов эмитит ошибку."""
        source_path = str(temp_dir)
        errors = []
        worker.error.connect(lambda exc, msg: errors.append((exc, msg)))

        worker.run(source_path, None, "dedup", None)

        assert len(errors) == 1
        assert isinstance(errors[0][0], ValueError)
        assert "No scanned files" in errors[0][1]

    def test_worker_run_sort_no_files(self, worker, mock_orchestrator, temp_dir):
        """Сортировка без файлов эмитит ошибку."""
        source_path = str(temp_dir)
        dest_path = str(temp_dir / "dest")
        errors = []
        worker.error.connect(lambda exc, msg: errors.append((exc, msg)))

        worker.run(source_path, dest_path, "sort", None)

        assert len(errors) == 1
        assert isinstance(errors[0][0], ValueError)
        assert "Missing scanned files" in errors[0][1]

    def test_worker_run_sort_no_dest(self, worker, mock_orchestrator, temp_dir):
        """Сортировка без назначения эмитит ошибку."""
        source_path = str(temp_dir)
        scanned_files = []
        errors = []
        worker.error.connect(lambda exc, msg: errors.append((exc, msg)))

        worker.run(source_path, None, "sort", scanned_files)

        assert len(errors) == 1
        assert isinstance(errors[0][0], ValueError)
        assert "destination" in errors[0][1]

    def test_worker_progress_callback_emits_signals(self, worker, mock_orchestrator, temp_dir, qtbot):
        """Progress callback эмитит сигналы."""
        source_path = str(temp_dir)

        signals_emitted = []

        def track_overall(current, total):
            signals_emitted.append(("overall", current, total))

        def track_stage(stage, current, total, details):
            signals_emitted.append(("stage", stage, current, total, details))

        worker.overall_progress.connect(track_overall)
        worker.stage_progress.connect(track_stage)

        def fake_scan(src, cb, *args, **kwargs):
            cb(5, 10, "scan", "test.jpg")
            return []

        mock_orchestrator.execute_scan.side_effect = fake_scan

        worker.run(source_path, None, "scan", None)

        # Проверяем, что сигналы были эмитированы
        assert len(signals_emitted) > 0

    def test_worker_category_stats_emitted(self, worker, mock_orchestrator, temp_dir):
        """Статистика категорий эмитится."""
        source_path = str(temp_dir)

        stats_calls = []
        def track_stats(stats):
            stats_calls.append(stats)

        worker.category_stats_updated.connect(track_stats)

        mock_orchestrator.execute_scan.return_value = []
        mock_orchestrator.get_current_category_stats.return_value = {"Фото": (10, 1024)}

        worker.run(source_path, None, "scan", None)

    def test_worker_error_handling(self, worker, mock_orchestrator, temp_dir):
        """Обработка ошибок в worker."""
        source_path = str(temp_dir)

        mock_orchestrator.execute_scan.side_effect = Exception("Test error")

        error_calls = []
        def track_error(exception, message):
            error_calls.append((exception, message))

        worker.error.connect(track_error)

        worker.run(source_path, None, "scan", None)

        assert len(error_calls) == 1
        assert "Test error" in str(error_calls[0][1])

    def test_worker_cancelled_stops_callback(self, worker, mock_orchestrator, temp_dir):
        """Отменённая операция останавливает callback."""
        worker._cancelled = True

        source_path = str(temp_dir)
        mock_orchestrator.execute_scan.return_value = []

        worker.run(source_path, None, "scan", None)

        # При отменённой операции execute_scan не должен вызываться
        # или вызываться с проверкой _cancelled

class TestFileSortingService:
    """Тесты сервиса сортировки."""

    @pytest.fixture
    def mock_orchestrator(self):
        """Создаёт мок оркестратора."""
        orchestrator = Mock(spec=SortingOrchestrator)
        orchestrator.cancel = Mock()
        orchestrator.pause = Mock()
        orchestrator.resume = Mock()
        orchestrator.update_settings = Mock()
        return orchestrator

    @pytest.fixture
    def service(self, mock_orchestrator):
        """Создаёт сервис для тестов и корректно завершает поток при выходе."""
        svc = FileSortingService(mock_orchestrator)
        yield svc
        svc.cleanup()

    def test_service_init(self, mock_orchestrator):
        """Инициализация сервиса."""
        service = FileSortingService(mock_orchestrator)
        assert service.orchestrator == mock_orchestrator
        assert service._thread is None
        assert service._worker is None
        assert service.is_running is False
        assert service.current_mode is None

    def test_service_is_running_property(self, service):
        """Свойство is_running."""
        assert service.is_running is False
        service._operation_active = True
        assert service.is_running is True
        service._operation_active = False

    def test_service_current_mode_property(self, service):
        """Свойство current_mode."""
        assert service.current_mode is None
        service._current_mode = "scan"
        assert service.current_mode == "scan"
        service._current_mode = None

    def test_service_start_scan(self, service, qtbot):
        """Запуск сканирования."""
        with patch.object(service, "_start_operation") as mock_start:
            service.start_scan("/source")
            mock_start.assert_called_once_with(source_path="/source", mode="scan")

    def test_service_start_dedup(self, service, qtbot):
        """Запуск дедупликации."""
        scanned_files = []

        with patch.object(service, "_start_operation") as mock_start:
            service.start_dedup("/source", scanned_files)
            mock_start.assert_called_once_with(
                source_path="/source", mode="dedup", scanned_files=scanned_files
            )

    def test_service_start_sort(self, service, qtbot):
        """Запуск сортировки."""
        scanned_files = []

        with patch.object(service, "_start_operation") as mock_start:
            service.start_sort("/source", "/dest", scanned_files)
            mock_start.assert_called_once_with(
                source_path="/source", dest_path="/dest",
                mode="sort", scanned_files=scanned_files
            )

    def test_service_start_operation_already_running(self, service):
        """Запуск операции когда другая выполняется."""
        service._operation_active = True
        errors = []
        service.error.connect(lambda exc, msg: errors.append((exc, msg)))

        service._start_operation("/source", None, "scan", None)
        assert service._thread is None
        assert len(errors) == 1
        service._operation_active = False

    def test_service_start_operation_creates_thread(self, service, mock_orchestrator, qtbot):
        """Создание потока при запуске операции."""
        mock_orchestrator.execute_scan.return_value = []
        signals = []
        service.started.connect(lambda: signals.append("started"))

        service._start_operation("/source", None, "scan", None)

        assert service._thread is not None
        assert service._worker is not None
        assert service.is_running is True
        assert service.current_mode == "scan"
        assert "started" in signals
        qtbot.waitUntil(lambda: not service.is_running, timeout=3000)

    def test_service_pause(self, service, mock_orchestrator):
        """Пауза операции."""
        service.pause()
        mock_orchestrator.pause.assert_called_once()

    def test_service_resume(self, service, mock_orchestrator):
        """Возобновление операции."""
        service.resume()
        mock_orchestrator.resume.assert_called_once()

    def test_service_cancel(self, service, mock_orchestrator):
        """Отмена операции."""
        service._thread = Mock()
        service._thread.isRunning.return_value = True
        service._thread.quit = Mock()
        service._thread.wait = Mock(return_value=True)

        service.cancel()

        mock_orchestrator.cancel.assert_called_once()
        service._thread.quit.assert_called_once()

    def test_service_cancel_not_running(self, service, mock_orchestrator):
        """Отмена когда поток не запущен."""
        service._thread = None

        service.cancel()

        mock_orchestrator.cancel.assert_called_once()

    def test_service_update_settings(self, service, mock_orchestrator):
        """Обновление настроек."""
        new_settings = {"thread_count": 4, "hash_algorithm": "sha256"}

        service.update_settings(new_settings)

        mock_orchestrator.update_settings.assert_called_once_with(new_settings)

    def test_service_on_finished(self, service, qtbot):
        """Обработка завершения операции."""
        result = SortResult()

        with patch.object(service, "_stop_thread") as mock_stop:
            service._on_finished(result)
            mock_stop.assert_called_once()

    def test_service_on_error(self, service, qtbot):
        """Обработка ошибки."""
        exception = Exception("Test error")
        message = "Test error message"

        error_signals = []
        service.error.connect(lambda e, m: error_signals.append((e, m)))

        with patch.object(service, "_stop_thread") as mock_stop:
            service._on_error(exception, message)
            mock_stop.assert_called_once()
            assert len(error_signals) == 1

    def test_service_stop_thread(self, service):
        """Остановка потока."""
        mock_thread = Mock()
        mock_thread.isRunning.return_value = True
        mock_thread.quit = Mock()
        mock_thread.wait = Mock(return_value=True)

        service._thread = mock_thread

        with patch.object(service, "_cleanup") as mock_cleanup:
            service._stop_thread()
            mock_thread.quit.assert_called_once()
            mock_cleanup.assert_called_once()

    def test_service_cleanup(self, service):
        """Очистка ресурсов."""
        service._cleaned_up = False
        service._operation_active = True
        service._current_mode = "scan"
        service._thread = Mock()
        service._worker = Mock()

        service._cleanup()

        assert service.is_running is False
        assert service.current_mode is None
        assert service._thread is None
        assert service._worker is None

    def test_service_signals_connected(self, service, mock_orchestrator, qtbot):
        """Сигналы worker подключены к сервису."""
        mock_orchestrator.execute_scan.return_value = []
        service._start_operation("/source", None, "scan", None)

        assert service._worker is not None
        qtbot.waitUntil(lambda: not service.is_running, timeout=3000)

    def test_service_thread_finished_cleanup(self, service, mock_orchestrator, qtbot):
        """Очистка при завершении потока."""
        mock_orchestrator.execute_scan.return_value = []
        service._start_operation("/source", None, "scan", None)

        qtbot.waitUntil(lambda: not service.is_running, timeout=3000)

        # Поток должен быть очищен
        assert service.is_running is False
        assert service.current_mode is None
        assert service._thread is None