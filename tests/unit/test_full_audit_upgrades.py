# -*- coding: utf-8 -*-
"""
Тесты для комплексного аудита и обновлений File Sorter Pro — Steampunk Edition.
Проверяют исправленные баги ядра, подключённые настройки, диалоги и виджеты.
"""
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.application.use_cases.deduplicate import DeduplicateUseCase
from src.application.use_cases.sort_folder import SortFolderUseCase
from src.domain.entities.file_item import FileItem
from src.infrastructure.cache.scan_cache import ScanCache
from src.infrastructure.config.app_settings import SettingsData
from src.infrastructure.file_system.file_operations import FileOperations
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.shared.utils.path_utils import (
    get_unique_destination,
    is_valid_filename,
    sanitize_filename,
    shorten_path_if_needed,
)


def _make_item(path: Path, category: str = "Документы", subcategory: str = "Текст") -> FileItem:
    return FileItem(
        path=path,
        name=path.name,
        size=path.stat().st_size if path.exists() else 128,
        extension=path.suffix.lstrip("."),
        modified_time=datetime.now(),
        created_time=datetime.now(),
        accessed_time=datetime.now(),
        is_hidden=False,
        category=category,
        subcategory=subcategory,
    )


class TestCoreAuditFixes:
    def test_file_operations_verify_integrity_rejects_empty_hashes(self, tmp_path, monkeypatch):
        a = tmp_path / "a.bin"
        b = tmp_path / "b.bin"
        a.write_bytes(b"hello")
        b.write_bytes(b"hello")
        monkeypatch.setattr(FileOperations, "_quick_hash", classmethod(lambda cls, *args, **kwargs: ""))
        assert FileOperations._verify_file_integrity(a, b) is False

    def test_file_operations_writes_jsonl_journal(self, tmp_path):
        src = tmp_path / "src.txt"
        src.write_text("payload", encoding="utf-8")
        dst = tmp_path / "sub" / "dst.txt"
        journal = tmp_path / "logs" / "ops.jsonl"
        ops = FileOperations(journal_path=journal, buffer_size_kb=32)

        moved = ops.atomic_move(src, dst, min_free_space_mb=0)
        assert moved == dst
        assert dst.exists()
        assert journal.exists()
        lines = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(lines) == 1
        assert lines[0]["op"] == "move"
        assert lines[0]["dst"] == str(dst)

    def test_sort_folder_dry_run_does_not_mutate_filesystem(self, tmp_path):
        src_file = tmp_path / "note.txt"
        src_file.write_text("important", encoding="utf-8")
        dest_root = tmp_path / "sorted"
        dest_root.mkdir()

        generic = Mock()
        generic.get_target_path.return_value = dest_root / "Документы" / "note.txt"
        file_ops = Mock()

        uc = SortFolderUseCase(
            media_processor=Mock(),
            generic_processor=generic,
            file_ops=file_ops,
            settings={
                "preview_mode": True,
                "backup_before_processing": True,
            },
        )
        res = uc.execute([_make_item(src_file)], dest_root)
        assert res.files_moved == 1
        assert src_file.exists()
        assert not (dest_root / "_BACKUP").exists()
        file_ops.atomic_move.assert_not_called()

    def test_sort_folder_skip_locked_files_does_not_trigger_rollback(self, tmp_path, monkeypatch):
        f1 = tmp_path / "locked.txt"
        f1.write_text("locked", encoding="utf-8")
        dest_root = tmp_path / "sorted"
        dest_root.mkdir()

        generic = Mock()
        generic.get_target_path.return_value = dest_root / "Документы" / "locked.txt"
        file_ops = Mock()
        monkeypatch.setattr(SortFolderUseCase, "_is_file_locked", staticmethod(lambda _p: True))

        uc = SortFolderUseCase(
            media_processor=Mock(),
            generic_processor=generic,
            file_ops=file_ops,
            settings={"skip_locked_files": True, "rollback_on_error": True},
        )
        res = uc.execute([_make_item(f1)], dest_root)
        assert res.files_skipped == 1
        assert res.errors_count == 0
        assert res.rolled_back == 0
        file_ops.atomic_move.assert_not_called()

    def test_deduplicate_resets_remover_cancelled_flag(self, tmp_path):
        f1 = tmp_path / "a.txt"
        f1.write_text("x", encoding="utf-8")
        remover = Mock()
        remover._cancelled = True
        remover.find_duplicates.return_value = {}

        uc = DeduplicateUseCase(remover, settings={"remove_duplicates": True})
        uc.execute([f1])
        assert remover._cancelled is False

    def test_scan_cache_invalidate_stale_clears_on_empty_folder(self, tmp_path):
        db_path = tmp_path / "cache.db"
        cache = ScanCache(db_path)
        try:
            cache.put_cached(tmp_path / "a.txt", 1.0, 10, "Документы", "Текст")
            cache.invalidate_stale(set())
            assert cache.get_cached(tmp_path / "a.txt", 1.0, 10) is None
        finally:
            cache.close()

    def test_settings_data_includes_preserve_exif_and_rollback(self):
        data = SettingsData()
        assert data.preserve_exif is True
        assert data.rollback_on_error is False

    def test_path_utils_compound_ext_and_validation(self, tmp_path):
        existing = tmp_path / "archive.tar.gz"
        existing.write_bytes(b"123")
        unique = get_unique_destination(tmp_path, "archive.tar.gz")
        assert unique.name == "archive (1).tar.gz"

        assert is_valid_filename("") is False
        assert is_valid_filename(".") is False
        assert is_valid_filename("..") is False
        assert is_valid_filename("bad.") is False
        assert is_valid_filename("good.txt") is True

        assert len(sanitize_filename("a" * 30 + ".verylongext", max_length=8)) <= 8

        long_dest = tmp_path / ("very_long_filename_" * 15 + ".txt")
        shortened = shorten_path_if_needed(long_dest, max_length=len(str(tmp_path)) + 40)
        assert len(str(shortened)) <= len(str(tmp_path)) + 40
        assert shortened.suffix == ".txt"

    def test_hardware_info_service_stop_safe_after_cleanup(self, qtbot):
        svc = HardwareInfoService(update_interval_ms=60000)
        svc.cleanup()
        svc.stop()  # Не должно падать с AttributeError


