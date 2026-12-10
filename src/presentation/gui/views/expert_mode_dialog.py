# -*- coding: utf-8 -*-
"""
Модуль: expert_mode_dialog.py
Слой: presentation.gui.views
Назначение: Диалог «Мастерская механика» (Экспертный режим) для расширенных
           настроек сортировки, аппаратной автоадаптации под ПК и подсветки
           рекомендуемых параметров.
Зависимости: PyQt6, typing, hardware_provider
"""
from typing import Any, Dict, Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QScrollArea, QSizePolicy, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from src.infrastructure.hardware.hardware_provider import (
    HardwareInfo, build_recommended_expert_settings,
    collect_hardware_info, recommend_settings,
)
from src.shared.constants.categories import (
    ALL_KNOWN_EXTENSIONS, CATEGORIES, get_supported_formats_summary,
    parse_custom_extension_rules,
)
from src.presentation.gui.views.steampunk_dialog_widgets import (
    HardwareBannerCard, STEAMPUNK_DIALOG_QSS, SteampunkDialogHeader,
    make_rec_badge, set_recommended_highlight, update_rec_badge,
)
from src.presentation.gui.widgets.steam_button import SteamButton


class ExpertModeDialog(QDialog):
    """Диалог экспертного режима с расширенными настройками и автоподстройкой под ПК."""

    settings_applied = pyqtSignal(dict)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        current_settings: Optional[Dict[str, Any]] = None,
        hw_info: Optional[HardwareInfo] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("⚙️ ЭКСПЕРТНЫЙ РЕЖИМ — РАСШИРЕННЫЕ НАСТРОЙКИ")
        self.setMinimumSize(920, 700)
        self.setStyleSheet(STEAMPUNK_DIALOG_QSS)

        self._current_settings = dict(current_settings) if current_settings is not None else self._default_settings()
        self._default_settings_copy = self._default_settings()
        self._hw_info = self._resolve_hw_info(hw_info)
        self._recommendations = recommend_settings(self._hw_info)
        self._recommended_settings = build_recommended_expert_settings(self._hw_info, self._recommendations)

        self._setup_ui()
        self._load_settings()
        self._setup_validators()
        self._connect_recommendation_signals()
        self._update_recommendation_highlights()

    @staticmethod
    def _resolve_hw_info(hw_info: Optional[HardwareInfo]) -> HardwareInfo:
        if hw_info is not None:
            return hw_info
        try:
            return collect_hardware_info()
        except Exception:
            return HardwareInfo()

    @staticmethod
    def _default_settings() -> Dict[str, Any]:
        from dataclasses import asdict
        from src.infrastructure.config.app_settings import SettingsData
        return asdict(SettingsData())

    @staticmethod
    def _wrap_scroll(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return scroll

    @staticmethod
    def _with_badge(control: QWidget, badge: QLabel) -> QWidget:
        row = QWidget()
        row.setStyleSheet("background: transparent;")
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(10)
        control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        badge.setMinimumWidth(148)
        hl.addWidget(control, 1)
        hl.addWidget(badge)
        return row

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 12, 14, 12)

        tier = str(self._recommendations.get("tier_title", "СТАНДАРТ"))
        self.header = SteampunkDialogHeader(
            "МАСТЕРСКАЯ МЕХАНИКА · КАЛИБРОВКА УЗЛОВ",
            "Расширенные настройки паровой машины с подсветкой оптимума под ваш ПК",
            icon_key="wrench",
        )
        self.header_tier_badge = make_rec_badge(f"★ {tier.split('·')[0].strip()}", matched=False)
        self.header.right_layout.addWidget(self.header_tier_badge)
        layout.addWidget(self.header)

        tabs = QTabWidget()
        self.tab_widget = tabs
        tabs.setDocumentMode(True)
        layout.addWidget(tabs, 1)

        # ---- Вкладка "Основные" ----
        tabs.addTab(self._wrap_scroll(self._build_main_tab()), "📋 Основные")
        # ---- Вкладка "Производительность" ----
        tabs.addTab(self._wrap_scroll(self._build_perf_tab()), "⚡ Производительность")
        # ---- Вкладка "Медиа и форматы" ----
        tabs.addTab(self._wrap_scroll(self._build_media_tab()), "📷 Медиа и форматы")

        # Статусная строка + кнопки действий
        self.action_status_label = QLabel("")
        self.action_status_label.setStyleSheet(
            "color: #d6ba84; font-family: Georgia; font-size: 10px; font-style: italic;"
        )
        layout.addWidget(self.action_status_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.auto_tune_button = SteamButton("Автонастройка под ПК", SteamButton.TEAL, "bolt", 36)
        self.auto_tune_button.setToolTip("Выставить все оптимальные параметры под процессор, диски и GPU этого ПК")
        self.auto_tune_button.clicked.connect(self.apply_recommended_settings)
        btn_row.addWidget(self.auto_tune_button)

        self.reset_button = SteamButton("Сбросить к заводским", SteamButton.ORANGE, "reset", 36)
        self.reset_button.setToolTip("Восстановить исходные заводские параметры")
        self.reset_button.clicked.connect(self._reset_to_defaults)
        btn_row.addWidget(self.reset_button)

        btn_row.addStretch()

        self.apply_button = SteamButton("Применить", SteamButton.GREEN, "check", 36)
        self.apply_button.setDefault(True)
        self.apply_button.clicked.connect(self.accept)
        btn_row.addWidget(self.apply_button)

        self.cancel_button = SteamButton("Отмена", SteamButton.DARK, "stop", 36)
        self.cancel_button.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_button)

        layout.addLayout(btn_row)

        help_label = QLabel("💡 Нажмите F1 для справки по параметрам мастерской")
        help_label.setStyleSheet("color:#7c5e36; font-size:9px; font-style:italic;")
        help_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(help_label)

    def _build_main_tab(self) -> QWidget:
        main_tab = QWidget()
        main_layout = QVBoxLayout(main_tab)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(6, 6, 6, 6)

        # Группа "Обработка файлов" — просторная 2-колоночная сетка
        file_group = QGroupBox("📁 ОБРАБОТКА ФАЙЛОВ")
        file_grid = QGridLayout(file_group)
        file_grid.setVerticalSpacing(10)
        file_grid.setHorizontalSpacing(22)
        file_grid.setContentsMargins(14, 14, 14, 12)

        self.keep_subfolders_check = QCheckBox("Сохранять структуру исходных подпапок")
        self.keep_subfolders_check.setToolTip("Файлы будут размещены с сохранением относительных путей")
        self.skip_system_check = QCheckBox("Пропускать системные и скрытые файлы")
        self.skip_system_check.setToolTip("Файлы с атрибутами Hidden и System будут пропущены")
        self.recycle_bin_check = QCheckBox("Использовать корзину для дубликатов")
        self.recycle_bin_check.setToolTip("Дубликаты будут перемещены в корзину, а не удалены навсегда")
        self.backup_check = QCheckBox("Создавать резервные копии перед работой")
        self.backup_check.setToolTip("Важные файлы будут скопированы перед перемещением")
        self.backup_dupes_check = QCheckBox("Резервировать дубликаты перед удалением")
        self.backup_dupes_check.setToolTip("Копировать удаляемые дубликаты в _BACKUP_DUPES")
        self.save_locations_check = QCheckBox("Сохранять карту путей (_original_locations)")
        self.save_locations_check.setToolTip("Сохраняет JSON/CSV-файл соответствия исходных и новых путей")
        self.skip_locked_check = QCheckBox("Пропускать занятые файлы (без остановки)")
        self.skip_locked_check.setToolTip("Файлы, занятые другими программами, будут пропущены")
        self.auto_shorten_check = QCheckBox("Автоматически укорачивать длинные пути")
        self.auto_shorten_check.setToolTip("Безопасно сокращать имя файла при превышении max_path_length")
        self.preview_mode_check = QCheckBox("Пробный прогон (без переноса и удаления)")
        self.preview_mode_check.setToolTip("Симуляция операций без изменения файлов на диске")
        self.read_only_check = QCheckBox("Режим «Только чтение» (без изменений)")
        self.read_only_check.setToolTip("Полный запрет любых изменений файловой системы")

        left_checks = (
            self.keep_subfolders_check, self.recycle_bin_check, self.backup_dupes_check,
            self.skip_locked_check, self.preview_mode_check,
        )
        right_checks = (
            self.skip_system_check, self.backup_check, self.save_locations_check,
            self.auto_shorten_check, self.read_only_check,
        )
        for row_idx, (lc, rc) in enumerate(zip(left_checks, right_checks)):
            file_grid.addWidget(lc, row_idx, 0)
            file_grid.addWidget(rc, row_idx, 1)
        main_layout.addWidget(file_group)

        # Группа "Исключения"
        exclude_group = QGroupBox("🚫 ИСКЛЮЧЕНИЯ И ОГРАНИЧЕНИЯ")
        exclude_layout = QFormLayout(exclude_group)
        exclude_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        exclude_layout.setVerticalSpacing(8)
        exclude_layout.setHorizontalSpacing(14)

        self.max_scan_depth_spin = QSpinBox()
        self.max_scan_depth_spin.setRange(0, 999)
        self.max_scan_depth_spin.setSpecialValueText("Без ограничений")
        self.max_scan_depth_spin.setSuffix(" уровней")
        self.max_scan_depth_spin.setToolTip("Максимальная глубина вложенности при сканировании")
        exclude_layout.addRow("Макс. глубина сканирования:", self.max_scan_depth_spin)

        self.excluded_ext_edit = QLineEdit()
        self.excluded_ext_edit.setPlaceholderText("например: .tmp .log .bak .cache")
        self.excluded_ext_edit.setToolTip("Расширения файлов, которые будут пропущены (через пробел)")
        exclude_layout.addRow("Исключить расширения:", self.excluded_ext_edit)

        self.max_file_size_spin = QSpinBox()
        self.max_file_size_spin.setRange(0, 100000)
        self.max_file_size_spin.setSpecialValueText("Без ограничений")
        self.max_file_size_spin.setSuffix(" МБ")
        self.max_file_size_spin.setToolTip("Пропускать файлы крупнее указанного порога (0 = без ограничений)")
        exclude_layout.addRow("Макс. размер файла:", self.max_file_size_spin)

        self.max_path_spin = QSpinBox()
        self.max_path_spin.setRange(80, 4096)
        self.max_path_spin.setValue(260)
        self.max_path_spin.setSuffix(" симв.")
        self.max_path_spin.setToolTip("Порог длины пути для автоматического укорачивания имени")
        exclude_layout.addRow("Макс. длина пути:", self.max_path_spin)

        self.backup_folder_edit = QLineEdit()
        self.backup_folder_edit.setPlaceholderText("По умолчанию: <назначение>/_BACKUP")
        self.backup_folder_edit.setToolTip("Необязательная папка для резервных копий")
        exclude_layout.addRow("Папка резервных копий:", self.backup_folder_edit)
        main_layout.addWidget(exclude_group)

        # Группа "Разрешение конфликтов"
        conflict_group = QGroupBox("⚡ РАЗРЕШЕНИЕ КОНФЛИКТОВ И ЗАПАС МЕСТА")
        conflict_layout = QFormLayout(conflict_group)
        conflict_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        conflict_layout.setVerticalSpacing(8)
        conflict_layout.setHorizontalSpacing(14)

        self.strategy_combo = QComboBox()
        self.strategy_combo.addItem("Суффикс (1), (2)...", "suffix")
        self.strategy_combo.addItem("Перезапись существующих", "overwrite")
        self.strategy_combo.addItem("Пропуск существующих", "skip")
        self.strategy_combo.setToolTip("Действие при обнаружении файла с таким же именем")
        conflict_layout.addRow("Стратегия совпадений:", self.strategy_combo)

        self.min_free_spin = QSpinBox()
        self.min_free_spin.setRange(0, 100000)
        self.min_free_spin.setSuffix(" МБ")
        self.min_free_spin.setSpecialValueText("Не проверять")
        self.min_free_spin.setToolTip("Минимальное свободное место на целевом диске")
        self.min_free_rec_badge = make_rec_badge()
        conflict_layout.addRow("Минимум свободного места:", self._with_badge(self.min_free_spin, self.min_free_rec_badge))

        self.confirm_large_check = QCheckBox("Подтверждать крупные операции более:")
        self.confirm_large_check.setToolTip("Требовать подтверждение для больших операций")
        self.large_threshold_spin = QSpinBox()
        self.large_threshold_spin.setRange(100, 100000)
        self.large_threshold_spin.setSuffix(" файлов")
        self.large_threshold_spin.setValue(1000)
        self.large_threshold_spin.setToolTip("Порог количества файлов для подтверждения")
        self.confirm_large_check.toggled.connect(self.large_threshold_spin.setEnabled)
        conflict_layout.addRow(self.confirm_large_check, self.large_threshold_spin)

        main_layout.addWidget(conflict_group)
        main_layout.addStretch()
        return main_tab

    def _build_perf_tab(self) -> QWidget:
        perf_tab = QWidget()
        perf_layout = QVBoxLayout(perf_tab)
        perf_layout.setSpacing(10)
        perf_layout.setContentsMargins(6, 6, 6, 6)

        self.hw_banner = HardwareBannerCard()
        perf_layout.addWidget(self.hw_banner)

        auto_group = QGroupBox("🤖 АДАПТАЦИЯ ПОД ЖЕЛЕЗО ПК")
        auto_layout = QVBoxLayout(auto_group)
        self.auto_tune_check = QCheckBox(
            "⚡ Автоматически подстраивать производительность под этот ПК при запуске"
        )
        self.auto_tune_check.setToolTip(
            "При наличии мощного CPU, SSD/NVMe и GPU программа сама включит ускорение и оптимальные потоки"
        )
        auto_layout.addWidget(self.auto_tune_check)
        perf_layout.addWidget(auto_group)

        thread_group = QGroupBox("🧠 МНОГОПОТОЧНОСТЬ И БУФЕР")
        thread_layout = QFormLayout(thread_group)
        thread_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        thread_layout.setVerticalSpacing(8)
        thread_layout.setHorizontalSpacing(14)

        self.thread_spin = QSpinBox()
        self.thread_spin.setRange(0, 64)
        self.thread_spin.setSpecialValueText("Авто (по диску и CPU)")
        self.thread_spin.setToolTip("0 = автоматический выбор на основе CPU и типа накопителя")
        self.thread_rec_badge = make_rec_badge()
        thread_layout.addRow("Количество потоков:", self._with_badge(self.thread_spin, self.thread_rec_badge))

        self.buffer_spin = QSpinBox()
        self.buffer_spin.setRange(16, 4096)
        self.buffer_spin.setSuffix(" КБ")
        self.buffer_spin.setValue(64)
        self.buffer_spin.setToolTip("Размер буфера для операций ввода-вывода")
        self.buffer_rec_badge = make_rec_badge()
        thread_layout.addRow("Размер IO-буфера:", self._with_badge(self.buffer_spin, self.buffer_rec_badge))
        perf_layout.addWidget(thread_group)

        gpu_group = QGroupBox("🎮 GPU И СВЕРКА ДУБЛИКАТОВ")
        gpu_layout = QFormLayout(gpu_group)
        gpu_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        gpu_layout.setVerticalSpacing(8)
        gpu_layout.setHorizontalSpacing(14)

        self.gpu_check = QCheckBox("Использовать GPU для ускорения")
        self.gpu_check.setToolTip("Ускоряет вычисление контрольных сумм при наличии совместимой видеокарты")
        self.gpu_rec_badge = make_rec_badge()
        gpu_layout.addRow("Аппаратное ускорение:", self._with_badge(self.gpu_check, self.gpu_rec_badge))

        self.hash_combo = QComboBox()
        self.hash_combo.addItem("xxhash (очень быстро)", "xxhash")
        self.hash_combo.addItem("md5 (быстро)", "md5")
        self.hash_combo.addItem("sha256 (надёжно)", "sha256")
        self.hash_combo.setToolTip("Алгоритм хеширования для поиска дубликатов")
        self.hash_rec_badge = make_rec_badge()
        gpu_layout.addRow("Алгоритм хеширования:", self._with_badge(self.hash_combo, self.hash_rec_badge))
        perf_layout.addWidget(gpu_group)

        cache_group = QGroupBox("⚡ КЭШИРОВАНИЕ")
        cache_layout = QVBoxLayout(cache_group)
        self.enable_cache_check = QCheckBox("Включить кэширование результатов")
        self.enable_cache_check.setToolTip("Ускоряет повторное сканирование тех же папок")
        self.cache_rec_badge = make_rec_badge()
        cache_layout.addWidget(self._with_badge(self.enable_cache_check, self.cache_rec_badge))

        cache_info = QLabel("💡 Кэш автоматически очищается при изменении файлов")
        cache_info.setStyleSheet("color:#a08050; font-size:10px; font-style:italic;")
        cache_layout.addWidget(cache_info)
        perf_layout.addWidget(cache_group)

        ui_group = QGroupBox("🎨 ИНТЕРФЕЙС И ТРЕЙ")
        ui_layout = QVBoxLayout(ui_group)

        self.enable_animations_check = QCheckBox("Включить анимации механизмов (паровоз, шестерни, лампы)")
        self.enable_animations_check.setToolTip("Отключение снижает нагрузку на слабых ноутбуках")
        self.anim_rec_badge = make_rec_badge()
        ui_layout.addWidget(self._with_badge(self.enable_animations_check, self.anim_rec_badge))

        self.sound_notifications_check = QCheckBox("Звуковые уведомления о завершении операций и ошибках")
        self.sound_notifications_check.setToolTip("Воспроизводить короткий системный сигнал по окончании работы")
        ui_layout.addWidget(self.sound_notifications_check)

        self.minimize_to_tray_check = QCheckBox("Сворачивать в системный трей")
        self.minimize_to_tray_check.setToolTip("При сворачивании окно скрывается в значок в трее")
        ui_layout.addWidget(self.minimize_to_tray_check)

        self.close_to_tray_check = QCheckBox("Сворачивать в трей вместо закрытия")
        self.close_to_tray_check.setToolTip("Кнопка закрытия окна сворачивает приложение в системный трей")
        ui_layout.addWidget(self.close_to_tray_check)

        perf_layout.addWidget(ui_group)
        perf_layout.addStretch()
        return perf_tab

    def _build_media_tab(self) -> QWidget:
        media_tab = QWidget()
        media_layout = QVBoxLayout(media_tab)
        media_layout.setSpacing(12)
        media_layout.setContentsMargins(6, 6, 6, 6)

        media_group = QGroupBox("📷 ОБРАБОТКА МЕДИАФАЙЛОВ")
        media_form = QVBoxLayout(media_group)
        media_form.setSpacing(8)

        self.rename_media_check = QCheckBox("Переименовывать медиафайлы по дате съёмки")
        self.rename_media_check.setToolTip("Формат: ГГГГ_ММ_ДД-ЧЧ_ММ_СС.расширение")
        media_form.addWidget(self.rename_media_check)

        self.preserve_exif_check = QCheckBox("Сохранять EXIF-метаданные")
        self.preserve_exif_check.setToolTip("Сохранять информацию о камере, настройках съёмки")
        media_form.addWidget(self.preserve_exif_check)
        media_layout.addWidget(media_group)

        formats_safety_group = QGroupBox("🛡 ЗАЩИТА И РАСПОЗНАВАНИЕ РЕДКИХ ФОРМАТОВ")
        safety_layout = QVBoxLayout(formats_safety_group)
        safety_layout.setSpacing(8)

        self.protect_unknown_dedup_check = QCheckBox(
            "Защищать неизвестные и редкие форматы от удаления при дедупликации"
        )
        self.protect_unknown_dedup_check.setToolTip(
            "Файлы редких/неизвестных расширений никогда не будут удалены при очистке дубликатов"
        )
        safety_layout.addWidget(self.protect_unknown_dedup_check)

        self.group_unknown_ext_check = QCheckBox(
            "Раскладывать неизвестные форматы по подпапкам их расширений (По_расширению)"
        )
        self.group_unknown_ext_check.setToolTip(
            "Вместо одной общей папки файлы «Прочее» аккуратно группируются по типу расширения"
        )
        safety_layout.addWidget(self.group_unknown_ext_check)

        self.deep_signature_check = QCheckBox(
            "Глубокое определение неизвестных файлов по сигнатуре (magic bytes)"
        )
        self.deep_signature_check.setToolTip(
            "Распознаёт формат по внутреннему заголовку файла, даже если расширение потеряно"
        )
        safety_layout.addWidget(self.deep_signature_check)

        rules_form = QFormLayout()
        rules_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.custom_rules_edit = QLineEdit()
        self.custom_rules_edit.setPlaceholderText(".xyz=Документы; .myraw=Фото и Видео")
        self.custom_rules_edit.setToolTip(
            "Свои правила формата расширение=Категория через ';' или пробел.\n"
            "Доступные категории: " + ", ".join(c for c in CATEGORIES if c != "Прочее")
        )
        rules_form.addRow("Свои правила форматов:", self.custom_rules_edit)
        safety_layout.addLayout(rules_form)
        media_layout.addWidget(formats_safety_group)

        formats_group = QGroupBox(f"🎞 КАТАЛОГ ПОДДЕРЖИВАЕМЫХ ФОРМАТОВ ({len(ALL_KNOWN_EXTENSIONS)}+ РАСШИРЕНИЙ)")
        fmt_layout = QVBoxLayout(formats_group)
        lines = [
            f"• <b>{cat}</b> ({cnt} форм.): {examples}"
            for cat, cnt, examples in get_supported_formats_summary()
        ]
        media_info = QLabel("<br>".join(lines))
        media_info.setTextFormat(Qt.TextFormat.RichText)
        media_info.setStyleSheet("color:#d6ba84; font-size:10px; line-height:1.45; background:transparent;")
        media_info.setWordWrap(True)
        fmt_layout.addWidget(media_info)
        media_layout.addWidget(formats_group)
        media_layout.addStretch()
        return media_tab

    def _setup_validators(self) -> None:
        self.excluded_ext_edit.textChanged.connect(self._validate_excluded_extensions)
        self.custom_rules_edit.textChanged.connect(self._validate_custom_rules)

    def _connect_recommendation_signals(self) -> None:
        self.thread_spin.valueChanged.connect(lambda _v: self._update_recommendation_highlights())
        self.buffer_spin.valueChanged.connect(lambda _v: self._update_recommendation_highlights())
        self.min_free_spin.valueChanged.connect(lambda _v: self._update_recommendation_highlights())
        self.gpu_check.toggled.connect(lambda _v: self._update_recommendation_highlights())
        self.hash_combo.currentIndexChanged.connect(lambda _v: self._update_recommendation_highlights())
        self.enable_cache_check.toggled.connect(lambda _v: self._update_recommendation_highlights())
        self.enable_animations_check.toggled.connect(lambda _v: self._update_recommendation_highlights())

    def _update_recommendation_highlights(self) -> None:
        r = self._recommended_settings
        rec_threads = int(r["thread_count"])
        rec_buf = int(r["io_buffer_size_kb"])
        rec_gpu = bool(r["use_gpu"])
        rec_hash = str(r["hash_algorithm"])
        rec_cache = bool(r["enable_cache"])
        rec_anim = bool(r["enable_animations"])
        rec_free = int(r["min_free_space_mb"])

        m_threads = self.thread_spin.value() in (0, rec_threads)
        m_buf = self.buffer_spin.value() == rec_buf
        m_gpu = self.gpu_check.isChecked() == rec_gpu
        m_hash = str(self.hash_combo.currentData()) == rec_hash
        m_cache = self.enable_cache_check.isChecked() == rec_cache
        m_anim = self.enable_animations_check.isChecked() == rec_anim
        m_free = self.min_free_spin.value() == rec_free

        pairs = (
            (self.thread_spin, self.thread_rec_badge, m_threads, f"★ Рек: {rec_threads} пот.", f"✓ Оптимум ({rec_threads})"),
            (self.buffer_spin, self.buffer_rec_badge, m_buf, f"★ Рек: {rec_buf} КБ", f"✓ Оптимум ({rec_buf} КБ)"),
            (self.gpu_check, self.gpu_rec_badge, m_gpu, f"★ Рек: {'ВКЛ (GPU)' if rec_gpu else 'ВЫКЛ'}", f"✓ Оптимум ({'GPU Вкл' if rec_gpu else 'CPU'})"),
            (self.hash_combo, self.hash_rec_badge, m_hash, f"★ Рек: {rec_hash.upper()}", f"✓ Оптимум ({rec_hash.upper()})"),
            (self.enable_cache_check, self.cache_rec_badge, m_cache, f"★ Рек: {'ВКЛ' if rec_cache else 'ВЫКЛ'}", "✓ Оптимум"),
            (self.enable_animations_check, self.anim_rec_badge, m_anim, f"★ Рек: {'ВКЛ' if rec_anim else 'ВЫКЛ'}", "✓ Оптимум"),
            (self.min_free_spin, self.min_free_rec_badge, m_free, f"★ Рек: {rec_free} МБ", f"✓ Оптимум ({rec_free} МБ)"),
        )
        matched = 0
        for widget, badge, is_match, hint_txt, ok_txt in pairs:
            if is_match:
                matched += 1
            update_rec_badge(badge, ok_txt if is_match else hint_txt, is_match)
            set_recommended_highlight(widget, is_match)

        self.hw_banner.update_profile(self._hw_info, self._recommendations, matched_count=matched, total_count=len(pairs))
        if matched == len(pairs):
            update_rec_badge(self.header_tier_badge, "✓ Оптимизировано под ПК", True)
        else:
            tier_short = str(self._recommendations.get("tier_title", "ПК")).split("·")[0].strip()
            update_rec_badge(self.header_tier_badge, f"★ {tier_short} · улучшений: {len(pairs) - matched}", False)

    def apply_recommended_settings(self) -> Dict[str, Any]:
        """Выставляет на форме оптимальные настройки под обнаруженное оборудование ПК."""
        r = self._recommended_settings
        self.thread_spin.setValue(int(r["thread_count"]))
        self.buffer_spin.setValue(int(r["io_buffer_size_kb"]))
        self.gpu_check.setChecked(bool(r["use_gpu"]))
        idx = self.hash_combo.findData(r["hash_algorithm"])
        if idx >= 0:
            self.hash_combo.setCurrentIndex(idx)
        self.enable_cache_check.setChecked(bool(r["enable_cache"]))
        self.enable_animations_check.setChecked(bool(r["enable_animations"]))
        self.min_free_spin.setValue(int(r["min_free_space_mb"]))
        self.auto_tune_check.setChecked(True)
        self._update_recommendation_highlights()
        self.action_status_label.setText(
            "⚡ Оптимальные параметры под ваш ПК выставлены — нажмите «Применить» для сохранения."
        )
        self.action_status_label.setStyleSheet(
            "color: #9af878; font-family: Georgia; font-size: 10px; font-weight: bold;"
        )
        return self.get_settings()

    def _load_settings(self) -> None:
        s = self._current_settings
        self.keep_subfolders_check.setChecked(s.get("keep_subfolders", False))
        self.skip_system_check.setChecked(s.get("skip_system_files", False))
        self.skip_locked_check.setChecked(s.get("skip_locked_files", False))
        self.auto_shorten_check.setChecked(s.get("auto_shorten_long_paths", True))
        self.recycle_bin_check.setChecked(s.get("use_recycle_bin", True))
        self.backup_check.setChecked(s.get("backup_before_processing", False))
        self.backup_dupes_check.setChecked(s.get("backup_before_duplicate_removal", False))
        self.save_locations_check.setChecked(s.get("save_original_locations", True))
        self.backup_folder_edit.setText(str(s.get("backup_folder", "") or ""))
        self.max_file_size_spin.setValue(int(s.get("max_file_size_mb", 0) or 0))
        self.max_path_spin.setValue(int(s.get("max_path_length", 260) or 260))
        self.preview_mode_check.setChecked(s.get("preview_mode", False))
        self.read_only_check.setChecked(s.get("read_only_mode", False))
        self.max_scan_depth_spin.setValue(s.get("max_scan_depth", 0))
        self.excluded_ext_edit.setText(s.get("excluded_extensions", ""))

        idx = self.strategy_combo.findData(s.get("conflict_strategy", "suffix"))
        if idx >= 0:
            self.strategy_combo.setCurrentIndex(idx)

        self.min_free_spin.setValue(s.get("min_free_space_mb", 100))
        confirm_large = bool(s.get("confirm_large_operations", True))
        self.confirm_large_check.setChecked(confirm_large)
        self.large_threshold_spin.setEnabled(confirm_large)
        self.large_threshold_spin.setValue(s.get("large_operation_threshold", 1000))

        self.auto_tune_check.setChecked(bool(s.get("auto_hardware_tuning", True)))
        self.enable_cache_check.setChecked(s.get("enable_cache", True))
        self.thread_spin.setValue(s.get("thread_count", 0))
        self.buffer_spin.setValue(s.get("io_buffer_size_kb", 64))
        self.gpu_check.setChecked(s.get("use_gpu", False))

        idx = self.hash_combo.findData(s.get("hash_algorithm", "xxhash"))
        if idx >= 0:
            self.hash_combo.setCurrentIndex(idx)

        self.enable_animations_check.setChecked(s.get("enable_animations", True))
        self.sound_notifications_check.setChecked(s.get("sound_notifications", False))
        self.minimize_to_tray_check.setChecked(s.get("minimize_to_tray", False))
        self.close_to_tray_check.setChecked(s.get("close_to_tray", False))

        self.rename_media_check.setChecked(s.get("rename_media", True))
        self.preserve_exif_check.setChecked(s.get("preserve_exif", True))
        self.protect_unknown_dedup_check.setChecked(bool(s.get("protect_unknown_from_dedup", True)))
        self.group_unknown_ext_check.setChecked(bool(s.get("group_unknown_by_extension", True)))
        self.deep_signature_check.setChecked(bool(s.get("deep_signature_detection", True)))
        self.custom_rules_edit.setText(str(s.get("custom_extension_rules", "") or ""))

    def get_settings(self) -> Dict[str, Any]:
        """Возвращает словарь с настройками из диалога."""
        return {
            "keep_subfolders": self.keep_subfolders_check.isChecked(),
            "skip_system_files": self.skip_system_check.isChecked(),
            "skip_locked_files": self.skip_locked_check.isChecked(),
            "auto_shorten_long_paths": self.auto_shorten_check.isChecked(),
            "use_recycle_bin": self.recycle_bin_check.isChecked(),
            "backup_before_processing": self.backup_check.isChecked(),
            "backup_before_duplicate_removal": self.backup_dupes_check.isChecked(),
            "backup_folder": self.backup_folder_edit.text().strip(),
            "save_original_locations": self.save_locations_check.isChecked(),
            "max_file_size_mb": self.max_file_size_spin.value(),
            "max_path_length": self.max_path_spin.value(),
            "preview_mode": self.preview_mode_check.isChecked(),
            "read_only_mode": self.read_only_check.isChecked(),
            "max_scan_depth": self.max_scan_depth_spin.value(),
            "excluded_extensions": self.excluded_ext_edit.text().strip(),
            "confirm_large_operations": self.confirm_large_check.isChecked(),
            "large_operation_threshold": self.large_threshold_spin.value(),
            "conflict_strategy": self.strategy_combo.currentData(),
            "min_free_space_mb": self.min_free_spin.value(),
            "auto_hardware_tuning": self.auto_tune_check.isChecked(),
            "enable_cache": self.enable_cache_check.isChecked(),
            "thread_count": self.thread_spin.value(),
            "io_buffer_size_kb": self.buffer_spin.value(),
            "use_gpu": self.gpu_check.isChecked(),
            "hash_algorithm": self.hash_combo.currentData(),
            "enable_animations": self.enable_animations_check.isChecked(),
            "sound_notifications": self.sound_notifications_check.isChecked(),
            "minimize_to_tray": self.minimize_to_tray_check.isChecked(),
            "close_to_tray": self.close_to_tray_check.isChecked(),
            "rename_media": self.rename_media_check.isChecked(),
            "preserve_exif": self.preserve_exif_check.isChecked(),
            "protect_unknown_from_dedup": self.protect_unknown_dedup_check.isChecked(),
            "group_unknown_by_extension": self.group_unknown_ext_check.isChecked(),
            "deep_signature_detection": self.deep_signature_check.isChecked(),
            "custom_extension_rules": self.custom_rules_edit.text().strip(),
        }

    def _validate_excluded_extensions(self, text: str) -> bool:
        """Проверяет, что строка содержит корректные расширения через пробел."""
        if not text.strip():
            self.excluded_ext_edit.setStyleSheet("")
            return True

        parts = text.strip().split()
        valid = all(part.startswith('.') and ' ' not in part and '\t' not in part for part in parts)
        if valid:
            self.excluded_ext_edit.setStyleSheet("")
        else:
            self.excluded_ext_edit.setStyleSheet("border:1px solid #e83010; background:#2a0808;")
        return valid

    def _validate_custom_rules(self, text: str) -> bool:
        """Проверяет синтаксис пользовательских правил '<расширение>=<Категория>'."""
        raw = text.strip()
        if not raw:
            self.custom_rules_edit.setStyleSheet("")
            return True
        parsed = parse_custom_extension_rules(raw)
        valid = bool(parsed) and raw.count("=") == len(parsed)
        self.custom_rules_edit.setStyleSheet(
            "" if valid else "border:1px solid #e83010; background:#2a0808;"
        )
        return valid

    def _reset_to_defaults(self) -> None:
        """Сбрасывает настройки к заводским."""
        reply = QMessageBox.question(
            self,
            "🔄 Сброс настроек",
            "Вы уверены, что хотите сбросить все настройки к значениям по умолчанию?\n\n"
            "Это действие затронет все вкладки.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._current_settings = self._default_settings_copy.copy()
            self._load_settings()
            self._update_recommendation_highlights()
            self.action_status_label.setText(
                "↺ Восстановлены заводские значения — вы можете нажать «Автонастройка под ПК» или «Применить»."
            )
            self.action_status_label.setStyleSheet(
                "color: #ffd660; font-family: Georgia; font-size: 10px; font-style: italic;"
            )
            QMessageBox.information(
                self,
                "✅ Сброс выполнен",
                "Настройки восстановлены к заводским значениям",
            )

    def accept(self) -> None:
        exts = self.excluded_ext_edit.text().strip()
        if exts and not self._validate_excluded_extensions(exts):
            QMessageBox.warning(
                self,
                "⚠️ Некорректный ввод",
                "Расширения должны начинаться с точки и разделяться пробелами.\n\n"
                "Пример: .tmp .log .bak",
            )
            return

        rules = self.custom_rules_edit.text().strip()
        if rules and not self._validate_custom_rules(rules):
            QMessageBox.warning(
                self,
                "⚠️ Некорректные правила форматов",
                "Формат правил: .расширение=Категория через ';' или пробел.\n\n"
                "Пример: .xyz=Документы; .myraw=Фото и Видео",
            )
            return

        if self.confirm_large_check.isChecked() and self.large_threshold_spin.value() < 100:
            reply = QMessageBox.warning(
                self,
                "⚠️ Низкий порог",
                "Порог подтверждения менее 100 файлов может быть неудобным.\n\n"
                "Продолжить?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.settings_applied.emit(self.get_settings())
        super().accept()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_F1:
            QMessageBox.information(
                self,
                "Справка — Мастерская механика",
                "• Основные: сохранение подпапок, системные файлы, корзина, резервная копия и фильтры.\n"
                "• Производительность: автонастройка под ПК, потоки, IO-буфер, GPU-ускорение, алгоритм хеша и кэш.\n"
                "• Медиа: переименование фото/видео по дате съёмки EXIF.",
            )
            return
        super().keyPressEvent(event)
