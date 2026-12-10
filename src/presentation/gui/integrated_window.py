# -*- coding: utf-8 -*-
"""
Интегрированное окно, наследующее AnalyticalEngine (дизайн) и добавляющее
всю бизнес-логику сортировки, аппаратного мониторинга и обновления времени.
ИСПРАВЛЕНО: Сигнал category_stats_updated подключён корректно (строка 50).
"""
import time
import re
from pathlib import Path
from PyQt6.QtCore import QEvent, QTimer, pyqtSlot, Qt
from PyQt6.QtWidgets import QMessageBox, QFileDialog
from PyQt6.QtGui import QGuiApplication
from loguru import logger
from src.presentation.gui.views.main_window import AnalyticalEngine
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.time_service import TimeService
from src.domain.interfaces.hardware_info import HardwareInfo
from src.shared.constants.categories import human_size
from src.shared.utils.format_utils import format_eta
from src.shared.utils.path_utils import is_forbidden_sort_nesting, normalize_drive_input
from src.presentation.gui.views.backup_warning_dialog import BackupWarningDialog
from src.presentation.gui.views.event_log_dialog import EventLogDialog
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.presentation.gui.views.preview_dialog import PreviewDialog
from src.presentation.gui.views.system_summary_dialog import SystemSummaryDialog
from src.presentation.gui.views.window_actions import (
    apply_startup_auto_tuning, open_dest_in_explorer, open_event_log_dialog,
    open_expert_mode_dialog, open_preview_dialog, open_system_summary_dialog,
    show_about_dialog, undo_last_sort_action,
)
from src.presentation.gui.widgets.steam_message_box import SteamMessageBox
from src.presentation.gui.widgets.gnome_assistant import attach_gnome_assistant
from src.presentation.gui.utils.window_state import save_window_state, restore_window_state
from src.presentation.gui.utils.hotkeys import HotkeyManager
from src.presentation.gui.utils.sound_notifier import play_notification
from src.presentation.gui.utils.tray_manager import TrayManager
from src.presentation.gui.views.hardware_advice import build_hardware_view_payload, generate_disk_advice
from src.infrastructure.config.app_settings import app_settings

