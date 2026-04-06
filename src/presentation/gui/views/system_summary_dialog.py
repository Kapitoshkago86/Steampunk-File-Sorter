"""
Модуль: system_summary_dialog.py
Слой: presentation.gui.views
Назначение: Диалог сводки системы с максимальной детализацией.
           Содержит вкладки: Общая информация, CPU (по ядрам), RAM (по модулям),
           GPU (несколько), Диски (со SMART), Сеть, Процессы, Температуры, Рекомендации.
           Поддерживает ручное обновление данных.
Зависимости: PyQt6, psutil, GPUtil, pynvml, wmi (опционально), hardware_provider
"""

import sys
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QColor, QBrush
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget, QLabel,
    QPushButton, QGridLayout, QGroupBox, QFormLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QApplication, QScrollArea,
    QFrame, QSplitter, QTextEdit, QProgressBar, QSizePolicy
)

import psutil
from src.infrastructure.hardware.hardware_provider import (
    HardwareInfo, DiskDetails, GPUInfo, MotherboardInfo,
    NetworkAdapterInfo, TemperatureInfo, collect_hardware_info,
    recommend_settings
)
from src.shared.utils.format_utils import format_size, format_speed
from src.presentation.gui.theme import C

# Попытка импорта дополнительных библиотек для GPU
try:
    import GPUtil
    GPUTIL_AVAILABLE = True
except ImportError:
    GPUTIL_AVAILABLE = False

try:
    import pynvml
    PYNVML_AVAILABLE = True
except ImportError:
    PYNVML_AVAILABLE = False

# Для SMART (Windows)
if sys.platform == 'win32':
    try:
        import wmi
        WMI_AVAILABLE = True
    except ImportError:
        WMI_AVAILABLE = False
else:
    WMI_AVAILABLE = False