class TestGuiAuditFixes:
    def test_event_log_dialog_shows_critical_and_debug_in_all_mode(self, qtbot):
        from src.presentation.gui.views.event_log_dialog import EventLogDialog

        dlg = EventLogDialog(None, [
            "[12:00:00] CRITICAL: Отказ диска",
            "[12:00:01] DEBUG: Диагностика",
            "[12:00:02] INFO: Старт",
        ])
        qtbot.addWidget(dlg)
        assert dlg.table.rowCount() == 3

    def test_expert_mode_dialog_exposes_new_settings(self, qtbot):
        from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog

        dlg = ExpertModeDialog(None, {
            "preview_mode": True,
            "read_only_mode": True,
            "skip_locked_files": True,
            "enable_animations": False,
            "minimize_to_tray": True,
            "close_to_tray": True,
            "preserve_exif": False,
        })
        qtbot.addWidget(dlg)
        s = dlg.get_settings()
        assert s["preview_mode"] is True
        assert s["read_only_mode"] is True
        assert s["skip_locked_files"] is True
        assert s["enable_animations"] is False
        assert s["minimize_to_tray"] is True
        assert s["close_to_tray"] is True
        assert s["preserve_exif"] is False

    def test_left_and_right_panels_fixes(self, qtbot):
        from src.presentation.gui.panels.left_panel import LeftPanel
        from src.presentation.gui.panels.right_panel import RightPanel
        from src.presentation.gui.widgets.steam_button import SteamButton

        lp = LeftPanel()
        qtbot.addWidget(lp)
        assert lp.btn_pause.text() == "МАЛЫЙ ХОД"
        assert "Escape" in lp.btn_cancel.toolTip()
        lp.set_dest_path_error(True)
        assert lp.dest_edit.property("error") is True

        rp = RightPanel()
        qtbot.addWidget(rp)
        assert rp.refresh_button._sty == SteamButton.DARK
        assert rp.summary_button._sty == SteamButton.BRASS

    def test_widgets_animation_toggle_stops_timers(self, qtbot):
        from src.presentation.gui.widgets.edison_lamp import EdisonLamp
        from src.presentation.gui.widgets.manometer import Manometer
        from src.presentation.gui.widgets.nixie_display import NixieDisplay
        from src.presentation.gui.widgets.smoke_emitter import SmokeEmitter
        from src.presentation.gui.widgets.ticker_tape import TickerTape

        lamp = EdisonLamp("СКАН")
        qtbot.addWidget(lamp)
        lamp.show()
        lamp.set_state(EdisonLamp.ACTIVE)
        assert lamp._timer.isActive()
        lamp.set_animations_enabled(False)
        assert not lamp._timer.isActive()

        mano = Manometer("CPU", drift=True)
        qtbot.addWidget(mano)
        mano.show()
        mano.set_animations_enabled(False)
        assert not mano._drift_timer.isActive()
        mano.set_value(75)
        assert mano._v == 75

        nixie = NixieDisplay(num_tubes=4, title="TEST")
        qtbot.addWidget(nixie)
        nixie.show()
        nixie.set_animations_enabled(False)
        assert not nixie._flicker_timer.isActive()

        ticker = TickerTape()
        qtbot.addWidget(ticker)
        ticker.show()
        ticker.set_active(True)
        ticker.set_animations_enabled(False)
        assert not ticker._timer.isActive()

        smoke = SmokeEmitter()
        qtbot.addWidget(smoke)
        smoke.show()
        smoke.set_active(True)
        smoke.set_animations_enabled(False)
        assert not smoke._timer.isActive()


