# -*- coding: utf-8 -*-
"""
Модуль: brass_gauge.py
Слой: presentation.gui.widgets
Назначение: Круглый манометр в латунной оправе для отображения процентов.
Богатый стимпанк-дизайн с заклёпками, градиентами и анимированной стрелкой.
"""
import math
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, pyqtProperty
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont, QPainterPath, QConicalGradient
from PyQt6.QtWidgets import QWidget
from src.presentation.gui.theme import C

class BrassGauge(QWidget):
    """Круглый манометр в латунной оправе для отображения процентов (0-100%)."""
    
    def __init__(self, value=0, title="%", sz=90, parent=None):
        super().__init__(parent)
        self._value = max(0, min(100, value))
        self._target_value = self._value
        self._title = title
        self._sz = sz
        self.setFixedSize(sz, sz)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Анимация плавного движения стрелки
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._animate)
        self._anim_timer.start(16)  # ~60 FPS
        self._anim_speed = 0.15  # Коэффициент сглаживания
        
    def set_value(self, value):
        """Устанавливает целевое значение (анимируется)."""
        self._target_value = max(0, min(100, int(value)))
        
    def _animate(self):
        """Плавная анимация стрелки к целевому значению."""
        diff = self._target_value - self._value
        if abs(diff) > 0.5:
            self._value += diff * self._anim_speed
            self.update()
        elif abs(diff) > 0.01:
            self._value = self._target_value
            self.update()
            
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        s = self._sz
        cx = cy = s / 2
        R = s / 2 - 3  # Радиус корпуса
        
        # ═══════════════════════════════════════════════════════════════
        # ВНЕШНЯЯ ОПРАВА (Латунь с градиентом)
        # ═══════════════════════════════════════════════════════════════
        outer_grad = QRadialGradient(QPointF(cx - R*0.3, cy - R*0.3), R * 1.4)
        outer_grad.setColorAt(0, C.BR_LIGHT)
        outer_grad.setColorAt(0.3, C.BR_BASE)
        outer_grad.setColorAt(0.7, C.BR_MID)
        outer_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(outer_grad))
        p.setPen(QPen(C.BR_SHADOW, 2))
        p.drawEllipse(QPointF(cx, cy), R, R)
        
        # Внутренняя фаска
        inner_grad = QRadialGradient(QPointF(cx - R*0.2, cy - R*0.2), R * 0.9)
        inner_grad.setColorAt(0, C.BR_MID)
        inner_grad.setColorAt(0.5, C.BR_DARK)
        inner_grad.setColorAt(1, C.BG_DEEP)
        
        p.setBrush(QBrush(inner_grad))
        p.setPen(QPen(C.BR_DARK, 1.5))
        p.drawEllipse(QPointF(cx, cy), R - 4, R - 4)
        
        # ═══════════════════════════════════════════════════════════════
        # ЗАКЛЁПКИ ПО КРУГУ (4 штуки)
        # ═══════════════════════════════════════════════════════════════
        p.setPen(Qt.PenStyle.NoPen)
        for angle in [0, 90, 180, 270]:
            rad = math.radians(angle)
            rx = cx + (R - 6) * math.cos(rad)
            ry = cy + (R - 6) * math.sin(rad)
            
            rivet_grad = QRadialGradient(QPointF(rx, ry), 4)
            rivet_grad.setColorAt(0, C.BR_SHINE)
            rivet_grad.setColorAt(0.5, C.BR_BASE)
            rivet_grad.setColorAt(1, C.BR_DARK)
            
            p.setBrush(QBrush(rivet_grad))
            p.drawEllipse(QPointF(rx, ry), 3.5, 3.5)
        
        # ═══════════════════════════════════════════════════════════════
        # ЦИФЕРБЛАТ (Пергамент/Медь)
        # ═══════════════════════════════════════════════════════════════
        dial_r = R - 12
        dial_grad = QRadialGradient(QPointF(cx, cy), dial_r)
        dial_grad.setColorAt(0, QColor("#d4b880"))
        dial_grad.setColorAt(0.6, QColor("#a88848"))
        dial_grad.setColorAt(1, QColor("#705828"))
        
        p.setBrush(QBrush(dial_grad))
        p.setPen(QPen(C.BR_DARK, 1))
        p.drawEllipse(QPointF(cx, cy), dial_r, dial_r)
        
        # Декоративные кольца
        p.setPen(QPen(C.BR_MID, 0.8))
        p.drawEllipse(QPointF(cx, cy), dial_r - 3, dial_r - 3)
        p.setPen(QPen(C.BR_SHADOW, 0.5))
        p.drawEllipse(QPointF(cx, cy), dial_r - 6, dial_r - 6)
        
        # ═══════════════════════════════════════════════════════════════
        # ДЕЛЕНИЯ (0-100)
        # ═══════════════════════════════════════════════════════════════
        p.save()
        p.translate(cx, cy)
        
        for i in range(0, 101, 5):
            angle = math.radians(225 - (i / 100) * 270)  # От -135° до +135°
            is_major = (i % 25 == 0)
            is_minor = (i % 10 == 0)
            
            if is_major:
                tl = 10
                pw = 2
                col = C.BR_DARK
            elif is_minor:
                tl = 6
                pw = 1.5
                col = C.BR_MID
            else:
                tl = 3
                pw = 0.8
                col = C.BR_MID
            
            r1 = dial_r - 8
            r2 = dial_r - 8 - tl
            
            p.setPen(QPen(col, pw))
            x1 = math.cos(angle) * r1
            y1 = -math.sin(angle) * r1
            x2 = math.cos(angle) * r2
            y2 = -math.sin(angle) * r2
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        
        # ═══════════════════════════════════════════════════════════════
        # ЦИФРЫ (0, 25, 50, 75, 100)
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Georgia", 8, QFont.Weight.Bold))
        p.setPen(QPen(C.BG_DEEP, 1))
        
        for val in [0, 25, 50, 75, 100]:
            angle = math.radians(225 - (val / 100) * 270)
            r = dial_r - 22
            x = math.cos(angle) * r - 6
            y = -math.sin(angle) * r - 6
            p.drawText(QRectF(x, y, 14, 14), Qt.AlignmentFlag.AlignCenter, str(val))
        
        # ═══════════════════════════════════════════════════════════════
        # ЦВЕТНЫЕ СЕКТОРА (Зелёный/Жёлтый/Красный)
        # ═══════════════════════════════════════════════════════════════
        # Зелёная зона (0-60%)
        green_grad = QConicalGradient(QPointF(cx, cy), 225)
        green_grad.setColorAt(0, QColor(60, 140, 40, 40))
        green_grad.setColorAt(0.6, QColor(60, 140, 40, 40))
        green_grad.setColorAt(0.61, QColor(0, 0, 0, 0))
        green_grad.setColorAt(1, QColor(0, 0, 0, 0))
        
        p.setBrush(QBrush(green_grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), dial_r - 28, dial_r - 28)
        
        # Жёлтая зона (60-80%)
        yellow_grad = QConicalGradient(QPointF(cx, cy), 225 - 0.6 * 270)
        yellow_grad.setColorAt(0, QColor(200, 160, 10, 50))
        yellow_grad.setColorAt(0.2, QColor(200, 160, 10, 50))
        yellow_grad.setColorAt(0.21, QColor(0, 0, 0, 0))
        
        p.setBrush(QBrush(yellow_grad))
        p.drawEllipse(QPointF(cx, cy), dial_r - 28, dial_r - 28)
        
        # Красная зона (80-100%)
        red_grad = QConicalGradient(QPointF(cx, cy), 225 - 0.8 * 270)
        red_grad.setColorAt(0, QColor(200, 30, 10, 60))
        red_grad.setColorAt(0.2, QColor(200, 30, 10, 60))
        red_grad.setColorAt(0.21, QColor(0, 0, 0, 0))
        
        p.setBrush(QBrush(red_grad))
        p.drawEllipse(QPointF(cx, cy), dial_r - 28, dial_r - 28)
        
        # ═══════════════════════════════════════════════════════════════
        # СТРЕЛКА (Анимированная)
        # ═══════════════════════════════════════════════════════════════
        needle_angle = math.radians(225 - (self._value / 100) * 270)
        needle_len = dial_r - 32
        needle_base = 12
        
        needle_path = QPainterPath()
        needle_path.moveTo(0, 0)
        needle_path.lineTo(math.cos(needle_angle) * needle_len, -math.sin(needle_angle) * needle_len)
        needle_path.lineTo(math.cos(needle_angle + 0.08) * needle_base, -math.sin(needle_angle + 0.08) * needle_base)
        needle_path.closeSubpath()
        
        # Цвет стрелки зависит от значения
        if self._value < 60:
            needle_col = C.LED_GREEN
        elif self._value < 80:
            needle_col = C.LED_AMBER
        else:
            needle_col = C.LED_HOT
        
        needle_grad = QLinearGradient(
            QPointF(0, 0),
            QPointF(math.cos(needle_angle) * needle_len, -math.sin(needle_angle) * needle_len)
        )
        needle_grad.setColorAt(0, needle_col.darker(150))
        needle_grad.setColorAt(0.5, needle_col)
        needle_grad.setColorAt(1, needle_col.lighter(120))
        
        p.setBrush(QBrush(needle_grad))
        p.setPen(QPen(C.BR_DARK, 1))
        p.drawPath(needle_path)
        
        # Тень от стрелки
        p.setPen(Qt.PenStyle.NoPen)
        shadow_grad = QRadialGradient(QPointF(0, 0), needle_len)
        shadow_grad.setColorAt(0, QColor(0, 0, 0, 80))
        shadow_grad.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(shadow_grad))
        p.drawPath(needle_path)
        
        # ═══════════════════════════════════════════════════════════════
        # ЦЕНТРАЛЬНАЯ ЗАКЛЁПКА
        # ═══════════════════════════════════════════════════════════════
        center_grad = QRadialGradient(QPointF(cx, cy), 10)
        center_grad.setColorAt(0, C.BR_SHINE)
        center_grad.setColorAt(0.4, C.BR_BASE)
        center_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(center_grad))
        p.setPen(QPen(C.BR_SHADOW, 1.5))
        p.drawEllipse(QPointF(cx, cy), 9, 9)
        
        p.setBrush(QBrush(C.BR_MID))
        p.drawEllipse(QPointF(cx, cy), 5, 5)
        
        p.restore()
        
        # ═══════════════════════════════════════════════════════════════
        # ЗАГОЛОВОК (%)
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        p.setPen(QPen(C.BG_DEEP, 1))
        p.drawText(QRectF(cx - 20, cy + R * 0.35, 40, 20), 
                   Qt.AlignmentFlag.AlignCenter, self._title)
        
        # ═══════════════════════════════════════════════════════════════
        # ЦИФРОВОЕ ЗНАЧЕНИЕ В ЦЕНТРЕ
        # ═══════════════════════════════════════════════════════════════
        p.setFont(QFont("Georgia", 14, QFont.Weight.Bold))
        val_col = needle_col
        p.setPen(QPen(val_col.darker(120), 1.5))
        p.drawText(QRectF(cx - 25, cy - 10, 50, 25),
                   Qt.AlignmentFlag.AlignCenter, f"{int(self._value):02d}")
        
        p.end()
