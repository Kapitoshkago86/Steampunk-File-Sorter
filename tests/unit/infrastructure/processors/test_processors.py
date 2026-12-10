# -*- coding: utf-8 -*-
"""
Тесты для процессоров файлов (DuplicateRemover, GenericProcessor, MediaProcessor).
"""
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from src.infrastructure.processors.duplicate_remover import DuplicateRemover
from src.infrastructure.processors.generic_processor import GenericProcessor
from src.infrastructure.processors.media_processor import MediaProcessor
from src.domain.entities.file_item import FileItem
from src.shared.constants.months import MONTHS_RU_GENITIVE

class TestDuplicateRemover:
    """Тесты удалителя дубликатов."""

    @pytest.fixture
    def remover(self):
        """Создаёт remover для тестов."""
        return DuplicateRemover(hash_algo='md5', use_trash=False, treat_empty_as_unique=True)

    def test_remover_init(self, remover):
        """Инициализация remover."""
        assert remover.hash_algo == 'md5'
        assert remover._use_trash is False
        assert remover._treat_empty_as_unique is True

    def test_remover_set_hash_algorithm_md5(self, remover):
        """Установка алгоритма MD5."""
        result = remover.set_hash_algorithm('md5')
        assert result is True
        assert remover.hash_algo == 'md5'

    def test_remover_set_hash_algorithm_sha256(self, remover):
        """Установка алгоритма SHA256."""
        result = remover.set_hash_algorithm('sha256')
        assert result is True
        assert remover.hash_algo == 'sha256'

    def test_remover_set_hash_algorithm_sha1(self, remover):
        """Установка алгоритма SHA1."""
        result = remover.set_hash_algorithm('sha1')
        assert result is True
        assert remover.hash_algo == 'sha1'

    def test_remover_set_hash_algorithm_invalid(self, remover):
        """Установка невалидного алгоритма."""
        result = remover.set_hash_algorithm('invalid')
        assert result is False
        assert remover.hash_algo == 'md5'  # Остаётся предыдущий

    def test_remover_quick_hash(self, remover, temp_dir):
        """Быстрое хеширование."""
        file_path = temp_dir / "test.txt"
        file_path.write_text("Hello World")

        result = remover._quick_hash(file_path)

        assert result is not None
        size, head = result
        assert size == 11
        assert head == b"Hello World"

    def test_remover_quick_hash_empty_file(self, remover, temp_dir):
        """Быстрое хеширование пустого файла."""
        file_path = temp_dir / "empty.txt"
        file_path.touch()

        result = remover._quick_hash(file_path)

        assert result is not None
        size, head = result
        assert size == 0
        assert isinstance(head, bytes)

    def test_remover_quick_hash_nonexistent(self, remover, temp_dir):
        """Быстрое хеширование несуществующего файла."""
        file_path = temp_dir / "nonexistent.txt"

        result = remover._quick_hash(file_path)

        assert result is None

    def test_remover_full_hash(self, remover, temp_dir):
        """Полное хеширование."""
        file_path = temp_dir / "test.txt"
        file_path.write_text("Hello World")

        result = remover._full_hash(file_path)

        assert result is not None
        assert len(result) == 32  # MD5 hash length

    def test_remover_full_hash_empty_unique(self, remover, temp_dir):
        """Полное хеширование пустого файла (уникальные)."""
        file_path1 = temp_dir / "empty1.txt"
        file_path2 = temp_dir / "empty2.txt"
        file_path1.touch()
        file_path2.touch()

        hash1 = remover._full_hash(file_path1)
        hash2 = remover._full_hash(file_path2)

        assert hash1 != hash2  # Пустые файлы имеют разные хеши

    def test_remover_find_duplicates(self, remover, temp_dir):
        """Поиск дубликатов."""
        file1 = temp_dir / "file1.txt"
        file2 = temp_dir / "file2.txt"
        file3 = temp_dir / "file3.txt"

        file1.write_text("same content")
        file2.write_text("same content")
        file3.write_text("different content")

        groups = remover.find_duplicates([file1, file2, file3])

        assert len(groups) == 1
        for paths in groups.values():
            assert len(paths) == 2
            assert file1 in paths
            assert file2 in paths

    def test_remover_find_duplicates_no_duplicates(self, remover, temp_dir):
        """Поиск дубликатов (нет дубликатов)."""
        file1 = temp_dir / "file1.txt"
        file2 = temp_dir / "file2.txt"

        file1.write_text("content 1")
        file2.write_text("content 2")

        groups = remover.find_duplicates([file1, file2])

        assert len(groups) == 0

    def test_remover_find_duplicates_empty_files_unique(self, remover, temp_dir):
        """Поиск дубликатов пустых файлов (уникальные)."""
        file1 = temp_dir / "empty1.txt"
        file2 = temp_dir / "empty2.txt"
        file1.touch()
        file2.touch()

        groups = remover.find_duplicates([file1, file2])

        assert len(groups) == 0

    def test_remover_remove_duplicates(self, remover, temp_dir):
        """Удаление дубликатов."""
        file1 = temp_dir / "keep.txt"
        file2 = temp_dir / "delete.txt"

        file1.write_text("content")
        file2.write_text("content")

        groups = {"hash123": [file1, file2]}

        removed, freed, errors = remover.remove_duplicates(groups, keep_strategy='first')

        assert removed == 1
        assert freed == 7
        assert errors == 0
        assert file1.exists()
        assert not file2.exists()

    def test_remover_remove_duplicates_strategy_newest(self, remover, temp_dir):
        """Удаление дубликатов (стратегия: newest)."""
        file1 = temp_dir / "old.txt"
        file2 = temp_dir / "new.txt"

        file1.write_text("content")
        file2.write_text("content")

        # Устанавливаем разное время модификации
        old_time = 1000000
        new_time = 2000000
        import os
        os.utime(str(file1), (old_time, old_time))
        os.utime(str(file2), (new_time, new_time))

        groups = {"hash123": [file1, file2]}

        removed, freed, errors = remover.remove_duplicates(groups, keep_strategy='newest')

        assert removed == 1
        assert file2.exists()
        assert not file1.exists()

    def test_remover_remove_duplicates_strategy_oldest(self, remover, temp_dir):
        """Удаление дубликатов (стратегия: oldest)."""
        file1 = temp_dir / "old.txt"
        file2 = temp_dir / "new.txt"

        file1.write_text("content")
        file2.write_text("content")

        old_time = 1000000
        new_time = 2000000
        import os
        os.utime(str(file1), (old_time, old_time))
        os.utime(str(file2), (new_time, new_time))

        groups = {"hash123": [file1, file2]}

        removed, freed, errors = remover.remove_duplicates(groups, keep_strategy='oldest')

        assert removed == 1
        assert file1.exists()
        assert not file2.exists()

    def test_remover_remove_duplicates_cancel_check(self, remover, temp_dir):
        """Удаление дубликатов с отменой."""
        file1 = temp_dir / "file1.txt"
        file2 = temp_dir / "file2.txt"
        file1.write_text("content")
        file2.write_text("content")

        groups = {"hash123": [file1, file2]}

        cancel_called = [False]
        def cancel_check():
            cancel_called[0] = True
            return True

        removed, freed, errors = remover.remove_duplicates(groups, cancel_check=cancel_check)

        assert cancel_called[0] is True
        assert removed == 0

    def test_remover_update_settings(self, remover):
        """Обновление настроек."""
        new_settings = {
            "hash_algorithm": "sha256",
            "use_gpu": True,
            "use_recycle_bin": False
        }

        remover.update_settings(new_settings)

        assert remover.hash_algo == 'sha256'
        assert remover.use_gpu is True
        assert remover._use_trash is False