class TestWave2Upgrades:
    def test_undo_sort_restores_only_last_session(self, tmp_path):
        from src.application.use_cases.undo_sort import UndoSortUseCase

        journal = tmp_path / "logs" / "ops.jsonl"
        ops = FileOperations(journal_path=journal)

        f1 = tmp_path / "old.txt"
        f2 = tmp_path / "new.txt"
        f1.write_text("1", encoding="utf-8")
        f2.write_text("2", encoding="utf-8")
        dst1 = tmp_path / "sorted" / "old.txt"
        dst2 = tmp_path / "sorted" / "new.txt"

        ops.begin_session("sess1")
        ops.atomic_move(f1, dst1, min_free_space_mb=0)
        ops.end_session()

        ops.begin_session("sess2")
        ops.atomic_move(f2, dst2, min_free_space_mb=0)
        ops.end_session()

        undo = UndoSortUseCase(ops)
        assert undo.has_undo_history() is True
        restored, skipped, errors = undo.execute()
        assert (restored, skipped, errors) == (1, 0, 0)
        assert f2.exists() and not dst2.exists()
        assert dst1.exists()  # Первая сессия не тронута

    def test_sort_folder_saves_original_locations_json_and_csv(self, tmp_path):
        for fmt, filename in (("JSON", "_original_locations.json"), ("CSV", "_original_locations.csv")):
            case_dir = tmp_path / fmt.lower()
            src_dir = case_dir / "src"
            dest_dir = case_dir / "dest"
            src_dir.mkdir(parents=True)
            dest_dir.mkdir(parents=True)
            f = src_dir / "doc.txt"
            f.write_text("abc", encoding="utf-8")

            ops = FileOperations()
            generic = Mock()
            generic.get_target_path.return_value = dest_dir / "Документы" / "doc.txt"
            uc = SortFolderUseCase(
                media_processor=Mock(),
                generic_processor=generic,
                file_ops=ops,
                settings={
                    "save_original_locations": True,
                    "original_location_format": fmt,
                    "min_free_space_mb": 0,
                },
            )
            uc.execute([_make_item(f)], dest_dir)
            out_file = dest_dir / filename
            assert out_file.exists()
            assert "doc.txt" in out_file.read_text(encoding="utf-8")

    def test_deduplicate_backup_before_removal(self, tmp_path):
        f1 = tmp_path / "a.txt"
        f2 = tmp_path / "b.txt"
        f1.write_text("same", encoding="utf-8")
        f2.write_text("same", encoding="utf-8")
        backup_root = tmp_path / "backups"

        remover = Mock()
        remover._cancelled = False
        remover.find_duplicates.return_value = {"h1": [f1, f2]}
        remover.remove_duplicates.return_value = (1, 4, 0)

        uc = DeduplicateUseCase(
            remover,
            settings={
                "remove_duplicates": True,
                "backup_before_duplicate_removal": True,
                "backup_folder": str(backup_root),
            },
        )
        uc.execute([f1, f2])
        assert (backup_root / "_BACKUP_DUPES" / "b.txt").exists()

    def test_preview_dialog_zip_listing(self, tmp_path, qtbot):
        import zipfile
        from src.presentation.gui.views.preview_dialog import PreviewDialog

        zp = tmp_path / "sample.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("hello.txt", "world")
            zf.writestr("sub/data.json", "{}")

        dlg = PreviewDialog(None, str(zp))
        qtbot.addWidget(dlg)
        assert "sample.zip" in dlg.title_label.text()

    def test_particle_preserves_base_size_and_time_service_cleanup(self, qtbot):
        from src.presentation.gui.widgets.particle import Particle
        from src.infrastructure.services.time_service import TimeService

        pt = Particle(x=10.0, y=20.0, vx=0.1, vy=-0.5, life=1.0, size=11.5)
        assert pt.base_size == 11.5
        pt.update(0.05)
        assert pt.size > 11.5

        ts = TimeService()
        ts.cleanup()
        assert not ts._timer.isActive()
        assert not ts._align_timer.isActive()

    def test_left_panel_has_undo_and_open_dest_buttons(self, qtbot):
        from src.presentation.gui.panels.left_panel import LeftPanel

        lp = LeftPanel()
        qtbot.addWidget(lp)
        assert lp.btn_undo.text() == "РЕВЕРС · ОТКАТ"
        assert lp.btn_dest_open.text() == "📂"


