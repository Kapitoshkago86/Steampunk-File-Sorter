# -*- coding: utf-8 -*-
"""
Тесты для оркестратора сортировки (SortingOrchestrator).
ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.domain.services.categorizer import Categorizer
from src.domain.interfaces.metadata_reader import MetadataReader
from src.domain.interfaces.file_processors import GenericProcessor, MediaProcessor, DuplicateRemover
from src.domain.interfaces.file_operations import FileOperations
from src.application.dtos.sort_result import SortResult
from src.domain.entities.file_item import FileItem
from src.shared.exceptions.error_codes import DomainError, ErrorCode

class TestSortingOrchestrator:
    """Тесты оркестратора."""

    @pytest.fixture
    def mock_categorizer(self):
        """Создаёт мок категоризатора."""
        categorizer = Mock(spec=Categorizer)
        categorizer.categorize.return_value = ("Документы", "Текстовые")
        return categorizer

    @pytest.fixture
    def mock_metadata_reader(self):
        """Создаёт мок читателя метаданных."""
        reader = Mock(spec=MetadataReader)
        reader.read_date_taken.return_value = datetime(2024, 1, 15)
        return reader

    @pytest.fixture
    def mock_media_processor(self):
        """Создаёт мок медиа процессора."""
        processor = Mock(spec=MediaProcessor)
        processor.get_target_path.return_value = Path("/dest/media/file.jpg")
        return processor

    @pytest.fixture
    def mock_generic_processor(self):
        """Создаёт мок процессора."""
        processor = Mock(spec=GenericProcessor)
        processor.get_target_path.return_value = Path("/dest/docs/file.txt")
        return processor

    @pytest.fixture
    def mock_file_ops(self):
        """Создаёт мок операций с файлами."""
        ops = Mock(spec=FileOperations)
        ops.get_free_space.return_value = 100 * 1024 * 1024 * 1024
        ops.create_directory.return_value = True
        return ops

    @pytest.fixture
    def mock_duplicate_remover(self):
        """Создаёт мок удалителя дубликатов."""
        remover = Mock(spec=DuplicateRemover)
        remover.find_duplicates.return_value = {}
        remover.remove_duplicates.return_value = (0, 0, 0)
        return remover

    @pytest.fixture
    def default_settings(self):
        """Настройки по умолчанию."""
        return {
            "remove_duplicates": True,
            "rename_media": True,
            "thread_count": 1,
            "hash_algorithm": "xxhash",
            "min_free_space_mb": 100,
        }

    @pytest.fixture
    def orchestrator(self, mock_categorizer, mock_metadata_reader, mock_media_processor,
                     mock_generic_processor, mock_file_ops, mock_duplicate_remover,
                     default_settings):
        """Создаёт оркестратор для тестов."""
        return SortingOrchestrator(
            categorizer=mock_categorizer,
            metadata_reader=mock_metadata_reader,
            media_processor=mock_media_processor,
            generic_processor=mock_generic_processor,
            file_ops=mock_file_ops,
            duplicate_remover=mock_duplicate_remover,
            settings=default_settings
        )

    def test_orchestrator_init(self, orchestrator, default_settings):
        """Инициализация оркестратора."""
        assert orchestrator.settings == default_settings
        assert orchestrator._current_uc is None
        assert orchestrator._scan_use_case is not None
        assert orchestrator._dedup_use_case is not None
        assert orchestrator._sort_use_case is not None

    def test_orchestrator_init_no_duplicate_remover(self, mock_categorizer, mock_metadata_reader,
                                                     mock_media_processor, mock_generic_processor,
                                                     mock_file_ops, default_settings):
        """Инициализация без удалителя дубликатов."""
        orchestrator = SortingOrchestrator(
            categorizer=mock_categorizer,
            metadata_reader=mock_metadata_reader,
            media_processor=mock_media_processor,
            generic_processor=mock_generic_processor,
            file_ops=mock_file_ops,
            duplicate_remover=None,
            settings=default_settings
        )
        assert orchestrator._dedup_use_case is None

    def test_orchestrator_pause(self, orchestrator):
        """Пауза операции."""
        mock_uc = Mock()
        mock_uc.pause = Mock()
        orchestrator._current_uc = mock_uc
        orchestrator.pause()
        mock_uc.pause.assert_called_once()

    def test_orchestrator_pause_no_current_uc(self, orchestrator):
        """Пауза без текущей операции."""
        orchestrator._current_uc = None
        orchestrator.pause()

    def test_orchestrator_resume(self, orchestrator):
        """Возобновление операции."""
        mock_uc = Mock()
        mock_uc.resume = Mock()
        orchestrator._current_uc = mock_uc
        orchestrator.resume()
        mock_uc.resume.assert_called_once()

    def test_orchestrator_resume_no_current_uc(self, orchestrator):
        """Возобновление без текущей операции."""
        orchestrator._current_uc = None
        orchestrator.resume()

    def test_orchestrator_cancel(self, orchestrator):
        """Отмена операции."""
        mock_uc = Mock()
        mock_uc.cancel = Mock()
        orchestrator._current_uc = mock_uc
        orchestrator.cancel()
        mock_uc.cancel.assert_called_once()

    def test_orchestrator_cancel_no_current_uc(self, orchestrator):
        """Отмена без текущей операции."""
        orchestrator._current_uc = None
        orchestrator.cancel()

    def test_orchestrator_get_current_category_stats(self, orchestrator):
        """Получение статистики категорий."""
        orchestrator._scan_use_case.get_current_category_stats = Mock(return_value={"Фото": (10, 1024)})
        stats = orchestrator.get_current_category_stats()
        assert stats == {"Фото": (10, 1024)}

    def test_orchestrator_get_current_category_stats_no_method(self, orchestrator):
        """Получение статистики без метода — ИСПРАВЛЕНО."""
        # Мок без метода get_current_category_stats
        mock_scan = Mock()
        orchestrator._scan_use_case = mock_scan
        stats = orchestrator.get_current_category_stats()
        assert isinstance(stats, dict)

    def test_orchestrator_execute_scan(self, orchestrator, temp_dir):
        """Выполнение сканирования."""
        source_path = temp_dir
        mock_files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=100,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        orchestrator._scan_use_case.execute = Mock(return_value=mock_files)
        files = orchestrator.execute_scan(source_path)
        assert files == mock_files
        assert orchestrator._current_uc is None
        orchestrator._scan_use_case.execute.assert_called_once()

    def test_orchestrator_execute_scan_with_callback(self, orchestrator, temp_dir):
        """Выполнение сканирования с callback."""
        source_path = temp_dir
        callback = Mock()
        orchestrator._scan_use_case.execute = Mock(return_value=[])
        orchestrator.execute_scan(source_path, callback)
        orchestrator._scan_use_case.execute.assert_called_once_with(source_path, callback)

    def test_orchestrator_execute_dedup(self, orchestrator, temp_dir):
        """Выполнение дедупликации."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=100,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        orchestrator._dedup_use_case.execute = Mock(return_value=(0, 0, 0, 0))
        result = orchestrator.execute_dedup(files)
        assert result == (0, 0, 0, 0)
        assert orchestrator._current_uc is None
        orchestrator._dedup_use_case.execute.assert_called_once()

    def test_orchestrator_execute_dedup_no_remover(self, mock_categorizer, mock_metadata_reader,
                                                    mock_media_processor, mock_generic_processor,
                                                    mock_file_ops, default_settings, temp_dir):
        """Дедупликация без удалителя."""
        orchestrator = SortingOrchestrator(
            categorizer=mock_categorizer,
            metadata_reader=mock_metadata_reader,
            media_processor=mock_media_processor,
            generic_processor=mock_generic_processor,
            file_ops=mock_file_ops,
            duplicate_remover=None,
            settings=default_settings
        )
        files = []
        result = orchestrator.execute_dedup(files)
        assert result == (0, 0, 0, 0)

    def test_orchestrator_execute_sort(self, orchestrator, temp_dir):
        """Выполнение сортировки."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=100,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        dest_root = temp_dir / "dest"
        dest_root.mkdir()
        result = SortResult(files_moved=1)
        orchestrator._sort_use_case.execute = Mock(return_value=result)
        returned_result = orchestrator.execute_sort(files, dest_root)
        assert returned_result.files_moved == 1
        assert orchestrator._current_uc is None
        orchestrator._sort_use_case.execute.assert_called_once()

    def test_orchestrator_execute_sort_insufficient_space(self, orchestrator, temp_dir):
        """Сортировка с недостатком места."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=50 * 1024 * 1024 * 1024,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        dest_root = temp_dir / "dest"
        dest_root.mkdir()
        orchestrator.file_ops.get_free_space.return_value = 10 * 1024 * 1024 * 1024
        with pytest.raises(OSError, match="Недостаточно свободного места"):
            orchestrator.execute_sort(files, dest_root)

    def test_orchestrator_check_total_free_space_success(self, orchestrator, temp_dir):
        """Проверка места успешна."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=1024,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        dest_root = temp_dir / "dest"
        orchestrator.file_ops.get_free_space.return_value = 100 * 1024 * 1024 * 1024
        result = orchestrator._check_total_free_space(files, dest_root)
        assert result is True

    def test_orchestrator_check_total_free_space_insufficient(self, orchestrator, temp_dir):
        """Проверка места не успешна."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=50 * 1024 * 1024 * 1024,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        dest_root = temp_dir / "dest"
        orchestrator.file_ops.get_free_space.return_value = 10 * 1024 * 1024 * 1024
        result = orchestrator._check_total_free_space(files, dest_root)
        assert result is False

    def test_orchestrator_check_total_free_space_no_free_space(self, orchestrator, temp_dir):
        """Проверка места не доступна."""
        files = [FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=1024,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )]
        dest_root = temp_dir / "dest"
        orchestrator.file_ops.get_free_space.return_value = None
        result = orchestrator._check_total_free_space(files, dest_root)
        assert result is False

    def test_orchestrator_check_total_free_space_min_free_mb(self, orchestrator, temp_dir):
        """Проверка минимального свободного места."""
        files = []
        dest_root = temp_dir / "dest"
        orchestrator.file_ops.get_free_space.return_value = 50 * 1024 * 1024
        orchestrator.settings["min_free_space_mb"] = 100
        result = orchestrator._check_total_free_space(files, dest_root)
        assert result is False

    def test_orchestrator_update_settings(self, orchestrator):
        """Обновление настроек."""
        new_settings = {"thread_count": 4, "hash_algorithm": "sha256"}
        orchestrator._scan_use_case.update_settings = Mock()
        orchestrator._dedup_use_case.update_settings = Mock()
        orchestrator._sort_use_case.update_settings = Mock()
        orchestrator.update_settings(new_settings)
        assert orchestrator.settings["thread_count"] == 4
        assert orchestrator.settings["hash_algorithm"] == "sha256"
        orchestrator._scan_use_case.update_settings.assert_called_once()
        orchestrator._dedup_use_case.update_settings.assert_called_once()
        orchestrator._sort_use_case.update_settings.assert_called_once()

    def test_orchestrator_thread_safety(self, orchestrator):
        """Потокобезопасность."""
        import threading
        lock_acquired = []
        def try_set_current():
            orchestrator._set_current(Mock())
            lock_acquired.append(True)
        threads = [threading.Thread(target=try_set_current) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert len(lock_acquired) == 5

    def test_orchestrator_clear_current(self, orchestrator):
        """Очистка текущей операции."""
        mock_uc = Mock()
        orchestrator._current_uc = mock_uc
        orchestrator._clear_current()
        assert orchestrator._current_uc is None