class TestGenericProcessor:
    """Тесты процессора обычных файлов."""

    @pytest.fixture
    def mock_file_ops(self):
        """Создаёт мок операций с файлами."""
        ops = Mock()
        ops.atomic_move.return_value = True
        ops.create_directory.return_value = True
        return ops

    @pytest.fixture
    def processor(self, mock_file_ops):
        """Создаёт processor для тестов."""
        return GenericProcessor(file_ops=mock_file_ops)

    def test_processor_init(self, mock_file_ops):
        """Инициализация processor."""
        processor = GenericProcessor(file_ops=mock_file_ops)
        assert processor.file_ops == mock_file_ops
        assert processor.keep_subfolders is False
        assert processor.conflict_strategy == "suffix"

    def test_processor_get_target_path(self, processor, temp_dir):
        """Получение целевого пути."""
        file_item = FileItem(
            path=temp_dir / "test.txt",
            name="test.txt",
            size=100,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False
        )
        dest_root = temp_dir / "dest"

        target = processor.get_target_path(file_item, dest_root, "Документы", "Текстовые")

        assert target == dest_root / "Документы" / "Текстовые" / "test.txt"

    def test_processor_get_target_path_preserve_subfolders(self, temp_dir, mock_file_ops):
        """Получение пути с сохранением подпапок."""
        processor = GenericProcessor(file_ops=mock_file_ops, preserve_subfolders=True)

        file_item = FileItem(
            path=temp_dir / "sub" / "test.txt",
            name="test.txt",
            size=100,
            extension="txt",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            relative_path=Path("sub") / "test.txt"
        )
        dest_root = temp_dir / "dest"

        target = processor.get_target_path(file_item, dest_root, "Документы", "Текстовые")

        assert target == dest_root / "Документы" / "Текстовые" / "sub" / "test.txt"

    def test_processor_resolve_destination_no_conflict(self, processor, temp_dir):
        """Разрешение назначения без конфликта."""
        target_dir = temp_dir / "dest"
        target_dir.mkdir()

        dest = processor._resolve_destination(target_dir, "file.txt")

        assert dest == target_dir / "file.txt"

    def test_processor_resolve_destination_conflict_suffix(self, processor, temp_dir):
        """Разрешение назначения с конфликтом (суффикс)."""
        target_dir = temp_dir / "dest"
        target_dir.mkdir()
        (target_dir / "file.txt").touch()

        dest = processor._resolve_destination(target_dir, "file.txt")

        assert dest.name == "file (1).txt"

    def test_processor_resolve_destination_conflict_overwrite(self, temp_dir, mock_file_ops):
        """Разрешение назначения с конфликтом (перезапись)."""
        processor = GenericProcessor(file_ops=mock_file_ops, conflict_strategy="overwrite")
        target_dir = temp_dir / "dest"
        target_dir.mkdir()
        existing = target_dir / "file.txt"
        existing.touch()

        dest = processor._resolve_destination(target_dir, "file.txt")

        assert dest == existing

    def test_processor_update_settings(self, processor):
        """Обновление настроек."""
        new_settings = {
            "keep_subfolders": True,
            "conflict_strategy": "overwrite",
            "min_free_space_mb": 200,
            "enable_cache": False
        }

        processor.update_settings(new_settings)

        assert processor.keep_subfolders is True
        assert processor.conflict_strategy == "overwrite"
        assert processor.min_free_space_mb == 200
        assert processor.enable_cache is False

