# -*- coding: utf-8 -*-
"""Глобальные фикстуры для всех тестов."""
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest
from PyQt6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def test_root_dir():
    """Корневая директория проекта для тестов."""
    return Path(__file__).parent.parent


@pytest.fixture(scope="session", autouse=True)
def qapp():
    """Создаёт QApplication для всех GUI тестов."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


@pytest.fixture
def temp_dir():
    """Временная директория для тестов."""
    tmp = tempfile.mkdtemp()
    yield Path(tmp)
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def temp_dirs():
    """Две временные директории (source/dest)."""
    source = tempfile.mkdtemp()
    dest = tempfile.mkdtemp()
    yield Path(source), Path(dest)
    shutil.rmtree(source, ignore_errors=True)
    shutil.rmtree(dest, ignore_errors=True)


@pytest.fixture
def mock_file_ops():
    """Mock для операций с файлами."""
    mock = Mock()
    mock.get_free_space.return_value = 10 * 1024 * 1024 * 1024
    mock.file_exists.return_value = True
    mock.move_file.return_value = True
    mock.create_directory.return_value = True
    mock.directory_exists.return_value = True
    mock.is_subpath.return_value = False
    mock.sanitize_filename.return_value = "safe_name.txt"
    return mock


@pytest.fixture
def mock_categorizer():
    """Mock для категоризатора."""
    mock = Mock()
    mock.categorize.return_value = ("Documents", "Text")
    return mock


@pytest.fixture
def mock_metadata_reader():
    """Mock для чтения метаданных."""
    mock = Mock()
    mock.read_date_taken.return_value = None
    return mock


@pytest.fixture
def mock_media_processor():
    """Mock для процессора медиа."""
    mock = Mock()
    mock.process.return_value = True
    mock.get_target_path.return_value = Path("/test/dest/2026/02/20/file.jpg")
    return mock


@pytest.fixture
def mock_generic_processor():
    """Mock для универсального процессора."""
    mock = Mock()
    mock.get_target_path.return_value = Path("/test/dest/Documents/file.txt")
    return mock


@pytest.fixture
def mock_duplicate_remover():
    """Mock для удаления дубликатов."""
    mock = Mock()
    mock.find_duplicates.return_value = {}
    mock.remove_duplicates.return_value = (0, 0, 0)
    return mock


@pytest.fixture
def default_settings():
    """Настройки по умолчанию для тестов."""
    return {
        "remove_duplicates": True,
        "rename_media": True,
        "keep_subfolders": True,
        "thread_count": 2,
        "conflict_strategy": "suffix",
        "min_free_space_mb": 100,
        "skip_system_files": False,
        "excluded_extensions": "",
        "max_depth": None,
        "hash_algorithm": "xxhash",
        "use_gpu": False,
        "use_recycle_bin": True,
    }


@pytest.fixture
def orchestrator(
    mock_categorizer,
    mock_metadata_reader,
    mock_media_processor,
    mock_generic_processor,
    mock_file_ops,
    mock_duplicate_remover,
    default_settings,
):
    """Создаёт оркестратор для тестов."""
    from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator

    return SortingOrchestrator(
        categorizer=mock_categorizer,
        metadata_reader=mock_metadata_reader,
        media_processor=mock_media_processor,
        generic_processor=mock_generic_processor,
        file_ops=mock_file_ops,
        duplicate_remover=mock_duplicate_remover,
        settings=default_settings,
    )


@pytest.fixture
def sample_files(temp_dir):
    """Создаёт тестовые файлы разных типов."""
    files = {}

    txt = temp_dir / "test.txt"
    txt.write_text("Hello, World!", encoding="utf-8")
    files["txt"] = txt

    jpg = temp_dir / "test.jpg"
    jpg.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    files["jpg"] = jpg

    png = temp_dir / "test.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    files["png"] = png

    pdf = temp_dir / "test.pdf"
    pdf.write_bytes(b"%PDF-1.4\n%test")
    files["pdf"] = pdf

    zip_file = temp_dir / "test.zip"
    zip_file.write_bytes(b"PK\x03\x04\x14\x00\x00\x00")
    files["zip"] = zip_file

    mp4 = temp_dir / "test.mp4"
    mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
    files["mp4"] = mp4

    empty = temp_dir / "empty.bin"
    empty.write_bytes(b"")
    files["empty"] = empty

    nested_dir = temp_dir / "subfolder" / "nested"
    nested_dir.mkdir(parents=True, exist_ok=True)
    nested_docx = nested_dir / "nested.docx"
    nested_docx.write_bytes(b"PK\x03\x04docx")
    files["subdir"] = temp_dir / "subfolder"
    files["nested_docx"] = nested_docx

    return files


@pytest.fixture
def sample_file_item(temp_dir):
    """Создаёт тестовый FileItem."""
    from src.domain.entities.file_item import FileItem

    test_file = temp_dir / "sample.txt"
    test_file.write_text("Test content", encoding="utf-8")
    return FileItem.from_path(test_file)


@pytest.fixture
def sample_image_file_item(temp_dir):
    """Создаёт тестовый FileItem для изображения."""
    from datetime import datetime
    from src.domain.entities.file_item import FileItem

    img = temp_dir / "photo.jpg"
    img.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    item = FileItem.from_path(img)
    item.category = "Фото и Видео"
    item.subcategory = "Фотографии"
    item.date_taken = datetime.now()
    return item
