# -*- coding: utf-8 -*-
"""
Модуль: mechanical_eta_display.py
Слой: presentation.gui.widgets
Назначение: Механический дисплей ETA в стиле стимпанк с Nixie-трубками.
Отображает время до завершения в формате ЧЧ:ММ:СС.
"""
import random
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont, QPainterPath
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QVBoxLayout
from src.presentation.gui.theme import C

class MechanicalDigit(QWidget):
    """Одна цифра в стиле Nixie-трубки с механическим корпусом."""
    
    def __init__(self, char="0", tube_w=28, parent=None):
        super().__init__(parent)
        self._char = char
        self._glow = 1.0
        self._flicker_timer = QTimer(self)
        self._flicker_timer.timeout.connect(self._flicker)
        self._flicker_timer.start(random.randint(2000, 5000))
        self.setFixedSize(tube_w, int(tube_w * 2.1))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    def set_char(self, c: str):
        if self._char != c:
            self._char = c
            self._glow = 1.3  # Вспышка при изменении
            self.update()
            
    def _flicker(self):
        self._glow = random.uniform(0.85, 1.0)
        self.update()
        
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # ═══════════════════════════════════════════════════════════════
        # МЕТАЛЛИЧЕСКИЙ КОРПУС
        # ═══════════════════════════════════════════════════════════════
        body_grad = QLinearGradient(0, 0, w, 0)
        body_grad.setColorAt(0, C.BR_DARK)
        body_grad.setColorAt(0.3, C.BR_MID)
        body_grad.setColorAt(0.7, C.BR_MID)
        body_grad.setColorAt(1, C.BR_DARK)
        
        p.setBrush(QBrush(body_grad))
        p.setPen(QPen(C.BR_SHADOW, 1.5))
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 4, 4)
        
        # Заклёпки по углам
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(C.BR_SHINE))
        for x, y in [(5, 5), (w - 5, 5), (5, h - 5), (w - 5, h - 5)]:
            p.drawEllipse(QPointF(x, y), 2, 2)
        
        # ═══════════════════════════════════════════════════════════════
        # СТЕКЛЯННАЯ КОЛБА
        # ═══════════════════════════════════════════════════════════════
        glass_path = QPainterPath()
        glass_path.addRoundedRect(QRectF(5, 5, w - 10, h - 15), 3, 3)
        
        glass_grad = QLinearGradient(0, 0, w, 0)
        glass_grad.setColorAt(0, QColor(30, 25, 20, 160))
        glass_grad.setColorAt(0.5, QColor(20, 15, 10, 120))
        glass_grad.setColorAt(1, QColor(30, 25, 20, 160))
        
        p.fillPath(glass_path, QBrush(glass_grad))
        p.setPen(QPen(QColor(80, 60, 40, 80), 1))
        p.drawPath(glass_path)
        
        # ═══════════════════════════════════════════════════════════════
        # СЕТКА ВНУТРИ (АНОД)
        # ═══════════════════════════════════════════════════════════════
        p.setPen(QPen(QColor(120, 100, 60, 25), 0.5))
        for x in range(int(w * 0.25), int(w * 0.75), 3):
            p.drawLine(x, int(h * 0.15), x, int(h * 0.7))
        for y in range(int(h * 0.15), int(h * 0.7), 3):
            p.drawLine(int(w * 0.25), y, int(w * 0.75), y)
        
        # ═══════════════════════════════════════════════════════════════
        # СВЕЧЕНИЕ ЦИФРЫ (NEON)
        # ═══════════════════════════════════════════════════════════════
        if self._char.strip():
            brightness = min(1.5, self._glow)
            
            # Заднее свечение
            glow1 = QRadialGradient(QPointF(w / 2, h / 2), w * 0.7)
            glow1.setColorAt(0, QColor(255, 180, 80, int(100 * brightness)))
            glow1.setColorAt(1, QColor(255, 100, 20, 0))
            
            p.setBrush(QBrush(glow1))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(w * 0.1, h * 0.15, w * 0.8, h * 0.55))
            
            # Цифра
            f = QFont("Georgia", int(h * 0.45), QFont.Weight.Bold)
            p.setFont(f)
            
            # Внешнее свечение
            p.setPen(QPen(QColor(255, 150, 50, int(180 * brightness)), 3))
            p.drawText(QRectF(0, h * 0.1, w, h * 0.6),
                       Qt.AlignmentFlag.AlignCenter, self._char)
            
            # Яркая нить
            p.setPen(QPen(QColor(255, 220, 150, int(255 * brightness))))
            p.drawText(QRectF(0, h * 0.1, w, h * 0.6),
                       Qt.AlignmentFlag.AlignCenter, self._char)
        
        # ═══════════════════════════════════════════════════════════════
        # БЛИК НА СТЕКЛЕ
        # ═══════════════════════════════════════════════════════════════
        glare = QLinearGradient(w * 0.2, 0, w * 0.5, 0)
        glare.setColorAt(0, QColor(255, 255, 255, 35))
        glare.setColorAt(1, QColor(255, 255, 255, 0))
        
        p.setBrush(QBrush(glare))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(w * 0.18, h * 0.15, w * 0.12, h * 0.45), 3, 3)
        
        p.end()


