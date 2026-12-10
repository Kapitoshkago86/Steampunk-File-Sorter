"""
Модуль: system_summary_dialog.py
Слой: presentation.gui.views
Назначение: Диалог сводки системы с максимальной детализацией.
           Содержит вкладки: Общая информация, CPU (по ядрам), RAM (по модулям),
           GPU (несколько), Диски (со SMART), Сеть, Процессы, Температуры, Рекомендации.
           Поддерживает ручное обновление данных.
Зависимости: PyQt6, psutil, GPUtil, pynvml, wmi (опционально), hardware_provider
"""

import socket
import sys
import threading
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget, QLabel,
    QGridLayout, QGroupBox, QFormLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QScrollArea,
    QFrame, QSizePolicy, QAbstractItemView,
)

import psutil
from src.infrastructure.hardware.hardware_provider import (
    HardwareInfo, collect_hardware_info, recommend_settings
)
from src.shared.utils.format_utils import format_size
from src.presentation.gui.views.steampunk_dialog_widgets import (
    STEAMPUNK_DIALOG_QSS, SteampunkDialogHeader,
)
from src.presentation.gui.views.system_summary_rec_tab import SystemSummaryRecommendationsWidget
from src.presentation.gui.widgets.steam_button import SteamButton

# Попытка импорта дополнительных библиотек для GPU
try:
    import GPUtil
    GPUTIL_AVAILABLE = True
except ImportError:
    GPUTIL_AVAILABLE = False

# Для SMART (Windows)
if sys.platform == 'win32':
    try:
        import wmi
        WMI_AVAILABLE = True
    except ImportError:
        WMI_AVAILABLE = False
else:
    WMI_AVAILABLE = False

class _NumericTableItem(QTableWidgetItem):
    """Элемент таблицы с корректной числовой сортировкой."""

    def __init__(self, text: str, sort_value: float):
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole, float(sort_value))

    def __lt__(self, other: QTableWidgetItem) -> bool:
        v1 = self.data(Qt.ItemDataRole.UserRole)
        v2 = other.data(Qt.ItemDataRole.UserRole)
        if isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
            return v1 < v2
        return super().__lt__(other)


