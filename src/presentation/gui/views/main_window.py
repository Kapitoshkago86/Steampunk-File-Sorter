"""
Модуль: main_window.py
Слой: presentation.gui.views
Назначение: Базовый класс AnalyticalEngine с дизайном и панелями. Наследник QMainWindow.
Содержит всю статическую разметку, таймеры и базовые методы обновления.
ИСПРАВЛЕНИЯ: правильные size policies, scroll areas, минимальные размеры.
Зависимости: PyQt6, presentation.gui.theme, shared.constants, presentation.gui.widgets,
presentation.gui.panels, presentation.gui.views
"""
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
║   THE ANALYTICAL ENGINE  —  File Sorting Apparatus v2.0     ║
"""
import sys, os, math, random, time, shutil
from pathlib import Path
from collections import defaultdict, deque
from typing import Optional
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QSize, QRect, pyqtSlot
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QRadialGradient, QPainterPath, QFont, QFontMetrics, QPolygonF, QPalette, QConicalGradient, QPixmap, QTransform, QGuiApplication
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog, QProgressBar, QFrame, QCheckBox, QLineEdit, QSizePolicy, QGridLayout, QMessageBox, QScrollArea, QTextEdit, QSplitter, QStackedWidget, QToolButton, QSpacerItem, QTableWidget, QTableWidgetItem, QHeaderView, QComboBox)
from src.presentation.gui.theme import C
from src.shared.constants.categories import CATEGORIES, categorize, human_size, human_speed
from src.presentation.gui.widgets.nixie_display import NixieDisplay
from src.presentation.gui.widgets.gear_widget import GearWidget
from src.presentation.gui.widgets.manometer import Manometer
from src.presentation.gui.widgets.edison_lamp import EdisonLamp
from src.presentation.gui.widgets.ticker_tape import TickerTape
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.steam_progress_bar import SteamProgressBar
from src.presentation.gui.widgets.category_row import CategoryRow
from src.presentation.gui.widgets.log_panel import LogPanel
from src.presentation.gui.widgets.smoke_emitter import SmokeEmitter
from src.presentation.gui.panels.left_panel import LeftPanel
from src.presentation.gui.panels.interactive_header_panel import InteractiveHeaderPanel
from src.presentation.gui.panels.smoke_row_panel import SmokeRowPanel
from src.presentation.gui.panels.center_panel import CenterPanel
from src.presentation.gui.panels.right_panel import RightPanel
from src.presentation.gui.panels.bottom_bar import BottomBar
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.presentation.gui.views.event_log_dialog import EventLogDialog
from src.presentation.gui.views.system_summary_dialog import SystemSummaryDialog
from src.presentation.gui.views.preview_dialog import PreviewDialog
from src.presentation.gui.widgets.steam_message_box import SteamMessageBox
from src.presentation.gui.utils.window_state import save_window_state, restore_window_state
from src.presentation.gui.utils.hotkeys import HotkeyManager
from src.presentation.gui.controllers.sorting_controller import SortingController
from src.presentation.gui.controllers.hardware_controller import HardwareController
from src.presentation.gui.controllers.time_controller import TimeController
from src.shared.constants.categories import CATEGORY_MAPPING, SUBCATEGORY_MAPPING
from src.shared.constants.months import MONTHS_RU_GENITIVE
from src.shared.utils.format_utils import format_eta
from src.shared.utils.path_utils import are_paths_nested
from src.domain.interfaces.hardware_info import HardwareInfo, DiskInfo, GPUInfo
import re
from loguru import logger

# Локальный генератор случайных чисел (не влияет на глобальный random)
_local_random = random.Random(42)

class AnalyticalEngine(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("«Механический Сортировщик Файлов»")
        self.setMinimumSize(1280, 900)  # Уменьшена минимальная высота
        self.resize(1520, 1000)
        self._src_path = ""
        self._dest_path = ""
        self._stats: dict = {}
        self._total_files = 0
        self._total_size = 0
        self._build_ui()
        self._build_timers()
        QTimer.singleShot(100, lambda: self._log("Аналитическая Машина инициализирована. Котёл под давлением.", "DONE"))
        QTimer.singleShot(100, lambda: self._log("Выберите исходную папку и нажмите СКАНИРОВАТЬ.", "INFO"))
        QTimer.singleShot(100, self._update_disk_info)

    def _build_ui(self):
        self.setStyleSheet("""
