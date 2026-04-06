# -*- coding: utf-8 -*-
"""
Модуль: category_row.py
Слой: presentation.gui.widgets
Назначение: Строка категории для правой панели.
ИСПРАВЛЕНО: Убраны прогресс-бары, только название + количество + размер.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel
from src.shared.constants.categories import human_size
from src.presentation.gui.theme import C

class CategoryRow(QWidget):
    """Строка категории БЕЗ прогресс-бара."""
    
    def __init__(self, name: str, info: dict, parent=None):
        super().__init__(parent)
        self._name = name
        self._info = info
        self.setFixedHeight(32)
        
        lo = QHBoxLayout(self)
        lo.setContentsMargins(6, 4, 6, 4)
        lo.setSpacing(8)
        
        # Название категории (цвет из info)
        lbl_name = QLabel(name)
        lbl_name.setStyleSheet(
            f"font-family:Georgia; font-size:10px; "
            f"color:{info['color'].name()}; "
            f"background:transparent; font-weight:bold;"
        )
        lbl_name.setFixedWidth(110)
        lo.addWidget(lbl_name)
        
        # Разделитель
        sep = QLabel("•")
        sep.setStyleSheet("color:#6a5030; font-size:14px; background:transparent;")
        lo.addWidget(sep)
        
        # Счётчик файлов (крупно)
        self.lbl_count = QLabel("0")
        self.lbl_count.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_count.setStyleSheet(
            "font-family:'Courier New'; font-size:11px; "
            "font-weight:bold; color:#d4b060; background:transparent;"
        )
        lo.addWidget(self.lbl_count)
        
        # Подпись "файлов"
        lbl_files = QLabel("файлов")
        lbl_files.setStyleSheet(
            "font-family:Georgia; font-size:9px; "
            "color:#907040; background:transparent;"
        )
        lo.addWidget(lbl_files)
        
        # Растягиватель
        lo.addStretch()
        
        # Размер (справа)
        self.lbl_size = QLabel("0 Б")
        self.lbl_size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_size.setStyleSheet(
            "font-family:'Courier New'; font-size:10px; "
            "color:#7a5828; background:transparent;"
        )
        self.lbl_size.setFixedWidth(80)
        lo.addWidget(self.lbl_size)
        
    def update_data(self, count: int, max_count: int, size_b: int):
        """Обновляет данные категории (max_count игнорируется)."""
        self.lbl_count.setText(str(count))
        size_str = human_size(size_b)
        self.lbl_size.setText(size_str)
        self.lbl_count.setToolTip(
            f"{self._name}: {count} файлов, общий размер {size_str}"
        )