class MechanicalEtaDisplay(QWidget):
    """Дисплей ETA с тремя секциями (ЧЧ:ММ:СС) в стиле стимпанк."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hours = 0
        self._minutes = 0
        self._seconds = 0
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Заголовок
        title = QLabel("ETA")
        title.setStyleSheet(
            "font-family:'Courier New'; font-size:8px; font-weight:bold; "
            "color:#a08050; letter-spacing:1px; background:transparent;"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Контейнер для цифр
        digits_w = QWidget()
        digits_l = QHBoxLayout(digits_w)
        digits_l.setContentsMargins(0, 0, 0, 0)
        digits_l.setSpacing(1)
        
        # Часы (2 цифры)
        self._hour_tubes = []
        for _ in range(2):
            t = MechanicalDigit("0", 24)
            self._hour_tubes.append(t)
            digits_l.addWidget(t)
        
        # Разделитель
        sep1 = QLabel(":")
        sep1.setStyleSheet("color:#c89020; font-size:16px; font-weight:bold;")
        digits_l.addWidget(sep1)
        
        # Минуты (2 цифры)
        self._min_tubes = []
        for _ in range(2):
            t = MechanicalDigit("0", 24)
            self._min_tubes.append(t)
            digits_l.addWidget(t)
        
        # Разделитель
        sep2 = QLabel(":")
        sep2.setStyleSheet("color:#c89020; font-size:16px; font-weight:bold;")
        digits_l.addWidget(sep2)
        
        # Секунды (2 цифры)
        self._sec_tubes = []
        for _ in range(2):
            t = MechanicalDigit("0", 24)
            self._sec_tubes.append(t)
            digits_l.addWidget(t)
        
        layout.addWidget(title)
        layout.addWidget(digits_w)
        
        self.setMinimumWidth(180)
        self.setFixedHeight(65)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
    def set_eta_seconds(self, seconds: int):
        """Устанавливает время в секундах и обновляет дисплей."""
        seconds = max(0, int(seconds))
        
        hours = min(99, seconds // 3600)
        minutes = min(99, (seconds % 3600) // 60)
        secs = min(99, seconds % 60)
        
        if (self._hours != hours or self._minutes != minutes or self._seconds != secs):
            self._hours = hours
            self._minutes = minutes
            self._seconds = secs
            
            # Обновляем цифры
            self._hour_tubes[0].set_char(str(hours // 10))
            self._hour_tubes[1].set_char(str(hours % 10))
            self._min_tubes[0].set_char(str(minutes // 10))
            self._min_tubes[1].set_char(str(minutes % 10))
            self._sec_tubes[0].set_char(str(secs // 10))
            self._sec_tubes[1].set_char(str(secs % 10))
            
            self.update()
    
    def reset(self):
        """Сбрасывает дисплей на 00:00:00."""
        self.set_eta_seconds(0)
    
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # Фон панели
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#1a0c04"))
        bg.setColorAt(1, QColor("#0d0804"))
        
        p.fillRect(0, 0, w, h, QBrush(bg))
        
        # Рамка
        p.setPen(QPen(C.BR_DARK, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 4, 4)
        
        # Декоративные линии
        p.setPen(QPen(C.BR_MID, 0.5))
        p.drawLine(QPointF(5, h - 3), QPointF(w - 5, h - 3))
        
        p.end()