QMainWindow, QWidget {
    background: #150c04;
    color: #d8c090;
}
QSplitter::handle {
    background: #2a1808;
    width: 5px;
}
QSplitter::handle:hover {
    background: #6a4010;
}
QToolTip {
    background: #1e1006;
    color: #e8c848;
    border: 1px solid #6a4808;
    font-family: Georgia;
}
/* Стилизация вертикального скроллбара в стиле стимпанк */
QScrollBar:vertical {
    background: #2a1a08;
    width: 16px;
    border: 1px solid #5a3808;
    border-radius: 8px;
}
QScrollBar::handle:vertical {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #c89020, stop:0.5 #e8b030, stop:1 #c89020);
    border: 1px solid #8a6010;
    border-radius: 7px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #e8b030, stop:0.5 #f8d040, stop:1 #e8b030);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
    background: none;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}
/* Горизонтальный скроллбар (если понадобится) */
QScrollBar:horizontal {
    background: #2a1a08;
    height: 16px;
    border: 1px solid #5a3808;
    border-radius: 8px;
}
QScrollBar::handle:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #c89020, stop:0.5 #e8b030, stop:1 #c89020);
    border: 1px solid #8a6010;
    border-radius: 7px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #e8b030, stop:0.5 #f8d040, stop:1 #e8b030);
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
    background: none;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
}
""")

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header (фиксированная высота)
        self.header = InteractiveHeaderPanel()
        self.header.setFixedHeight(92)
        root.addWidget(self.header)

        # Smoke row (фиксированная высота)
        self.smoke_row = SmokeRowPanel()
        self.smoke_row.setFixedHeight(55)
        root.addWidget(self.smoke_row)

        # Основная область с панелями
        body = QWidget()
        body_lo = QHBoxLayout(body)
        body_lo.setContentsMargins(6, 0, 6, 0)
        body_lo.setSpacing(6)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Левая панель
        self.left_panel = LeftPanel()
        self.left_panel.setMinimumWidth(270)
        self.left_panel.setMaximumWidth(400)
        splitter.addWidget(self.left_panel)

        # Центральная панель (растягивается)
        self.center_panel = CenterPanel()
        self.center_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        splitter.addWidget(self.center_panel)

        # Правая панель
        self.right_panel = RightPanel()
        self.right_panel.setMinimumWidth(280)
        self.right_panel.setMaximumWidth(450)
        splitter.addWidget(self.right_panel)

        # Stretch factors для правильного распределения
        splitter.setStretchFactor(0, 2)  # Left
        splitter.setStretchFactor(1, 5)  # Center (основная)
        splitter.setStretchFactor(2, 3)  # Right
        splitter.setSizes([295, 680, 350])

        body_lo.addWidget(splitter, 1)  # 1 = stretch

        # Scroll area для основной области
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(body)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        scroll_area.setMinimumHeight(400)  # Минимальная высота для контента
        root.addWidget(scroll_area, 1)  # 1 = stretch

        # Bottom bar (фиксированная высота)
        self.bottom_bar = BottomBar()
        self.bottom_bar.setFixedHeight(100)
        root.addWidget(self.bottom_bar)

        # Подключения
        self.left_panel.source_browse.connect(self._choose_source)
        self.left_panel.source_clear.connect(self._clear_source)
        self.left_panel.dest_browse.connect(self._choose_dest)

    def _build_timers(self):
        self._lamp_on = True
        t = QTimer(self)
        t.timeout.connect(self._blink_lamp)
        t.start(1200)
        t2 = QTimer(self)
        t2.timeout.connect(self._update_disk_info)
        t2.start(8000)

    def _blink_lamp(self):
        # Лампа статуса удалена из верхней панели
        pass

    def _log(self, text: str, level="INFO"):
        self.center_panel.log(text, level)

    def _set_progress(self, key: str, pct: int):
        self.center_panel.set_progress(key, pct)

    def _set_stat(self, key: str, text: str):
        self.center_panel.set_stat(key, text)

    def _set_overall(self, pct: int):
        self.bottom_bar.set_overall_progress(pct)
        self.left_panel.set_overall_progress(pct)

    def _update_disk_info(self):
        try:
            path = self._src_path or "/"
            usage = shutil.disk_usage(path)
            total = usage.total / 1024**3
            used = usage.used / 1024**3
            free = usage.free / 1024**3
            pct = int(usage.used / usage.total * 100)
            # RightPanel.update_disk_info ожидает список DiskData
            from src.presentation.gui.widgets.disk_info_widget import DiskData
            disk_data = DiskData(
                drive=path, label="Основной", type="HDD",
                total_gb=round(total, 1), used_gb=round(used, 1),
                free_gb=round(free, 1), used_percent=pct, is_system=True
            )
            self.right_panel.update_disk_info([disk_data])
        except Exception as e:
            logger.debug(f"Disk info update error: {e}")

    def _generate_advice(self, total, free, pct):
        if pct > 90:
            return "⚠ КРИТИЧНО: диск заполнен на >90%! Немедленно запустите сортировку."
        elif pct > 75:
            return "⚡ ВНИМАНИЕ: диск заполнен на 75%. Рекомендована дедупликация."
        elif free < 5:
            return "⚠ Осталось <5 ГБ. Пора чистить хранилище."
        else:
            return f"✓ Диск в норме. Свободно {free:.1f} ГБ из {total:.1f} ГБ."

    def _choose_source(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите исходную папку", "", QFileDialog.Option.ShowDirsOnly)
        if path:
            self._src_path = path
            self.left_panel.set_src_path(path)
            self._log(f"Источник установлен: {path}", "INFO")
            QTimer.singleShot(100, self._update_disk_info)

    def _clear_source(self):
        self._src_path = ""
        self.left_panel.set_src_path("")
        self._log("Источник очищен", "INFO")

    def _choose_dest(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите папку назначения", "", QFileDialog.Option.ShowDirsOnly)
        if path:
            self._dest_path = path
            self.left_panel.set_dest_path(path)
            self._log(f"Назначение: {path}", "INFO")

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#2a1408"))
        g.setColorAt(0.3, QColor("#1e0e04"))
        g.setColorAt(0.7, QColor("#150c04"))
        g.setColorAt(1, QColor("#0d0804"))
        p.fillRect(0, 0, w, h, QBrush(g))
        hg = QLinearGradient(0, 0, 0, 95)
        hg.setColorAt(0, QColor("#4a2210"))
        hg.setColorAt(0.4, QColor("#3a1a08"))
        hg.setColorAt(0.7, QColor("#281408"))
        hg.setColorAt(1, QColor("#1a0c04"))
        p.fillRect(0, 0, w, 95, QBrush(hg))
        ag = QLinearGradient(0, 0, w, 0)
        ag.setColorAt(0, QColor(0,0,0,0))
        ag.setColorAt(.15, C.BR_MID)
        ag.setColorAt(.5, C.BR_GLOW)
        ag.setColorAt(.85, C.BR_MID)
        ag.setColorAt(1, QColor(0,0,0,0))
        p.setPen(QPen(QBrush(ag), 2))
        p.drawLine(0, 93, w, 93)
        p.setPen(QPen(C.BR_SHADOW, 4))
        p.drawLine(0, 95, w, 95)
        bg2 = QLinearGradient(0, h - 50, 0, h)
        bg2.setColorAt(0, QColor("#1e1006"))
        bg2.setColorAt(1, QColor("#2a1608"))
        p.fillRect(0, h - 50, w, 50, QBrush(bg2))
        p.setPen(QPen(C.BR_SHADOW, 2))
        p.drawLine(0, h - 50, w, h - 50)
        p.end()


class MainWindow(AnalyticalEngine):
    def __init__(self, sorting_controller: SortingController,
                 hardware_controller: HardwareController,
                 time_controller: TimeController,
                 settings: dict):
        super().__init__()
        self.sorting_controller = sorting_controller
        self.hardware_controller = hardware_controller
        self.time_controller = time_controller
        self.settings = settings

        # Подключение сигналов контроллеров
        self.sorting_controller.started.connect(self._on_operation_started)
        self.sorting_controller.finished.connect(self._on_operation_finished)
        self.sorting_controller.error.connect(self._on_operation_error)
        self.sorting_controller.progress.connect(self._update_overall_progress)
        self.sorting_controller.category_stats.connect(self._update_category_stats)
        self.hardware_controller.updated.connect(self._update_gauges)
        self.time_controller.minute_changed.connect(self._update_datetime)
        self.header.expert_mode_requested.connect(self._on_expert_mode_requested)
        self.header.log_requested.connect(self._on_log_requested)

        self._update_datetime(self.time_controller.get_current_datetime())
        if self.hardware_controller.last_hardware_info:
            self._update_gauges(
                self.hardware_controller.last_hardware_info,
                self.hardware_controller.last_recommendations
            )

        # Подключение сигналов левой панели
        self.left_panel.source_clear.connect(self._clear_source)
        self.left_panel.dest_clear.connect(self._clear_dest)
        self.left_panel.preview_clicked.connect(self._on_preview_clicked)
        self.left_panel.source_browse.connect(lambda: QTimer.singleShot(100, self.hardware_controller.refresh))
        self.left_panel.dest_browse.connect(lambda: QTimer.singleShot(100, self.hardware_controller.refresh))
        self.left_panel.dest_edit.textChanged.connect(self._on_dest_text_changed)
        self.center_panel.log_panel.error_double_clicked.connect(self._on_error_double_clicked)

        # Подключение сигналов новых кнопок левой панели
        self.left_panel.system_info_clicked.connect(self._open_system_summary)
        self.left_panel.expert_mode_clicked.connect(self._on_expert_mode_requested)
        self.left_panel.log_clicked.connect(self._on_log_requested)
        self.left_panel.scan_clicked.connect(self._start_scan)
        self.left_panel.dedup_clicked.connect(self._start_dedup)
        self.left_panel.sort_clicked.connect(self._start_sort)
        self.left_panel.cancel_clicked.connect(self._cancel_all)

        self._operation_active = False
        self._current_mode = None
        self._start_time = 0
        self._last_processed = 0
        self._total_files = 0
        self._last_file_path = None
        self._last_scan_result = None

        restore_window_state(self)
        self._setup_hotkeys()
        self._update_buttons_state()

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
                self.sorting_controller.cancel()
                save_window_state(self)
                event.accept()
            else:
                event.ignore()
        else:
            save_window_state(self)
            event.accept()

    def _choose_source(self):
        super()._choose_source()
        self.right_panel.set_folder_path(self._src_path)
        self._update_buttons_state()
        self.hardware_controller.refresh()

    def _choose_dest(self):
        super()._choose_dest()
        self._update_buttons_state()
        self.hardware_controller.refresh()

    def _start_scan(self):
        if not self._src_path:
            SteamMessageBox.show_message(self, "Нет источника", "Выберите папку для обработки.", QMessageBox.Icon.Warning)
            return
        self._current_mode = 'scan'
        self.sorting_controller.start_scan(self._src_path)

    def _start_dedup(self):
        if not self._src_path:
            SteamMessageBox.show_message(self, "Нет источника", "Сначала выберите папку для обработки.", QMessageBox.Icon.Warning)
            return
        if self._last_scan_result is None:
            SteamMessageBox.show_message(self, "Нет данных", "Сначала выполните сканирование.", QMessageBox.Icon.Warning)
            return
        self._current_mode = 'dedup'
        self.sorting_controller.start_dedup(self._src_path, self._last_scan_result)

    def _start_sort(self):
        if not self._src_path:
            SteamMessageBox.show_message(self, "Нет источника", "Сначала выберите папку для обработки.", QMessageBox.Icon.Warning)
            return
        if self._last_scan_result is None:
            SteamMessageBox.show_message(self, "Нет данных", "Сначала выполните сканирование.", QMessageBox.Icon.Warning)
            return
        dest = self._dest_path
        if not dest:
            from datetime import datetime as dt
            dest = str(Path(self._src_path).parent / f"Sorted_{dt.now().strftime('%Y%m%d_%H%M')}")
            if dest == self._src_path:
                SteamMessageBox.show_message(self, "Ошибка", "Источник и назначение совпадают!", QMessageBox.Icon.Warning)
                return
            if are_paths_nested(self._src_path, dest):
                SteamMessageBox.show_message(self, "Ошибка", "Папка назначения не может быть вложена в исходную папку (или наоборот).", QMessageBox.Icon.Warning)
                return
            if SteamMessageBox.show_message(
                self, "Подтверждение",
                f"Переместить файлы:\n{self._src_path}\n→  {dest}",
                QMessageBox.Icon.Question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return
        self._current_mode = 'sort'
        self.sorting_controller.start_sort(self._src_path, dest, self._last_scan_result)

    def _cancel_all(self):
        self.sorting_controller.cancel()

    def _update_buttons_state(self):
        if self._operation_active:
            self.left_panel.enable_buttons(scan=False, dedup=False, sort=False, cancel=True)
            self.left_panel.btn_preview.setEnabled(False)
        else:
            scan_enabled = bool(self._src_path)
            dedup_enabled = scan_enabled and self._last_scan_result is not None
            sort_enabled = dedup_enabled and bool(self._dest_path)
            self.left_panel.enable_buttons(scan=scan_enabled, dedup=dedup_enabled, sort=sort_enabled, cancel=False)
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
        self.hardware_controller.refresh()
        self._update_buttons_state()

    def _on_dest_text_changed(self, text):
        path = text.strip()
        if not path:
            self._dest_path = ""
            self._update_buttons_state()
            return
        if self.left_panel.is_dest_path_valid():
            self._dest_path = path
            self.hardware_controller.refresh()
        else:
            self._dest_path = ""
            self._update_buttons_state()

    def _on_preview_clicked(self):
        if self._last_file_path and Path(self._last_file_path).exists():
            file_path = self._last_file_path
        else:
            file_path, _ = QFileDialog.getOpenFileName(self, "Выберите файл для предпросмотра")
            if not file_path:
                return
        dlg = PreviewDialog(self, file_path)
        dlg.exec()

    def _on_expert_mode_requested(self):
        dlg = ExpertModeDialog(self, self.settings)
        dlg.settings_applied.connect(self._on_expert_settings_applied)
        dlg.exec()

    def _on_expert_settings_applied(self, settings):
        self.settings.update(settings)
        self.center_panel.log("Настройки экспертного режима применены", "INFO")

    def _on_log_requested(self):
        messages = []
        if hasattr(self.center_panel, 'log_panel') and hasattr(self.center_panel.log_panel, '_entries'):
            import re
            for entry in self.center_panel.log_panel._entries:
                plain = re.sub(r'<[^>]+>', '', entry.html)
                messages.append(plain)
        if not messages:
            messages = ["Журнал пока пуст"]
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
        self.setCursor(Qt.CursorShape.WaitCursor)

    @pyqtSlot(object)
    def _on_operation_finished(self, result):
        self._operation_active = False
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
        self._operation_active = False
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
        self.center_panel.log(f"ОШИБКА: {message}", "ERROR")
        self.unsetCursor()
        SteamMessageBox.show_message(self, "❌ Ошибка", message, QMessageBox.Icon.Critical)

    def _update_overall_progress(self, current, total, stage, filename):
        if total > 0:
            percent = int(current / total * 100)
            self._set_overall(percent)
            phase_map = {
                "Сканирование файлов": 'scan',
                "Поиск дубликатов": 'dedup',
                "Удаление дубликатов": 'dedup',
                "Сортировка файлов": 'sort'
            }
            phase = phase_map.get(stage)
            if phase and total > 0:
                pct = int(current / total * 100)
                self._set_progress(phase, pct)
            if stage == "Сканирование файлов" and total > 0:
                self.header.set_files(current)
                self._set_stat('files', str(total))
            elif stage == "Поиск дубликатов" and total > 0:
                self.header.set_dupes(current)
                self._set_stat('dupes', str(current))
            elif stage == "Сортировка файлов" and total > 0:
                self._set_stat('moved', str(current))
            if filename:
                self.center_panel.set_ticker_text(filename)
                self._last_file_path = filename
            if self._start_time > 0 and total > 0 and current > 0:
                elapsed = time.time() - self._start_time
                speed = current / elapsed if elapsed > 0 else 0
                eta_seconds = (total - current) / speed if speed > 0 else 0
                self.bottom_bar.set_eta(format_eta(eta_seconds))
                self.header.set_speed(int(speed * 1024 * 1024))

    @pyqtSlot(dict)
    def _update_category_stats(self, stats):
        self.right_panel.update_categories(stats)

    @pyqtSlot(object, object)
    def _update_gauges(self, hw_info: HardwareInfo, rec):
        if hw_info is None:
            return
        self.center_panel.set_cpu_value(int(hw_info.cpu_used_percent))
        self.center_panel.set_ram_value(int(hw_info.ram_used_percent))
        target_disk = None
        if self._src_path:
            src_path = Path(self._src_path)
            for disk in hw_info.disks:
                if src_path.drive and disk.drive and src_path.drive.upper() == disk.drive.upper():
                    target_disk = disk
                    break
        if not target_disk and hw_info.disks:
            target_disk = next((d for d in hw_info.disks if getattr(d, 'is_system', False)), hw_info.disks[0])
        if target_disk:
            self.center_panel.set_disk_value(int(target_disk.used_percent))
            self.right_panel.update_disk_usage(
                target_disk.total_gb,
                target_disk.free_gb,
                target_disk.used_gb,
                int(target_disk.used_percent)
            )
            self.right_panel.set_disk_type(target_disk.type)
            advice = self._generate_advice(target_disk.total_gb, target_disk.free_gb, target_disk.used_percent)
            self.right_panel.set_advice(advice)
        else:
            self.center_panel.set_disk_value(0)
            self.right_panel.update_disk_usage(0, 0, 0, 0)
            self.right_panel.set_disk_type("—")
        if hw_info.cpu_model == "Неизвестно" and hw_info.ram_total_gb == 0:
            self.left_panel.set_lamp_state('sys', 4)
        else:
            self.left_panel.set_lamp_state('sys', 2)

    @pyqtSlot(object)
    def _update_datetime(self, dt):
        self.bottom_bar.set_datetime(dt.strftime("%d.%m.%Y · %H:%M"))

    def _set_stat(self, key: str, text: str):
        super()._set_stat(key, text)
        if key == 'files':
            try:
                self.header.set_files(int(text))
            except Exception as e:
                pass
        elif key == 'size':
            try:
                match = re.search(r'\d+', text)
                if match:
                    self.header.set_size(int(match.group()))
            except Exception as e:
                pass
        elif key == 'dupes':
            try:
                self.header.set_dupes(int(text))
            except Exception as e:
                pass
        elif key == 'speed':
            try:
                match = re.search(r'[\d.]+', text)
                if match:
                    speed_mb = float(match.group())
                    self.header.set_speed(int(speed_mb * 1024))
            except Exception as e:
                pass

    def _on_error_double_clicked(self, error_text: str):
        SteamMessageBox.show_message(
            self,
            "Детали ошибки",
            f"Подробная информация:\n{error_text}",
            QMessageBox.Icon.Critical
        )

    def _open_system_summary(self):
        hw = self.hardware_controller.last_hardware_info
        if hw is None:
            self.hardware_controller.refresh()
            hw = self.hardware_controller.last_hardware_info
        dlg = SystemSummaryDialog(self, hw_info=hw, initial_tab=0)
        dlg.exec()
