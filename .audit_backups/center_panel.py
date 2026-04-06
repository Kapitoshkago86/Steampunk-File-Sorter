# -*- coding: utf-8 -*-
"""
Модуль: center_panel.py
Слой: presentation.gui.panels
Назначение: Центральная панель главного окна. Содержит тикер текущего файла,
прогресс-бары этапов (сканирование, дедупликация, сортировка),
статистику анализа, бортовой журнал с фильтром.
Зависимости: PyQt6, виджеты (ticker_tape, steam_progress_bar, log_panel), theme
"""
import time
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QFrame, QSizePolicy, QLineEdit, QCheckBox
from src.presentation.gui.widgets.ticker_tape import TickerTape
from src.presentation.gui.widgets.steam_progress_bar import SteamProgressBar
from src.presentation.gui.widgets.log_panel import LogPanel
from src.presentation.gui.theme import C

class CenterPanel(QWidget):
    filter_changed = pyqtSignal(str, bool, bool, bool, bool)  # поиск, ошибки, предупреждения, инфо, завершено
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._bars = {}
        self._bar_labels = {}
        self._details_labels = {}
        self._last_ticker_update = 0
        self._last_progress_update = {}
        self._update_interval = 0.08
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 6, 4, 6)
        layout.setSpacing(6)
        
        # Секция с тикером
        layout.addWidget(self._section_head("⊛  ТЕКУЩИЙ ФАЙЛ — ПЕРФОЛЕНТА"))
        self.ticker = TickerTape()
        self.ticker.setToolTip("Отображает имя текущего обрабатываемого файла")
        layout.addWidget(self.ticker)
        
        # Заголовок "ПОТОЧНАЯ ОБРАБОТКА" и статус
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 2, 0, 0)
        header_row.addWidget(self._section_head("⊛  ПОТОЧНАЯ ОБРАБОТКА"))
        header_row.addStretch()
        self.status_lbl = QLabel("ОЖИДАНИЕ")
        self.status_lbl.setStyleSheet("font-family:'Courier New'; font-size:10px; font-weight:bold; color:#e8c848; background:transparent;")
        self.status_lbl.setToolTip("Текущее состояние процесса")
        header_row.addWidget(self.status_lbl)
        layout.addLayout(header_row)
        
        # Прогресс-бары с дополнительной информацией
        phases = [
            ("СКАНИРОВАНИЕ:", C.LED_LIME, "scan"),
            ("ДЕДУПЛИКАЦИЯ:", C.LED_PURPLE, "dedup"),
            ("СОРТИРОВКА:", C.BR_BASE, "sort")
        ]
        for label, color, key in phases:
            # Горизонтальный ряд: название + прогресс-бар + процент
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(label)
            lbl.setFixedWidth(120)
            lbl.setStyleSheet("font-family:'Courier New'; font-size:9px; color:#907040; background:transparent;")
            row.addWidget(lbl)
            bar = SteamProgressBar(color, 15)
            bar.setToolTip(f"Прогресс этапа {label.strip(':')}")
            row.addWidget(bar, 1)
            self._bars[key] = bar
            pct = QLabel("0%")
            pct.setFixedWidth(36)
            pct.setStyleSheet(f"font-family:'Courier New'; font-size:10px; font-weight:bold; color:{color.name()}; background:transparent;")
            pct.setToolTip(f"Процент выполнения этапа {label.strip(':')}")
            row.addWidget(pct)
            self._bar_labels[key] = pct
            layout.addLayout(row)
            
            # Дополнительная информация (обработано / всего, скорость, ETA)
            details_row = QHBoxLayout()
            details_row.setContentsMargins(130, 0, 0, 2)  # отступ под названием
            details_row.setSpacing(10)
            details_count = QLabel("—")
            details_count.setStyleSheet("font-family:'Courier New'; font-size:8px; color:#b09060; background:transparent;")
            details_count.setToolTip("Обработано / всего файлов на этапе")
            details_row.addWidget(details_count)
            details_speed = QLabel("—")
            details_speed.setStyleSheet("font-family:'Courier New'; font-size:8px; color:#a07040; background:transparent;")
            details_speed.setToolTip("Текущая скорость обработки")
            details_row.addWidget(details_speed)
            details_row.addStretch()
            layout.addLayout(details_row)
            self._details_labels[key] = (details_count, details_speed)
        
        layout.addWidget(self._divider())
        
        # Статистика
        layout.addWidget(self._section_head("⊛  СТАТИСТИКА АНАЛИЗА"))
        stats_grid = QWidget()
        sg = QGridLayout(stats_grid)
        sg.setContentsMargins(4, 4, 4, 4)
        sg.setSpacing(6)
        self._stat_widgets = {}
        stats_defs = [
            ("Файлов найдено:", "files", C.LED_AMBER),
            ("Общий размер:", "size", C.LED_TEAL),
            ("Дубликатов:", "dupes", C.LED_PURPLE),
            ("Сэкономить:", "saved", C.LED_LIME),
            ("Скорость скан.:", "speed", C.LED_GREEN),
            ("ETA сортировки:", "eta", C.CU_BRIGHT),
            ("Ошибок:", "errors", C.LED_HOT),
            ("Переработано:", "moved", C.BR_BASE),
        ]
        for i, (label, key, color) in enumerate(stats_defs):
            kl = QLabel(label)
            kl.setStyleSheet("font-family:Georgia; font-size:10px; color:#7a5828; background:transparent;")
            kl.setToolTip(label)
            vl = QLabel("—")
            vl.setStyleSheet(f"font-family:'Courier New'; font-size:11px; font-weight:bold; color:{color.name()}; background:transparent;")
            vl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            vl.setToolTip("—")
            sg.addWidget(kl, i // 2, (i % 2) * 2)
            sg.addWidget(vl, i // 2, (i % 2) * 2 + 1)
            self._stat_widgets[key] = vl
        layout.addWidget(stats_grid)
        layout.addWidget(self._divider())
        
        # Бортовой журнал с фильтром
        layout.addWidget(self._section_head("⊛  БОРТОВОЙ ЖУРНАЛ (ФИЛЬТР)"))
        # Фильтр
        filter_widget = QWidget()
        filter_layout = QHBoxLayout(filter_widget)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(5)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔍 Поиск...")
        self.search_edit.setStyleSheet("""
QLineEdit {
    background: #0d0804;
    border: 1px solid #5a3808;
    border-radius: 3px;
    color: #d8c060;
    font-family: 'Courier New';
    font-size: 10px;
    padding: 3px 5px;
}
""")
        self.search_edit.setToolTip("Введите текст для поиска в журнале")
        self.search_edit.textChanged.connect(self._emit_filter)
        filter_layout.addWidget(self.search_edit, 1)
        self.error_check = QCheckBox("Ошибки")
        self.error_check.setStyleSheet("color:#e83010;")
        self.error_check.setToolTip("Показывать только ошибки")
        self.error_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.error_check)
        self.warn_check = QCheckBox("Предупреждения")
        self.warn_check.setStyleSheet("color:#e8a020;")
        self.warn_check.setToolTip("Показывать только предупреждения")
        self.warn_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.warn_check)
        self.info_check = QCheckBox("Инфо")
        self.info_check.setStyleSheet("color:#40e820;")
        self.info_check.setToolTip("Показывать информационные сообщения")
        self.info_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.info_check)
        self.done_check = QCheckBox("Завершено")
        self.done_check.setStyleSheet("color:#20d0a0;")
        self.done_check.setToolTip("Показывать сообщения о завершении этапов")
        self.done_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.done_check)
        layout.addWidget(filter_widget)
        
        # Лог
        self.log_panel = LogPanel()
        self.log_panel.setToolTip("Журнал событий программы")
        layout.addWidget(self.log_panel, 1)  # лог будет растягиваться
    
    def _section_head(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("font-family:Georgia; font-size:9px; font-weight:bold; color:#e8c848; letter-spacing:2px; background:transparent; margin-top:2px;")
        return lbl
    
    def _divider(self) -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        f.setFixedHeight(1)
        f.setStyleSheet("background:#2a1808; border:none; margin:2px 0;")
        return f
    
    def _emit_filter(self):
        search = self.search_edit.text()
        show_error = self.error_check.isChecked()
        show_warn = self.warn_check.isChecked()
        show_info = self.info_check.isChecked()
        show_done = self.done_check.isChecked()
        self.log_panel.set_filter(search, show_error, show_warn, show_info, show_done)
    
    # Публичные методы
    def set_ticker_text(self, text: str):
        now = time.time()
        if now - self._last_ticker_update < self._update_interval:
            return
        self._last_ticker_update = now
        self.ticker.set_text(text)
        self.ticker.setToolTip(f"Текущий файл: {text}")
    
    def set_ticker_active(self, active: bool):
        self.ticker.set_active(active)
    
    def set_progress(self, phase: str, percent: int):
        now = time.time()
        last_upd = self._last_progress_update.get(phase, 0)
        if percent < 100 and now - last_upd < self._update_interval:
            return
        self._last_progress_update[phase] = now
        
        bar = self._bars.get(phase)
        if bar is None:
            return
        bar.set_value(percent)
        lbl = self._bar_labels.get(phase)
        if lbl:
            lbl.setText(f"{percent}%")
            lbl.setToolTip(f"Этап {phase}: {percent}%")
    
    def set_progress_details(self, phase: str, count_text: str, speed_text: str = ""):
        labels = self._details_labels.get(phase)
        if labels:
            count_lbl, speed_lbl = labels
            count_lbl.setText(count_text)
            speed_lbl.setText(speed_text)
            count_lbl.setToolTip(f"Обработано: {count_text}")
            if speed_text:
                speed_lbl.setToolTip(f"Скорость: {speed_text}")
    
    def set_stat(self, key: str, text: str):
        w = self._stat_widgets.get(key)
        if w:
            w.setText(text)
            # Обновляем тултип с актуальным значением
            desc_map = {
                'files': 'Количество найденных файлов',
                'size': 'Общий размер всех файлов',
                'dupes': 'Количество найденных дубликатов',
                'saved': 'Объём сэкономленного места после удаления дубликатов',
                'speed': 'Текущая скорость обработки',
                'eta': 'Оценочное время до завершения',
                'errors': 'Количество ошибок',
                'moved': 'Количество перемещённых файлов',
            }
            w.setToolTip(f"{desc_map.get(key, '')}: {text}")
    
    def log(self, text: str, level="INFO"):
        self.log_panel.log(text, level)
    
    def set_status(self, text: str):
        self.status_lbl.setText(text)
        self.status_lbl.setToolTip(f"Статус: {text}")
