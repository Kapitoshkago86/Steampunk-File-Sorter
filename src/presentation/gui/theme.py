"""
Модуль: theme.py
Слой: presentation.gui
Назначение: Определяет цветовую палитру приложения в стиле стимпанк.
           Все цвета представлены как экземпляры QColor.
Зависимости: PyQt6.QtGui
"""

from PyQt6.QtGui import QColor

class C:
    BG_ABYSS    = QColor("#0d0804")
    BG_DEEP     = QColor("#150c04")
    BG_DARK     = QColor("#1e1006")
    BG_MID      = QColor("#2c1608")
    BG_PANEL    = QColor("#38180a")
    BG_CARD     = QColor("#421c0c")
    BG_HOVER    = QColor("#50220e")
    BR_SHADOW   = QColor("#2a1c06")
    BR_DARK     = QColor("#4a3008")
    BR_MID      = QColor("#7a5010")
    BR_BASE     = QColor("#c89020")
    BR_LIGHT    = QColor("#e8c030")
    BR_SHINE    = QColor("#f8e040")
    BR_GLOW     = QColor("#ffe878")
    CU_DARK     = QColor("#7a3a10")
    CU_MID      = QColor("#b85820")
    CU_LIGHT    = QColor("#e07830")
    CU_BRIGHT   = QColor("#f09840")
    TXT_GOLD    = QColor("#f5e060")
    TXT_PARCH   = QColor("#e8c878")
    TXT_CREAM   = QColor("#d0a858")
    TXT_DIM     = QColor("#907040")
    TXT_FADED   = QColor("#604828")
    LED_HOT     = QColor("#ff3a10")
    LED_WARM    = QColor("#ff8820")
    LED_AMBER   = QColor("#ffb830")
    LED_LIME    = QColor("#80e820")
    LED_GREEN   = QColor("#30d060")
    LED_TEAL    = QColor("#20c8a0")
    LED_BLUE    = QColor("#4090e0")
    LED_PURPLE  = QColor("#9040d0")
    STEAM1      = QColor(220, 200, 180, 80)
    STEAM2      = QColor(200, 180, 160, 50)
    STEAM3      = QColor(180, 160, 140, 25)