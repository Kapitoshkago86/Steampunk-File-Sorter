# -*- coding: utf-8 -*-
"""
Модуль: optimizer_tips_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет советов оптимизатора с приоритетами, иконками и анимацией.
ИСПРАВЛЕНИЕ: Динамическая высота, скрытие когда пусто.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer, pyqtSignal, QSize
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont, QPainterPath
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QScrollArea, QFrame, QHBoxLayout
from src.presentation.gui.theme import C
from dataclasses import dataclass
from typing import List, Optional
from enum import IntEnum

class TipPriority(IntEnum):
    INFO = 0
    WARNING = 1
    CRITICAL = 2

@dataclass
class OptimizerTip:
    title: str
    description: str
    priority: TipPriority
    icon: str
    action_text: str = ""
    
class TipCard(QWidget):
    """Карточка одного совета."""
    
    def __init__(self, tip: OptimizerTip, parent=None):
        super().__init__(parent)
        self._tip = tip
        self._hover = False
        self.setFixedHeight(70)  # Уменьшено с 85
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip.description)
        
    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)
        
    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)
        
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # Фон
        bg = QLinearGradient(0, 0, 0, h)
        if self._hover:
            bg.setColorAt(0, QColor("#2a1808"))
            bg.setColorAt(1, QColor("#1a0c04"))
        else:
            bg.setColorAt(0, QColor("#1e1006"))
            bg.setColorAt(1, QColor("#0d0804"))
        
        p.fillRect(0, 0, w, h, QBrush(bg))
        
        # Рамка (цвет от приоритета)
        if self._tip.priority == TipPriority.CRITICAL:
            border_col = C.LED_HOT
        elif self._tip.priority == TipPriority.WARNING:
            border_col = C.LED_AMBER
        else:
            border_col = C.LED_BLUE
        
        p.setPen(QPen(border_col, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 4, 4)
        
        # Иконка
        p.setFont(QFont("Segoe UI Symbol", 16))
        p.setPen(QPen(border_col, 1))
        p.drawText(QRectF(18, 8, 20, 20), Qt.AlignmentFlag.AlignCenter, self._tip.icon)
        
        # Заголовок
        p.setFont(QFont("Georgia", 9, QFont.Weight.Bold))
        p.setPen(QPen(C.TXT_PARCH, 1))
        p.drawText(QRectF(45, 8, w - 55, 18), Qt.AlignmentFlag.AlignLeft, self._tip.title)
        
        # Описание
        p.setFont(QFont("Courier New", 7))
        p.setPen(QPen(C.TXT_DIM, 1))
        p.drawText(QRectF(45, 26, w - 55, 35), 
                   Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, 
                   self._tip.description)
        
        p.end()


class OptimizerTipsWidget(QWidget):
    """Виджет советов оптимизатора."""
    
    tip_clicked = pyqtSignal(OptimizerTip)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tips: List[OptimizerTip] = []
        self._setup_ui()
        self._update_size()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        
        # Scroll area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        
        # Контейнер
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(2, 2, 2, 2)
        self.cards_layout.setSpacing(3)
        self.cards_layout.addStretch()
        
        self.scroll.setWidget(self.cards_container)
        layout.addWidget(self.scroll)
        
        # Пустая заглушка
        self.empty_label = QLabel("💡 Нет рекомендаций")
        self.empty_label.setStyleSheet("color:#6a5030; font-size:9px; font-style:italic; padding:8px;")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label)
        
        self.setMinimumHeight(40)  # Минимальная высота когда пусто
        self.setMaximumHeight(300)  # Максимальная высота
        
    def _update_size(self):
        """Обновляет высоту виджета в зависимости от количества советов."""
        if len(self._tips) == 0:
            self.setFixedHeight(40)
            self.empty_label.setVisible(True)
            self.scroll.setVisible(False)
        else:
            # Высота = заглушка + карточки + отступы
            card_height = 70 * len(self._tips)
            spacing = 3 * (len(self._tips) - 1) if len(self._tips) > 1 else 0
            total = 40 + card_height + spacing
            self.setFixedHeight(min(300, total))
            self.empty_label.setVisible(False)
            self.scroll.setVisible(True)
        
    def set_tips(self, tips: List[OptimizerTip]):
        self._tips = tips
        self._rebuild_cards()
        self._update_size()
        
    def _rebuild_cards(self):
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        for tip in self._tips:
            card = TipCard(tip)
            self.cards_layout.insertWidget(0, card)
            
    def add_tip(self, tip: OptimizerTip):
        self._tips.append(tip)
        self._rebuild_cards()
        self._update_size()
        
    def clear_tips(self):
        self._tips.clear()
        self._rebuild_cards()
        self._update_size()
        
    def get_critical_count(self) -> int:
        return sum(1 for t in self._tips if t.priority == TipPriority.CRITICAL)
        
    def get_warning_count(self) -> int:
        return sum(1 for t in self._tips if t.priority == TipPriority.WARNING)
