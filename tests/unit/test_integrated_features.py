# -*- coding: utf-8 -*-
"""Тесты для интегрированных улучшений из старых копий проекта."""
import os
import time
from datetime import datetime
from pathlib import Path

from src.domain.entities.file_item import FileItem
from src.infrastructure.hardware.disk_detector import DiskDetector, DiskType, PERFORMANCE_PROFILES
from src.infrastructure.metadata.exif_reader import ExifReader
from src.infrastructure.processors.duplicate_remover import DuplicateRemoverImpl
from src.infrastructure.processors.gpu_hasher import GPUHasher
from src.infrastructure.processors.media_processor import MediaProcessor
from src.presentation.gui.panels.right_panel import RightPanel
from src.presentation.gui.views.backup_warning_dialog import BackupWarningDialog
from src.presentation.gui.widgets.category_row import CategoryRow
from src.presentation.gui.widgets.disk_info_widget import DiskData, DiskInfoWidget
from src.presentation.gui.widgets.optimizer_tips_text_widget import OptimizerTipsTextWidget
from src.shared.constants.categories import categorize, CATEGORY_PHOTO_VIDEO, CATEGORY_CODE, CATEGORY_DOCUMENTS
from src.shared.utils.throttle import throttle


def test_extended_categories():
    assert categorize("cr3") == CATEGORY_PHOTO_VIDEO
    assert categorize("jxl") == CATEGORY_PHOTO_VIDEO
    assert categorize("djvu") == CATEGORY_DOCUMENTS
    assert categorize("tsx") == CATEGORY_CODE
    assert categorize("rs") == CATEGORY_CODE


def test_exif_reader_cache_invalidation(tmp_path):
    reader = ExifReader(enable_cache=True, cache_size=10)
    f = tmp_path / "photo.bin"
    f.write_bytes(b"1234")
    d1 = reader.read_date_taken(f)
    assert d1 is not None
    assert reader.get_cache_stats()["size"] == 1

    # Меняем файл и mtime -> кэш должен обновиться
    new_ts = time.time() - 3600
    f.write_bytes(b"12345678")
    os.utime(f, (new_ts, new_ts))
    d2 = reader.read_date_taken(f)
    assert d2 is not None
    assert abs(d2.timestamp() - new_ts) < 2.0

    reader.clear_cache()
    assert reader.get_cache_stats()["size"] == 0


def test_media_processor_invalid_date_and_preview(tmp_path):
    mp = MediaProcessor(rename=True)
    f = tmp_path / "img.jpg"
    f.write_bytes(b"fake")
    item_bad = FileItem.from_path(f)
    item_bad.date_taken = datetime(1904, 1, 1)
    preview = mp.preview_rename(item_bad, tmp_path / "dest")
    assert "Без даты" in preview["target_directory"]
    assert preview["date_taken"] is None


def test_duplicate_remover_best_quality_and_simulate(tmp_path):
    orig = tmp_path / "vacation.jpg"
    copy1 = tmp_path / "vacation (1).jpg"
    copy2 = tmp_path / "vacation копия.jpg"
    for p in (orig, copy1, copy2):
        p.write_bytes(b"identical-data-12345")

    remover = DuplicateRemoverImpl(hash_algo="sha256", use_trash=False)
    groups = remover.find_duplicates([orig, copy1, copy2])
    assert len(groups) == 1

    info = remover.get_duplicate_groups_info(groups)
    assert len(info) == 1
    assert info[0].wasted_space == 2 * len(b"identical-data-12345")

    removed, freed, errors = remover.remove_duplicates(groups, keep_strategy="best_quality", simulate=True)
    assert removed == 2
    assert errors == 0
    assert freed == 2 * len(b"identical-data-12345")
    assert orig.exists() and copy1.exists() and copy2.exists()


def test_gpu_hasher_cpu_fallback(tmp_path):
    hasher = GPUHasher(use_gpu=False)
    f = tmp_path / "data.bin"
    f.write_bytes(b"steampunk-hash-test")
    digest = hasher.hash_file(f, "sha256")
    assert digest is not None and len(digest) == 64


def test_disk_detector_profiles(tmp_path):
    detector = DiskDetector()
    profile = detector.get_performance_profile(tmp_path)
    assert profile is not None
    assert profile.scan_threads >= 1
    assert DiskType.NVME in PERFORMANCE_PROFILES


def test_throttle_decorator():
    calls = []

    @throttle(fps=100, leading=True, trailing=False)
    def hit(val):
        calls.append(val)

    hit(1)
    assert calls == [1]


def test_redesigned_right_panel_and_dialogs(qapp):
    panel = RightPanel()
    panel.update_category_from_stats({CATEGORY_PHOTO_VIDEO: (12, 4096)})
    panel.update_disk_info([
        {"drive": "C:", "label": "System", "type": "NVMe", "total_gb": 500, "used_gb": 200, "free_gb": 300, "used_percent": 40, "is_system": True}
    ])
    panel.reset_categories()

    row = CategoryRow("Тест", {"color": "#ffb830", "icon": "⚙"})
    row.update_data(5, 10, 1024)

    disk_widget = DiskInfoWidget()
    disk_widget.set_disks([DiskData("C:", "Sys", "SSD", 100.0, 50.0, 50.0, 50, True)])
    disk_widget.clear_disks()

    tips = OptimizerTipsTextWidget()
    tips.set_tips(["Совет 1"])
    tips.add_tip("Совет 2")
    tips.clear_tips()

    dlg = BackupWarningDialog(file_count=10, total_size=2048)
    assert dlg.file_count == 10


