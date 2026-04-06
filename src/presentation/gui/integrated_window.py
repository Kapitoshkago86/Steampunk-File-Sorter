# -*- coding: utf-8 -*-
"""
Интегрированное окно, наследующее AnalyticalEngine (дизайн) и добавляющее
всю бизнес-логику сортировки, аппаратного мониторинга и обновления времени.
ИСПРАВЛЕНО: Сигнал category_stats_updated подключён корректно (строка 50).
"""
import time
import re
from pathlib import Path
from PyQt6.QtCore import QTimer, pyqtSlot, Qt
from PyQt6.QtWidgets import QMessageBox, QFileDialog, QApplication
from PyQt6.QtGui import QGuiApplication
from loguru import logger
from src.presentation.gui.views.main_window import AnalyticalEngine
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.time_service import TimeService
from src.domain.interfaces.hardware_info import HardwareInfo
from src.shared.constants.categories import human_size
from src.shared.utils.format_utils import format_eta
from src.shared.utils.path_utils import are_paths_nested
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.presentation.gui.views.event_log_dialog import EventLogDialog
from src.presentation.gui.views.system_summary_dialog import SystemSummaryDialog
from src.presentation.gui.views.preview_dialog import PreviewDialog
from src.presentation.gui.widgets.steam_message_box import SteamMessageBox
from src.presentation.gui.utils.window_state import save_window_state, restore_window_state
from src.presentation.gui.utils.hotkeys import HotkeyManager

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

        # ═══════════════════════════════════════════════════════════════
        # ПОДКЛЮЧЕНИЕ СИГНАЛОВ СЕРВИСА СОРТИРОВКИ
        # ═══════════════════════════════════════════════════════════════
        self.sorting_service.started.connect(self._on_operation_started)
        self.sorting_service.finished.connect(self._on_operation_finished)
        self.sorting_service.error.connect(self._on_operation_error)
        self.sorting_service.progress.connect(self._update_overall_progress)
        self.sorting_service.stage_progress.connect(self._update_stage_progress)
        self.sorting_service.operation_message.connect(self._on_operation_message)
        # 🔧 КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Подключаем сигнал статистики категорий
        self.sorting_service.category_stats_updated.connect(self._update_category_stats)
        self.sorting_service.status_message.connect(self.center_panel.log)

        # Подключение сигналов сервисов
        self.hardware_service.updated.connect(self._update_gauges)
        self.time_service.minute_changed.connect(self._update_datetime)

        # Подключение сигналов header
        self.header.expert_mode_requested.connect(self._on_expert_mode_requested)
        self.header.log_requested.connect(self._on_log_requested)

        # Инициализация времени и оборудования
        self._update_datetime(self.time_service.get_current_datetime())
        if self.hardware_service.last_hardware_info:
            self._update_gauges(
                self.hardware_service.last_hardware_info,
                self.hardware_service.last_recommendations
            )

        # Подключение сигналов левой панели
        self.left_panel.source_clear.connect(self._clear_source)
        self.left_panel.dest_clear.connect(self._clear_dest)
        self.left_panel.preview_clicked.connect(self._on_preview_clicked)
        self.left_panel.source_browse.connect(lambda: QTimer.singleShot(100, self._refresh_hardware))
        self.left_panel.dest_browse.connect(lambda: QTimer.singleShot(100, self._refresh_hardware))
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

        # Состояние операций
        self._operation_active = False
        self._current_mode = None
        self._paused = False
        self._start_time = 0
        self._last_processed = 0
        self._total_files = 0
        self._last_file_path = None
        self._last_scan_result = None
        self._stage_start_time = 0
        self._stage_last_processed = 0
        self._stage_total = 0
        self._current_stage = 0
        self._current_details = ""

        # Восстановление состояния окна
        restore_window_state(self)
        if self.height() < 1000:
            self.resize(self.width(), 1000)
        self.setMinimumHeight(1000)
        self._setup_hotkeys()
        self._update_buttons_state()
        logger.info("IntegratedSorterWindow инициализировано успешно")

    def _setup_hotkeys(self):
        self.hotkey_mgr = HotkeyManager(self)
        self.hotkey_mgr.setup_defaults(self)

    def closeEvent(self, event):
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
                save_window_state(self)
                event.accept()
            else:
                event.ignore()
        else:
            save_window_state(self)
            event.accept()

    def _choose_source(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите исходную папку", "", QFileDialog.Option.ShowDirsOnly)
        if path:
            # Проверка прав доступа
            import os
            if not os.access(path, os.R_OK):
                SteamMessageBox.show_message(
                    self, "Нет доступа",
                    f"Недостаточно прав для чтения папки:\n{path}\n\nПроверьте разрешения доступа или запустите от имени администратора.",
                    QMessageBox.Icon.Warning
                )
                return
            self._src_path = path
            self.left_panel.set_src_path(path)
            self.right_panel.set_folder_path(path)
            self._log(f"Источник установлен: {path}", "INFO")
            QTimer.singleShot(100, self._update_disk_info)
            self._update_buttons_state()
            self._refresh_hardware()

    def _choose_dest(self):
        super()._choose_dest()
        self._update_buttons_state()
        self._refresh_hardware()

    def _start_scan(self):
        logger.debug("_start_scan called")
        if not self._src_path:
            SteamMessageBox.show_message(
                self, "Нет источника",
                "Выберите папку для обработки.",
                QMessageBox.Icon.Warning
            )
            return
        if self._dest_path and are_paths_nested(self._src_path, self._dest_path):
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

    def _start_dedup(self):
        logger.debug("_start_dedup called")
        if not self._src_path:
            SteamMessageBox.show_message(
                self, "Нет источника",
                "Сначала выберите папку для обработки.",
                QMessageBox.Icon.Warning
            )
            return
        if self._last_scan_result is None:
            SteamMessageBox.show_message(
                self, "Нет данных",
                "Сначала выполните сканирование.",
                QMessageBox.Icon.Warning
            )
            return

        # Подтверждение перед удалением дубликатов
        dup_count = sum(len(group) - 1 for group in self._last_scan_result.duplicates.values()) if hasattr(self._last_scan_result, 'duplicates') else 0
        if dup_count > 0:
            use_trash = self.settings.get('use_recycle_bin', True)
            warning_text = (
                f"Найдено {dup_count} дубликатов файлов.\n\n"
                f"{'Файлы будут перемещены в корзину.' if use_trash else '⚠️ ВНИМАНИЕ: Файлы будут удалены БЕЗВОЗВРАТНО!'}\n\n"
                f"Продолжить удаление дубликатов?"
            )
            reply = SteamMessageBox.show_message(
                self, "⚠️ Подтверждение удаления дубликатов",
                warning_text,
                QMessageBox.Icon.Warning,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                self.center_panel.log("Удаление дубликатов отменено пользователем", "INFO")
                return

        self._current_mode = 'dedup'
        self.sorting_service.start_dedup(self._src_path, self._last_scan_result)

    def _start_sort(self):
        logger.debug("_start_sort called")
        if not self._src_path:
            SteamMessageBox.show_message(
                self, "Нет источника",
                "Сначала выберите папку для обработки.",
                QMessageBox.Icon.Warning
            )
            return
        if self._last_scan_result is None:
            SteamMessageBox.show_message(
                self, "Нет данных",
                "Сначала выполните сканирование.",
                QMessageBox.Icon.Warning
            )
            return
        dest = self._dest_path
        if not dest:
            from datetime import datetime as dt
            dest = str(Path(self._src_path).parent / f"Sorted_{dt.now().strftime('%Y%m%d_%H%M')}")
            if dest == self._src_path:
                SteamMessageBox.show_message(
                    self, "Ошибка",
                    "Источник и назначение совпадают!",
                    QMessageBox.Icon.Warning
                )
                return
            if are_paths_nested(self._src_path, dest):
                SteamMessageBox.show_message(
                    self, "Ошибка путей",
                    "Папка назначения не может быть вложена в исходную папку (или наоборот).",
                    QMessageBox.Icon.Warning
                )
                self.left_panel.set_dest_path_error(True)
                return
            if SteamMessageBox.show_message(
                self, "Подтверждение",
                f"Переместить файлы:\n{self._src_path}\n→  {dest}",
                QMessageBox.Icon.Question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return
        self._current_mode = 'sort'
        self.sorting_service.start_sort(self._src_path, dest, self._last_scan_result)

    def _cancel_all(self):
        logger.debug("_cancel_all called")
        self.sorting_service.cancel()
        self._paused = False

    def _toggle_pause(self):
        """Переключение состояния паузы."""
        logger.debug(f"_toggle_pause called, current paused={self._paused}")
        if self._paused:
            self.sorting_service.resume()
            self._paused = False
            self.center_panel.log("Операция возобновлена", "INFO")
        else:
            self.sorting_service.pause()
            self._paused = True
            self.center_panel.log("Операция приостановлена", "INFO")
        self._update_buttons_state()

    def _update_buttons_state(self):
        if self._operation_active:
            cancel_enabled = not self._paused
            pause_enabled = True
            pause_text = "▶ ВОЗОБНОВИТЬ" if self._paused else "⏸ ПАУЗА"
            self.left_panel.enable_buttons(
                scan=False, dedup=False, sort=False,
                cancel=cancel_enabled, pause=pause_enabled,
                pause_text=pause_text
            )
            self.left_panel.btn_preview.setEnabled(False)
        else:
            scan_enabled = bool(self._src_path)
            dedup_enabled = scan_enabled and self._last_scan_result is not None
            sort_enabled = dedup_enabled and bool(self._dest_path) and self.left_panel.is_dest_path_valid()
            self.left_panel.enable_buttons(
                scan=scan_enabled, dedup=dedup_enabled,
                sort=sort_enabled, cancel=False, pause=False
            )
            self.left_panel.btn_preview.setEnabled(True)

    def _clear_source(self):
        super()._clear_source()
        self._src_path = ""
        self.left_panel.set_src_path("")
        self.center_panel.log("Источник очищен", "INFO")
        self._last_scan_result = None
        self.right_panel.set_folder_path("")
        self.right_panel.set_folder_size("")
        self._update_buttons_state()

    def _clear_dest(self):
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
        nested_error = False
        if self._src_path and are_paths_nested(self._src_path, path):
            nested_error = True
        if nested_error:
            self.left_panel.set_dest_path_error(True)
            self._dest_path = ""
        else:
            if self.left_panel.is_dest_path_valid():
                self._dest_path = path
                self._refresh_hardware()
            else:
                self._dest_path = ""
                self._update_buttons_state()

    def _on_preview_clicked(self):
        logger.debug("_on_preview_clicked called")
        if self._last_file_path and Path(self._last_file_path).exists():
            file_path = self._last_file_path
        else:
            file_path, _ = QFileDialog.getOpenFileName(self, "Выберите файл для предпросмотра")
            if not file_path:
                return
        dlg = PreviewDialog(self, file_path)
        dlg.exec()

    def _on_expert_mode_requested(self):
        logger.debug("_on_expert_mode_requested called")
        dlg = ExpertModeDialog(self, self.settings)
        dlg.settings_applied.connect(self._on_expert_settings_applied)
        if hasattr(self, 'vfx_overlay'):
            rect = self.header.geometry()
            x = rect.center().x()
            y = rect.center().y()
            self.vfx_overlay.trigger_burst(x, y)
        dlg.exec()

    def _on_expert_settings_applied(self, settings):
        self.settings.update(settings)
        self.sorting_service.update_settings(settings)
        self.center_panel.log("Настройки экспертного режима применены", "INFO")

    def _on_log_requested(self):
        logger.debug("_on_log_requested called")
        messages = []
        if hasattr(self.center_panel, 'log_panel') and hasattr(self.center_panel.log_panel, '_entries'):
            import re
            for entry in self.center_panel.log_panel._entries:
                plain = re.sub(r'<[^>]+>', '', entry.html)
                messages.append(plain)
        if not messages:
            messages = ["Журнал пока пуст"]
        if hasattr(self, 'vfx_overlay'):
            rect = self.header.geometry()
            x = rect.center().x()
            y = rect.center().y()
            self.vfx_overlay.trigger_burst(x, y)
        dlg = EventLogDialog(self, messages)
        dlg.log_cleared.connect(self._clear_log_panel)
        dlg.exec()

    def _clear_log_panel(self):
        if hasattr(self.center_panel, 'log_panel'):
            self.center_panel.log_panel._entries.clear()
            self.center_panel.log_panel._text.clear()

    def _show_about_dialog(self):
        SteamMessageBox.show_message(
            self,
            "О программе",
            "Механический Сортировщик Файлов\n"
            "Версия 2.0 (стимпанк-издание)\n"
            "Автор: Яковлев Антон\n"
            "Год: 2025\n"
            "Все права защищены патентом Российской Империи.",
            QMessageBox.Icon.Information
        )

    @pyqtSlot()
    def _on_operation_started(self):
        logger.debug("_on_operation_started called")
        self.hardware_service.stop()
        self._operation_active = True
        self.left_panel.set_lamp_state('scan', 1)
        self.left_panel.set_lamp_state('dedup', 1)
        self.left_panel.set_lamp_state('sort', 1)
        if self._current_mode == 'scan':
            self.left_panel.set_lamp_state('scan', 2)
        elif self._current_mode == 'dedup':
            self.left_panel.set_lamp_state('dedup', 2)
        elif self._current_mode == 'sort':
            self.left_panel.set_lamp_state('sort', 2)
        self._update_buttons_state()
        self.center_panel.set_status("ОПЕРАЦИЯ ВЫПОЛНЯЕТСЯ...")
        self.smoke_row.set_active(True)
        self._start_time = time.time()
        self._last_processed = 0
        self._total_files = 0
        self.bottom_bar.set_eta_seconds(0)
        self.bottom_bar.set_overall_progress(0)
        self.setCursor(Qt.CursorShape.WaitCursor)
        self._stage_start_time = 0
        self._stage_last_processed = 0
        self._stage_total = 0
        self._current_stage = 0
        self._current_details = ""

    @pyqtSlot(object)
    def _on_operation_finished(self, result):
        logger.debug("_on_operation_finished called")
        self._operation_active = False
        self.hardware_service.start()
        if self._current_mode == 'scan':
            self.left_panel.set_lamp_state('scan', 3)
        elif self._current_mode == 'dedup':
            self.left_panel.set_lamp_state('dedup', 3)
        elif self._current_mode == 'sort':
            self.left_panel.set_lamp_state('sort', 3)
        self._current_mode = None
        self._update_buttons_state()
        self.center_panel.set_status("ОПЕРАЦИЯ ЗАВЕРШЕНА")
        self.smoke_row.set_active(False)
        self._set_overall(100)
        self._set_progress('scan', 100)
        self._set_progress('dedup', 100)
        self._set_progress('sort', 100)
        self.bottom_bar.set_eta_seconds(0)
        self.bottom_bar.set_overall_progress(0)
        self.unsetCursor()
        if result.scanned_files and len(result.scanned_files) > 0:
            self._last_scan_result = result.scanned_files
            folder_size_str = human_size(int(result.total_size_mb * 1024 * 1024))
            self.right_panel.set_folder_size(folder_size_str)
            if hasattr(result, 'category_stats') and result.category_stats:
                self.right_panel.update_category_from_stats(result.category_stats)
            self._set_stat('files', str(result.total_files))
            self._set_stat('size', human_size(int(result.total_size_mb * 1024 * 1024)))
            self._set_stat('dupes', str(result.duplicates_found))
            self._set_stat('saved', human_size(int(result.space_saved_mb * 1024 * 1024)))
            self._set_stat('errors', str(result.errors_count))
            self._set_stat('moved', str(result.files_moved))
            self._update_buttons_state()
            SteamMessageBox.show_message(
                self, "✅ Операция завершена",
                f"Файлов обработано: {result.total_files}\n"
                f"Удалено дубликатов: {result.duplicates_removed}\n"
                f"Сэкономлено места: {result.space_saved_mb:.1f} МБ\n"
                f"Время: {result.duration_seconds:.1f} с",
                QMessageBox.Icon.Information
            )

    @pyqtSlot(Exception, str)
    def _on_operation_error(self, exception, message):
        logger.debug(f"_on_operation_error called: {message}")
        self._operation_active = False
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
        self.bottom_bar.set_eta_seconds(0)
        self.bottom_bar.set_overall_progress(0)
        self.center_panel.log(f"ОШИБКА: {message}", "ERROR")
        self.unsetCursor()
        SteamMessageBox.show_message(self, "❌ Ошибка", message, QMessageBox.Icon.Critical)

    @pyqtSlot(int, int)
    def _update_overall_progress(self, current, total):
        if total > 0:
            percent = int(current / total * 100)
            self.bottom_bar.progress.set_value(percent)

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
        if stage == 1:
            self.header.set_files(current)
            self._set_stat('files', str(total))
        elif stage == 2:
            self.header.set_dupes(current)
            match = re.search(r'\d+', details)
            if match:
                self._set_stat('dupes', match.group())
        elif stage == 3:
            self._set_stat('moved', str(current))
        if stage != self._current_stage or details != self._current_details:
            self._current_stage = stage
            self._current_details = details
            self._stage_start_time = now
            self._stage_last_processed = current
            self._stage_total = total
        else:
            elapsed = now - self._stage_start_time
            if elapsed > 0 and current > self._stage_last_processed and total > 0:
                speed = (current - self._stage_last_processed) / elapsed
                remaining = total - current
                if speed > 0:
                    eta_seconds = remaining / speed
                    self.bottom_bar.set_eta_seconds(int(eta_seconds))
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
    def _on_operation_message(self, filepath):
        self._last_file_path = filepath
        self._last_processed += 1

        now = time.time()
        if not hasattr(self, '_last_ui_refresh'): self._last_ui_refresh = 0

        if now - self._last_ui_refresh > 0.25:
            self.center_panel.set_ticker_text(filepath)
            if hasattr(self, '_start_time') and self._last_processed is not None:
                elapsed = now - self._start_time
                if elapsed > 0:
                    speed = self._last_processed / elapsed  # файлов/сек
                    self.header.set_speed(int(speed))
                    self._set_stat('speed', f"{speed:.1f} ф/с")

            self._last_ui_refresh = now

    @pyqtSlot(object, object)
    def _update_gauges(self, hw_info: HardwareInfo, rec):
        """Обновление информации об оборудовании."""
        if hw_info is None:
            return

        # Обновляем правую панель (информация о ВСЕХ дисках)
        if hw_info.disks:
            disks_data = []
            for disk in hw_info.disks:
                disks_data.append({
                    'drive': disk.drive,
                    'label': disk.label,
                    'type': disk.type,
                    'total_gb': disk.total_gb,
                    'used_gb': disk.used_gb,
                    'free_gb': disk.free_gb,
                    'used_percent': disk.used_percent,
                    'is_system': disk.is_system
                })
            self.right_panel.update_disk_info(disks_data)
        else:
            self.right_panel.update_disk_info([])

        # Лампа системы на левой панели
        if hw_info.cpu_model == "Неизвестно" and hw_info.ram_total_gb == 0:
            self.left_panel.set_lamp_state('sys', 4)
        else:
            self.left_panel.set_lamp_state('sys', 2)

    @pyqtSlot(object)
    def _update_datetime(self, dt):
        logger.debug(f'Обновление времени: {dt}')
        self.bottom_bar.set_time(dt)

    def _refresh_hardware(self):
        self.hardware_service.refresh()

    def _generate_advice(self, total, free, pct):
        if pct > 90:
            return "⚠ КРИТИЧНО: диск заполнен на >90%! Немедленно запустите сортировку."
        elif pct > 75:
            return "⚡ ВНИМАНИЕ: диск заполнен на 75%. Рекомендована дедупликация."
        elif free < 5:
            return "⚠ Осталось <5 ГБ. Пора чистить хранилище."
        else:
            return f"✓ Диск в норме. Свободно {free:.1f} ГБ из {total:.1f} ГБ."

    def _set_stat(self, key: str, text: str):
        super()._set_stat(key, text)
        if key == 'files':
            try:
                self.header.set_files(int(text))
            except Exception:
                pass
        elif key == 'size':
            try:
                match = re.search(r'\d+', text)
                if match:
                    self.header.set_size(int(match.group()))
            except Exception:
                pass
        elif key == 'dupes':
            try:
                self.header.set_dupes(int(text))
            except Exception:
                pass
        elif key == 'speed':
            try:
                match = re.search(r'[\d.]+', text)
                if match:
                    speed_mb = float(match.group())
                    self.header.set_speed(int(speed_mb * 1024))
            except Exception:
                pass

    def _on_error_double_clicked(self, error_text: str):
        SteamMessageBox.show_message(
            self,
            "Детали ошибки",
            f"Подробная информация:\n{error_text}",
            QMessageBox.Icon.Critical
        )

    def _open_system_summary(self):
        hw = self.hardware_service.last_hardware_info
        if hw is None:
            self.hardware_service.refresh()
            hw = self.hardware_service.last_hardware_info
        dlg = SystemSummaryDialog(self, hw_info=hw, initial_tab=0)
        dlg.exec()
