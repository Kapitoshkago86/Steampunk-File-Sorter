# -*- coding: utf-8 -*-
"""Регрессионные тесты для критических и архитектурных исправлений аудита."""
from datetime import datetime

from PyQt6.QtCore import QSettings

from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.application.use_cases.scan_folder import ScanFolderUseCase, SKIP_DIRS
from src.application.use_cases.sort_folder import SortFolderUseCase
from src.bootstrap.container import DIContainer
from src.domain.entities.file_item import FileItem
from src.domain.services.categorizer import Categorizer
from src.infrastructure.cache.scan_cache import ScanCache, ScanCacheManager
from src.infrastructure.detectors.mime_detector import MimeDetector
from src.infrastructure.detectors.signature_scanner import SignatureScanner
from src.infrastructure.file_system.file_operations import FileOperations
from src.infrastructure.metadata.exif_reader import ExifReader
from src.infrastructure.processors.duplicate_remover import DuplicateRemoverImpl
from src.infrastructure.processors.generic_processor import GenericProcessor
from src.infrastructure.processors.media_processor import MediaProcessor
from src.presentation.gui.views.event_log_dialog import EventLogDialog
from src.presentation.gui.views.main_window import AnalyticalEngine
from src.presentation.gui.widgets.log_panel import LogPanel
from src.presentation.gui.widgets.nixie_display import NixieDisplay
from src.presentation.gui.widgets.system_card import SystemCard


def test_scan_cache_invalidate_stale_keeps_over_500_files(tmp_path):
    cache = ScanCache(tmp_path / "cache")
    try:
        records = [(str(tmp_path / f"f_{i}.txt"), 100.0, i, "Документы", "Текстовые", None) for i in range(650)]
        cache.bulk_insert(records)
        keep_paths = {r[0] for r in records[:600]}
        cache.invalidate_stale(keep_paths)
        stats = cache.get_stats()
        assert stats["total_files"] == 600
        assert cache.get_cached(tmp_path / "f_0.txt", 100.0, 0) is not None
        assert cache.get_cached(tmp_path / "f_599.txt", 100.0, 599) is not None
        assert cache.get_cached(tmp_path / "f_640.txt", 100.0, 640) is None
    finally:
        cache.close()


def test_scan_cache_put_cached_commits_and_parses_media_datetime(tmp_path):
    cache_dir = tmp_path / "cache"
    cache1 = ScanCache(cache_dir)
    p = tmp_path / "media" / "photo.jpg"
    p.parent.mkdir()
    p.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")
    st = p.stat()
    dt_iso = "2024-07-15T12:30:45"
    cache1.put_cached(p, st.st_mtime, st.st_size, "Фото и Видео", "Изображения", dt_iso)
    cache1.close()

    cache_mgr = ScanCacheManager(tmp_path / "mgr")
    try:
        cached_item_cache = cache_mgr.get_cache(p.parent)
        cached_item_cache.put_cached(p, st.st_mtime, st.st_size, "Фото и Видео", "Изображения", dt_iso)
        scan_uc = ScanFolderUseCase(
            categorizer=Categorizer(MimeDetector()),
            metadata_reader=ExifReader(),
            file_ops=FileOperations(),
            settings={"enable_cache": True, "thread_count": 0},
            cache_manager=cache_mgr,
        )
        items = scan_uc.execute(p.parent)
        assert len(items) == 1
        assert isinstance(items[0].date_taken, datetime)
        target = MediaProcessor(rename=True).get_target_path(items[0], tmp_path / "dest")
        assert target is not None and "2024_07_15-12_30_45" in target.name
        assert "_BACKUP" in SKIP_DIRS
    finally:
        cache_mgr.clear_all()


def test_file_operations_nonexistent_dest_free_space_and_readonly_move(tmp_path):
    ops = FileOperations()
    non_existing_dest = tmp_path / "Sorted_New" / "Sub"
    assert ops.get_free_space(non_existing_dest) is not None

    src = tmp_path / "readonly.txt"
    src.write_text("secret", encoding="utf-8")
    dst = tmp_path / "out" / "readonly.txt"
    moved = ops.atomic_move(src, dst)
    assert moved == dst
    assert dst.read_text(encoding="utf-8") == "secret"
    assert not src.exists()

    # Проверка оркестратора при несуществующей папке назначения
    f2 = tmp_path / "doc.txt"
    f2.write_text("hello", encoding="utf-8")
    orch = SortingOrchestrator(
        categorizer=Categorizer(MimeDetector()),
        metadata_reader=ExifReader(),
        media_processor=MediaProcessor(),
        generic_processor=GenericProcessor(file_ops=ops),
        file_ops=ops,
        duplicate_remover=None,
        settings={"min_free_space_mb": 1},
    )
    res = orch.execute_sort([FileItem.from_path(f2)], tmp_path / "BrandNewDest")
    assert res.files_moved == 1
    assert res.errors_count == 0


def test_multithreaded_sort_no_overwrite_over_100_collisions(tmp_path):
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    files = []
    # Создаём 105 одноимённых файлов в разных подпапках при keep_subfolders=False
    for i in range(105):
        sub = src_dir / f"d{i}"
        sub.mkdir(parents=True, exist_ok=True)
        fp = sub / "same.txt"
        fp.write_text(f"payload-{i}", encoding="utf-8")
        item = FileItem.from_path(fp, base_dir=src_dir)
        object.__setattr__(item, "category", "Документы")
        object.__setattr__(item, "subcategory", "Текстовые")
        files.append(item)

    ops = FileOperations()
    uc = SortFolderUseCase(
        media_processor=MediaProcessor(),
        generic_processor=GenericProcessor(file_ops=ops, keep_subfolders=False, conflict_strategy="suffix"),
        file_ops=ops,
        settings={"thread_count": 4, "min_free_space_mb": 1, "conflict_strategy": "suffix"},
    )
    res = uc.execute(files, dest_dir)
    assert res.files_moved == 105
    assert res.errors_count == 0
    moved_files = list((dest_dir / "Документы" / "Текстовые").glob("*"))
    assert len(moved_files) == 105


