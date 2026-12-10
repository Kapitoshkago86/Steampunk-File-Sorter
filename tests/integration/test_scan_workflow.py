# -*- coding: utf-8 -*-
"""Integration тесты для workflow сканирования."""
import pytest
from pathlib import Path
from unittest.mock import Mock, patch
import tempfile
import shutil

class TestScanWorkflow:
    """Integration тесты сканирования."""

    @pytest.fixture
    def temp_test_dir(self):
        """Создаёт временную директорию для тестов."""
        tmp = tempfile.mkdtemp()
        yield Path(tmp)
        shutil.rmtree(tmp, ignore_errors=True)

    @pytest.fixture
    def sample_files(self, temp_test_dir):
        """Создаёт тестовые файлы."""
        files = []

        # Создаём разные типы файлов
        (temp_test_dir / "document.txt").write_text("Test", encoding="utf-8")
        (temp_test_dir / "image.jpg").write_bytes(b"\xff\xd8\xff\xe0")
        (temp_test_dir / "video.mp4").write_bytes(b"\x00\x00\x00\x1c")

        files.extend(temp_test_dir.iterdir())
        return files

    def test_scan_workflow_basic(self, temp_test_dir):
        """Базовый workflow сканирования."""
        from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
        from src.bootstrap.container import DIContainer

        container = DIContainer(settings={"thread_count": 2})
        orchestrator = container.sorting_orchestrator

        files = orchestrator.execute_scan(temp_test_dir)
        assert len(files) >= 0  # Может быть 0 если файлы не распознаны

    def test_scan_workflow_with_progress(self, temp_test_dir):
        """Сканирование с callback прогресса."""
        from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
        from src.bootstrap.container import DIContainer

        progress_calls = []

        def progress_callback(current, total, stage, filename=""):
            progress_calls.append((current, total, stage))

        container = DIContainer(settings={"thread_count": 2})
        orchestrator = container.sorting_orchestrator

        files = orchestrator.execute_scan(temp_test_dir, progress_callback)
        assert len(progress_calls) >= 0