# -*- coding: utf-8 -*-
"""
Модуль: interactive_header_panel.py
Слой: presentation.gui.panels
Назначение: Расширенная версия HeaderPanel с кликабельными шестернями.
           Испускает сигналы expert_mode_requested и log_requested при нажатии
           на соответствующие шестерни.
           УЛУЧШЕНО: информативные многострочные tooltip для каждой шестерни.
Зависимости: PyQt6, header_panel, gear_widget
"""

from PyQt6.QtCore import pyqtSignal

from .header_panel import HeaderPanel
from src.presentation.gui.widgets.gear_widget import GearWidget


class InteractiveHeaderPanel(HeaderPanel):
    """
    Расширенная верхняя панель с кликабельными шестернями,
    испускающими сигналы при нажатии.

    Порядок шестерён (слева → справа):
      0 — большая левая  (52px) → expert_mode_requested
      1 — средняя левая  (34px) → log_requested
      2 — малая левая    (22px) → (декоративная)
      3 — малая правая   (22px) → (декоративная)
      4 — средняя правая (34px) → log_requested
      5 — большая правая (52px) → expert_mode_requested
    """

    expert_mode_requested = pyqtSignal()
    log_requested = pyqtSignal()
    about_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._gears: list[GearWidget] = []
        self._collect_gears(self.layout())

        if len(self._gears) >= 6:
            # ── Большие шестерни → Экспертный режим ──
            expert_tooltip = (
                "⚙ ЭКСПЕРТНЫЙ РЕЖИМ\n\n"
                "Нажмите для открытия расширенных настроек:\n"
                "  • Обработка файлов\n"
                "  • Производительность\n"
                "  • Медиафайлы\n"
                "  • Разрешение конфликтов"
            )
            self._gears[0].setToolTip(expert_tooltip)
            self._gears[5].setToolTip(expert_tooltip)
            self._gears[0].clicked.connect(self.expert_mode_requested.emit)
            self._gears[5].clicked.connect(self.expert_mode_requested.emit)

            # ── Средние шестерни → Журнал событий ──
            log_tooltip = (
                "📋 БОРТОВОЙ ЖУРНАЛ\n\n"
                "Нажмите для просмотра событий:\n"
                "  • Ошибки и предупреждения\n"
                "  • Информация о файлах\n"
                "  • Фильтрация по дате/уровню\n"
                "  • Экспорт в CSV/HTML"
            )
            self._gears[1].setToolTip(log_tooltip)
            self._gears[4].setToolTip(log_tooltip)
            self._gears[1].clicked.connect(self.log_requested.emit)
            self._gears[4].clicked.connect(self.log_requested.emit)

            # ── Маленькие шестерни → О программе и горячие клавиши ──
            about_tooltip = (
                "ℹ О ПРОГРАММЕ И СПРАВКА (F1)\n\n"
                "Нажмите для просмотра версии,\n"
                "автора и горячих клавиш."
            )
            self._gears[2].setToolTip(about_tooltip)
            self._gears[3].setToolTip(about_tooltip)
            self._gears[2].clicked.connect(self.about_requested.emit)
            self._gears[3].clicked.connect(self.about_requested.emit)

    def _collect_gears(self, layout):
        """Рекурсивно собирает все GearWidget из layout.
        Защита от None-layout и виджетов без layout.
        """
        if layout is None:
            return
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                if isinstance(widget, GearWidget):
                    self._gears.append(widget)
                else:
                    # Рекурсивно заходим в дочерний layout виджета
                    child_layout = widget.layout()
                    if child_layout is not None:
                        self._collect_gears(child_layout)
            else:
                # Элемент — вложенный layout (не виджет)
                child_layout = item.layout()
                if child_layout is not None:
                    self._collect_gears(child_layout)
