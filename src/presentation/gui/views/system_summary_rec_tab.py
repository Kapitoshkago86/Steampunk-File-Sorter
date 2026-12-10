# -*- coding: utf-8 -*-
"""
Модуль: system_summary_rec_tab.py
Слой: presentation.gui.views
Назначение: Приборная вкладка «Рекомендации» для диалога Сводки системы:
           профиль мощности ПК, карточки рекомендуемых параметров и кнопка
           применения настроек в один клик.
"""
from typing import Any, Dict, Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from src.infrastructure.hardware.hardware_provider import (
    HardwareInfo, build_recommended_expert_settings,
)
from src.presentation.gui.views.steampunk_dialog_widgets import (
    HardwareBannerCard, RecommendationMetricCard,
)
from src.presentation.gui.widgets.steam_button import SteamButton


class SystemSummaryRecommendationsWidget(QWidget):
    """Интерактивная панель рекомендаций оптимизации под текущее железо ПК."""

    apply_requested = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._recommended_settings: Dict[str, Any] = {}
        self._hw_info: Optional[HardwareInfo] = None
        self._rec: Dict[str, Any] = {}
        self._current_settings: Dict[str, Any] = {}

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(6, 6, 6, 6)

        self.banner = HardwareBannerCard()
        layout.addWidget(self.banner)

        # Сетка 2x3 приборных карточек параметров
        cards_grid = QGridLayout()
        cards_grid.setSpacing(10)
        self.card_threads = RecommendationMetricCard("⚙ ПОТОКИ ОБРАБОТКИ")
        self.card_hash = RecommendationMetricCard("🔍 АЛГОРИТМ СВЕРКИ")
        self.card_gpu = RecommendationMetricCard("⚡ УСКОРЕНИЕ GPU")
        self.card_buffer = RecommendationMetricCard("🛢 IO-БУФЕР КОТЛА")
        self.card_cache = RecommendationMetricCard("📜 КЭШ ПЕРФОКАРТ")
        self.card_space = RecommendationMetricCard("💾 СТРАХОВОЙ ЗАПАС")

        cards_grid.addWidget(self.card_threads, 0, 0)
        cards_grid.addWidget(self.card_hash, 0, 1)
        cards_grid.addWidget(self.card_gpu, 0, 2)
        cards_grid.addWidget(self.card_buffer, 1, 0)
        cards_grid.addWidget(self.card_cache, 1, 1)
        cards_grid.addWidget(self.card_space, 1, 2)
        layout.addLayout(cards_grid)

        # Заключение системного инженера
        notes_group = QGroupBox("💡 ЗАКЛЮЧЕНИЕ БОРТОВОГО ИНЖЕНЕРА")
        notes_layout = QVBoxLayout(notes_group)
        notes_layout.setSpacing(6)
        self.analyst_comment = QLabel("Анализ узлов...")
        self.analyst_comment.setWordWrap(True)
        self.analyst_comment.setStyleSheet(
            "color: #e4cca0; font-family: Georgia; font-size: 11px; line-height: 1.45; background: transparent;"
        )
        notes_layout.addWidget(self.analyst_comment)
        layout.addWidget(notes_group)

        # Скрытые/вспомогательные атрибуты для обратной совместимости
        self.recommendations_text = QLabel()
        self.recommendations_text.setVisible(False)

        # Нижняя панель 1-клик применения рекомендаций
        action_bar = QFrame()
        action_bar.setObjectName("recActionBar")
        action_bar.setStyleSheet(
            "QFrame#recActionBar {"
            "  background: #1b0f07; border: 1.5px solid #8a5c14; border-radius: 6px;"
            "}"
        )
        bar_layout = QHBoxLayout(action_bar)
        bar_layout.setContentsMargins(12, 8, 12, 8)
        bar_layout.setSpacing(12)

        self.apply_status_label = QLabel("⚡ Можно применить оптимальные настройки под ваш ПК")
        self.apply_status_label.setWordWrap(True)
        self.apply_status_label.setStyleSheet(
            "color: #f0d070; font-family: Georgia; font-size: 11px; font-weight: bold; background: transparent;"
        )
        bar_layout.addWidget(self.apply_status_label, 1)

        self.apply_rec_button = SteamButton("ПРИМЕНИТЬ РЕКОМЕНДАЦИИ", SteamButton.GREEN, "bolt", 38)
        self.apply_rec_button.clicked.connect(self._on_apply_clicked)
        bar_layout.addWidget(self.apply_rec_button)

        layout.addWidget(action_bar)
        layout.addStretch()

    def update_recommendations(
        self,
        hw_info: HardwareInfo,
        rec: Dict[str, Any],
        current_settings: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Обновляет все карточки и статус оптимизации по текущим данным ПК."""
        self._hw_info = hw_info
        self._rec = rec
        if current_settings is not None:
            self._current_settings = dict(current_settings)

        rec_settings = build_recommended_expert_settings(hw_info, rec)
        self._recommended_settings = rec_settings
        reasons = rec.get("reasons", {})
        cur = self._current_settings

        def _is_matched(key: str, default_val: Any) -> bool:
            if not cur:
                return False
            if key == "thread_count":
                val = cur.get("thread_count", 0)
                return val in (0, rec_settings["thread_count"])
            return cur.get(key, default_val) == rec_settings[key]

        matches = [
            _is_matched("thread_count", 0),
            _is_matched("hash_algorithm", "xxhash"),
            _is_matched("use_gpu", False),
            _is_matched("io_buffer_size_kb", 64),
            _is_matched("enable_cache", True),
            _is_matched("min_free_space_mb", 100),
        ]
        matched_count = sum(1 for m in matches if m)

        self.banner.update_profile(hw_info, rec, matched_count=matched_count, total_count=len(matches) if cur else 0)

        self.card_threads.set_data(
            f"{rec_settings['thread_count']} потоков",
            reasons.get("thread_count", f"Оптимально для {hw_info.cpu_logical_cores} логич. потоков"),
            matches[0],
        )
        self.card_hash.set_data(
            rec_settings["hash_algorithm"].upper(),
            reasons.get("hash_algorithm", "Выбрано по скорости накопителя"),
            matches[1],
        )
        self.card_gpu.set_data(
            "ВКЛЮЧЁН" if rec_settings["use_gpu"] else "ОТКЛЮЧЁН",
            reasons.get("use_gpu", hw_info.gpu.model),
            matches[2],
        )
        self.card_buffer.set_data(
            f"{rec_settings['io_buffer_size_kb']} КБ",
            reasons.get("io_buffer_size_kb", "Оптимальный блок чтения/записи"),
            matches[3],
        )
        self.card_cache.set_data(
            "ВКЛЮЧЁН" if rec_settings["enable_cache"] else "ОТКЛЮЧЁН",
            reasons.get("enable_cache", "Кэширование результатов сканирования"),
            matches[4],
        )
        self.card_space.set_data(
            f"{rec_settings['min_free_space_mb']} МБ",
            reasons.get("min_free_space_mb", "Минимальный порог свободного места"),
            matches[5],
        )

        # Заполняем заключение инженера
        comment = []
        if hw_info.disks:
            sys_disk = next((d for d in hw_info.disks if d.is_system), hw_info.disks[0])
            comment.append(
                f"• Главный котёл-накопитель: {sys_disk.drive} ({sys_disk.type}, "
                f"{sys_disk.total_gb} ГБ, свободно {sys_disk.free_gb} ГБ)"
            )
        if hw_info.gpu.recommended_for_hashing:
            comment.append(f"• Видеоускоритель готов к работе: {hw_info.gpu.model} (ускорение хеширования).")
        else:
            comment.append(f"• Графический узел: {hw_info.gpu.model} (обработка силами CPU).")
        if hw_info.ram_total_gb >= 16:
            comment.append(f"• Запас ОЗУ ({hw_info.ram_total_gb:.1f} ГБ): разрешено расширенное кэширование и крупный буфер.")
        elif hw_info.ram_total_gb >= 8:
            comment.append(f"• Объём ОЗУ ({hw_info.ram_total_gb:.1f} ГБ): достаточно для штатного кэширования.")
        else:
            comment.append("• Ограниченный объём ОЗУ (<8 ГБ): рекомендуется экономия памяти.")
        if hw_info.temperatures.cpu is not None:
            comment.append(f"• Температура CPU: {hw_info.temperatures.cpu:.1f} °C")
        if hw_info.temperatures.gpu is not None:
            comment.append(f"• Температура GPU: {hw_info.temperatures.gpu:.1f} °C")
        for w in rec.get("warnings") or []:
            comment.append(f"⚠ {w}")
        self.analyst_comment.setText("\n".join(comment))

        # Совместимость со старым текстовым полем
        self.recommendations_text.setText(
            f"<b>Потоки:</b> {rec_settings['thread_count']} | "
            f"<b>Алгоритм:</b> {rec_settings['hash_algorithm'].upper()} | "
            f"<b>GPU:</b> {'Да' if rec_settings['use_gpu'] else 'Нет'} | "
            f"<b>Буфер:</b> {rec_settings['io_buffer_size_kb']} КБ"
        )

        if cur and matched_count >= len(matches):
            self.apply_status_label.setText("✓ Все рекомендуемые параметры уже активны — машина настроена оптимально!")
            self.apply_status_label.setStyleSheet(
                "color: #9af878; font-family: Georgia; font-size: 11px; font-weight: bold; background: transparent;"
            )
        else:
            self.apply_status_label.setText(
                f"⚡ Режим «{rec.get('recommended_mode', 'Оптимум')}»: нажмите справа, чтобы применить все параметры."
            )
            self.apply_status_label.setStyleSheet(
                "color: #ffd660; font-family: Georgia; font-size: 11px; font-weight: bold; background: transparent;"
            )

    def _on_apply_clicked(self) -> None:
        if not self._recommended_settings or self._hw_info is None:
            return
        payload = dict(self._recommended_settings)
        payload["auto_hardware_tuning"] = True
        self._current_settings.update(payload)
        self.update_recommendations(self._hw_info, self._rec, self._current_settings)
        self.apply_requested.emit(payload)