def test_generic_processor_skip_and_keep_subfolders(tmp_path):
    from src.infrastructure.processors.generic_processor import GenericProcessor

    src_dir = tmp_path / "src" / "sub"
    src_dir.mkdir(parents=True)
    dest_dir = tmp_path / "dest"
    src_file = src_dir / "notes.txt"
    src_file.write_text("hello", encoding="utf-8")

    item = FileItem.from_path(src_file, base_dir=tmp_path / "src")

    proc_keep = GenericProcessor(conflict_strategy="skip", keep_subfolders=True)
    target = proc_keep.get_target_path(item, dest_dir, CATEGORY_DOCUMENTS, "Текстовые")
    assert target is not None
    assert "sub" in str(target)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("existing", encoding="utf-8")
    assert proc_keep.get_target_path(item, dest_dir, CATEGORY_DOCUMENTS, "Текстовые") is None


def test_file_operations_self_move_does_not_delete(tmp_path):
    from src.infrastructure.file_system.file_operations import FileOperations

    f = tmp_path / "keep_me.txt"
    f.write_text("important data", encoding="utf-8")
    ops = FileOperations()
    moved = ops.atomic_move(f, f)
    assert moved == f
    assert f.exists()
    assert f.read_text(encoding="utf-8") == "important data"


def test_scan_folder_with_di_cache_and_disk_detector(tmp_path):
    from src.application.use_cases.scan_folder import ScanFolderUseCase
    from src.domain.services.categorizer import Categorizer
    from src.infrastructure.cache.scan_cache import ScanCacheManager
    from src.infrastructure.detectors.mime_detector import MimeDetector
    from src.infrastructure.file_system.file_operations import FileOperations
    from src.infrastructure.metadata.exif_reader import ExifReader

    src_dir = tmp_path / "data"
    src_dir.mkdir()
    (src_dir / "doc.txt").write_text("text", encoding="utf-8")
    (src_dir / "img.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")

    cache_mgr = ScanCacheManager(tmp_path / "cache")
    try:
        use_case = ScanFolderUseCase(
            categorizer=Categorizer(MimeDetector()),
            metadata_reader=ExifReader(),
            file_ops=FileOperations(),
            settings={"enable_cache": True, "thread_count": 0},
            cache_manager=cache_mgr,
            disk_detector=DiskDetector(),
        )
        first = use_case.execute(src_dir)
        second = use_case.execute(src_dir)
        assert len(first) == 2
        assert len(second) == 2
        stats = cache_mgr.get_all_stats()
        assert len(stats) == 1
    finally:
        cache_mgr.clear_all()


def test_log_panel_filter_reset(qapp):
    from src.presentation.gui.widgets.log_panel import LogPanel

    panel = LogPanel()
    panel.log("обычное сообщение", level="INFO")
    panel.set_show_scan_files(True)
    panel.set_filter("", show_error=False, show_warn=False, show_info=False, show_done=False)
    assert panel._is_level_visible("INFO") is True


def test_di_container_and_window_smoke(qtbot):
    from unittest.mock import patch
    from src.application.dtos.sort_result import SortResult
    from src.bootstrap.container import DIContainer
    from src.infrastructure.config.app_settings import app_settings
    from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
    from src.infrastructure.services.file_sorting_service import FileSortingService
    from src.infrastructure.services.time_service import TimeService
    from src.presentation.gui.integrated_window import IntegratedSorterWindow

    container = DIContainer()
    hw_service = HardwareInfoService(update_interval_ms=60000)
    hw_service._timer.stop()
    time_service = TimeService()
    time_service._timer.stop()
    sorting_service = FileSortingService(container.sorting_orchestrator)
    try:
        assert container.scan_cache_manager is not None
        assert container.disk_detector is not None
        assert container.sorting_orchestrator is not None

        win = IntegratedSorterWindow(
            sorting_service=sorting_service,
            hardware_service=hw_service,
            time_service=time_service,
            settings=app_settings.get_all(),
        )
        qtbot.addWidget(win)
        with patch("src.presentation.gui.integrated_window.SteamMessageBox.show_message") as mock_msg:
            win._current_mode = "scan"
            win._on_operation_finished(
                SortResult(total_files=3, total_size_mb=1.5, category_stats={CATEGORY_DOCUMENTS: (3, 1536)})
            )
            win._current_mode = "dedup"
            win._on_operation_finished(
                SortResult(total_files=5, duplicates_found=2, duplicates_removed=1, space_saved_mb=0.5)
            )
            win._current_mode = "sort"
            win._on_operation_finished(
                SortResult(total_files=3, files_moved=3, files_skipped=0)
            )
            assert mock_msg.call_count == 3
            assert win._current_mode is None
            hw_service.stop()
    finally:
        hw_service.cleanup()
        sorting_service.cleanup()
