# -*- coding: utf-8 -*-
"""
Модуль: disk_info_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет отображения информации обо всех дисках системы.
ИСПРАВЛЕНО: Динамическая сетка на основе QFontMetrics, все значения видны.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QFont, QFontMetrics
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from src.presentation.gui.theme import C
from typing import List
from dataclasses import dataclass

@dataclass
class DiskData:
    """Данные о диске."""
    drive: str
    label: str
    type: str
    total_gb: float
    used_gb: float
    free_gb: float
    used_percent: float
    is_system: bool = False

class DiskCard(QWidget):
    """Карточка одного диска с динамической сеткой под текст."""
    
    def __init__(self, disk: DiskData, parent=None):
        super().__init__(parent)
        self._disk = disk
        self.setFixedHeight(55)
        self.setMinimumWidth(280)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # ═══════════════════════════════════════════════════════════════
        # ФОН (лёгкий градиент, без рамок)
        # ═══════════════════════════════════════════════════════════════
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#1a0c04"))
        bg.setColorAt(1, QColor("#0d0804"))
        p.fillRect(0, 0, w, h, QBrush(bg))
        
        # ═══════════════════════════════════════════════════════════════
        # ИЗМЕРЕНИЕ ТЕКСТА (QFontMetrics для динамической сетки)
        # ═══════════════════════════════════════════════════════════════
        title_font = QFont("Georgia", 10, QFont.Weight.Bold)
        p.setFont(title_font)
        fm_title = QFontMetrics(title_font)
        
        stat_font = QFont("Courier New", 9)
        p.setFont(stat_font)
        fm_stat = QFontMetrics(stat_font)
        
        # ═══════════════════════════════════════════════════════════════
        # СТРОКА 1: Название диска + Тип диска
        # ═══════════════════════════════════════════════════════════════
        y1 = 6
        h1 = 18
        margin_left = 10
        margin_right = 10
        
        sys_badge = " [СИСТЕМНЫЙ]" if self._disk.is_system else ""
        disk_name = f"{self._disk.drive}: {self._disk.label or 'Без метки'}"
        disk_type = f"({self._disk.type}{sys_badge})"
        
        type_width = fm_title.horizontalAdvance(disk_type)
        available_for_name = w - margin_left - margin_right - type_width - 20
        
        if fm_title.horizontalAdvance(disk_name) > available_for_name:
            disk_name = fm_title.elidedText(disk_name, Qt.TextElideMode.ElideRight, available_for_name)
        
        text_color = QColor("#d4b060")
        p.setPen(QPen(text_color, 1))
        p.drawText(QRectF(margin_left, y1, available_for_name, h1), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, 
                   disk_name)
        
        p.drawText(QRectF(w - margin_right - type_width, y1, type_width, h1), 
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, 
                   disk_type)
        
        # ═══════════════════════════════════════════════════════════════
        # СТРОКА 2: Всего / Занято / Свободно + Процент
        # ═══════════════════════════════════════════════════════════════
        y2 = 28
        h2 = 14
        
        lbl_total = "Всего:"
        val_total = f"{self._disk.total_gb:.0f} ГБ"
        
        lbl_used = "Занято:"
        val_used = f"{self._disk.used_gb:.0f} ГБ"
        
        lbl_free = "Свободно:"
        val_free = f"{self._disk.free_gb:.0f} ГБ"
        
        pct_text = f"{self._disk.used_percent:.0f}%"
        
        # ═══════════════════════════════════════════════════════════════
        # ИЗМЕРЯЕМ ШИРИНУ ВСЕХ ЭЛЕМЕНТОВ
        # ═══════════════════════════════════════════════════════════════
        w_lbl_total = fm_stat.horizontalAdvance(lbl_total)
        w_val_total = fm_stat.horizontalAdvance(val_total)
        
        w_lbl_used = fm_stat.horizontalAdvance(lbl_used)
        w_val_used = fm_stat.horizontalAdvance(val_used)
        
        w_lbl_free = fm_stat.horizontalAdvance(lbl_free)
        w_val_free = fm_stat.horizontalAdvance(val_free)
        
        w_pct = fm_stat.horizontalAdvance(pct_text)
        
        max_lbl_width = max(w_lbl_total, w_lbl_used, w_lbl_free)
        max_val_width = max(w_val_total, w_val_used, w_val_free)
        
        col_spacing = 15
        pct_spacing = 20
        
        # ═══════════════════════════════════════════════════════════════
        # ВЫЧИСЛЯЕМ ПОЗИЦИИ КОЛОНОК ДИНАМИЧЕСКИ
        # ═══════════════════════════════════════════════════════════════
        col1_x = margin_left
        col2_x = col1_x + max_lbl_width + max_val_width + col_spacing
        pct_x = w - margin_right - w_pct
        col3_x = pct_x - max_lbl_width - max_val_width - col_spacing - pct_spacing
        
        # ═══════════════════════════════════════════════════════════════
        # РИСУЕМ КОЛОНКУ 1: ВСЕГО
        # ═══════════════════════════════════════════════════════════════
        p.setPen(QPen(text_color, 1))
        p.drawText(QRectF(col1_x, y2, max_lbl_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl_total)
        
        val1_x = col1_x + max_lbl_width + 5
        p.drawText(QRectF(val1_x, y2, max_val_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, val_total)
        
        # ═══════════════════════════════════════════════════════════════
        # РИСУЕМ КОЛОНКУ 2: ЗАНЯТО
        # ═══════════════════════════════════════════════════════════════
        p.setPen(QPen(text_color, 1))
        p.drawText(QRectF(col2_x, y2, max_lbl_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl_used)
        
        val2_x = col2_x + max_lbl_width + 5
        p.drawText(QRectF(val2_x, y2, max_val_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, val_used)
        
        # ═══════════════════════════════════════════════════════════════
        # РИСУЕМ ПРОЦЕНТ (справа)
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(text_color, 1.5))
        p.drawText(QRectF(pct_x, y2, w_pct, h2), 
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, pct_text)
        
        # ═══════════════════════════════════════════════════════════════
        # РИСУЕМ КОЛОНКУ 3: СВОБОДНО
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Courier New", 9))
        
        p.setPen(QPen(text_color, 1))
        p.drawText(QRectF(col3_x, y2, max_lbl_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lbl_free)
        
        val3_x = col3_x + max_lbl_width + 5
        p.drawText(QRectF(val3_x, y2, max_val_width, h2), 
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, val_free)
        
        p.end()


class DiskInfoWidget(QWidget):
    """Виджет отображения информации обо всех дисках системы."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._disks: List[DiskData] = []
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        
        self.header = QLabel("💾 ДИСКИ СИСТЕМЫ")
        self.header.setFixedHeight(24)
        self.header.setStyleSheet(
            "font-family:Georgia; font-size:12px; font-weight:bold; "
            "color:#e8c848; letter-spacing:2px; background:transparent;"
        )
        layout.addWidget(self.header)
        
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(2)
        
        layout.addWidget(self.cards_container)
        
        self.empty_label = QLabel("ℹ Информация о дисках отсутствует")
        self.empty_label.setStyleSheet(
            "color:#6a5030; font-size:10px; font-style:italic; "
            "padding:12px; background:transparent;"
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label)
        
        self.setMinimumHeight(50)
        self.setMaximumHeight(500)
        
    def set_disks(self, disks: List[DiskData]):
        self._disks = disks
        self._rebuild_cards()
        self._update_height()
        
    def _rebuild_cards(self):
        while self.cards_layout.count() > 0:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not self._disks:
            self.empty_label.setVisible(True)
            self.cards_container.setVisible(False)
            return
        
        self.empty_label.setVisible(False)
        self.cards_container.setVisible(True)
        
        for disk in self._disks:
            card = DiskCard(disk)
            self.cards_layout.addWidget(card)
        
    def _update_height(self):
        if not self._disks:
            self.setFixedHeight(60)
        else:
            card_height = 55 * len(self._disks)
            spacing = 2 * (len(self._disks) - 1) if len(self._disks) > 1 else 0
            total = 24 + card_height + spacing + 4
            self.setFixedHeight(min(500, total))
        
    def clear_disks(self):
        self._disks.clear()
        self._rebuild_cards()
        self._update_height()
