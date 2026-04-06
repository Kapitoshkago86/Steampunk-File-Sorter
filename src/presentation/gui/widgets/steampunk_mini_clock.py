# -*- coding: utf-8 -*-
"""
Модуль: steampunk_mini_clock.py
Слой: presentation.gui.widgets
Назначение: Компактные аналоговые часы в стиле стимпанк для нижней панели.
Отображает текущее системное время.
"""
import math
from datetime import datetime
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSlot
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont
from PyQt6.QtWidgets import QWidget
from src.presentation.gui.theme import C

class SteampunkMiniClock(QWidget):
    """Компактные аналоговые часы в стиле стимпанк (60x60px)."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(70, 70)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._current_time = datetime.now()
        
    @pyqtSlot(datetime)
    def set_time(self, dt: datetime):
        """Устанавливает отображаемое время."""
        self._current_time = dt
        self.update()
        
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        w = self.width()
        h = self.height()
        center = QPointF(w / 2, h / 2)
        radius = min(w, h) * 0.4
        
        # ═══════════════════════════════════════════════════════════════
        # ВНЕШНЯЯ ОПРАВА (Медь)
        # ═══════════════════════════════════════════════════════════════
        outer_grad = QRadialGradient(center - QPointF(3, 3), radius * 1.3)
        outer_grad.setColorAt(0, C.BR_LIGHT)
        outer_grad.setColorAt(0.5, C.BR_BASE)
        outer_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(outer_grad))
        p.setPen(QPen(C.BR_SHADOW, 2))
        p.drawEllipse(center, radius + 6, radius + 6)
        
        # Внутренняя фаска
        inner_grad = QRadialGradient(center - QPointF(2, 2), radius * 0.9)
        inner_grad.setColorAt(0, C.BR_MID)
        inner_grad.setColorAt(1, C.BG_DEEP)
        
        p.setBrush(QBrush(inner_grad))
        p.setPen(QPen(C.BR_DARK, 1.5))
        p.drawEllipse(center, radius + 3, radius + 3)
        
        # ═══════════════════════════════════════════════════════════════
        # ЦИФЕРБЛАТ (Пергамент)
        # ═══════════════════════════════════════════════════════════════
        dial_grad = QRadialGradient(center, radius)
        dial_grad.setColorAt(0, QColor("#e8d8b8"))
        dial_grad.setColorAt(0.7, QColor("#c8b080"))
        dial_grad.setColorAt(1, QColor("#a08050"))
        
        p.setBrush(QBrush(dial_grad))
        p.setPen(QPen(C.BR_MID, 1))
        p.drawEllipse(center, radius, radius)
        
        # Декоративное кольцо
        p.setPen(QPen(C.BR_BASE, 0.8))
        p.drawEllipse(center, radius - 2, radius - 2)
        
        # ═══════════════════════════════════════════════════════════════
        # ЗАКЛЁПКИ (4 штуки)
        # ═══════════════════════════════════════════════════════════════
        p.setPen(Qt.PenStyle.NoPen)
        for angle in [0, 90, 180, 270]:
            rad = math.radians(angle)
            rx = center.x() + (radius - 3) * math.cos(rad)
            ry = center.y() + (radius - 3) * math.sin(rad)
            
            rivet_grad = QRadialGradient(QPointF(rx, ry), 3)
            rivet_grad.setColorAt(0, C.BR_SHINE)
            rivet_grad.setColorAt(1, C.BR_DARK)
            
            p.setBrush(QBrush(rivet_grad))
            p.drawEllipse(QPointF(rx, ry), 2.5, 2.5)
        
        # ═══════════════════════════════════════════════════════════════
        # ДЕЛЕНИЯ (12 часов)
        # ═══════════════════════════════════════════════════════════════
        p.save()
        p.translate(center.x(), center.y())
        
        for i in range(12):
            angle = math.radians(90 - i * 30)
            is_major = (i % 3 == 0)
            
            if is_major:
                tl = 6
                pw = 2
                col = C.BR_DARK
            else:
                tl = 3
                pw = 1
                col = C.BR_MID
            
            r1 = radius - 4
            r2 = radius - 4 - tl
            
            p.setPen(QPen(col, pw))
            x1 = math.cos(angle) * r1
            y1 = -math.sin(angle) * r1
            x2 = math.cos(angle) * r2
            y2 = -math.sin(angle) * r2
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        
        # ═══════════════════════════════════════════════════════════════
        # ЧАСОВАЯ СТРЕЛКА
        # ═══════════════════════════════════════════════════════════════
        hour = self._current_time.hour % 12
        minute = self._current_time.minute
        hour_angle = math.radians(90 - (hour * 30 + minute * 0.5))
        hour_len = radius * 0.45
        
        hx = math.cos(hour_angle) * hour_len
        hy = -math.sin(hour_angle) * hour_len
        
        p.setPen(QPen(QColor("#b04810"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, 0), QPointF(hx, hy))
        
        # ═══════════════════════════════════════════════════════════════
        # МИНУТНАЯ СТРЕЛКА
        # ═══════════════════════════════════════════════════════════════
        min_angle = math.radians(90 - minute * 6)
        min_len = radius * 0.65
        
        mx = math.cos(min_angle) * min_len
        my = -math.sin(min_angle) * min_len
        
        p.setPen(QPen(QColor("#505050"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, 0), QPointF(mx, my))
        
        # ═══════════════════════════════════════════════════════════════
        # СЕКУНДНАЯ СТРЕЛКА (Тонкая, красная)
        # ═══════════════════════════════════════════════════════════════
        second = self._current_time.second
        sec_angle = math.radians(90 - second * 6)
        sec_len = radius * 0.7
        
        sx = math.cos(sec_angle) * sec_len
        sy = -math.sin(sec_angle) * sec_len
        
        p.setPen(QPen(QColor("#d03020"), 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, 0), QPointF(sx, sy))
        
        # ═══════════════════════════════════════════════════════════════
        # ЦЕНТРАЛЬНАЯ ЗАКЛЁПКА
        # ═══════════════════════════════════════════════════════════════
        center_grad = QRadialGradient(QPointF(0, 0), 6)
        center_grad.setColorAt(0, C.BR_SHINE)
        center_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(center_grad))
        p.setPen(QPen(C.BR_SHADOW, 1))
        p.drawEllipse(QPointF(0, 0), 5, 5)
        
        p.setBrush(QBrush(C.BR_MID))
        p.drawEllipse(QPointF(0, 0), 2.5, 2.5)
        
        p.restore()
        
        p.end()
