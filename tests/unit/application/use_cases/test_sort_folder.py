# -*- coding: utf-8 -*-
"""
Тесты для use case сортировки папок.
"""
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from src.application.use_cases.sort_folder import SortFolderUseCase
from src.domain.entities.file_item import FileItem
from src.shared.exceptions.error_codes import DomainError, ErrorCode

class TestSortFolderUseCase:
    """Тесты класса SortFolderUseCase."""

    @pytest.fixture
    def use_case(self, mock_file_ops, default_settings):
        """Создаёт use case с мок-зависимостями."""
        media_processor = Mock()
        media_processor.get_target_path.return_value = Path("/dest/media/file.jpg")

        generic_processor = Mock()
        generic_processor.get_target_path.return_value = Path("/dest/docs/file.txt")

        return SortFolderUseCase(
            media_processor=media_processor,
            generic_processor=generic_processor,
            file_ops=mock_file_ops,
            settings=default_settings
        )

    def test_execute_empty_folder(self, use_case, temp_dir):
        """Сортировка пустой папки."""
        source = temp_dir / "source"
        source.mkdir()
        dest = temp_dir / "dest"

        result = use_case.execute([], dest)

        assert result.files_moved == 0
        assert result.files_skipped == 0
        assert result.errors_count == 0

    def test_execute_single_file(self, use_case, temp_dir, sample_files):
        """Сортировка одного файла."""
        source = temp_dir / "source"
        source.mkdir()
        dest = temp_dir / "dest"
        dest.mkdir()

        # Создаём тестовый файл
        test_file = source / "test.txt"
        test_file.write_text("content")

        file_item = FileItem.from_path(test_file)
        object.__setattr__(file_item, "category", "Документы")
        object.__setattr__(file_item, "subcategory", "Текстовые")

        use_case.generic_processor.get_target_path.side_effect = (
            lambda item, d, *args, **kwargs: d / "Документы" / item.name
        )
        use_case.file_ops.atomic_move.return_value = dest / "Документы" / "test.txt"

        result = use_case.execute([file_item], dest)

        assert result.files_moved == 1
        use_case.file_ops.atomic_move.assert_called_once()

    def test_execute_media_file(self, use_case, temp_dir):
        """Сортировка медиафайла."""
        from datetime import datetime
        from src.domain.entities.file_item import FileItem
        from src.shared.constants.categories import CATEGORY_PHOTO_VIDEO
        
        # Создаём JPEG файл с валидной сигнатурой
        img_file = temp_dir / "photo.jpg"
        img_file.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")
        
        # Создаём FileItem через from_path
        file_item = FileItem.from_path(img_file)
        
        # Меняем категорию через object.__setattr__ (работает с frozen dataclass)
        object.__setattr__(file_item, "category", CATEGORY_PHOTO_VIDEO)
        object.__setattr__(file_item, "subcategory", "Фотографии")
        
        dest = temp_dir / "dest"
        dest.mkdir()
        
        use_case.media_processor.get_target_path.return_value = dest / "2024" / "01" / "photo.jpg"
        use_case.file_ops.atomic_move.return_value = dest / "2024" / "01" / "photo.jpg"
        
        result = use_case.execute([file_item], dest)
        assert result.files_moved == 1
        use_case.media_processor.get_target_path.assert_called_once()
    def test_execute_generic_file(self, use_case, temp_dir, sample_file_item):
        """Сортировка обычного файла."""
        dest = temp_dir / "dest"
        dest.mkdir()

        object.__setattr__(sample_file_item, "category", "Документы")
        object.__setattr__(sample_file_item, "subcategory", "Текстовые")

        use_case.generic_processor.get_target_path.return_value = dest / "docs" / "document.txt"
        use_case.file_ops.atomic_move.return_value = dest / "docs" / "document.txt"

        result = use_case.execute([sample_file_item], dest)

        assert result.files_moved == 1
        use_case.generic_processor.get_target_path.assert_called_once()

    def test_execute_file_not_exists(self, use_case, temp_dir):
        """Сортировка несуществующего файла."""
        dest = temp_dir / "dest"
        dest.mkdir()

        file_item = FileItem(
            path=temp_dir / "nonexistent.txt",
            name="nonexistent.txt",
            size=0,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )

        result = use_case.execute([file_item], dest)

        assert result.files_skipped == 1
        assert result.files_moved == 0

    def test_execute_with_errors(self, use_case, temp_dir, sample_file_item):
        """Сортировка с ошибками."""
        dest = temp_dir / "dest"
        dest.mkdir()

        object.__setattr__(sample_file_item, "category", "Документы")
        object.__setattr__(sample_file_item, "subcategory", "Текстовые")

        use_case.file_ops.atomic_move.side_effect = Exception("Move failed")

        result = use_case.execute([sample_file_item], dest)

        assert result.errors_count == 1

    def test_pause(self, use_case):
        """Пауза выполнения."""
        use_case.pause()

        assert use_case._pause_event.is_set() is False

    def test_resume(self, use_case):
        """Возобновление выполнения."""
        use_case.pause()
        use_case.resume()

        assert use_case._pause_event.is_set() is True

    def test_cancel(self, use_case):
        """Отмена выполнения."""
        use_case.cancel()

        assert use_case._cancelled is True

    def test_cancel_stops_executor(self, use_case):
        """Отмена останавливает executor."""
        use_case._executor = Mock()
        use_case.cancel()

        use_case._executor.shutdown.assert_called_once()

    def test_update_settings(self, use_case):
        """Обновление настроек."""
        new_settings = {"rename_media": False, "thread_count": 4}

        use_case.update_settings(new_settings)

        assert use_case.settings["rename_media"] is False
        assert use_case.settings["thread_count"] == 4

    def test_execute_progress_callback(self, use_case, temp_dir, sample_file_item):
        """Вызов callback прогресса."""
        dest = temp_dir / "dest"
        dest.mkdir()

        object.__setattr__(sample_file_item, "category", "Документы")
        object.__setattr__(sample_file_item, "subcategory", "Текстовые")

        use_case.file_ops.atomic_move.return_value = dest / "document.txt"

        callback = Mock()
        result = use_case.execute([sample_file_item], dest, progress_callback=callback)

        callback.assert_called()

    def test_execute_multiple_files(self, use_case, temp_dir):
        """Сортировка нескольких файлов."""
        source = temp_dir / "source"
        source.mkdir()
        dest = temp_dir / "dest"
        dest.mkdir()

        files = []
        for i in range(5):
            file_path = source / f"file{i}.txt"
            file_path.write_text(f"content{i}")
            file_item = FileItem.from_path(file_path)
            object.__setattr__(file_item, "category", "Документы")
            object.__setattr__(file_item, "subcategory", "Текстовые")
            files.append(file_item)

        use_case.generic_processor.get_target_path.side_effect = (
            lambda item, d, *args, **kwargs: d / "Документы" / item.name
        )
        use_case.file_ops.atomic_move.side_effect = lambda src, dst, **kw: dst

        result = use_case.execute(files, dest)

        assert result.files_moved == 5
        assert use_case.file_ops.atomic_move.call_count == 5

    def test_execute_threaded(self, use_case, temp_dir):
        """Многопоточная сортировка."""
        use_case.settings["thread_count"] = 4

        source = temp_dir / "source"
        source.mkdir()
        dest = temp_dir / "dest"
        dest.mkdir()

        files = []
        for i in range(10):
            file_path = source / f"file{i}.txt"
            file_path.write_text(f"content{i}")
            file_item = FileItem.from_path(file_path)
            object.__setattr__(file_item, "category", "Документы")
            object.__setattr__(file_item, "subcategory", "Текстовые")
            files.append(file_item)

        use_case.generic_processor.get_target_path.side_effect = (
            lambda item, d, *args, **kwargs: d / "Документы" / item.name
        )
        use_case.file_ops.atomic_move.side_effect = lambda src, dst, **kw: dst

        result = use_case.execute(files, dest)

        assert result.files_moved == 10
        assert use_case.file_ops.atomic_move.call_count == 10