class SystemSummaryDialog(QDialog):
    """
    Диалог «Паспорт машины — Сводка системы» с расширенной диагностикой.
    """
    _hw_refreshed = pyqtSignal(object, object)
    recommendations_applied = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None,
                 hw_info: Optional[HardwareInfo] = None,
                 initial_tab: int = 0,
                 current_settings: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("⚙ ПАСПОРТ МАШИНЫ — СВОДКА СИСТЕМЫ")
        self.setStyleSheet(STEAMPUNK_DIALOG_QSS)
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else None
        min_w = min(980, max(760, geo.width() - 40)) if geo else 960
        min_h = min(680, max(540, geo.height() - 40)) if geo else 660
        self.setMinimumSize(min_w, min_h)
        if geo:
            self.resize(min(1260, geo.width() - 32), min(820, geo.height() - 32))
        self._hw_info = hw_info or collect_hardware_info()
        self._recommendations = recommend_settings(self._hw_info)
        self._current_settings = dict(current_settings or {})
        self._setup_ui()
        self._connect_signals()
        self._populate_data()
        self._refresh_processes()
        self.tab_widget.setCurrentIndex(initial_tab)

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(14, 12, 14, 12)

        # Кованая шапка с датой и чёткой кнопкой обновления
        self.header = SteampunkDialogHeader(
            "ПАСПОРТ ПАРОВОЙ МАШИНЫ",
            "Снятие показаний узлов...",
            icon_key="gauge",
        )
        self.timestamp_label = self.header.subtitle_label
        self.refresh_button = SteamButton("ОБНОВИТЬ ДАННЫЕ", SteamButton.ORANGE, "refresh", 36)
        self.header.right_layout.addWidget(self.refresh_button)
        main_layout.addWidget(self.header)

        self.tab_widget = QTabWidget()
        self.tab_widget.setDocumentMode(True)

        # Вкладка "Конфигурация" (базовая информация)
        self.config_tab = QWidget()
        self._setup_config_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.config_tab), "💻 Конфигурация")

        # Вкладка "CPU (детально)"
        self.cpu_tab = QWidget()
        self._setup_cpu_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.cpu_tab), "⚙ CPU")

        # Вкладка "Память (RAM)"
        self.ram_tab = QWidget()
        self._setup_ram_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.ram_tab), "🧠 RAM")

        # Вкладка "GPU"
        self.gpu_tab = QWidget()
        self._setup_gpu_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.gpu_tab), "🎮 GPU")

        # Вкладка "Диски"
        self.disks_tab = QWidget()
        self._setup_disks_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.disks_tab), "💾 Диски")

        # Вкладка "Сеть"
        self.network_tab = QWidget()
        self._setup_network_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.network_tab), "🌐 Сеть")

        # Вкладка "Процессы"
        self.processes_tab = QWidget()
        self._setup_processes_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.processes_tab), "⚡ Процессы")

        # Вкладка "Температуры"
        self.temp_tab = QWidget()
        self._setup_temp_tab()
        self.tab_widget.addTab(self._wrap_in_scroll(self.temp_tab), "🌡️ Температуры")

        # Вкладка "Рекомендации"
        self.rec_tab = QWidget()
        self._setup_recommendations_tab()
        rec_scroll = self._wrap_in_scroll(self.rec_tab)
        rec_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tab_widget.addTab(rec_scroll, "🔧 Рекомендации")

        main_layout.addWidget(self.tab_widget)

        # Кнопка закрытия
        btn_layout = QHBoxLayout()
        hint = QLabel("⚡ Нажмите «ОБНОВИТЬ ДАННЫЕ» для повторного снятия показаний узлов")
        hint.setStyleSheet("color: #9e804c; font-size: 10px; font-style: italic;")
        btn_layout.addWidget(hint)
        btn_layout.addStretch()
        self.close_button = SteamButton("ЗАКРЫТЬ", SteamButton.BRASS, "check", 36)
        self.close_button.clicked.connect(self.accept)
        self.close_button.setMinimumWidth(140)
        btn_layout.addWidget(self.close_button)
        main_layout.addLayout(btn_layout)

    def _wrap_in_scroll(self, widget: QWidget) -> QWidget:
        """Оборачивает виджет в QScrollArea для возможности прокрутки."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        return scroll

    def _setup_config_tab(self):
        layout = QVBoxLayout(self.config_tab)
        layout.setSpacing(10)

        # ---- BIOS ----
        bios_group = self._create_group("🔧 BIOS")
        bios_layout = QGridLayout(bios_group)
        bios_layout.setColumnStretch(1, 1)
        self.bios_vendor_label = self._add_row(bios_layout, "Производитель:", 0)
        self.bios_version_label = self._add_row(bios_layout, "Версия:", 1)
        self.bios_date_label = self._add_row(bios_layout, "Дата:", 2)
        layout.addWidget(bios_group)

        # ---- ОПЕРАЦИОННАЯ СИСТЕМА ----
        os_group = self._create_group("💻 ОПЕРАЦИОННАЯ СИСТЕМА")
        os_layout = QGridLayout(os_group)
        os_layout.setColumnStretch(1, 1)
        self.os_name_label = self._add_row(os_layout, "Название:", 0)
        self.os_version_label = self._add_row(os_layout, "Версия:", 1)
        self.os_build_label = self._add_row(os_layout, "Сборка:", 2)
        self.os_arch_label = self._add_row(os_layout, "Архитектура:", 3)
        self.os_lang_label = self._add_row(os_layout, "Язык:", 4)
        self.os_theme_label = self._add_row(os_layout, "Тема:", 5)
        layout.addWidget(os_group)

        # ---- МАТЕРИНСКАЯ ПЛАТА ----
        mb_group = self._create_group("🖥️ МАТЕРИНСКАЯ ПЛАТА")
        mb_layout = QGridLayout(mb_group)
        mb_layout.setColumnStretch(1, 1)
        self.mb_manufacturer_label = self._add_row(mb_layout, "Производитель:", 0)
        self.mb_model_label = self._add_row(mb_layout, "Модель:", 1)
        self.mb_version_label = self._add_row(mb_layout, "Версия:", 2)
        self.mb_serial_label = self._add_row(mb_layout, "Серийный номер:", 3)
        layout.addWidget(mb_group)

        # ---- ПРОЦЕССОР ----
        cpu_group = self._create_group("⚡ ПРОЦЕССОР")
        cpu_layout = QGridLayout(cpu_group)
        cpu_layout.setColumnStretch(1, 1)
        self.cpu_model_label = self._add_row(cpu_layout, "Модель:", 0)
        self.cpu_arch_label = self._add_row(cpu_layout, "Архитектура:", 1)
        self.cpu_physical_label = self._add_row(cpu_layout, "Физические ядра:", 2)
        self.cpu_logical_label = self._add_row(cpu_layout, "Логические процессоры:", 3)
        self.cpu_base_freq_label = self._add_row(cpu_layout, "Базовая частота:", 4)
        self.cpu_max_freq_label = self._add_row(cpu_layout, "Максимальная частота:", 5)
        self.cpu_cache_l3_label = self._add_row(cpu_layout, "Кэш L3:", 6)
        self.cpu_used_label = self._add_row(cpu_layout, "Загрузка (средняя):", 7)
        self.cpu_temp_label = self._add_row(cpu_layout, "Температура CPU:", 8)
        self.cpu_recommended_threads = self._add_row(cpu_layout, "Рек. потоков:", 9)
        layout.addWidget(cpu_group)

        # ---- ОПЕРАТИВНАЯ ПАМЯТЬ ----
        ram_group = self._create_group("🧠 ОПЕРАТИВНАЯ ПАМЯТЬ")
        ram_layout = QGridLayout(ram_group)
        ram_layout.setColumnStretch(1, 1)
        self.ram_total_label = self._add_row(ram_layout, "Объём:", 0)
        self.ram_type_label = self._add_row(ram_layout, "Тип:", 1)
        self.ram_freq_label = self._add_row(ram_layout, "Частота:", 2)
        self.ram_available_label = self._add_row(ram_layout, "Доступно:", 3)
        self.ram_used_label = self._add_row(ram_layout, "Используется:", 4)
        self.ram_percent_label = self._add_row(ram_layout, "Загрузка:", 5)
        layout.addWidget(ram_group)

        layout.addStretch()

    def _setup_cpu_tab(self):
        layout = QVBoxLayout(self.cpu_tab)

        # Группа общей информации
        general_group = QGroupBox("Общая информация")
        general_layout = QFormLayout(general_group)
        self.cpu_general_model = QLabel()
        self.cpu_general_model.setWordWrap(True)
        self.cpu_general_cores = QLabel()
        self.cpu_general_threads = QLabel()
        self.cpu_general_base_freq = QLabel()
        self.cpu_general_max_freq = QLabel()
        self.cpu_general_cache_l1 = QLabel()
        self.cpu_general_cache_l2 = QLabel()
        self.cpu_general_cache_l3 = QLabel()
        self.cpu_general_temp = QLabel()
        general_layout.addRow("Модель:", self.cpu_general_model)
        general_layout.addRow("Ядра/потоки:", self.cpu_general_cores)
        general_layout.addRow("Базовая частота:", self.cpu_general_base_freq)
        general_layout.addRow("Макс. частота:", self.cpu_general_max_freq)
        general_layout.addRow("Кэш L1:", self.cpu_general_cache_l1)
        general_layout.addRow("Кэш L2:", self.cpu_general_cache_l2)
        general_layout.addRow("Кэш L3:", self.cpu_general_cache_l3)
        general_layout.addRow("Температура:", self.cpu_general_temp)
        layout.addWidget(general_group)

        # Таблица по ядрам
        cores_group = QGroupBox("Загрузка по ядрам")
        cores_layout = QVBoxLayout(cores_group)
        self.cpu_cores_table = self._make_readonly_table(
            ["Ядро", "Загрузка %", "Текущая частота (МГц)"]
        )
        cores_layout.addWidget(self.cpu_cores_table)
        layout.addWidget(cores_group)

    @staticmethod
    def _make_readonly_table(headers: list[str], sortable: bool = False) -> QTableWidget:
        table = QTableWidget()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setStretchLastSection(True)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        if sortable:
            table.setSortingEnabled(True)
        return table

    def _setup_ram_tab(self):
        layout = QVBoxLayout(self.ram_tab)

        # Общая информация
        general_group = QGroupBox("Общая информация")
        general_layout = QFormLayout(general_group)
        self.ram_general_total = QLabel()
        self.ram_general_type = QLabel()
        self.ram_general_freq = QLabel()
        self.ram_general_used = QLabel()
        self.ram_general_available = QLabel()
        self.ram_general_percent = QLabel()
        general_layout.addRow("Всего:", self.ram_general_total)
        general_layout.addRow("Тип:", self.ram_general_type)
        general_layout.addRow("Частота:", self.ram_general_freq)
        general_layout.addRow("Использовано:", self.ram_general_used)
        general_layout.addRow("Доступно:", self.ram_general_available)
        general_layout.addRow("Загрузка:", self.ram_general_percent)
        layout.addWidget(general_group)

        # Таблица модулей памяти
        modules_group = QGroupBox("Модули памяти")
        modules_layout = QVBoxLayout(modules_group)
        self.ram_modules_table = self._make_readonly_table(
            ["Слот", "Тип", "Объём (ГБ)", "Частота (МГц)", "Производитель"]
        )
        modules_layout.addWidget(self.ram_modules_table)
        layout.addWidget(modules_group)

    def _setup_gpu_tab(self):
        layout = QVBoxLayout(self.gpu_tab)
        self.gpu_table = self._make_readonly_table([
            "GPU", "Модель", "Память (ГБ)", "Исп. память (МБ)", "Загрузка %",
            "Температура °C", "Частота ядра (МГц)", "Частота памяти (МГц)", "Драйвер"
        ])
        layout.addWidget(self.gpu_table)

    def _setup_disks_tab(self):
        layout = QVBoxLayout(self.disks_tab)
        self.disks_table = self._make_readonly_table([
            "Диск", "Метка", "Модель", "Серийный", "Тип", "ФС",
            "Всего (ГБ)", "Свободно (ГБ)", "Занято %",
            "Темп. (°C)", "SMART статус"
        ])
        layout.addWidget(self.disks_table)

    def _setup_network_tab(self):
        layout = QVBoxLayout(self.network_tab)
        self.network_table = self._make_readonly_table([
            "Интерфейс", "MAC-адрес", "IPv4", "IPv6",
            "Статус", "Скорость (Мбит/с)", "Отправлено", "Получено"
        ])
        layout.addWidget(self.network_table)

    def _setup_processes_tab(self):
        layout = QVBoxLayout(self.processes_tab)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.refresh_processes_btn = SteamButton("Обновить список", SteamButton.DARK, "refresh", 34)
        self.refresh_processes_btn.clicked.connect(self._refresh_processes)
        btn_layout.addWidget(self.refresh_processes_btn)
        layout.addLayout(btn_layout)

        self.processes_table = self._make_readonly_table(
            ["PID", "Имя", "CPU %", "Память (МБ)", "Статус"], sortable=True
        )
        layout.addWidget(self.processes_table)

    def _setup_temp_tab(self):
        layout = QVBoxLayout(self.temp_tab)

        # Группа температур
        temp_group = self._create_group("🌡️ ТЕМПЕРАТУРЫ")
        temp_layout = QGridLayout(temp_group)
        temp_layout.setColumnStretch(1, 1)
        self.temp_cpu_label = self._add_row(temp_layout, "CPU:", 0)
        self.temp_gpu_label = self._add_row(temp_layout, "GPU:", 1)
        self.temp_mb_label = self._add_row(temp_layout, "Материнская плата:", 2)
        layout.addWidget(temp_group)

        self.disk_temp_table = self._make_readonly_table(["Диск", "Температура (°C)"])
        layout.addWidget(self.disk_temp_table)
        layout.addStretch()

    def _setup_recommendations_tab(self):
        layout = QVBoxLayout(self.rec_tab)
        layout.setContentsMargins(4, 4, 4, 4)
        self.rec_widget = SystemSummaryRecommendationsWidget()
        self.rec_widget.apply_requested.connect(self._on_apply_recommendations)
        self.recommendations_text = self.rec_widget.recommendations_text
        self.analyst_comment = self.rec_widget.analyst_comment
        layout.addWidget(self.rec_widget)

    def _on_apply_recommendations(self, rec_settings: Dict[str, Any]) -> None:
        self._current_settings.update(rec_settings)
        self.recommendations_applied.emit(rec_settings)

    def _create_group(self, title: str) -> QGroupBox:
        return QGroupBox(title)

    def _add_row(self, grid: QGridLayout, label: str, row: int) -> QLabel:
        lbl = QLabel(label)
        lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        val = QLabel("—")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val.setWordWrap(True)
        val.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
        grid.addWidget(lbl, row, 0)
        grid.addWidget(val, row, 1)
        return val

    def _connect_signals(self):
        self.refresh_button.clicked.connect(self._refresh_all)
        self._hw_refreshed.connect(self._apply_refreshed_hw)

    def _refresh_all(self):
        """Неблокирующее обновление всех данных в фоновом потоке."""
        self.refresh_button.setEnabled(False)

        def collect():
            try:
                hw = collect_hardware_info(force_refresh=True)
                if not getattr(self, "_closed", False):
                    self._hw_refreshed.emit(hw, None)
            except RuntimeError:
                pass
            except Exception as e:
                if not getattr(self, "_closed", False):
                    try:
                        self._hw_refreshed.emit(None, str(e))
                    except RuntimeError:
                        pass

        threading.Thread(target=collect, daemon=True).start()

    def closeEvent(self, event):
        self._closed = True
        super().closeEvent(event)

    def done(self, result):
        self._closed = True
        super().done(result)

    def _apply_refreshed_hw(self, hw, err: Optional[str]):
        if getattr(self, "_closed", False):
            return
        self.refresh_button.setEnabled(True)
        if err:
            QMessageBox.warning(self, "Ошибка", f"Не удалось обновить данные:\n{err}")
            return
        if hw is not None:
            self._hw_info = hw
            self._recommendations = recommend_settings(hw)
            self._populate_data()
            self._refresh_processes()

    def _populate_data(self):
        """Заполняет все вкладки, кроме процессов."""
        hw = self._hw_info
        self.timestamp_label.setText(
            f"📊 АКТУАЛЬНЫЕ ДАННЫЕ СИСТЕМЫ (ОТ {hw.timestamp.strftime('%d.%m.%Y %H:%M:%S')})"
        )

        # ---- Конфигурация ----
        # BIOS
        mb = hw.motherboard
        self.bios_vendor_label.setText(mb.bios_vendor or "—")
        self.bios_version_label.setText(mb.bios_version or "—")
        self.bios_date_label.setText(mb.bios_date or "—")

        # ОС
        self.os_name_label.setText(hw.os_name)
        self.os_version_label.setText(hw.os_version)
        self.os_build_label.setText(hw.os_build or "—")
        self.os_arch_label.setText(hw.os_arch)
        self.os_lang_label.setText(hw.os_lang)
        self.os_theme_label.setText(hw.os_theme)

        # Материнская плата
        self.mb_manufacturer_label.setText(mb.manufacturer)
        self.mb_model_label.setText(mb.model)
        self.mb_version_label.setText(mb.version or "—")
        self.mb_serial_label.setText(mb.serial or "—")

        # CPU
        self.cpu_model_label.setText(hw.cpu_model)
        self.cpu_arch_label.setText(hw.cpu_architecture or "—")
        self.cpu_physical_label.setText(f"{hw.cpu_physical_cores} ядер" if hw.cpu_physical_cores else "—")
        self.cpu_logical_label.setText(f"{hw.cpu_logical_cores} потоков" if hw.cpu_logical_cores else "—")
        self.cpu_base_freq_label.setText(f"{hw.cpu_base_freq_mhz} МГц" if hw.cpu_base_freq_mhz else "—")
        self.cpu_max_freq_label.setText(f"{hw.cpu_max_freq_mhz} МГц" if hw.cpu_max_freq_mhz else "—")
        self.cpu_cache_l3_label.setText(f"{hw.cpu_cache_l3_kb} КБ" if hw.cpu_cache_l3_kb else "—")
        self.cpu_used_label.setText(f"{hw.cpu_used_percent:.1f}%")
        cpu_temp = hw.temperatures.cpu
        self.cpu_temp_label.setText(f"{cpu_temp:.1f} °C" if cpu_temp is not None else "— (нет данных)")
        self.cpu_recommended_threads.setText(str(hw.cpu_recommended_threads))

        # RAM
        self.ram_total_label.setText(f"{hw.ram_total_gb:.1f} ГБ")
        self.ram_type_label.setText(hw.ram_type or "—")
        self.ram_freq_label.setText(f"{hw.ram_freq_mhz} МГц" if hw.ram_freq_mhz else "—")
        self.ram_available_label.setText(f"{hw.ram_available_gb:.1f} ГБ")
        self.ram_used_label.setText(f"{hw.ram_used_gb:.1f} ГБ")
        self.ram_percent_label.setText(f"{hw.ram_used_percent:.1f}%")

        # ---- CPU детально ----
        self._populate_cpu_tab()

        # ---- RAM детально (модули) ----
        self._populate_ram_tab()

        # ---- GPU ----
        self._populate_gpu_tab()

        # ---- Диски ----
        self._populate_disks_tab()

        # ---- Сеть ----
        self._populate_network_tab()

        # ---- Температуры ----
        self._populate_temp_tab()

        # ---- Рекомендации ----
        self._populate_recommendations()

        # Автоматическая подгонка высоты строк
        for table in [self.cpu_cores_table, self.ram_modules_table, self.gpu_table,
                      self.disks_table, self.network_table, self.processes_table,
                      self.disk_temp_table]:
            table.resizeRowsToContents()

        # Автоматическая подгонка ширины столбцов
        for table in [self.cpu_cores_table, self.ram_modules_table, self.gpu_table,
                      self.disks_table, self.network_table, self.processes_table,
                      self.disk_temp_table]:
            table.resizeColumnsToContents()
            # Последний столбец всё равно растягивается (setStretchLastSection уже установлен)
            # Дополнительно можно разрешить пользователю изменять ширину вручную
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

    def _populate_cpu_tab(self):
        hw = self._hw_info
        self.cpu_general_model.setText(hw.cpu_model)
        self.cpu_general_cores.setText(f"{hw.cpu_physical_cores} физических, {hw.cpu_logical_cores} логических")
        self.cpu_general_base_freq.setText(f"{hw.cpu_base_freq_mhz} МГц" if hw.cpu_base_freq_mhz else "—")
        self.cpu_general_max_freq.setText(f"{hw.cpu_max_freq_mhz} МГц" if hw.cpu_max_freq_mhz else "—")
        self.cpu_general_cache_l1.setText("—")  # пока недоступно
        self.cpu_general_cache_l2.setText("—")
        self.cpu_general_cache_l3.setText(f"{hw.cpu_cache_l3_kb} КБ" if hw.cpu_cache_l3_kb else "—")
        cpu_temp = hw.temperatures.cpu
        self.cpu_general_temp.setText(f"{cpu_temp:.1f} °C" if cpu_temp is not None else "— (нет данных)")

        # Загрузка по ядрам
        try:
            percents = psutil.cpu_percent(percpu=True, interval=0.1)
            freqs = psutil.cpu_freq(percpu=True)
            self.cpu_cores_table.setRowCount(len(percents))
            for i, (p, f) in enumerate(zip(percents, freqs if freqs else [None]*len(percents))):
                self.cpu_cores_table.setItem(i, 0, QTableWidgetItem(f"Ядро {i}"))
                self.cpu_cores_table.setItem(i, 1, QTableWidgetItem(f"{p:.1f}"))
                self.cpu_cores_table.setItem(i, 2, QTableWidgetItem(f"{f.current:.0f}" if f else "—"))
        except Exception:
            self.cpu_cores_table.setRowCount(1)
            self.cpu_cores_table.setItem(0, 0, QTableWidgetItem("Данные недоступны"))

    def _populate_ram_tab(self):
        hw = self._hw_info
        self.ram_general_total.setText(f"{hw.ram_total_gb:.1f} ГБ")
        self.ram_general_type.setText(hw.ram_type or "—")
        self.ram_general_freq.setText(f"{hw.ram_freq_mhz} МГц" if hw.ram_freq_mhz else "—")
        self.ram_general_used.setText(f"{hw.ram_used_gb:.1f} ГБ ({hw.ram_used_percent:.1f}%)")
        self.ram_general_available.setText(f"{hw.ram_available_gb:.1f} ГБ")
        self.ram_general_percent.setText(f"{hw.ram_used_percent:.1f}%")

        # Модули памяти (Windows через WMI)
        modules = []
        if WMI_AVAILABLE:
            try:
                c = wmi.WMI()
                for mem in c.Win32_PhysicalMemory():
                    modules.append({
                        'slot': mem.DeviceLocator,
                        'type': mem.SMBIOSMemoryType,
                        'size': int(mem.Capacity) // (1024**3),
                        'speed': mem.Speed,
                        'manufacturer': mem.Manufacturer,
                    })
            except Exception:
                # Игнорируем ошибки WMI (например, нет прав)
                pass

        if modules:
            self.ram_modules_table.setRowCount(len(modules))
            for row, m in enumerate(modules):
                self.ram_modules_table.setItem(row, 0, QTableWidgetItem(m.get('slot', '—')))
                self.ram_modules_table.setItem(row, 1, QTableWidgetItem(str(m.get('type', '—'))))
                self.ram_modules_table.setItem(row, 2, QTableWidgetItem(str(m.get('size', '—'))))
                self.ram_modules_table.setItem(row, 3, QTableWidgetItem(str(m.get('speed', '—'))))
                self.ram_modules_table.setItem(row, 4, QTableWidgetItem(m.get('manufacturer', '—')))
        else:
            self.ram_modules_table.setRowCount(1)
            self.ram_modules_table.setItem(0, 0, QTableWidgetItem("Информация о модулях недоступна"))

    def _populate_gpu_tab(self):
        gpus = []
        # Используем GPUtil для получения детальной информации
        if GPUTIL_AVAILABLE:
            try:
                gpus = GPUtil.getGPUs()
            except Exception:
                pass

        if gpus:
            self.gpu_table.setRowCount(len(gpus))
            for row, g in enumerate(gpus):
                # Безопасное получение частот
                core_clock = getattr(g, 'coreClock', getattr(g, 'clockCore', None))
                mem_clock = getattr(g, 'memClock', getattr(g, 'clockMemory', None))

                self.gpu_table.setItem(row, 0, QTableWidgetItem(str(row)))
                self.gpu_table.setItem(row, 1, QTableWidgetItem(g.name))
                self.gpu_table.setItem(row, 2, QTableWidgetItem(f"{g.memoryTotal:.1f}"))
                self.gpu_table.setItem(row, 3, QTableWidgetItem(f"{g.memoryUsed:.0f}"))
                self.gpu_table.setItem(row, 4, QTableWidgetItem(f"{g.load*100:.1f}"))
                self.gpu_table.setItem(row, 5, QTableWidgetItem(f"{g.temperature:.0f}" if g.temperature else "—"))
                self.gpu_table.setItem(row, 6, QTableWidgetItem(f"{core_clock:.0f}" if core_clock else "—"))
                self.gpu_table.setItem(row, 7, QTableWidgetItem(f"{mem_clock:.0f}" if mem_clock else "—"))
                self.gpu_table.setItem(row, 8, QTableWidgetItem(g.driver or "—"))
        else:
            # Если GPUtil не доступен, используем информацию из HardwareInfo
            hw = self._hw_info
            self.gpu_table.setRowCount(1)
            self.gpu_table.setItem(0, 0, QTableWidgetItem("0"))
            self.gpu_table.setItem(0, 1, QTableWidgetItem(hw.gpu.model))
            self.gpu_table.setItem(0, 2, QTableWidgetItem(f"{hw.gpu.memory_gb:.1f}" if hw.gpu.memory_gb else "—"))
            self.gpu_table.setItem(0, 3, QTableWidgetItem("—"))
            self.gpu_table.setItem(0, 4, QTableWidgetItem("—"))
            self.gpu_table.setItem(0, 5, QTableWidgetItem("—"))
            self.gpu_table.setItem(0, 6, QTableWidgetItem("—"))
            self.gpu_table.setItem(0, 7, QTableWidgetItem("—"))
            self.gpu_table.setItem(0, 8, QTableWidgetItem(hw.gpu.driver_version or "—"))

    def _populate_disks_tab(self):
        hw = self._hw_info
        self.disks_table.setRowCount(len(hw.disks))
        for row, disk in enumerate(hw.disks):
            self.disks_table.setItem(row, 0, QTableWidgetItem(disk.drive))
            self.disks_table.setItem(row, 1, QTableWidgetItem(disk.label or "—"))
            self.disks_table.setItem(row, 2, QTableWidgetItem(disk.model or "—"))
            self.disks_table.setItem(row, 3, QTableWidgetItem(disk.serial or "—"))
            self.disks_table.setItem(row, 4, QTableWidgetItem(disk.type or "—"))
            self.disks_table.setItem(row, 5, QTableWidgetItem(disk.fs or "—"))
            self.disks_table.setItem(row, 6, QTableWidgetItem(str(disk.total_gb)))
            self.disks_table.setItem(row, 7, QTableWidgetItem(str(disk.free_gb)))
            self.disks_table.setItem(row, 8, QTableWidgetItem(f"{disk.used_percent:.1f}"))
            temp = hw.temperatures.disks.get(disk.drive, None)
            self.disks_table.setItem(row, 9, QTableWidgetItem(f"{temp:.1f}" if temp else "—"))
            self.disks_table.setItem(row, 10, QTableWidgetItem("В норме" if disk.model else "—"))

    def _populate_network_tab(self):
        stats = psutil.net_io_counters(pernic=True)
        addrs = psutil.net_if_addrs()
        if_stats = psutil.net_if_stats()
        self.network_table.setRowCount(len(stats))
        for row, (iface, data) in enumerate(stats.items()):
            self.network_table.setItem(row, 0, QTableWidgetItem(iface))
            mac = next((a.address for a in addrs.get(iface, []) if a.family == psutil.AF_LINK), "—")
            self.network_table.setItem(row, 1, QTableWidgetItem(mac))
            ipv4 = ", ".join(a.address for a in addrs.get(iface, []) if a.family == socket.AF_INET)
            self.network_table.setItem(row, 2, QTableWidgetItem(ipv4 or "—"))
            ipv6 = ", ".join(a.address for a in addrs.get(iface, []) if a.family == socket.AF_INET6)
            self.network_table.setItem(row, 3, QTableWidgetItem(ipv6 or "—"))
            st = if_stats.get(iface)
            status = "Вкл" if st and st.isup else "Выкл"
            self.network_table.setItem(row, 4, QTableWidgetItem(status))
            speed = st.speed if st else 0
            self.network_table.setItem(row, 5, QTableWidgetItem(str(speed) if speed else "—"))
            self.network_table.setItem(row, 6, QTableWidgetItem(format_size(data.bytes_sent)))
            self.network_table.setItem(row, 7, QTableWidgetItem(format_size(data.bytes_recv)))

    def _refresh_processes(self):
        """Обновляет таблицу процессов."""
        status_ru = {
            "running": "Работает",
            "sleeping": "Ожидание",
            "idle": "Простой",
            "stopped": "Остановлен",
            "zombie": "Зомби",
            "disk-sleep": "Ожидание I/O",
        }
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info', 'status']):
            try:
                pinfo = proc.info
                cpu_val = float(pinfo.get('cpu_percent') or 0.0)
                mem_info = pinfo.get('memory_info')
                mem_mb = float(mem_info.rss / (1024 * 1024)) if mem_info else 0.0
                raw_status = str(pinfo.get('status') or "—")
                processes.append((
                    int(pinfo.get('pid') or 0),
                    str(pinfo.get('name') or "—"),
                    cpu_val,
                    mem_mb,
                    status_ru.get(raw_status.lower(), raw_status),
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        processes.sort(key=lambda x: x[2], reverse=True)
        top = processes[:100]
        was_sorting = self.processes_table.isSortingEnabled()
        self.processes_table.setSortingEnabled(False)
        try:
            self.processes_table.setRowCount(len(top))
            for row, p in enumerate(top):
                self.processes_table.setItem(row, 0, _NumericTableItem(str(p[0]), p[0]))
                self.processes_table.setItem(row, 1, QTableWidgetItem(p[1]))
                self.processes_table.setItem(row, 2, _NumericTableItem(f"{p[2]:.1f}", p[2]))
                self.processes_table.setItem(row, 3, _NumericTableItem(f"{p[3]:.1f}", p[3]))
                self.processes_table.setItem(row, 4, QTableWidgetItem(p[4]))
        finally:
            self.processes_table.setSortingEnabled(was_sorting)
        self.processes_table.resizeRowsToContents()
        self.processes_table.resizeColumnsToContents()

    def _populate_temp_tab(self):
        temps = self._hw_info.temperatures
        self.temp_cpu_label.setText(f"{temps.cpu:.1f} °C" if temps.cpu is not None else "— (нет данных)")
        self.temp_gpu_label.setText(f"{temps.gpu:.1f} °C" if temps.gpu is not None else "— (нет данных)")
        self.temp_mb_label.setText(f"{temps.motherboard:.1f} °C" if temps.motherboard is not None else "— (нет данных)")

        self.disk_temp_table.setRowCount(len(temps.disks))
        for row, (disk, temp) in enumerate(temps.disks.items()):
            self.disk_temp_table.setItem(row, 0, QTableWidgetItem(disk))
            self.disk_temp_table.setItem(row, 1, QTableWidgetItem(f"{temp:.1f} °C" if temp is not None else "—"))

    def _populate_recommendations(self):
        self.rec_widget.update_recommendations(
            self._hw_info,
            self._recommendations,
            self._current_settings if self._current_settings else None,
        )
