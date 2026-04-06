# -*- coding: utf-8 -*-
"""
Модуль: right_panel.py
Слой: presentation.gui.panels
Назначение: Правая панель главного окна. Отображает распределение категорий,
информацию о дисках системы, советы оптимизатора.
ИСПРАВЛЕНО: Корректная обработка статистики категорий из словаря.
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy, QGridLayout, QFrame, QTextEdit, QScrollArea
from PyQt6.QtGui import QPainter, QBrush
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.gear_widget import GearWidget
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.category_row import CategoryRow
from src.presentation.gui.widgets.disk_info_widget import DiskInfoWidget, DiskData
from src.presentation.gui.widgets.optimizer_tips_text_widget import OptimizerTipsTextWidget
from src.shared.constants.categories import CATEGORIES

class RightPanel(QWidget):
    """Правая панель с категориями, информацией о дисках, советами."""
    refresh_clicked = pyqtSignal()
    summary_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("rightPanel")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumWidth(280)
        self.setMaximumWidth(450)
        self._setup_ui()
        
    def _setup_ui(self):
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        
        # Заголовок панели
        hdr = QWidget()
        hdr.setObjectName("rpHeader")
        hdr.setFixedHeight(40)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(16, 0, 16, 0)
        hl.setSpacing(10)
        hl.addWidget(GearWidget(22, 7, 1.0, False, C.BR_MID, C.BR_DARK))
        hl.addWidget(GearWidget(16, 6, 1.6, True, C.CU_MID, C.BR_DARK))
        rt = QLabel("⚙ АНАЛИТИЧЕСКИЙ МОДУЛЬ СИСТЕМЫ")
        rt.setObjectName("rpTitle")
        hl.addWidget(rt)
        hl.addStretch()
        lo.addWidget(hdr)
        
        # Scroll area для прокрутки
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(12, 8, 12, 8)
        content_layout.setSpacing(8)
        
        # 1. Распределение по категориям
        cat_header = QLabel("⊛ РАСПРЕДЕЛЕНИЕ КАТЕГОРИЙ")
        cat_header.setStyleSheet("font-family:Georgia;font-size:10px;font-weight:bold;color:#e8c848;background:transparent;letter-spacing:2px;padding:4px;")
        content_layout.addWidget(cat_header)
        
        cat_widget = QWidget()
        cat_widget.setStyleSheet("QWidget{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #1a0c04,stop:1 #0d0804);border:none;border-radius:6px;padding:6px;}")
        cat_layout = QVBoxLayout(cat_widget)
        cat_layout.setContentsMargins(4, 4, 4, 4)
        cat_layout.setSpacing(3)
        
        self.category_rows = {}
        for name, info in CATEGORIES.items():
            row = CategoryRow(name, info)
            self.category_rows[name] = row
            cat_layout.addWidget(row)
        
        content_layout.addWidget(cat_widget)
        
        # 2. Диски системы
        self.disk_info_widget = DiskInfoWidget()
        content_layout.addWidget(self.disk_info_widget)
        
        # 3. Советы оптимизатора
        self.optimizer_tips = OptimizerTipsTextWidget()
        content_layout.addWidget(self.optimizer_tips)
        
        # 4. Кнопка обновления
        self.refresh_button = SteamButton("⚙ ПЕРЕЗАПУСТИТЬ АНАЛИТИЧЕСКИЙ МОДУЛЬ", "dark")
        self.refresh_button.setToolTip("Обновить информацию о системе (F5)")
        self.refresh_button.clicked.connect(self.refresh_clicked.emit)
        content_layout.addWidget(self.refresh_button)
        
        content_layout.addStretch()
        scroll.setWidget(content_widget)
        lo.addWidget(scroll)
        
    def update_disk_info(self, disks: list):
        """Обновляет информацию о всех дисках системы."""
        if not disks:
            self.disk_info_widget.clear_disks()
            return
        
        disk_data_list = []
        for d in disks:
            disk_data = DiskData(
                drive=d.get('drive', '?:'),
                label=d.get('label', ''),
                type=d.get('type', 'Неизвестно'),
                total_gb=d.get('total_gb', 0),
                used_gb=d.get('used_gb', 0),
                free_gb=d.get('free_gb', 0),
                used_percent=d.get('used_percent', 0),
                is_system=d.get('is_system', False)
            )
            disk_data_list.append(disk_data)
        
        self.disk_info_widget.set_disks(disk_data_list)
        
    def set_folder_path(self, path: str):
        pass
        
    def set_folder_size(self, size_str: str):
        pass
        
    def set_disk_type(self, dtype: str):
        pass
        
    def set_advice(self, text: str):
        pass
        
    def update_category(self, name: str, count: int, max_count: int, size_b: int):
        """Обновляет данные одной категории."""
        if name in self.category_rows:
            self.category_rows[name].update_data(count, max_count, size_b)
            
    def update_category_from_stats(self, stats):
        """
        Обновить все категории из статистики без полного сброса.
        
        Args:
            stats: Словарь {"Фото и Видео": [count, size], ...}
        """
        if not stats or not isinstance(stats, dict):
            return
        
        # Находим максимальное количество для пропорций
        max_count = 1
        items = []
        for cat_name, cat_data in stats.items():
            if isinstance(cat_data, (list, tuple)) and len(cat_data) >= 2:
                cnt = cat_data[0]
                max_count = max(max_count, cnt)
                items.append((cat_name, cnt, cat_data[1]))
        
        # Обновляем каждую категорию
        for name, count, size in items:
            self.update_category(name, count, max_count, size)
                    
    def reset_categories(self):
        """Сбрасывает все категории на 0."""
        for row in self.category_rows.values():
            row.update_data(0, 1, 0)