class TestMediaProcessor:
    """Тесты процессора медиа файлов."""

    @pytest.fixture
    def processor(self):
        """Создаёт processor для тестов."""
        return MediaProcessor(
            rename=True,
            no_date_folder="📅 Без даты",
            month_names=MONTHS_RU_GENITIVE,
            name_template="%Y_%m_%d-%H_%M_%S"
        )

    def test_processor_init(self, processor):
        """Инициализация processor."""
        assert processor.rename is True
        assert processor.no_date_folder == "📅 Без даты"
        assert processor.name_template == "%Y_%m_%d-%H_%M_%S"

    def test_processor_get_target_path_with_date(self, processor, temp_dir):
        """Получение пути с датой."""
        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=datetime(2024, 7, 15, 14, 30, 45),
            category="Фото и Видео"
        )
        dest_root = temp_dir / "dest"

        target = processor.get_target_path(file_item, dest_root)

        assert target.parent == dest_root / "Фото и Видео" / "2024" / "07_Июля" / "15"
        assert target.name.startswith("2024_07_15-14_30_45")
        assert target.suffix == ".jpg"

    def test_processor_get_target_path_no_date(self, processor, temp_dir):
        """Получение пути без даты."""
        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=None,
            category="Фото и Видео"
        )
        dest_root = temp_dir / "dest"

        target = processor.get_target_path(file_item, dest_root)

        year = datetime.now().year
        assert target.parent == dest_root / "Фото и Видео" / str(year) / "📅 Без даты"
        assert target.name == "photo.jpg"

    def test_processor_get_target_path_no_rename(self, temp_dir):
        """Получение пути без переименования."""
        processor = MediaProcessor(rename=False)

        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=datetime(2024, 7, 15),
            category="Фото и Видео"
        )
        dest_root = temp_dir / "dest"

        target = processor.get_target_path(file_item, dest_root)

        assert target.name == "photo.jpg"  # Имя не изменено

    def test_processor_get_target_path_conflict(self, processor, temp_dir):
        """Получение пути с конфликтом."""
        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=datetime(2024, 7, 15, 14, 30, 45),
            category="Фото и Видео"
        )
        dest_root = temp_dir / "dest"
        dest_root.mkdir(parents=True)

        # Создаём существующий файл
        target_dir = dest_root / "Фото и Видео" / "2024" / "07_Июля" / "15"
        target_dir.mkdir(parents=True)
        existing = target_dir / "2024_07_15-14_30_45.jpg"
        existing.touch()

        target = processor.get_target_path(file_item, dest_root)

        assert target.name == "2024_07_15-14_30_45 (1).jpg"

    def test_processor_get_date_taken_from_item(self, processor, temp_dir):
        """Получение даты из FileItem."""
        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=datetime(2024, 7, 15),
            category="Фото и Видео"
        )

        date = processor._get_date_taken(file_item)

        assert date == datetime(2024, 7, 15)

    def test_processor_get_date_taken_from_exif(self, processor, temp_dir):
        """Получение даты из EXIF."""
        file_item = FileItem(
            path=temp_dir / "photo.jpg",
            name="photo.jpg",
            size=1024,
            extension="jpg",
            modified_time=datetime.now(),
            created_time=datetime.now(),
            accessed_time=datetime.now(),
            is_hidden=False,
            date_taken=None,
            category="Фото и Видео"
        )

        expected_date = datetime(2024, 7, 15)
        processor.exif_reader.read_date_taken = Mock(return_value=expected_date)

        date = processor._get_date_taken(file_item)

        assert date == expected_date
        processor.exif_reader.read_date_taken.assert_called_once()

    def test_processor_update_settings(self, processor):
        """Обновление настроек."""
        new_settings = {"rename_media": False}

        processor.update_settings(new_settings)

        assert processor.rename is False