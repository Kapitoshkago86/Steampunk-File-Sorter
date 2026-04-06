# -*- coding: utf-8 -*-
"""
Модуль: steampunk_datetime_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет отображения даты и времени в стиле стимпанк.
Высота: 80px, горизонтальное расположение.
"""
from datetime import datetime
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSlot
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget
from src.presentation.gui.theme import C

class SteampunkDateTimeWidget(QWidget):
    """Виджет даты и времени в стиле стимпанк."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_time = datetime.now()
        self.setFixedHeight(80)
        self.setMinimumWidth(220)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    @pyqtSlot(datetime)
    def set_time(self, dt: datetime):
        self._current_time = dt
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
        p.drawText(QRectF(0, 4, w, 16), Qt.AlignmentFlag.AlignCenter, "ДАТА И ВРЕМЯ")
        
        # ═══════════════════════════════════════════════════════════════
        # ИКОНКА КАЛЕНДАРЯ (Посередине слева)
        # ═══════════════════════════════════════════════════════════════
        cal_x = w * 0.15
        cal_y = h * 0.45
        cal_w = 20
        cal_h = 18
        
        # Корпус календаря
        cal_grad = QLinearGradient(cal_x - cal_w/2, cal_y - cal_h/2, 
                                    cal_x + cal_w/2, cal_y + cal_h/2)
        cal_grad.setColorAt(0, C.BR_LIGHT)
        cal_grad.setColorAt(0.5, C.BR_BASE)
        cal_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(cal_grad))
        p.setPen(QPen(C.BR_SHADOW, 1.5))
        p.drawRoundedRect(QRectF(cal_x - cal_w/2, cal_y - cal_h/2, cal_w, cal_h), 2, 2)
        
        # Линии календаря
        p.setPen(QPen(C.BR_DARK, 1))
        p.drawLine(QPointF(cal_x - cal_w/2 + 3, cal_y - 3), 
                   QPointF(cal_x + cal_w/2 - 3, cal_y - 3))
        p.drawLine(QPointF(cal_x, cal_y - cal_h/2 + 2), 
                   QPointF(cal_x, cal_y + cal_h/2 - 2))
        
        # ═══════════════════════════════════════════════════════════════
        # ДАТА (Внизу слева)
        # ═══════════════════════════════════════════════════════════════
        date_str = self._current_time.strftime("%d.%m.%Y")
        
        p.setFont(QFont("Courier New", 13, QFont.Weight.Bold))
        p.setPen(QPen(C.LED_BLUE.lighter(120), 1.5))
        p.drawText(QRectF(cal_x + 15, 30, w - cal_x - 30, 20), 
                   Qt.AlignmentFlag.AlignCenter, date_str)
        
        # ═══════════════════════════════════════════════════════════════
        # ВРЕМЯ (Внизу справа)
        # ═══════════════════════════════════════════════════════════════
        time_str = self._current_time.strftime("%H:%M:%S")
        
        p.setFont(QFont("Courier New", 16, QFont.Weight.Bold))
        p.setPen(QPen(C.LED_GREEN.lighter(120), 1.5))
        p.drawText(QRectF(cal_x + 15, 50, w - cal_x - 30, 20), 
                   Qt.AlignmentFlag.AlignCenter, time_str)
        
        p.end()
