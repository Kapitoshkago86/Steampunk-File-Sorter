# -*- coding: utf-8 -*-
"""
Тесты для сервиса Categorizer.
"""
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import Mock, patch
from src.domain.services.categorizer import Categorizer
from src.domain.entities.file_item import FileItem
from src.shared.constants.categories import CATEGORY_MAPPING, SUBCATEGORY_MAPPING

class TestCategorizer:
    """Тесты класса Categorizer."""

    @pytest.fixture
    def categorizer(self):
        """Создаёт категоризатор с мок-детектором."""
        mock_detector = Mock()
        mock_detector.detect.return_value = None
        return Categorizer(mock_detector)

    def test_categorize_by_extension_txt(self, categorizer, temp_dir):
        """Категоризация TXT файла по расширению."""
        file_path = temp_dir / "document.txt"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Документы"
        assert subcategory == "Текстовые документы"

    def test_categorize_by_extension_jpg(self, categorizer, temp_dir):
        """Категоризация JPG файла по расширению."""
        file_path = temp_dir / "photo.jpg"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Фото и Видео"
        assert subcategory == "Фотографии"

    def test_categorize_by_extension_mp4(self, categorizer, temp_dir):
        """Категоризация MP4 файла по расширению."""
        file_path = temp_dir / "video.mp4"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Фото и Видео"
        assert subcategory == "Видео"

    def test_categorize_by_extension_mp3(self, categorizer, temp_dir):
        """Категоризация MP3 файла по расширению."""
        file_path = temp_dir / "music.mp3"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Аудио и Музыка"
        assert subcategory == "Музыка"

    def test_categorize_by_extension_zip(self, categorizer, temp_dir):
        """Категоризация ZIP файла по расширению."""
        file_path = temp_dir / "archive.zip"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Архивы"
        assert subcategory == "Архивы"

    def test_categorize_by_extension_py(self, categorizer, temp_dir):
        """Категоризация PY файла по расширению."""
        file_path = temp_dir / "script.py"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Код"
        assert subcategory == "Исходный код"

    def test_categorize_by_extension_exe(self, categorizer, temp_dir):
        """Категоризация EXE файла по расширению."""
        file_path = temp_dir / "program.exe"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Программы"
        assert subcategory in ("Программы", "Инсталляторы", "Прочее")

    def test_categorize_unknown_extension(self, categorizer, temp_dir):
        """Категоризация файла с неизвестным расширением."""
        file_path = temp_dir / "unknown.xyz"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Прочее"
        assert subcategory == "Прочее"

    def test_categorize_by_mime_type(self, temp_dir):
        """Категоризация по MIME-типу для файла без известного расширения."""
        mock_detector = Mock()
        mock_detector.detect.return_value = "image/jpeg"
        categorizer = Categorizer(mock_detector)
        file_path = temp_dir / "unknown_image_noext"
        file_path.touch()
        item = FileItem.from_path(file_path)
        category, subcategory = categorizer.categorize(item)
        assert category == "Фото и Видео"
        mock_detector.detect.assert_called_once()

    def test_categorize_case_insensitive(self, categorizer, temp_dir):
        """Категоризация нечувствительна к регистру."""
        test_cases = [
            ("FILE.TXT", "Документы"),
            ("file.Txt", "Документы"),
            ("PHOTO.JPG", "Фото и Видео"),
            ("photo.JpG", "Фото и Видео"),
        ]
        for filename, expected_category in test_cases:
            file_path = temp_dir / filename
            file_path.touch()
            item = FileItem.from_path(file_path)
            category, _ = categorizer.categorize(item)
            assert category == expected_category

    def test_categorize_compound_extensions(self, categorizer, temp_dir):
        """Категоризация файлов со сложными расширениями."""
        test_cases = [
            ("archive.tar.gz", "Архивы"),
            ("backup.tar.bz2", "Архивы"),
        ]
        for filename, expected_category in test_cases:
            file_path = temp_dir / filename
            file_path.touch()
            item = FileItem.from_path(file_path)
            category, _ = categorizer.categorize(item)
            assert category == expected_category

    def test_categorize_all_known_categories(self, categorizer, temp_dir):
        """Проверка всех известных категорий."""
        from src.shared.constants.categories import CATEGORIES
        for category_name, info in CATEGORIES.items():
            if info["exts"]:
                ext = list(info["exts"])[0]
                file_path = temp_dir / f"test.{ext}"
                file_path.touch()
                item = FileItem.from_path(file_path)
                category, _ = categorizer.categorize(item)
                # Просто проверяем что категория определена
                assert category is not None