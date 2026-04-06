# -*- coding: utf-8 -*-
"""
Модуль: steampunk_eta_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет отображения оставшегося времени в стиле стимпанк.
Высота: 80px, горизонтальное расположение.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget
from src.presentation.gui.theme import C

class SteampunkEtaWidget(QWidget):
    """Виджет оставшегося времени в стиле стимпанк."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._seconds = 0
        self.setFixedHeight(80)
        self.setMinimumWidth(220)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    def set_eta_seconds(self, seconds: int):
        self._seconds = max(0, int(seconds))
        self.update()
        
    def _format_eta(self, total_seconds: int) -> str:
        """Форматирует секунды в читаемый формат."""
        if total_seconds < 0:
            return "—"
        
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        secs = total_seconds % 60
        
        if hours > 0:
            return f"{hours} ч {minutes} м {secs} с"
        elif minutes > 0:
            return f"{minutes} м {secs} с"
        else:
            return f"{secs} с"
        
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
        p.drawText(QRectF(0, 4, w, 16), Qt.AlignmentFlag.AlignCenter, "ОСТАЛОСЬ")
        
        # ═══════════════════════════════════════════════════════════════
        # ИКОНКА ЧАСОВ (Посередине слева)
        # ═══════════════════════════════════════════════════════════════
        clock_x = w * 0.15
        clock_y = h * 0.45
        clock_r = 12
        
        # Корпус часов
        clock_grad = QRadialGradient(QPointF(clock_x, clock_y), clock_r)
        clock_grad.setColorAt(0, C.BR_SHINE)
        clock_grad.setColorAt(0.5, C.BR_BASE)
        clock_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(clock_grad))
        p.setPen(QPen(C.BR_SHADOW, 1.5))
        p.drawEllipse(QPointF(clock_x, clock_y), clock_r, clock_r)
        
        # Циферблат
        p.setBrush(QBrush(QColor("#f0e8c0")))
        p.drawEllipse(QPointF(clock_x, clock_y), clock_r - 2, clock_r - 2)
        
        # Стрелки
        p.setPen(QPen(QColor("#b04810"), 1.5))
        p.drawLine(QPointF(clock_x, clock_y), QPointF(clock_x, clock_y - clock_r + 4))
        p.setPen(QPen(QColor("#505050"), 1))
        p.drawLine(QPointF(clock_x, clock_y), QPointF(clock_x + clock_r - 4, clock_y))
        
        # ═══════════════════════════════════════════════════════════════
        # ЗНАЧЕНИЕ (Внизу, крупно)
        # ═══════════════════════════════════════════════════════════════
        eta_text = self._format_eta(self._seconds)
        
        p.setFont(QFont("Courier New", 14, QFont.Weight.Bold))
        p.setPen(QPen(C.LED_AMBER.lighter(120), 1.5))
        p.drawText(QRectF(clock_x + 20, 35, w - clock_x - 40, 35), 
                   Qt.AlignmentFlag.AlignCenter, eta_text)
        
        p.end()