class SystemSummaryDialog(QDialog):
    """
    Диалог «Сводка системы» с расширенной информацией.
    """

    def __init__(self, parent: Optional[QWidget] = None,
                 hw_info: Optional[HardwareInfo] = None,
                 initial_tab: int = 0) -> None:
        super().__init__(parent)
        self.setWindowTitle("СВОДКА СИСТЕМЫ — ПОЛНЫЙ АНАЛИЗ")
        self.setMinimumSize(1400, 900)
        self._hw_info = hw_info or collect_hardware_info()
        self._recommendations = recommend_settings(self._hw_info)
        self._setup_ui()
        self._connect_signals()
        self._populate_data()
        self.tab_widget.setCurrentIndex(initial_tab)

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # Заголовок с датой и кнопкой обновления
        title_layout = QHBoxLayout()
        self.timestamp_label = QLabel()
        self.timestamp_label.setStyleSheet("font-size:12px; font-weight:bold; color:#e8c848;")
        self.timestamp_label.setWordWrap(True)
        title_layout.addWidget(self.timestamp_label)
        title_layout.addStretch()
        self.refresh_button = QPushButton("🔄 ОБНОВИТЬ ДАННЫЕ")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5a3808, stop:0.4 #8a5810, stop:1 #3a2808);
                color: #f0d880;
                border: 1px solid #b08820;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #8a5810, stop:0.6 #b07820, stop:1 #5a3808);
            }
        """)
        title_layout.addWidget(self.refresh_button)
        main_layout.addLayout(title_layout)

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
        self.tab_widget.addTab(self._wrap_in_scroll(self.rec_tab), "🔧 Рекомендации")

        main_layout.addWidget(self.tab_widget)

        # Кнопка закрытия
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.close_button = QPushButton("ЗАКРЫТЬ")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.accept)
        self.close_button.setMinimumWidth(120)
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
        self.cpu_cores_table = QTableWidget()
        self.cpu_cores_table.setColumnCount(3)
        self.cpu_cores_table.setHorizontalHeaderLabels(["Ядро", "Загрузка %", "Текущая частота (МГц)"])
        self.cpu_cores_table.horizontalHeader().setStretchLastSection(True)
        self.cpu_cores_table.setAlternatingRowColors(True)
        cores_layout.addWidget(self.cpu_cores_table)
        layout.addWidget(cores_group)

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
        self.ram_modules_table = QTableWidget()
        self.ram_modules_table.setColumnCount(5)
        self.ram_modules_table.setHorizontalHeaderLabels(["Слот", "Тип", "Объём (ГБ)", "Частота (МГц)", "Производитель"])
        self.ram_modules_table.horizontalHeader().setStretchLastSection(True)
        self.ram_modules_table.setAlternatingRowColors(True)
        modules_layout.addWidget(self.ram_modules_table)
        layout.addWidget(modules_group)

    def _setup_gpu_tab(self):
        layout = QVBoxLayout(self.gpu_tab)

        # Таблица GPU
        self.gpu_table = QTableWidget()
        self.gpu_table.setColumnCount(9)
        self.gpu_table.setHorizontalHeaderLabels([
            "GPU", "Модель", "Память (ГБ)", "Исп. память (МБ)", "Загрузка %",
            "Температура °C", "Частота ядра (МГц)", "Частота памяти (МГц)", "Драйвер"
        ])
        self.gpu_table.horizontalHeader().setStretchLastSection(True)
        self.gpu_table.setAlternatingRowColors(True)
        layout.addWidget(self.gpu_table)

    def _setup_disks_tab(self):
        layout = QVBoxLayout(self.disks_tab)

        # Таблица дисков
        self.disks_table = QTableWidget()
        self.disks_table.setColumnCount(11)
        self.disks_table.setHorizontalHeaderLabels([
            "Диск", "Метка", "Модель", "Серийный", "Тип", "ФС",
            "Всего (ГБ)", "Свободно (ГБ)", "Занято %",
            "Темп. (°C)", "SMART статус"
        ])
        self.disks_table.horizontalHeader().setStretchLastSection(True)
        self.disks_table.setAlternatingRowColors(True)
        layout.addWidget(self.disks_table)

    def _setup_network_tab(self):
        layout = QVBoxLayout(self.network_tab)

        # Таблица интерфейсов
        self.network_table = QTableWidget()
        self.network_table.setColumnCount(8)
        self.network_table.setHorizontalHeaderLabels([
            "Интерфейс", "MAC-адрес", "IPv4", "IPv6",
            "Статус", "Скорость (Мбит/с)", "Отправлено", "Получено"
        ])
        self.network_table.horizontalHeader().setStretchLastSection(True)
        self.network_table.setAlternatingRowColors(True)
        layout.addWidget(self.network_table)

    def _setup_processes_tab(self):
        layout = QVBoxLayout(self.processes_tab)

        # Кнопка обновления процессов
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.refresh_processes_btn = QPushButton("🔄 Обновить список")
        self.refresh_processes_btn.clicked.connect(self._refresh_processes)
        btn_layout.addWidget(self.refresh_processes_btn)
        layout.addLayout(btn_layout)

        # Таблица процессов
        self.processes_table = QTableWidget()
        self.processes_table.setColumnCount(5)
        self.processes_table.setHorizontalHeaderLabels(["PID", "Имя", "CPU %", "Память (МБ)", "Статус"])
        self.processes_table.horizontalHeader().setStretchLastSection(True)
        self.processes_table.setAlternatingRowColors(True)
        self.processes_table.setSortingEnabled(True)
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

        # Таблица температур дисков
        self.disk_temp_table = QTableWidget()
        self.disk_temp_table.setColumnCount(2)
        self.disk_temp_table.setHorizontalHeaderLabels(["Диск", "Температура (°C)"])
        self.disk_temp_table.horizontalHeader().setStretchLastSection(True)
        self.disk_temp_table.setAlternatingRowColors(True)
        layout.addWidget(self.disk_temp_table)

        layout.addStretch()

    def _setup_recommendations_tab(self):
        layout = QVBoxLayout(self.rec_tab)

        self.rec_header_label = QLabel(
            "🔧 РЕКОМЕНДОВАННЫЕ НАСТРОЙКИ ДЛЯ МАКСИМАЛЬНОЙ ПРОИЗВОДИТЕЛЬНОСТИ"
        )
        self.rec_header_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.rec_header_label.setWordWrap(True)
        layout.addWidget(self.rec_header_label)

        self.rec_info_label = QLabel(
            "На основе анализа вашей системы рекомендуются следующие "
            "оптимальные настройки:"
        )
        self.rec_info_label.setWordWrap(True)
        layout.addWidget(self.rec_info_label)

        self.recommendations_text = QLabel()
        self.recommendations_text.setTextFormat(Qt.TextFormat.RichText)
        self.recommendations_text.setWordWrap(True)
        self.recommendations_text.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.recommendations_text)

        comment_label = QLabel("💡 КОММЕНТАРИЙ СИСТЕМНОГО АНАЛИТИКА:")
        comment_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        comment_label.setWordWrap(True)
        layout.addWidget(comment_label)

        self.analyst_comment = QLabel()
        self.analyst_comment.setWordWrap(True)
        self.analyst_comment.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.analyst_comment)

        layout.addStretch()

    def _create_group(self, title: str) -> QGroupBox:
        group = QGroupBox(title)
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 1px solid #5a3808;
                border-radius: 4px;
                margin-top: 0.5em;
                padding-top: 0.5em;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #e8c848;
            }
        """)
        return group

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

    def _refresh_all(self):
        """Полное обновление всех данных (кроме процессов, которые обновляются отдельно)."""
        try:
            # Таймаут 10 секунд для сбора данных
            import threading
            result = [None]
            exception = [None]

            def collect():
                try:
                    result[0] = collect_hardware_info(force_refresh=True)
                except Exception as e:
                    exception[0] = e

            thread = threading.Thread(target=collect, daemon=True)
            thread.start()
            thread.join(timeout=10)

            if thread.is_alive():
                QMessageBox.warning(
                    self, "Таймаут",
                    "Сбор данных о системе превысил 10 секунд. Показаны предыдущие данные."
                )
                return

            if exception[0]:
                raise exception[0]

            if result[0]:
                self._hw_info = result[0]
                self._recommendations = recommend_settings(self._hw_info)
                self._populate_data()
                self._refresh_processes()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось обновить данные:\n{str(e)}")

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
            self.disks_table.setItem(row, 10, QTableWidgetItem("OK" if disk.model else "—"))

    def _populate_network_tab(self):
        stats = psutil.net_io_counters(pernic=True)
        addrs = psutil.net_if_addrs()
        self.network_table.setRowCount(len(stats))
        for row, (iface, data) in enumerate(stats.items()):
            self.network_table.setItem(row, 0, QTableWidgetItem(iface))
            mac = next((a.address for a in addrs.get(iface, []) if a.family == psutil.AF_LINK), "—")
            self.network_table.setItem(row, 1, QTableWidgetItem(mac))
            ipv4 = ", ".join([a.address for a in addrs.get(iface, []) if a.family == 2])  # AF_INET
            self.network_table.setItem(row, 2, QTableWidgetItem(ipv4 or "—"))
            ipv6 = ", ".join([a.address for a in addrs.get(iface, []) if a.family == 23]) # AF_INET6
            self.network_table.setItem(row, 3, QTableWidgetItem(ipv6 or "—"))
            status = "Вкл" if iface in psutil.net_if_stats() and psutil.net_if_stats()[iface].isup else "Выкл"
            self.network_table.setItem(row, 4, QTableWidgetItem(status))
            speed = psutil.net_if_stats()[iface].speed if iface in psutil.net_if_stats() else 0
            self.network_table.setItem(row, 5, QTableWidgetItem(str(speed) if speed else "—"))
            self.network_table.setItem(row, 6, QTableWidgetItem(format_size(data.bytes_sent)))
            self.network_table.setItem(row, 7, QTableWidgetItem(format_size(data.bytes_recv)))

    def _refresh_processes(self):
        """Обновляет таблицу процессов."""
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info', 'status']):
            try:
                pinfo = proc.info
                processes.append((
                    pinfo['pid'],
                    pinfo['name'],
                    pinfo['cpu_percent'],
                    pinfo['memory_info'].rss / (1024*1024) if pinfo['memory_info'] else 0,
                    pinfo['status']
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        processes.sort(key=lambda x: x[2], reverse=True)  # сортировка по CPU
        self.processes_table.setRowCount(min(len(processes), 100))  # показываем топ-100
        for row, p in enumerate(processes[:100]):
            self.processes_table.setItem(row, 0, QTableWidgetItem(str(p[0])))
            self.processes_table.setItem(row, 1, QTableWidgetItem(p[1]))
            self.processes_table.setItem(row, 2, QTableWidgetItem(f"{p[2]:.1f}"))
            self.processes_table.setItem(row, 3, QTableWidgetItem(f"{p[3]:.1f}"))
            self.processes_table.setItem(row, 4, QTableWidgetItem(p[4]))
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
        rec = self._recommendations
        hw = self._hw_info

        lines = []
        lines.append(f"<b>Количество потоков:</b> {rec.get('threads', 'авто')}")
        lines.append(f"<b>Алгоритм хеширования:</b> {rec.get('hash_algorithm', 'xxhash').upper()}")
        lines.append(f"<b>Использовать GPU:</b> {'Да' if rec.get('use_gpu', False) else 'Нет'}")
        lines.append(f"<b>Размер буфера:</b> {rec.get('buffer_size_kb', 64)} КБ")
        self.recommendations_text.setText("<br>".join(lines))

        comment = []
        if hw.disks:
            sys_disk = next((d for d in hw.disks if d.is_system), hw.disks[0])
            comment.append(f"• Основной диск: {sys_disk.type} ({sys_disk.total_gb} ГБ, свободно {sys_disk.free_gb} ГБ)")
        if hw.gpu.recommended_for_hashing:
            comment.append("• GPU подходит для ускорения хеширования.")
        if hw.ram_total_gb >= 16:
            comment.append("• Достаточно ОЗУ для кэширования.")
        else:
            comment.append("• Ограниченный объём ОЗУ, кэширование может быть отключено.")
        if hw.temperatures.cpu is not None:
            comment.append(f"• Температура CPU: {hw.temperatures.cpu:.1f} °C")
        if hw.temperatures.gpu is not None:
            comment.append(f"• Температура GPU: {hw.temperatures.gpu:.1f} °C")
        self.analyst_comment.setText("\n".join(comment))
