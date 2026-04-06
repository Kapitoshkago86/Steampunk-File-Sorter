# -*- coding: utf-8 -*-
"""
Модуль: expert_mode_dialog.py
Слой: presentation.gui.views
Назначение: Диалог экспертного режима для расширенных настроек сортировки.
Позволяет пользователю настраивать параметры обработки файлов,
производительности и конфликтов.
Зависимости: PyQt6, typing
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIntValidator, QDoubleValidator
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QCheckBox, QComboBox, QSpinBox, QPushButton, QDialogButtonBox,
    QTabWidget, QWidget, QFormLayout, QLineEdit, QMessageBox,
    QScrollArea, QFrame
)
from typing import Optional, Dict, Any

class ExpertModeDialog(QDialog):
    """Диалог экспертного режима с расширенными настройками."""
    settings_applied = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None,
                 current_settings: Optional[Dict[str, Any]] = None):
        super().__init__(parent)
        self.setWindowTitle("⚙️ ЭКСПЕРТНЫЙ РЕЖИМ — РАСШИРЕННЫЕ НАСТРОЙКИ")
        self.setMinimumSize(750, 650)
        self._current_settings = current_settings or self._default_settings()
        self._default_settings_copy = self._default_settings()  # для сброса
        self._setup_ui()
        self._load_settings()
        self._setup_validators()

    @staticmethod
    def _default_settings() -> Dict[str, Any]:
        return {
            # Основные
            "keep_subfolders": False,
            "skip_system_files": False,
            "use_recycle_bin": True,
            "max_scan_depth": 0,  # 0 = без ограничений
            "excluded_extensions": "",
            "backup_before_processing": False,
            "confirm_large_operations": True,
            "large_operation_threshold": 1000,

            # Конфликты
            "conflict_strategy": "suffix",
            "min_free_space_mb": 100,

            # Производительность
            "enable_cache": True,
            "thread_count": 0,
            "use_gpu": False,
            "hash_algorithm": "xxhash",
            "io_buffer_size_kb": 64,

            # Медиа
            "rename_media": True,
            "preserve_exif": True,
        }

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        tabs = QTabWidget()
        self.tab_widget = tabs  # Сохраняем для тестов
        tabs.setDocumentMode(True)
        layout.addWidget(tabs)

        # ---- Вкладка "Основные" ----
        main_tab = QWidget()
        main_layout = QVBoxLayout(main_tab)
        main_layout.setSpacing(10)

        # Группа "Обработка файлов"
        file_group = QGroupBox("📁 ОБРАБОТКА ФАЙЛОВ")
        file_layout = QVBoxLayout(file_group)

        self.keep_subfolders_check = QCheckBox("Сохранять структуру исходных подпапок")
        self.keep_subfolders_check.setToolTip("Файлы будут размещены с сохранением относительных путей")
        file_layout.addWidget(self.keep_subfolders_check)

        self.skip_system_check = QCheckBox("Пропускать системные и скрытые файлы")
        self.skip_system_check.setToolTip("Файлы с атрибутами Hidden и System будут пропущены")
        file_layout.addWidget(self.skip_system_check)

        self.recycle_bin_check = QCheckBox("Использовать корзину для удаления дубликатов")
        self.recycle_bin_check.setToolTip("Дубликаты будут перемещены в корзину, а не удалены навсегда")
        file_layout.addWidget(self.recycle_bin_check)

        self.backup_check = QCheckBox("Создавать резервные копии перед обработкой")
        self.backup_check.setToolTip("Важные файлы будут скопированы перед перемещением")
        file_layout.addWidget(self.backup_check)

        main_layout.addWidget(file_group)

        # Группа "Исключения"
        exclude_group = QGroupBox("🚫 ИСКЛЮЧЕНИЯ")
        exclude_layout = QFormLayout(exclude_group)

        self.max_scan_depth_spin = QSpinBox()
        self.max_scan_depth_spin.setRange(0, 999)
        self.max_scan_depth_spin.setSpecialValueText("Без ограничений")
        self.max_scan_depth_spin.setSuffix(" уровней")
        self.max_scan_depth_spin.setToolTip("Максимальная глубина вложенности при сканировании")
        exclude_layout.addRow("Максимальная глубина сканирования:", self.max_scan_depth_spin)

        self.excluded_ext_edit = QLineEdit()
        self.excluded_ext_edit.setPlaceholderText("например: .tmp .log .bak .cache")
        self.excluded_ext_edit.setToolTip("Расширения файлов, которые будут пропущены (через пробел)")
        exclude_layout.addRow("Исключить расширения (через пробел):", self.excluded_ext_edit)

        main_layout.addWidget(exclude_group)

        # Группа "Разрешение конфликтов"
        conflict_group = QGroupBox("⚡ РАЗРЕШЕНИЕ КОНФЛИКТОВ")
        conflict_layout = QFormLayout(conflict_group)

        self.strategy_combo = QComboBox()
        self.strategy_combo.addItem("Суффикс (1), (2)...", "suffix")
        self.strategy_combo.addItem("Перезапись существующих", "overwrite")
        self.strategy_combo.addItem("Пропуск существующих", "skip")
        self.strategy_combo.setToolTip("Действие при обнаружении файла с таким же именем")
        conflict_layout.addRow("Стратегия:", self.strategy_combo)

        self.min_free_spin = QSpinBox()
        self.min_free_spin.setRange(0, 100000)
        self.min_free_spin.setSuffix(" МБ")
        self.min_free_spin.setSpecialValueText("Не проверять")
        self.min_free_spin.setToolTip("Минимальное свободное место на целевом диске")
        conflict_layout.addRow("Минимум свободного места:", self.min_free_spin)

        self.confirm_large_check = QCheckBox("Подтверждать операции более")
        self.confirm_large_check.setToolTip("Требовать подтверждение для больших операций")
        conflict_layout.addRow(self.confirm_large_check)

        self.large_threshold_spin = QSpinBox()
        self.large_threshold_spin.setRange(100, 100000)
        self.large_threshold_spin.setSuffix(" файлов")
        self.large_threshold_spin.setValue(1000)
        self.large_threshold_spin.setToolTip("Порог количества файлов для подтверждения")
        conflict_layout.addRow("", self.large_threshold_spin)

        main_layout.addWidget(conflict_group)
        main_layout.addStretch()
        tabs.addTab(main_tab, "📋 Основные")

        # ---- Вкладка "Производительность" ----
        perf_tab = QWidget()
        perf_layout = QVBoxLayout(perf_tab)
        perf_layout.setSpacing(10)

        thread_group = QGroupBox("🧠 МНОГОПОТОЧНОСТЬ")
        thread_layout = QFormLayout(thread_group)

        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(0, 64)
        self.thread_spin.setSpecialValueText("Авто (рекомендуется)")
        self.thread_spin.setToolTip("0 = автоматический выбор на основе CPU")
        thread_layout.addRow("Количество потоков:", self.thread_spin)

        self.buffer_spin = QSpinBox()
        self.buffer_spin.setRange(16, 4096)
        self.buffer_spin.setSuffix(" КБ")
        self.buffer_spin.setValue(64)
        self.buffer_spin.setToolTip("Размер буфера для операций ввода-вывода")
        thread_layout.addRow("Размер IO-буфера:", self.buffer_spin)

        perf_layout.addWidget(thread_group)

        gpu_group = QGroupBox("🎮 GPU И ХЕШИРОВАНИЕ")
        gpu_layout = QFormLayout(gpu_group)

        self.gpu_check = QCheckBox("Использовать GPU для ускорения")
        self.gpu_check.setToolTip("Требует наличия совместимой видеокарты NVIDIA/AMD")
        gpu_layout.addRow(self.gpu_check)

        self.hash_combo = QComboBox()
        self.hash_combo.addItem("xxhash (очень быстро)", "xxhash")
        self.hash_combo.addItem("md5 (быстро)", "md5")
        self.hash_combo.addItem("sha256 (надёжно)", "sha256")
        self.hash_combo.setToolTip("Алгоритм хеширования для поиска дубликатов")
        gpu_layout.addRow("Алгоритм хеширования:", self.hash_combo)

        perf_layout.addWidget(gpu_group)

        cache_group = QGroupBox("⚡ КЭШИРОВАНИЕ")
        cache_layout = QVBoxLayout(cache_group)

        self.enable_cache_check = QCheckBox("Включить кэширование результатов")
        self.enable_cache_check.setToolTip("Ускоряет повторное сканирование тех же папок")
        cache_layout.addWidget(self.enable_cache_check)

        cache_info = QLabel("💡 Кэш автоматически очищается при изменении файлов")
        cache_info.setStyleSheet("color:#a08050; font-size:10px; font-style:italic;")
        cache_layout.addWidget(cache_info)

        perf_layout.addWidget(cache_group)
        perf_layout.addStretch()
        tabs.addTab(perf_tab, "⚡ Производительность")

        # ---- Вкладка "Медиа" ----
        media_tab = QWidget()
        media_layout = QVBoxLayout(media_tab)
        media_layout.setSpacing(10)

        media_group = QGroupBox("📷 ОБРАБОТКА МЕДИАФАЙЛОВ")
        media_form = QFormLayout(media_group)

        self.rename_media_check = QCheckBox("Переименовывать медиафайлы по дате")
        self.rename_media_check.setToolTip("Формат: ГГГГ_ММ_ДД-ЧЧ_ММ_СС.расширение")
        media_form.addRow(self.rename_media_check)

        self.preserve_exif_check = QCheckBox("Сохранять EXIF-метаданные")
        self.preserve_exif_check.setToolTip("Сохранять информацию о камере, настройках съёмки")
        media_form.addRow(self.preserve_exif_check)

        media_layout.addWidget(media_group)

        media_info = QLabel(
            "💡 Поддерживаемые форматы:\n"
            "• Изображения: JPG, PNG, HEIC, RAW\n"
            "• Видео: MP4, AVI, MKV, MOV\n"
            "• Аудио: MP3, FLAC, WAV"
        )
        media_info.setStyleSheet("color:#a08050; font-size:10px;")
        media_info.setWordWrap(True)
        media_layout.addWidget(media_info)
        media_layout.addStretch()
        tabs.addTab(media_tab, "📷 Медиа")

        # ---- Кнопки внизу ----
        button_box = QDialogButtonBox()

        self.reset_button = QPushButton("🔄 Сбросить к заводским")
        self.reset_button.setStyleSheet("color:#e8a020; font-weight:bold;")
        self.reset_button.clicked.connect(self._reset_to_defaults)
        button_box.addButton(self.reset_button, QDialogButtonBox.ButtonRole.ActionRole)

        button_box.addButton(QDialogButtonBox.StandardButton.Ok)
        button_box.addButton(QDialogButtonBox.StandardButton.Cancel)

        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)

        layout.addWidget(button_box)

        # Подсказка внизу
        help_label = QLabel("💡 Нажмите F1 для получения справки по настройкам")
        help_label.setStyleSheet("color:#6a5030; font-size:9px; font-style:italic;")
        help_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(help_label)

    def _setup_validators(self):
        """Добавляет валидаторы для числовых полей."""
        self.excluded_ext_edit.textChanged.connect(self._validate_excluded_extensions)

    def _load_settings(self):
        s = self._current_settings
        self.keep_subfolders_check.setChecked(s.get("keep_subfolders", False))
        self.skip_system_check.setChecked(s.get("skip_system_files", False))
        self.recycle_bin_check.setChecked(s.get("use_recycle_bin", True))
        self.backup_check.setChecked(s.get("backup_before_processing", False))
        self.max_scan_depth_spin.setValue(s.get("max_scan_depth", 0))
        self.excluded_ext_edit.setText(s.get("excluded_extensions", ""))

        idx = self.strategy_combo.findData(s.get("conflict_strategy", "suffix"))
        if idx >= 0:
            self.strategy_combo.setCurrentIndex(idx)

        self.min_free_spin.setValue(s.get("min_free_space_mb", 100))
        self.confirm_large_check.setChecked(s.get("confirm_large_operations", True))
        self.large_threshold_spin.setValue(s.get("large_operation_threshold", 1000))

        self.enable_cache_check.setChecked(s.get("enable_cache", True))
        self.thread_spin.setValue(s.get("thread_count", 0))
        self.buffer_spin.setValue(s.get("io_buffer_size_kb", 64))
        self.gpu_check.setChecked(s.get("use_gpu", False))

        idx = self.hash_combo.findData(s.get("hash_algorithm", "xxhash"))
        if idx >= 0:
            self.hash_combo.setCurrentIndex(idx)

        self.rename_media_check.setChecked(s.get("rename_media", True))
        self.preserve_exif_check.setChecked(s.get("preserve_exif", True))

    def get_settings(self) -> Dict[str, Any]:
        """Возвращает словарь с настройками из диалога."""
        return {
            # Основные
            "keep_subfolders": self.keep_subfolders_check.isChecked(),
            "skip_system_files": self.skip_system_check.isChecked(),
            "use_recycle_bin": self.recycle_bin_check.isChecked(),
            "backup_before_processing": self.backup_check.isChecked(),
            "max_scan_depth": self.max_scan_depth_spin.value(),
            "excluded_extensions": self.excluded_ext_edit.text().strip(),
            "confirm_large_operations": self.confirm_large_check.isChecked(),
            "large_operation_threshold": self.large_threshold_spin.value(),

            # Конфликты
            "conflict_strategy": self.strategy_combo.currentData(),
            "min_free_space_mb": self.min_free_spin.value(),

            # Производительность
            "enable_cache": self.enable_cache_check.isChecked(),
            "thread_count": self.thread_spin.value(),
            "io_buffer_size_kb": self.buffer_spin.value(),
            "use_gpu": self.gpu_check.isChecked(),
            "hash_algorithm": self.hash_combo.currentData(),

            # Медиа
            "rename_media": self.rename_media_check.isChecked(),
            "preserve_exif": self.preserve_exif_check.isChecked(),
        }

    def _validate_excluded_extensions(self, text: str) -> bool:
        """Проверяет, что строка содержит корректные расширения через пробел."""
        if not text.strip():
            self.excluded_ext_edit.setStyleSheet("")
            return True

        parts = text.strip().split()
        valid = True
        for part in parts:
            if not part.startswith('.'):
                valid = False
                break
            if ' ' in part or '\t' in part:
                valid = False
                break

        if valid:
            self.excluded_ext_edit.setStyleSheet("")
        else:
            self.excluded_ext_edit.setStyleSheet("border:1px solid #e83010; background:#2a0808;")

        return valid

    def _reset_to_defaults(self):
        """Сбрасывает настройки к заводским."""
        reply = QMessageBox.question(
            self,
            "🔄 Сброс настроек",
            "Вы уверены, что хотите сбросить все настройки к значениям по умолчанию?\n\n"
            "Это действие затронет все вкладки.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._current_settings = self._default_settings_copy.copy()
            self._load_settings()
            QMessageBox.information(
                self,
                "✅ Сброс выполнен",
                "Настройки восстановлены к заводским значениям"
            )

    def accept(self):
        # Валидация поля excluded_extensions
        exts = self.excluded_ext_edit.text().strip()
        if exts and not self._validate_excluded_extensions(exts):
            QMessageBox.warning(
                self,
                "⚠️ Некорректный ввод",
                "Расширения должны начинаться с точки и разделяться пробелами.\n\n"
                "Пример: .tmp .log .bak"
            )
            return

        # Предупреждение о больших операциях
        if self.confirm_large_check.isChecked() and self.large_threshold_spin.value() < 100:
            reply = QMessageBox.warning(
                self,
                "⚠️ Низкий порог",
                "Порог подтверждения менее 100 файлов может быть неудобным.\n\n"
                "Продолжить?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.settings_applied.emit(self.get_settings())
        super().accept()