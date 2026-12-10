# -*- coding: utf-8 -*-
"""
Модуль: center_panel.py
Слой: presentation.gui.panels
Назначение: Центральная панель главного окна с кэшированным латунным корпусом,
           перфолентой, двумя стрелочными манометрами, полосами этапов,
           приборным блоком статистики и LED-фильтрами бортового журнала.
"""
import time
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.log_panel import LogPanel
from src.presentation.gui.widgets.manometer import Manometer
from src.presentation.gui.widgets.steam_progress_bar import SteamProgressBar
from src.presentation.gui.widgets.steampunk_chrome import (
    BrassPanelFrame,
    ChassisBackgroundCache,
    CopperPipeDivider,
    LedFilterCheckBox,
    RivetedSectionHeader,
    StatusPlaque,
)
from src.presentation.gui.widgets.ticker_tape import TickerTape


class CenterPanel(QWidget):
    filter_changed = pyqtSignal(str, bool, bool, bool, bool)  # поиск, ошибки, предупреждения, инфо, завершено
    gauge_clicked = pyqtSignal(str)  # "cpu" | "pressure"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._bg_cache = ChassisBackgroundCache()
        self._bars = {}
        self._bar_labels = {}
        self._details_labels = {}
        self._last_ticker_update = 0.0
        self._last_progress_update = {}
        self._update_interval = 0.08

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        # ── Перфолента текущего файла ──────────────────────────────────
        layout.addWidget(RivetedSectionHeader("ТЕЛЕГРАФНАЯ ПЕРФОЛЕНТА", "⊛", C.TXT_GOLD))
        self.ticker = TickerTape()
        self.ticker.setToolTip("Телеграфная перфолента текущего обрабатываемого файла")
        layout.addWidget(self.ticker)

        # ── Заголовок поточно-паровой обработки и табличка статуса ─────
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 2, 0, 0)
        header_row.setSpacing(8)
        header_row.addWidget(RivetedSectionHeader("ПАРОВОЙ КОНВЕЙЕР", "⊛", C.TXT_GOLD), 1)
        self.status_lbl = StatusPlaque("НА СТОЯНКЕ")
        self.status_lbl.setToolTip("Текущий режим хода паровой машины")
        header_row.addWidget(self.status_lbl)
        layout.addLayout(header_row)

        # ── Полосы этапов (слева) + Стрелочные манометры (справа) ──────
        process_frame = BrassPanelFrame()
        process_row = QHBoxLayout(process_frame)
        process_row.setContentsMargins(8, 5, 8, 5)
        process_row.setSpacing(8)

        bars_col = QVBoxLayout()
        bars_col.setSpacing(4)
        phases = (
            ("ОПИСЬ:", C.LED_LIME, "scan"),
            ("ОТСЕВ:", C.LED_PURPLE, "dedup"),
            ("УКЛАДКА:", C.BR_BASE, "sort"),
        )
        for label, color, key in phases:
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(label)
            lbl.setFixedWidth(116)
            lbl.setStyleSheet("font-family:Georgia; font-size:10px; font-weight:bold; color:#d8b878; background:transparent;")
            row.addWidget(lbl)
            bar = SteamProgressBar(color, 16)
            bar.setToolTip(f"Прогресс этапа {label.strip(':')}")
            row.addWidget(bar, 1)
            self._bars[key] = bar
            pct = QLabel("0%")
            pct.setFixedWidth(36)
            pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            pct.setStyleSheet(
                f"font-family:'Courier New'; font-size:10px; font-weight:bold; color:{color.name()}; background:transparent;"
            )
            pct.setToolTip(f"Процент выполнения этапа {label.strip(':')}")
            row.addWidget(pct)
            self._bar_labels[key] = pct
            bars_col.addLayout(row)

            details_row = QHBoxLayout()
            details_row.setContentsMargins(124, 0, 0, 2)
            details_row.setSpacing(10)
            details_count = QLabel("—")
            details_count.setStyleSheet("font-family:'Courier New'; font-size:8px; color:#b09060; background:transparent;")
            details_count.setToolTip("Обработано / всего файлов на этапе")
            details_row.addWidget(details_count)
            details_speed = QLabel("—")
            details_speed.setStyleSheet("font-family:'Courier New'; font-size:8px; color:#a07040; background:transparent;")
            details_speed.setToolTip("Текущая скорость / детали этапа")
            details_row.addWidget(details_speed)
            details_row.addStretch()
            bars_col.addLayout(details_row)
            self._details_labels[key] = (details_count, details_speed)

        process_row.addLayout(bars_col, 1)

        # Живые круглые манометры CPU и давления диска/операции
        gauges_box = QHBoxLayout()
        gauges_box.setSpacing(8)
        self.cpu_gauge = Manometer("ТЯГА", 0, "%", sz=106, color=C.LED_AMBER, drift=False)
        self.cpu_gauge.setToolTip("Тяга мельницы (CPU): % — клик для Паспорта машины")
        self.cpu_gauge.clicked.connect(lambda: self.gauge_clicked.emit("cpu"))
        self.pressure_gauge = Manometer("ПАР", 0, "%", sz=106, color=C.CU_BRIGHT, drift=False)
        self.pressure_gauge.setToolTip("Давление пара / бункер (%) — клик для вкладки Бункеров")
        self.pressure_gauge.clicked.connect(lambda: self.gauge_clicked.emit("pressure"))
        gauges_box.addWidget(self.cpu_gauge)
        gauges_box.addWidget(self.pressure_gauge)
        process_row.addLayout(gauges_box)

        layout.addWidget(process_frame)
        layout.addWidget(CopperPipeDivider())

        # ── Статистика анализа в приборной рамке ────────────────────────
        layout.addWidget(RivetedSectionHeader("ВЕДОМОСТЬ МАШИНЫ", "◈", C.TXT_GOLD))
        stats_grid = BrassPanelFrame()
        sg = QGridLayout(stats_grid)
        sg.setContentsMargins(10, 5, 10, 5)
        sg.setHorizontalSpacing(12)
        sg.setVerticalSpacing(3)
        self._stat_widgets = {}
        stats_defs = (
            ("Учтено перфокарт:", "files", C.LED_AMBER),
            ("Общий тоннаж:", "size", C.LED_TEAL),
            ("Выявлено двойников:", "dupes", C.LED_PURPLE),
            ("Сброшено балласта:", "saved", C.LED_LIME),
            ("Темп хода:", "speed", C.LED_GREEN),
            ("До станции:", "eta", C.CU_BRIGHT),
            ("Сбоев клапана:", "errors", C.LED_HOT),
            ("Уложено в отсеки:", "moved", C.BR_SHINE),
        )
        for i, (label, key, color) in enumerate(stats_defs):
            kl = QLabel(label)
            kl.setStyleSheet("font-family:Georgia; font-size:11px; color:#d8c290; background:transparent;")
            kl.setToolTip(label)
            vl = QLabel("—")
            vl.setStyleSheet(
                f"font-family:'Courier New'; font-size:12px; font-weight:bold; color:{color.name()};"
                " background:#140b04; border:1px solid #4a2e10; border-radius:3px; padding:1px 6px;"
            )
            vl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            vl.setToolTip("—")
            sg.addWidget(kl, i // 2, (i % 2) * 2)
            sg.addWidget(vl, i // 2, (i % 2) * 2 + 1)
            self._stat_widgets[key] = vl
        layout.addWidget(stats_grid)
        layout.addWidget(CopperPipeDivider())

        # ── Бортовой журнал с LED-переключателями фильтра ───────────────
        layout.addWidget(RivetedSectionHeader("БОРТОВОЙ ЖУРНАЛ", "◈", C.CU_LIGHT))
        filter_widget = QWidget()
        filter_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        filter_layout = QHBoxLayout(filter_widget)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(5)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по телеграфным записям...")
        self.search_edit.setStyleSheet(
            "QLineEdit { background: #0d0804; border: 1.5px solid #5a3808; border-radius: 4px;"
            " color: #d8c060; font-family: 'Courier New'; font-size: 10px; padding: 4px 7px; }"
            "QLineEdit:focus { border-color: #c89020; }"
        )
        self.search_edit.setToolTip("Введите текст для поиска в бортовом журнале")
        self.search_edit.textChanged.connect(self._emit_filter)
        filter_layout.addWidget(self.search_edit, 1)

        self.error_check = LedFilterCheckBox("Сбои", C.LED_HOT)
        self.error_check.setToolTip("Показывать сбои клапана (ошибки)")
        self.error_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.error_check)

        self.warn_check = LedFilterCheckBox("Тревоги", C.LED_AMBER)
        self.warn_check.setToolTip("Показывать предупреждения")
        self.warn_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.warn_check)

        self.info_check = LedFilterCheckBox("Депеши", C.LED_GREEN)
        self.info_check.setToolTip("Показывать информационные депеши")
        self.info_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.info_check)

        self.done_check = LedFilterCheckBox("Рейсы", C.LED_TEAL)
        self.done_check.setToolTip("Показывать отчёты о завершённых рейсах")
        self.done_check.toggled.connect(self._emit_filter)
        filter_layout.addWidget(self.done_check)
        layout.addWidget(filter_widget)

        log_frame = BrassPanelFrame()
        log_lo = QVBoxLayout(log_frame)
        log_lo.setContentsMargins(6, 6, 6, 6)
        self.log_panel = LogPanel()
        self.log_panel.setToolTip("Журнал событий программы")
        log_lo.addWidget(self.log_panel, 1)
        layout.addWidget(log_frame, 1)

    def paintEvent(self, _):
        p = QPainter(self)
        self._bg_cache.draw(self, p)
        p.end()

    def _emit_filter(self):
        search = self.search_edit.text()
        show_error = self.error_check.isChecked()
        show_warn = self.warn_check.isChecked()
        show_info = self.info_check.isChecked()
        show_done = self.done_check.isChecked()
        self.log_panel.set_filter(search, show_error, show_warn, show_info, show_done)
        self.filter_changed.emit(search, show_error, show_warn, show_info, show_done)

    # Публичные методы
    def set_cpu_gauge(self, cpu_pct: float):
        self.cpu_gauge.set_value(cpu_pct)
        self.cpu_gauge.setToolTip(f"Тяга мельницы (CPU): {cpu_pct:.0f}% (клик — Паспорт машины)")

    def set_gauges(self, cpu_pct: float, pressure_pct: float):
        self.set_cpu_gauge(cpu_pct)
        self.pressure_gauge.set_value(pressure_pct)
        self.pressure_gauge.setToolTip(f"Давление пара / бункер: {pressure_pct:.0f}% (клик — Бункеры)")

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
        last_upd = self._last_progress_update.get(phase, 0.0)
        if 0 < percent < 100 and now - last_upd < self._update_interval:
            return
        self._last_progress_update[phase] = now

        bar = self._bars.get(phase)
        if bar is None:
            return
        bar.set_value(percent)
        lbl = self._bar_labels.get(phase)
        if lbl:
            phase_ru = {'scan': 'Сканирование', 'dedup': 'Дедупликация', 'sort': 'Сортировка'}.get(phase, phase)
            lbl.setText(f"{percent}%")
            lbl.setToolTip(f"{phase_ru}: {percent}%")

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

    def set_animations_enabled(self, enabled: bool) -> None:
        for w in (self.cpu_gauge, self.pressure_gauge, self.ticker):
            if hasattr(w, "set_animations_enabled"):
                w.set_animations_enabled(enabled)