class IntegratedSorterWindow(AnalyticalEngine):
    def __init__(self, sorting_service: FileSortingService,
                 hardware_service: HardwareInfoService,
                 time_service: TimeService,
                 settings: dict):
        super().__init__()
        logger.debug("Initializing IntegratedSorterWindow")
        self.sorting_service = sorting_service
        self.hardware_service = hardware_service
        self.time_service = time_service
        self.settings = settings

        # Подключение сигналов сервиса сортировки
        self.sorting_service.started.connect(self._on_operation_started)
        self.sorting_service.finished.connect(self._on_operation_finished)
        self.sorting_service.error.connect(self._on_operation_error)
        self.sorting_service.progress.connect(self._update_overall_progress)
        self.sorting_service.stage_progress.connect(self._update_stage_progress)
        self.sorting_service.operation_message.connect(self._on_operation_message)
        # 🔧 КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Подключаем сигнал статистики категорий
        self.sorting_service.category_stats_updated.connect(self._update_category_stats)
        self.sorting_service.status_message.connect(self._on_status_message)

        # Подключение сигналов сервисов
        self.hardware_service.updated.connect(self._update_gauges)
        self.hardware_service.cpu_updated.connect(self.center_panel.set_cpu_gauge)
        self.center_panel.gauge_clicked.connect(lambda k: self._open_system_summary(4 if k == "pressure" else 0))
        self.time_service.minute_changed.connect(self._update_datetime)

        # Подключение сигналов header (все 6 шестерёнок)
        self.header.expert_mode_requested.connect(self._on_expert_mode_requested)
        self.header.log_requested.connect(self._on_log_requested)
        self.header.about_requested.connect(self._show_about_dialog)

        # Инициализация времени и оборудования
        self._update_datetime(self.time_service.get_current_datetime())
        if self.hardware_service.last_hardware_info:
            self._update_gauges(
                self.hardware_service.last_hardware_info,
                self.hardware_service.last_recommendations
            )

        # Подключение сигналов левой панели (source_clear уже подключён в AnalyticalEngine)
        self.left_panel.source_dropped.connect(self._set_source_path)
        self.left_panel.dest_clear.connect(self._clear_dest)
        self.left_panel.open_dest_clicked.connect(self._open_dest_folder)
        self.left_panel.undo_clicked.connect(self._undo_last_sort)
        self.left_panel.preview_clicked.connect(self._on_preview_clicked)
        self.left_panel.dest_edit.textChanged.connect(self._on_dest_text_changed)

        # Подключение сигналов новых кнопок левой панели
        self.left_panel.system_info_clicked.connect(self._open_system_summary)
        self.left_panel.expert_mode_clicked.connect(self._on_expert_mode_requested)
        self.left_panel.log_clicked.connect(self._on_log_requested)

        # Подключение сигналов центральной панели
        self.center_panel.log_panel.error_double_clicked.connect(self._on_error_double_clicked)

        # Подключение кнопок управления
        self.left_panel.scan_clicked.connect(self._start_scan)
        self.left_panel.dedup_clicked.connect(self._start_dedup)
        self.left_panel.sort_clicked.connect(self._start_sort)
        self.left_panel.cancel_clicked.connect(self._cancel_all)
        self.left_panel.pause_clicked.connect(self._toggle_pause)
        self.right_panel.refresh_clicked.connect(self._refresh_hardware)
        self.right_panel.summary_clicked.connect(self._open_system_summary)
        self.right_panel.disk_clicked.connect(lambda _drive: self._open_system_summary(initial_tab=4))
        self.right_panel.category_clicked.connect(self._on_category_clicked)

        # Состояние операций
        self._operation_active, self._current_mode, self._paused, self._cancel_requested = False, None, False, False
        self._completed_stages = set()
        self._start_time, self._last_processed, self._total_files, self._bytes_processed = 0, 0, 0, 0
        self._last_file_path, self._last_scan_result = None, None
        self._stage_start_time, self._stage_last_processed, self._stage_total, self._current_stage = 0, 0, 0, 0
        self._current_details, self._file_sizes_map, self._force_quit = "", {}, False
        self._tray_mgr = TrayManager(self, self._quit_from_tray)

        # Восстановление состояния окна (с адаптацией под реальный экран)
        restore_window_state(self)
        screen = QGuiApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 900
        min_h = min(720, max(560, avail_h - 40))
        self.setMinimumHeight(min_h)
        if not self.isMaximized() and self.height() > avail_h - 24:
            self.resize(self.width(), max(min_h, avail_h - 24))
        self._setup_hotkeys()
        self._gnome = attach_gnome_assistant(self)
        self._apply_animation_settings(bool(self.settings.get("enable_animations", True)))
        self._update_buttons_state()
        logger.info("IntegratedSorterWindow инициализировано успешно")

    def _setup_hotkeys(self):
        self.hotkey_mgr = HotkeyManager(self)
        self.hotkey_mgr.setup_defaults(self)

    def _apply_animation_settings(self, enabled: bool) -> None:
        """Включает или приостанавливает все декоративные анимации GUI."""
        for component in (self.header, self.smoke_row, self.left_panel, self.center_panel, self.right_panel, self.bottom_bar, self._gnome):
            if hasattr(component, "set_animations_enabled"):
                component.set_animations_enabled(enabled)

    def _quit_from_tray(self) -> None:
        self._force_quit = True
        self.close()

    def changeEvent(self, event):
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self.settings.get("minimize_to_tray", False)
        ):
            if self._tray_mgr.hide_to_tray("Приложение свёрнуто в системный трей"):
                event.ignore()
                return
        super().changeEvent(event)

    def closeEvent(self, event):
        if (
            not self._force_quit
            and self.settings.get("close_to_tray", False)
            and self._tray_mgr.hide_to_tray("Приложение продолжает работу в системном трее")
        ):
            event.ignore()
            return
        if self._operation_active:
            reply = SteamMessageBox.show_message(
                self,
                "Операция выполняется",
                "Операция ещё выполняется. Выйти?",
                QMessageBox.Icon.Question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.sorting_service.cancel()
                self._tray_mgr.cleanup()
                save_window_state(self)
                event.accept()
            else:
                event.ignore()
        else:
            self._tray_mgr.cleanup()
            save_window_state(self)
            event.accept()

    def _choose_source(self):
        if self._operation_active:
            return
        start_dir = self._src_path if (self._src_path and Path(self._src_path).exists()) else ""
        if path := QFileDialog.getExistingDirectory(self, "Выберите исходную папку или диск целиком", start_dir, QFileDialog.Option.ShowDirsOnly):
            self._set_source_path(path)

    def _reset_operation_display(self) -> None:
        """Сбрасывает индикаторы прогресса, статистики и счётчики шапки."""
        self.left_panel.reset_lamps()
        self.right_panel.reset_categories()
        self.bottom_bar.reset_all()
        self.center_panel.ticker.reset_text()
        self.center_panel.set_ticker_active(False)
        for phase in ('scan', 'dedup', 'sort'):
            self._set_progress(phase, 0)
            self.center_panel.set_progress_details(phase, "—", "")
        for stat_key in ('files', 'size', 'dupes', 'saved', 'speed', 'eta', 'errors', 'moved'):
            self.center_panel.set_stat(stat_key, "—")
        self.header.set_files(0, force=True)
        self.header.set_size(0, force=True)
        self.header.set_dupes(0, force=True)
        self.header.set_speed(0, force=True)

    def _set_source_path(self, path: str):
        import os
        if self._operation_active:
            return
        cleaned = normalize_drive_input(path)
        if cleaned and Path(cleaned).is_file():
            cleaned = str(Path(cleaned).parent)
        if not cleaned or not Path(cleaned).is_dir() or not os.access(cleaned, os.R_OK):
            SteamMessageBox.show_message(
                self, "Нет доступа",
                f"Недостаточно прав или неверная папка/диск:\n{path}\n\nПроверьте разрешения доступа или выберите папку/диск целиком.",
                QMessageBox.Icon.Warning
            )
            return
        self._src_path = cleaned
        self._last_scan_result = None
        self._completed_stages.clear()
        self.left_panel.set_src_path(cleaned)
        self._on_dest_text_changed(self.left_panel.dest_edit.text())
        self.right_panel.set_folder_path(cleaned)
        self._reset_operation_display()
        self._log(f"Источник установлен: {cleaned}", "INFO")
        self._update_buttons_state()
        QTimer.singleShot(100, self._refresh_hardware)

    def _choose_dest(self):
        if self._operation_active:
            return
        super()._choose_dest()
        self._update_buttons_state()
        self._refresh_hardware()

    def _start_scan(self):
        logger.debug("_start_scan called")
        if self._operation_active:
            return
        if not self._src_path:
            SteamMessageBox.show_message(
                self, "Нет источника",
                "Выберите папку для обработки.",
                QMessageBox.Icon.Warning
            )
            return
        if self._dest_path and is_forbidden_sort_nesting(self._src_path, self._dest_path):
            SteamMessageBox.show_message(
                self, "Ошибка путей",
                "Папка назначения не может быть вложена в исходную (или наоборот).",
                QMessageBox.Icon.Warning
            )
            self.left_panel.set_dest_path_error(True)
            return
        logger.debug(f"Starting scan with source: {self._src_path}")
        self._current_mode = 'scan'
        self.sorting_service.start_scan(self._src_path)

    def _ensure_scan_ready(self) -> bool:
        if not self._src_path:
            SteamMessageBox.show_message(self, "Нет источника", "Сначала выберите папку для обработки.", QMessageBox.Icon.Warning)
            return False
        if self._last_scan_result is None:
            SteamMessageBox.show_message(self, "Нет данных", "Сначала выполните сканирование.", QMessageBox.Icon.Warning)
            return False
        return True

    def _confirm_operation(self, cancel_log_msg: str) -> bool:
        total_count = len(self._last_scan_result)
        total_size_b = sum(getattr(f, 'size', 0) for f in self._last_scan_result)
        if not self.settings.get("backup_before_processing", False):
            prev_skip = self.settings.get("skip_backup_warning", False)
            if not BackupWarningDialog.show_warning(self, total_count, total_size_b, self.settings):
                self.center_panel.log(cancel_log_msg, "INFO")
                return False
            if self.settings.get("skip_backup_warning", False) != prev_skip:
                app_settings.set("skip_backup_warning", True)
                app_settings.save()
        if (
            self.settings.get("confirm_large_operations", False)
            and total_count >= self.settings.get("large_operation_threshold", 1000)
        ):
            if SteamMessageBox.show_message(
                self, "Крупная операция",
                f"Будет обработано {total_count} файлов ({human_size(total_size_b)}). Продолжить?",
                QMessageBox.Icon.Question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return False
        return True

    def _start_dedup(self):
        logger.debug("_start_dedup called")
        if self._operation_active:
            return
        if not self._ensure_scan_ready() or not self._confirm_operation("Удаление дубликатов отменено пользователем"):
            return
        self._current_mode = 'dedup'
        self.sorting_service.start_dedup(self._src_path, self._last_scan_result)

    def _start_sort(self):
        logger.debug("_start_sort called")
        if self._operation_active or not self._ensure_scan_ready():
            return
        raw_dest = self.left_panel.dest_edit.text().strip()
        if raw_dest and not self.left_panel.is_dest_path_valid():
            SteamMessageBox.show_message(
                self, "Ошибка пути", "Указан некорректный путь назначения.", QMessageBox.Icon.Warning
            )
            return
        dest = self._dest_path
        auto_dest = False
        if not dest:
            from datetime import datetime as dt
            dest = str(Path(self._src_path).parent / f"Sorted_{dt.now().strftime('%Y%m%d_%H%M')}")
            auto_dest = True
        if dest == self._src_path:
            SteamMessageBox.show_message(self, "Ошибка", "Источник и назначение совпадают!", QMessageBox.Icon.Warning)
            return
        if is_forbidden_sort_nesting(self._src_path, dest):
            SteamMessageBox.show_message(
                self, "Ошибка путей",
                "Папка назначения не может быть вложена в исходную папку (или наоборот).",
                QMessageBox.Icon.Warning
            )
            self.left_panel.set_dest_path_error(True)
            return
        if auto_dest:
            if SteamMessageBox.show_message(
                self, "Подтверждение", f"Переместить файлы:\n{self._src_path}\n→  {dest}",
                QMessageBox.Icon.Question, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return

        if not self._confirm_operation("Сортировка отменена пользователем"):
            return
        self._current_mode = 'sort'
        self.sorting_service.start_sort(self._src_path, dest, self._last_scan_result)

    def _cancel_all(self):
        logger.debug("_cancel_all called")
        self._cancel_requested = True
        self._paused = False
        self.sorting_service.cancel()
        if self._operation_active:
            self.bottom_bar.set_engine_state("stopping")
            self.center_panel.set_status("ОТМЕНА ОПЕРАЦИИ...")
            self.center_panel.log("Запрошена отмена операции...", "WARN")

    def _toggle_pause(self):
        """Переключение состояния паузы."""
        logger.debug(f"_toggle_pause called, current paused={self._paused}")
        if self._paused:
            self.sorting_service.resume()
            self._paused = False
            if self._current_mode in ('scan', 'dedup', 'sort'):
                self.left_panel.set_lamp_state(self._current_mode, 2)
            self.smoke_row.set_active(True)
            self.bottom_bar.set_engine_state("running")
            self.center_panel.set_ticker_active(True)
            self.header.set_operation_state(True, paused=False)
            self.center_panel.set_status("ОПЕРАЦИЯ ВЫПОЛНЯЕТСЯ...")
            self.center_panel.log("Операция возобновлена", "INFO")
        else:
            self.sorting_service.pause()
            self._paused = True
            if self._current_mode in ('scan', 'dedup', 'sort'):
                self.left_panel.set_lamp_state(self._current_mode, 1)
            self.smoke_row.set_active(False)
            self.bottom_bar.set_engine_state("paused")
            self.center_panel.set_ticker_active(False)
            self.header.set_operation_state(True, paused=True)
            self.center_panel.set_status("НА ПАУЗЕ")
            self.center_panel.log("Операция приостановлена", "INFO")
        self._update_buttons_state()

    def _update_buttons_state(self):
        if self._operation_active:
            pause_text = "▶ ВОЗОБНОВИТЬ ХОД" if self._paused else "⏸ МАЛЫЙ ХОД"
            self.left_panel.enable_buttons(
                scan=False, dedup=False, sort=False,
                cancel=True, pause=True,
                pause_text=pause_text
            )
            self.left_panel.btn_preview.setEnabled(False)
            self.left_panel.btn_undo.setEnabled(False)
        else:
            scan_enabled = bool(self._src_path)
            dedup_enabled = scan_enabled and self._last_scan_result is not None
            sort_enabled = dedup_enabled and bool(self._dest_path) and self.left_panel.is_dest_path_valid()
            self.left_panel.enable_buttons(
                scan=scan_enabled, dedup=dedup_enabled,
                sort=sort_enabled, cancel=False, pause=False,
                pause_text="⏸ ПАУЗА"
            )
            self.left_panel.btn_preview.setEnabled(True)
            self.left_panel.btn_undo.setEnabled(True)
        if hasattr(self, "_gnome"):
            self._gnome.sync()

    def _clear_source(self):
        if self._operation_active:
            return
        super()._clear_source()
        self._src_path = ""
        self._last_scan_result = None
        self._completed_stages.clear()
        self.left_panel.set_src_path("")
        self.right_panel.set_folder_path("")
        self.right_panel.set_folder_size("")
        self._reset_operation_display()
        self.center_panel.set_status("ОЖИДАНИЕ")
        self.header.set_operation_state(False)
        self._update_buttons_state()

    def _clear_dest(self):
        if self._operation_active:
            return
        self._dest_path = ""
        self.left_panel.set_dest_path("")
        self.center_panel.log("Назначение очищено", "INFO")
        self._refresh_hardware()
        self._update_buttons_state()

    def _on_dest_text_changed(self, text):
        path = text.strip()
        if not path:
            self._dest_path = ""
            self._update_buttons_state()
            return
        if self._src_path and is_forbidden_sort_nesting(self._src_path, path):
            self.left_panel.set_dest_path_error(True)
            self._dest_path = ""
        else:
            self.left_panel.set_dest_path_error(False)
            if self.left_panel.is_dest_path_valid():
                self._dest_path = path
            else:
                self._dest_path = ""
        self._update_buttons_state()

    def _on_preview_clicked(self):
        open_preview_dialog(self)

    def _on_expert_mode_requested(self):
        open_expert_mode_dialog(self)

    def _on_expert_settings_applied(self, settings):
        self.settings.update(settings)
        app_settings.set_many(settings)
        app_settings.save()
        self.sorting_service.update_settings(settings)
        if "enable_animations" in settings:
            self._apply_animation_settings(bool(settings["enable_animations"]))
        self.center_panel.log("Настройки экспертного режима применены и сохранены", "INFO")

    def _on_log_requested(self):
        open_event_log_dialog(self)

    def _clear_log_panel(self):
        if hasattr(self.center_panel, 'log_panel') and hasattr(self.center_panel.log_panel, 'clear'):
            self.center_panel.log_panel.clear()

    def _show_about_dialog(self): show_about_dialog(self)
    def _open_dest_folder(self): open_dest_in_explorer(self)
    def _undo_last_sort(self): undo_last_sort_action(self)

    @pyqtSlot()
    def _on_operation_started(self):
        logger.debug("_on_operation_started called")
        self.hardware_service.stop()
        self._operation_active = True
        self._paused = False
        self._cancel_requested = False
        if self._current_mode == 'scan':
            self._completed_stages.clear()
        for lamp_key in ('scan', 'dedup', 'sort'):
            if lamp_key == self._current_mode:
                self.left_panel.set_lamp_state(lamp_key, 2)
            elif lamp_key in self._completed_stages:
                self.left_panel.set_lamp_state(lamp_key, 3)
            else:
                self.left_panel.set_lamp_state(lamp_key, 1)
        self._update_buttons_state()
        self.center_panel.set_status("ОПЕРАЦИЯ ВЫПОЛНЯЕТСЯ...")
        self.center_panel.set_ticker_active(True)
        self.header.set_operation_state(True, paused=False)
        self.smoke_row.set_active(True)
        self._start_time = time.time()
        self._last_processed = 0
        self._bytes_processed = 0
        self._total_files = 0
        self.bottom_bar.progress.reset()
        self.bottom_bar.set_engine_state("running")
        self.bottom_bar.set_eta_seconds(0)
        self.bottom_bar.percent_display.set_value(0)
        self.setCursor(Qt.CursorShape.WaitCursor)
        self._stage_start_time = 0
        self._stage_last_processed = 0
        self._stage_total = 0
        self._current_stage = 0
        self._current_details = ""
        self._last_logged_stage, self._last_file_log_time = "", 0.0
        if self._current_mode == 'scan':
            self._file_sizes_map = {}

    @pyqtSlot(object)
    def _on_operation_finished(self, result):
        logger.debug("_on_operation_finished called")
        self._operation_active = False
        self._paused = False
        self.hardware_service.start()
        completed_mode = self._current_mode
        was_cancelled = self._cancel_requested or bool(getattr(result, 'cancelled', False))
        self._cancel_requested = False
        self._current_mode = None
        self.smoke_row.set_active(False)
        self.center_panel.set_ticker_active(False)
        self.header.set_operation_state(False)
        self.header.set_speed(0, force=True)
        self.bottom_bar.set_eta_seconds(0)
        self.center_panel.set_stat('eta', "0 с")
        self.unsetCursor()

        if was_cancelled:
            if completed_mode in ('scan', 'dedup', 'sort'):
                self.left_panel.set_lamp_state(completed_mode, 1)
            self._update_buttons_state()
            self.center_panel.set_status("ОПЕРАЦИЯ ОСТАНОВЛЕНА")
            self.bottom_bar.set_engine_state("idle")
            self.bottom_bar.percent_display.set_value(0)
            self.center_panel.log("Операция остановлена пользователем", "WARN")
            SteamMessageBox.show_message(
                self, "⚠ Операция остановлена",
                "Выполнение операции прервано по запросу пользователя.",
                QMessageBox.Icon.Warning,
            )
            return

        if completed_mode in ('scan', 'dedup', 'sort'):
            self.left_panel.set_lamp_state(completed_mode, 3)
            self._completed_stages.add(completed_mode)
            self._set_progress(completed_mode, 100)
        self._update_buttons_state()
        self.center_panel.set_status("ОПЕРАЦИЯ ЗАВЕРШЕНА")
        self._set_overall(100)
        self.bottom_bar.set_engine_state("completed")

        if result is None:
            return

        if completed_mode == 'scan':
            scanned = result.scanned_files or []
            self._last_scan_result = scanned
            self._file_sizes_map = {str(f.path): f.size for f in scanned}
            total_bytes = int(result.total_size_mb * 1024 * 1024)
            self.right_panel.set_folder_size(human_size(total_bytes))
            if getattr(result, 'category_stats', None):
                self.right_panel.update_category_from_stats(result.category_stats)
            self._set_stat('files', str(result.total_files))
            self._set_stat('size', human_size(total_bytes))
            self._set_stat('errors', str(result.errors_count))
            self._update_buttons_state()
            self.center_panel.log(
                f"Сканирование завершено: {result.total_files} файлов ({human_size(total_bytes)}) за {result.duration_seconds:.1f} с",
                "DONE",
            )
            SteamMessageBox.show_message(
                self, "✅ Сканирование завершено",
                f"Найдено файлов: {result.total_files}\nОбщий размер: {human_size(total_bytes)}\nВремя: {result.duration_seconds:.1f} с",
                QMessageBox.Icon.Information,
            )
        elif completed_mode == 'dedup':
            if self._last_scan_result and not self.settings.get("preview_mode", False):
                self._last_scan_result = [f for f in self._last_scan_result if f.path.exists()]
            self._set_stat('dupes', str(result.duplicates_found))
            self._set_stat('saved', human_size(int(result.space_saved_mb * 1024 * 1024)))
            self._set_stat('errors', str(result.errors_count))
            self.header.set_dupes(result.duplicates_found)
            self.center_panel.log(
                f"Дедупликация завершена: найдено {result.duplicates_found}, удалено {result.duplicates_removed}, освобождено {result.space_saved_mb:.1f} МБ",
                "DONE",
            )
            SteamMessageBox.show_message(
                self, "✅ Дедупликация завершена",
                f"Найдено дубликатов: {result.duplicates_found}\nУдалено: {result.duplicates_removed}\nОсвобождено места: {result.space_saved_mb:.1f} МБ\nОшибок: {result.errors_count}",
                QMessageBox.Icon.Information,
            )
        elif completed_mode == 'sort':
            if self._last_scan_result and not self.settings.get("read_only_mode", False):
                self._last_scan_result = [f for f in self._last_scan_result if f.path.exists()]
            self._set_stat('moved', str(result.files_moved))
            self._set_stat('errors', str(result.errors_count))
            self._set_stat('size', human_size(int(result.total_size_mb * 1024 * 1024)))
            self.center_panel.log(
                f"Сортировка завершена: перемещено {result.files_moved}, пропущено {result.files_skipped}, ошибок {result.errors_count}",
                "DONE" if result.errors_count == 0 else "WARN",
            )
            rollback_note = f"\nВыполнен откат: {result.rolled_back} файлов" if result.rolled_back else ""
            SteamMessageBox.show_message(
                self, "✅ Сортировка завершена",
                f"Перемещено файлов: {result.files_moved}\nПропущено: {result.files_skipped}\nОшибок: {result.errors_count}{rollback_note}\nВремя: {result.duration_seconds:.1f} с",
                QMessageBox.Icon.Information,
            )
        play_notification(bool(self.settings.get("sound_notifications", False)), is_error=False)

    @pyqtSlot(Exception, str)
    def _on_operation_error(self, exception, message):
        logger.debug(f"_on_operation_error called: {message}")
        play_notification(bool(self.settings.get("sound_notifications", False)), is_error=True)
        self._operation_active = False
        self._paused = False
        self._cancel_requested = False
        self.hardware_service.start()
        if self._current_mode == 'scan':
            self.left_panel.set_lamp_state('scan', 4)
        elif self._current_mode == 'dedup':
            self.left_panel.set_lamp_state('dedup', 4)
        elif self._current_mode == 'sort':
            self.left_panel.set_lamp_state('sort', 4)
        self._current_mode = None
        self._update_buttons_state()
        self.center_panel.set_status("ОШИБКА")
        self.smoke_row.set_active(False)
        self.center_panel.set_ticker_active(False)
        self.header.set_operation_state(False)
        self.header.set_speed(0, force=True)
        self.bottom_bar.set_engine_state("idle")
        self.bottom_bar.reset_eta()
        self.bottom_bar.percent_display.set_value(0)
        self.center_panel.log(f"ОШИБКА: {message}", "ERROR")
        if hasattr(self, "_gnome"):
            self._gnome.sync(last_error=message)
        self.unsetCursor()
        SteamMessageBox.show_message(self, "❌ Ошибка", message, QMessageBox.Icon.Critical)

    @pyqtSlot(int, int)
    def _update_overall_progress(self, current, total):
        if total > 0:
            percent = int(current / total * 100)
            self.bottom_bar.set_overall_progress(percent)
            self.center_panel.pressure_gauge.set_value(percent)

    @pyqtSlot(int, int, int, str)
    def _update_stage_progress(self, stage, current, total, details):
        now = time.time()
        if not hasattr(self, '_last_stage_ui_upd'): self._last_stage_ui_upd = 0
        if now - self._last_stage_ui_upd < 0.25 and current < total:
            return
        self._last_stage_ui_upd = now

        phase_map = {1: 'scan', 2: 'dedup', 3: 'sort'}
        phase = phase_map.get(stage)
        if not phase:
            return
        pct = int(current / total * 100) if total > 0 else 0
        self._set_progress(phase, pct)
        self.center_panel.set_progress_details(
            phase,
            f"{current:,} / {total:,}".replace(",", " "),
            details or "",
        )
        if stage == 1:
            self.header.set_files(current, force=(current >= total))
            self._set_stat('files', str(total), force=(current >= total), update_header=False)
        elif stage == 2:
            if details and "удален" in details.lower():
                self.header.set_dupes(current, force=(current >= total))
        elif stage == 3:
            self._set_stat('moved', str(current), force=(current >= total))
        if stage != self._current_stage:
            self._current_stage = stage
            self._current_details = details
            self._stage_start_time = now
            self._stage_last_processed = current
            self._stage_total = total
        else:
            self._current_details = details
            elapsed = now - self._stage_start_time
            if elapsed > 0 and current > 0:
                speed = current / elapsed
                self._set_stat('speed', f"{speed:.1f} ф/с")
                if total > current:
                    eta_seconds = int((total - current) / speed)
                    self.bottom_bar.set_eta_seconds(eta_seconds)
                    self._set_stat('eta', format_eta(eta_seconds))
            self._stage_last_processed = current

    @pyqtSlot(dict)
    def _update_category_stats(self, stats):
        if stats:
            # Троттлинг обновлений категорий в UI (не чаще 1 раза в 2 секунды во время работы)
            now = time.time()
            if not hasattr(self, '_last_cat_ui_upd'): self._last_cat_ui_upd = 0
            if now - self._last_cat_ui_upd < 2.0 and self._operation_active:
                return

            self._last_cat_ui_upd = now
            logger.debug(f"Updating category stats: {len(stats)} categories")
            self.right_panel.update_category_from_stats(stats)

    @pyqtSlot(str)
    def _on_status_message(self, stage: str):
        if stage and stage != getattr(self, "_last_logged_stage", ""):
            self._last_logged_stage = stage
            self.center_panel.log(f"Этап: {stage}", "INFO")

    @pyqtSlot(str)
    def _on_operation_message(self, filepath):
        self._last_file_path = filepath
        self._last_processed += 1
        file_size = self._file_sizes_map.get(filepath, 0)
        p = Path(filepath)
        if file_size == 0:
            try:
                if p.is_file():
                    file_size = p.stat().st_size
            except OSError:
                pass
        self._bytes_processed += file_size

        now = time.time()
        if not hasattr(self, '_last_ui_refresh'):
            self._last_ui_refresh = 0
        if now - self._last_ui_refresh > 0.25:
            self.center_panel.set_ticker_text(filepath)
            if hasattr(self, '_start_time') and (elapsed := now - self._start_time) > 0:
                self.header.set_speed(int((self._bytes_processed / 1024) / elapsed))
            self._last_ui_refresh = now

        if now - getattr(self, '_last_file_log_time', 0.0) >= 0.5:
            self._last_file_log_time = now
            cur = self._stage_last_processed or self._last_processed
            tot = self._stage_total
            cnt = f"[{cur}/{tot} · ост. {max(0, tot - cur)}] " if tot > 0 else f"[{cur}] "
            verb = {"scan": "Скан", "dedup": "Дубли", "sort": "Сорт"}.get(self._current_mode or "", "Файл")
            name = f"{p.parent.name}\\{p.name}" if p.parent.name else p.name
            sz = f" ({human_size(file_size)})" if file_size > 0 else ""
            self.center_panel.log(f"{cnt}{verb}: {name}{sz}", "SCAN" if self._current_mode == "scan" else "INFO")

    @pyqtSlot(object, object)
    def _update_gauges(self, hw_info: HardwareInfo, rec):
        if hw_info is None:
            return
        disks_data, cpu_pct, disk_pct, tips, is_unknown = build_hardware_view_payload(hw_info, rec)
        self.right_panel.update_disk_info(disks_data)
        pressure = disk_pct if not self._operation_active else self.center_panel.pressure_gauge._target_value
        self.center_panel.set_gauges(cpu_pct, pressure)
        if tips and hasattr(self.right_panel, 'optimizer_tips'):
            self.right_panel.optimizer_tips.set_tips(tips)
        self.left_panel.set_lamp_state('sys', 4 if is_unknown else 2)
        apply_startup_auto_tuning(self, hw_info, rec)

    @pyqtSlot(object)
    def _update_datetime(self, dt): self.bottom_bar.set_time(dt)
    def _refresh_hardware(self): self.hardware_service.refresh()
    def _generate_advice(self, total, free, pct): return generate_disk_advice(total, free, pct)

    def _set_stat(self, key: str, text: str, force: bool = True, update_header: bool = True):
        super()._set_stat(key, text)
        if not update_header:
            return
        try:
            if key == 'files':
                self.header.set_files(int(text), force=force)
            elif key == 'size' and (match := re.search(r'[\d.]+', text)):
                val = float(match.group())
                mb = (int(val * 1024 * 1024) if "ТБ" in text else int(val * 1024) if "ГБ" in text
                      else int(val) if "МБ" in text else (max(1, int(val / 1024)) if "КБ" in text and val > 0 else 0))
                self.header.set_size(mb, force=force)
            elif key == 'dupes':
                self.header.set_dupes(int(text), force=force)
        except Exception:
            pass

    def _on_error_double_clicked(self, error_text: str):
        SteamMessageBox.show_message(self, "Детали ошибки", f"Подробная информация:\n{error_text}", QMessageBox.Icon.Critical)

    def _on_category_clicked(self, category_name: str):
        if not self._last_scan_result:
            self.center_panel.log(f"Категория «{category_name}»: сначала выполните сканирование папки", "INFO")
            return
        cat_files = [f for f in self._last_scan_result if getattr(f, 'category', '') == category_name]
        self.center_panel.log(
            f"Категория «{category_name}»: {len(cat_files)} файлов ({human_size(sum(getattr(f, 'size', 0) for f in cat_files))})",
            "INFO",
        )

    def _open_system_summary(self, initial_tab: int = 0):
        open_system_summary_dialog(self, initial_tab=initial_tab, dialog_cls=SystemSummaryDialog)


__all__ = ["IntegratedSorterWindow", "ExpertModeDialog", "EventLogDialog", "SystemSummaryDialog", "PreviewDialog"]
