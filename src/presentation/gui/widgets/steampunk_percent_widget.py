# -*- coding: utf-8 -*-
"""
Модуль: steampunk_percent_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет отображения процента выполнения в стиле стимпанк.
Высота: 80px, горизонтальное расположение.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget
from src.presentation.gui.theme import C

class SteampunkPercentWidget(QWidget):
    """Виджет процента выполнения в стиле стимпанк."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self.setFixedHeight(80)
        self.setMinimumWidth(180)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    def set_value(self, value: int):
        self._value = max(0, min(100, int(value)))
        self.update()
        
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # ═══════════════════════════════════════════════════════════════
        # ФОН ПАНЕЛИ (Тёмное дерево)
        # ═══════════════════════════════════════════════════════════════
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#1a0c04"))
        bg.setColorAt(0.5, QColor("#2a1808"))
        bg.setColorAt(1, QColor("#1a0c04"))
        
        p.fillRect(0, 0, w, h, QBrush(bg))
        
        # ═══════════════════════════════════════════════════════════════
        # РАМКА (Латунь)
        # ═══════════════════════════════════════════════════════════════
        p.setPen(QPen(C.BR_DARK, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 4, 4)
        
        # Внутренняя рамка
        p.setPen(QPen(C.BR_MID, 1))
        p.drawRoundedRect(QRectF(3, 3, w - 6, h - 6), 3, 3)
        
        # ═══════════════════════════════════════════════════════════════
        # ЗАКЛЁПКИ ПО УГЛАМ
        # ═══════════════════════════════════════════════════════════════
        p.setPen(Qt.PenStyle.NoPen)
        for x, y in [(6, 6), (w - 6, 6), (6, h - 6), (w - 6, h - 6)]:
            rivet_grad = QRadialGradient(QPointF(x, y), 4)
            rivet_grad.setColorAt(0, C.BR_SHINE)
            rivet_grad.setColorAt(1, C.BR_DARK)
            p.setBrush(QBrush(rivet_grad))
            p.drawEllipse(QPointF(x, y), 3.5, 3.5)
        
        # ═══════════════════════════════════════════════════════════════
        # НАЗВАНИЕ (Вверху)
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Georgia", 9, QFont.Weight.Bold))
        p.setPen(QPen(C.TXT_PARCH, 1))
        p.drawText(QRectF(0, 4, w, 16), Qt.AlignmentFlag.AlignCenter, "ВЫПОЛНЕНО")
        
        # ═══════════════════════════════════════════════════════════════
        # ПРОГРЕСС-БАР (Посередине)
        # ═══════════════════════════════════════════════════════════════
        bar_y = 24
        bar_h = 20
        bar_x = 10
        bar_w = w - 20
        
        # Фон бара
        track_grad = QLinearGradient(0, bar_y, 0, bar_y + bar_h)
        track_grad.setColorAt(0, QColor("#0a0604"))
        track_grad.setColorAt(1, QColor("#1c0e06"))
        
        p.setBrush(QBrush(track_grad))
        p.setPen(QPen(C.BR_SHADOW, 1))
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 3, 3)
        
        # Заполнение
        if self._value > 0:
            fill_w = bar_w * self._value / 100
            
            # Цвет зависит от процента
            if self._value < 50:
                fill_col = C.LED_GREEN
            elif self._value < 80:
                fill_col = C.LED_AMBER
            else:
                fill_col = C.LED_HOT
            
            fill_grad = QLinearGradient(0, bar_y, 0, bar_y + bar_h)
            fill_grad.setColorAt(0, fill_col.lighter(140))
            fill_grad.setColorAt(0.5, fill_col)
            fill_grad.setColorAt(1, fill_col.darker(130))
            
            p.setBrush(QBrush(fill_grad))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(bar_x + 1, bar_y + 1, fill_w - 2, bar_h - 2), 2, 2)
            
            # Блик на заполнении
            shine_grad = QLinearGradient(0, bar_y, 0, bar_y + bar_h * 0.5)
            shine_grad.setColorAt(0, QColor(255, 255, 255, 50))
            shine_grad.setColorAt(1, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(shine_grad))
            p.drawRoundedRect(QRectF(bar_x + 1, bar_y + 1, fill_w - 2, bar_h * 0.45), 2, 2)
        
        # ═══════════════════════════════════════════════════════════════
        # ЗНАЧЕНИЕ (Внизу, крупно)
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Courier New", 18, QFont.Weight.Bold))
        
        # Цвет значения зависит от процента
        if self._value < 50:
            val_col = C.LED_GREEN
        elif self._value < 80:
            val_col = C.LED_AMBER
        else:
            val_col = C.LED_HOT
        
        p.setPen(QPen(val_col.lighter(120), 1.5))
        p.drawText(QRectF(0, 48, w, 28), Qt.AlignmentFlag.AlignCenter, f"{self._value}%")
        
        p.end()
