#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль: percentage_display.py
Слой: presentation.gui.widgets
Назначение: Отображение процентов в 4 зелёных лампах: три цифры и знак "%".
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QHBoxLayout

from src.presentation.gui.widgets.green_nixie_tube import GreenNixieTube

class PercentageDisplay(QWidget):
    """
    Виджет для отображения процентов в зелёных Nixie-лампах:
    - 3 лампы для цифр (с ведущими нулями)
    - 1 лампа для знака "%"
    """

    def __init__(self, parent=None, tube_size=24):
        super().__init__(parent)
        self._tube_size = tube_size

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Три цифровые лампы
        self._digit_tubes = []
        for _ in range(3):
            tube = GreenNixieTube("0", tube_w=tube_size)
            self._digit_tubes.append(tube)
            layout.addWidget(tube)

        # Лампа для знака процента
        self._percent_tube = GreenNixieTube("%", tube_w=tube_size)
        layout.addWidget(self._percent_tube)

        self.set_value(0)

    def set_value(self, value: int):
        """
        Устанавливает значение (0-100). Отображает с ведущими нулями.
        """
        value = max(0, min(100, value))
        s = f"{value:03d}"
        for i, tube in enumerate(self._digit_tubes):
            tube.set_char(s[i])
        self._percent_tube.set_char("%")