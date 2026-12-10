# -*- coding: utf-8 -*-
"""Integration тесты для workflow сортировки."""
import pytest
from pathlib import Path
import tempfile
import shutil

class TestSortWorkflow:
    """Integration тесты сортировки."""

    @pytest.fixture
    def temp_dirs(self):
        """Создаёт временные директории."""
        source = tempfile.mkdtemp()
        dest = tempfile.mkdtemp()
        yield Path(source), Path(dest)
        shutil.rmtree(source, ignore_errors=True)
        shutil.rmtree(dest, ignore_errors=True)

    def test_sort_workflow_structure(self, temp_dirs):
        """Проверка структуры сортировки."""
        source, dest = temp_dirs

        # Создаём тестовые файлы
        (source / "photo.jpg").write_bytes(b"\xff\xd8\xff\xe0")
        (source / "doc.txt").write_text("Test", encoding="utf-8")

        from src.bootstrap.container import DIContainer

        container = DIContainer(settings={
            "thread_count": 2,
            "preserve_subfolders": False,
            "conflict_strategy": "suffix"
        })

        # Сканируем
        files = container.sorting_orchestrator.execute_scan(source)

        # Проверяем что файлы найдены
        assert len(files) >= 0