class TestDeepAuditRegressions:
    def test_second_undo_does_not_re_sort_files(self, tmp_path):
        from src.application.use_cases.undo_sort import UndoSortUseCase

        journal = tmp_path / "logs" / "ops.jsonl"
        ops = FileOperations(journal_path=journal)
        f = tmp_path / "doc.txt"
        f.write_text("payload", encoding="utf-8")
        dst = tmp_path / "sorted" / "doc.txt"

        ops.begin_session("s1")
        ops.atomic_move(f, dst, min_free_space_mb=0)
        ops.end_session()

        undo = UndoSortUseCase(ops)
        assert undo.execute() == (1, 0, 0)
        assert f.exists() and not dst.exists()
        # Повторный Undo не должен видеть откат как новую сессию и не должен возвращать файл в dst
        assert undo.has_undo_history() is False
        assert undo.execute() == (0, 0, 0)
        assert f.exists() and not dst.exists()

    def test_dry_run_never_triggers_filesystem_rollback(self, tmp_path):
        src = tmp_path / "src"
        dest = tmp_path / "dest"
        src.mkdir()
        dest.mkdir()
        f1 = src / "a.txt"
        f2 = src / "b.txt"
        f1.write_text("orig_a", encoding="utf-8")
        f2.write_text("orig_b", encoding="utf-8")
        # В dest уже существует a.txt — dry-run не должен откатить его поверх src/a.txt при ошибке на b.txt
        existing_dest = dest / "Документы" / "a.txt"
        existing_dest.parent.mkdir(parents=True)
        existing_dest.write_text("existing_dest_content", encoding="utf-8")

        ops = FileOperations()
        generic = Mock()
        generic.get_target_path.side_effect = [existing_dest, RuntimeError("boom")]
        uc = SortFolderUseCase(
            media_processor=Mock(),
            generic_processor=generic,
            file_ops=ops,
            settings={"preview_mode": True, "rollback_on_error": True},
        )
        items = [FileItem.from_path(f1), FileItem.from_path(f2)]
        res = uc.execute(items, dest)
        assert res.rolled_back == 0
        assert f1.read_text(encoding="utf-8") == "orig_a"
        assert existing_dest.read_text(encoding="utf-8") == "existing_dest_content"

    def test_nixie_initial_zero_renders_and_header_respects_disabled_animations(self, qtbot):
        from src.presentation.gui.widgets.nixie_display import NixieDisplay
        from src.presentation.gui.panels.header_panel import HeaderPanel

        nd = NixieDisplay("TEST", num_tubes=3)
        qtbot.addWidget(nd)
        nd.set_value(0, force=True)
        assert any(t._char == "0" for t in nd._tubes)

        hp = HeaderPanel()
        qtbot.addWidget(hp)
        hp.show()
        hp.set_animations_enabled(False)
        hp.set_operation_state(True, paused=False)
        assert not hp._anim_timer.isActive()
        assert hp._gear_big_l._paused is True

    def test_drive_root_selection_normalization_and_sort_into_subfolder(self, qtbot, tmp_path):
        from src.shared.utils.path_utils import (
            is_drive_root,
            is_forbidden_sort_nesting,
            normalize_drive_input,
        )
        from src.presentation.gui.panels.left_panel import LeftPanel

        assert normalize_drive_input("D:") == "D:\\"
        assert normalize_drive_input(' "E:" ') == "E:\\"
        assert is_drive_root("C:\\") is True
        assert is_forbidden_sort_nesting("D:\\", "D:\\Sorted") is False
        assert is_forbidden_sort_nesting("D:\\", "D:\\") is True
        assert is_forbidden_sort_nesting(tmp_path / "a", tmp_path / "a" / "b") is True

        lp = LeftPanel()
        qtbot.addWidget(lp)
        assert lp.src_edit.isReadOnly() is False
        assert lp.btn_src_drive.text() == "ТОМ"
        assert lp.btn_preview.text() == "ОКУЛЯР · ОСМОТР"
