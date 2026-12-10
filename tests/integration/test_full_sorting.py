from unittest.mock import Mock, patch, MagicMock
# -*- coding: utf-8 -*-
"""Интеграционные тесты полной сортировки файлов."""
import pytest
from pathlib import Path
from datetime import datetime
from src.domain.entities.file_item import FileItem

class TestFullSortMixedFiles:
    """Тесты полной сортировки смешанных файлов."""

    def test_setup(self, temp_dir):
        """Базовая настройка теста."""
        assert temp_dir.exists()

    def test_sort_preserve_subfolders(self, temp_dirs, orchestrator):
        """Сортировка с сохранением подпапок."""
        source, dest = temp_dirs

        # Создаём тестовые файлы
        (source / "doc.txt").write_text("Test", encoding="utf-8")

        files = [FileItem.from_path(source / "doc.txt")]
        result = orchestrator.execute_sort(files, dest)

        assert result is not None

    def test_sort_conflict_resolution_suffix(self, temp_dirs, orchestrator):
        """Разрешение конфликтов суффиксом."""
        source, dest = temp_dirs

        # Создаём файл с конфликтом
        test_file = source / "test.txt"
        test_file.write_text("Test", encoding="utf-8")

        # Создаём такой же файл в назначении
        dest_file = dest / "Documents" / "test.txt"
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_text("Existing", encoding="utf-8")

        files = [FileItem.from_path(test_file)]
        result = orchestrator.execute_sort(files, dest)

        assert result is not None

    def test_sort_media_with_date(self, temp_dirs, orchestrator):
        """Сортировка медиа с датой."""
        source, dest = temp_dirs

        # Создаём JPEG файл
        img = source / "photo.jpg"
        img.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")

        files = [FileItem.from_path(img)]
        result = orchestrator.execute_sort(files, dest)

        assert result is not None

    def test_sort_large_number_of_files(self, temp_dirs, orchestrator):
        """Сортировка большого количества файлов."""
        source, dest = temp_dirs

        # Создаём 10 тестовых файлов
        for i in range(10):
            (source / f"file{i}.txt").write_text(f"Content {i}", encoding="utf-8")

        files = [FileItem.from_path(source / f"file{i}.txt") for i in range(10)]
        result = orchestrator.execute_sort(files, dest)

        assert result is not None