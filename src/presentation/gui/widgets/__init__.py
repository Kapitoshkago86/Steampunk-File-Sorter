# -*- coding: utf-8 -*-
"""
Модуль: widgets.__init__.py
Слой: presentation.gui.widgets
Назначение: Экспорт всех виджетов для удобного импорта
"""
# Индикаторы прогресса
from src.presentation.gui.widgets.detailed_train_progress import DetailedSteamLocomotive
from src.presentation.gui.widgets.steam_progress_bar import SteamProgressBar

# Отображение времени, процентов и ETA
from src.presentation.gui.widgets.steampunk_percent_widget import SteampunkPercentWidget
from src.presentation.gui.widgets.steampunk_eta_widget import SteampunkEtaWidget
from src.presentation.gui.widgets.steampunk_datetime_widget import SteampunkDateTimeWidget

# Nixie-лампы и индикаторы
from src.presentation.gui.widgets.nixie_display import NixieDisplay
from src.presentation.gui.widgets.bar_gauge import BarGauge
from src.presentation.gui.widgets.manometer import Manometer

# Лампы и освещение
from src.presentation.gui.widgets.edison_lamp import EdisonLamp

# Кнопки и элементы управления
from src.presentation.gui.widgets.steam_button import SteamButton

# Декоративные элементы
from src.presentation.gui.widgets.ticker_tape import TickerTape
from src.presentation.gui.widgets.system_card import SystemCard

# Диски
from src.presentation.gui.widgets.disk_info_widget import DiskInfoWidget, DiskData

# Оптимизатор
from src.presentation.gui.widgets.optimizer_tips_text_widget import OptimizerTipsTextWidget

# Категории
from src.presentation.gui.widgets.category_row import CategoryRow

__all__ = [
    # Прогресс
    'DetailedSteamLocomotive',
    'SteamProgressBar',
    # Время, проценты и ETA
    'SteampunkPercentWidget',
    'SteampunkEtaWidget',
    'SteampunkDateTimeWidget',
    # Индикаторы
    'NixieDisplay',
    'BarGauge',
    'Manometer',
    # Лампы
    'EdisonLamp',
    # Кнопки
    'SteamButton',
    # Декор
    'TickerTape',
    'SystemCard',
    # Диски
    'DiskInfoWidget',
    'DiskData',
    # Оптимизатор
    'OptimizerTipsTextWidget',
    # Категории
    'CategoryRow',
]