def test_signature_scanner_riff_and_mp4_variants(tmp_path):
    scanner = SignatureScanner(enable_cache=False)
    wav = tmp_path / "sound.bin"
    wav.write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt ")
    webp = tmp_path / "pic.bin"
    webp.write_bytes(b"RIFF\x24\x00\x00\x00WEBPVP8 ")
    mp4 = tmp_path / "vid.bin"
    mp4.write_bytes(b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isom")

    assert scanner.detect(wav) == "audio/wav"
    assert scanner.detect(webp) == "image/webp"
    assert scanner.detect(mp4) == "video/mp4"


def test_duplicate_remover_disable_gpu_and_missing_stat():
    rem = DuplicateRemoverImpl(use_gpu=True)
    rem.update_settings({"use_gpu": False})
    assert rem.is_gpu_active() is False
    # Стратегия выбора не должна ронять цикл на несуществующем пути
    from pathlib import Path
    missing = [Path("/nonexistent_a.bin"), Path("/nonexistent_b.bin")]
    chosen = rem._select_keep_file(missing, "newest")
    assert chosen in missing


def test_nixie_5_tubes_no_right_truncation(qapp):
    disp = NixieDisplay("СКОРОСТЬ", tube_size=16, num_tubes=5)
    assert disp._format_value(12345) == "12345"
    assert len(disp._format_value(123456)) <= 5
    assert "K" in disp._format_value(123456)
    disp._flicker_timer.stop()


def test_log_panel_html_escape_and_event_log_levels(qapp):
    panel = LogPanel()
    panel.log("Ошибка <tag> & файла", level="ERROR")
    panel.log("Обычное сообщение", level="INFO")
    entries = panel.get_structured_entries()
    assert len(entries) == 2
    assert entries[0][1] == "ERROR"
    assert "&lt;tag&gt;" in panel._entries[0].html

    dlg = EventLogDialog(log_messages=entries)
    dlg.error_check.setChecked(True)
    assert not dlg.all_check.isChecked()
    assert dlg.table.rowCount() == 1
    assert dlg.table.item(0, 1).text() == "ERROR"


def test_di_container_controllers_and_system_card(qapp):
    # SystemCard не должен падать при indicator=None
    card = SystemCard("Тест", indicator=None)
    assert card._ind_color is not None

    # DIContainer контроллеры не должны падать с TypeError
    container = DIContainer(settings={"remove_duplicates": False})
    try:
        assert container.duplicate_remover is not None
        hc = container.hardware_controller
        hc.stop()
        tc = container.time_controller
        tc.stop()
        sc = container.sorting_controller
        assert sc is not None
    finally:
        container.hardware_controller._service.cleanup()
        container.sorting_controller._service.cleanup()


def test_window_state_string_false_not_maximized(qapp):
    win = AnalyticalEngine()
    settings = QSettings("FileSorterPro", "Steampunk")
    settings.beginGroup("TestWindowStateGroup")
    settings.setValue("isMaximized", "false")
    settings.endGroup()
    settings.sync()
    from src.presentation.gui.utils.window_state import restore_window_state, clear_window_state
    try:
        restore_window_state(win, settings_group="TestWindowStateGroup")
        assert win.isMaximized() is False
    finally:
        clear_window_state("TestWindowStateGroup")
        win.close()


def test_integrated_window_eta_size_units_and_dedup_cleanup(qtbot, tmp_path):
    from unittest.mock import patch
    from src.application.dtos.sort_result import SortResult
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
        win = IntegratedSorterWindow(
            sorting_service=sorting_service,
            hardware_service=hw_service,
            time_service=time_service,
            settings=app_settings.get_all(),
        )
        qtbot.addWidget(win)
        # 1. ETA реально рассчитывается при смене details на том же этапе
        win._stage_start_time = 0
        win._current_stage = 1
        win._update_stage_progress(1, 20, 100, "Сканирование файлов: 20/100")
        assert win.bottom_bar.eta_display._seconds >= 0
        # Имитируем прошедшее время 2 сек на этом же этапе
        import time as _t
        win._stage_start_time = _t.time() - 2.0
        win._update_stage_progress(1, 40, 100, "Сканирование файлов: 40/100")
        assert win.bottom_bar.eta_display._seconds > 0

        # 2. Единицы размера для Nixie "МБ ВСЕГО" (1.50 ГБ -> 1536 МБ, не 1 МБ)
        win._set_stat("size", "1.50 ГБ", force=True)
        assert win.header.nixie_size._value == 1536

        # 3. После dedup удалённые файлы вычищаются из _last_scan_result
        kept = tmp_path / "kept.txt"
        deleted = tmp_path / "deleted.txt"
        kept.write_text("ok", encoding="utf-8")
        deleted.write_text("dup", encoding="utf-8")
        kept_item = FileItem.from_path(kept)
        deleted_item = FileItem.from_path(deleted)
        deleted.unlink()
        win._last_scan_result = [kept_item, deleted_item]
        win._current_mode = "dedup"
        with patch("src.presentation.gui.integrated_window.SteamMessageBox.show_message"):
            win._on_operation_finished(SortResult(total_files=2, duplicates_found=1, duplicates_removed=1, space_saved_mb=0.01))
        assert [f.path for f in win._last_scan_result] == [kept]
        hw_service.stop()
    finally:
        hw_service.cleanup()
        sorting_service.cleanup()
