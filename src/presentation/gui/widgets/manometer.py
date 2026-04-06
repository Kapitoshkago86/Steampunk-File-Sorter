"""
Модуль: manometer.py
Слой: presentation.gui.widgets
Назначение: Кастомный виджет круглого манометра с анимированной стрелкой.
           Отображает значение в процентах, меняет цвет в зависимости от значения.
           Поддерживает анимацию через QPropertyAnimation.
Зависимости: PyQt6, theme
"""

import math
import random
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont, QPainterPath
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C

class Manometer(QWidget):
    def __init__(self, title="", value=0, unit="%", sz=95,
                 color=None, drift=False, parent=None):
        super().__init__(parent)
        self._title = title
        self._v = value
        self._unit = unit
        self._col = color or C.LED_AMBER
        self._sz = sz
        self.setFixedSize(sz, sz)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Анимация
        self._anim = QPropertyAnimation(self, b"angle")
        self._anim.setDuration(300)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._target_value = value

        if drift:
            t = QTimer(self)
            t.timeout.connect(self._drift)
            t.start(150)

    def _drift(self):
        new_val = max(2, min(98, self._v + random.uniform(-1.8, 1.8)))
        self.set_value(new_val)

    def get_angle(self):
        return self._v

    def set_angle(self, v):
        self._v = v
        self.update()

    angle = pyqtProperty(float, get_angle, set_angle)

    def set_value(self, v):
        self._target_value = max(0, min(100, v))
        self._anim.stop()  # останавливаем текущую анимацию
        self._anim.setStartValue(self._v)
        self._anim.setEndValue(self._target_value)
        self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._sz
        cx = cy = s / 2
        R = s / 2 - 2

        cg = QRadialGradient(QPointF(cx - R * 0.25, cy - R * 0.25), R * 1.35)
        cg.setColorAt(0, C.BR_LIGHT)
        cg.setColorAt(0.45, C.BR_BASE)
        cg.setColorAt(0.8, C.BR_DARK)
        cg.setColorAt(1, C.BG_DEEP)
        p.setBrush(QBrush(cg))
        p.setPen(QPen(C.BR_SHADOW, 1.5))
        p.drawEllipse(QRectF(cx - R, cy - R, R * 2, R * 2))

        for i in range(6):
            a = math.radians(i * 60)
            bx, by = cx + (R - 4) * math.cos(a), cy + (R - 4) * math.sin(a)
            bg2 = QRadialGradient(QPointF(bx - 0.8, by - 0.8), 3.5)
            bg2.setColorAt(0, C.BR_SHINE)
            bg2.setColorAt(1, C.BR_DARK)
            p.setBrush(QBrush(bg2))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(bx, by), 2.8, 2.8)

        dr = R * 0.80
        dg = QRadialGradient(QPointF(cx, cy - dr * 0.08), dr)
        dg.setColorAt(0, QColor("#d0ba80"))
        dg.setColorAt(0.5, QColor("#a88840"))
        dg.setColorAt(0.85, QColor("#705820"))
        dg.setColorAt(1, QColor("#3a2808"))
        p.setBrush(QBrush(dg))
        p.setPen(QPen(C.BR_SHADOW, 0.7))
        p.drawEllipse(QRectF(cx - dr, cy - dr, dr * 2, dr * 2))

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(20, 160, 40, 40)))
        p.drawPie(QRectF(cx - dr * 0.82, cy - dr * 0.82, dr * 1.64, dr * 1.64),
                  int(225 * 16), int(-270 * 0.6 * 16))
        p.setBrush(QBrush(QColor(200, 160, 10, 50)))
        p.drawPie(QRectF(cx - dr * 0.82, cy - dr * 0.82, dr * 1.64, dr * 1.64),
                  int((225 - 270 * 0.6) * 16), int(-270 * 0.2 * 16))
        p.setBrush(QBrush(QColor(200, 30, 10, 55)))
        p.drawPie(QRectF(cx - dr * 0.82, cy - dr * 0.82, dr * 1.64, dr * 1.64),
                  int((225 - 270 * 0.8) * 16), int(-270 * 0.2 * 16))

        p.save()
        p.translate(cx, cy)
        for i in range(21):
            a = math.radians(225 - i * 270 / 20)
            mj = i % 4 == 0
            md = i % 2 == 0
            tl = dr * (0.15 if mj else (0.10 if md else 0.06))
            r1 = dr * 0.86
            p.setPen(QPen(QColor("#1a0c04"), 1.7 if mj else (1.0 if md else 0.6)))
            p.drawLine(QPointF(math.cos(a) * r1, -math.sin(a) * r1),
                       QPointF(math.cos(a) * (r1 - tl), -math.sin(a) * (r1 - tl)))

        f = QFont("Courier New", max(4, int(dr * 0.15)), QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QPen(QColor("#2a1808")))
        for i, v in enumerate([0, 25, 50, 75, 100]):
            a = math.radians(225 - i * 67.5)
            d = dr * 0.62
            p.drawText(QRectF(d * math.cos(a) - 11, -d * math.sin(a) - 6, 22, 12),
                       Qt.AlignmentFlag.AlignCenter, str(v))

        na = math.radians(225 - self._v / 100 * 270)
        nl = dr * 0.69
        pw = dr * 0.040
        np_path = QPainterPath()
        perp = na + math.pi / 2
        np_path.moveTo(0, 0)
        np_path.lineTo(math.cos(perp) * pw, -math.sin(perp) * pw)
        np_path.lineTo(math.cos(na) * nl, -math.sin(na) * nl)
        np_path.lineTo(math.cos(perp + math.pi) * pw, -math.sin(perp + math.pi) * pw)
        np_path.closeSubpath()
        nc = C.LED_GREEN if self._v < 60 else (C.LED_AMBER if self._v < 80 else C.LED_HOT)
        p.fillPath(np_path, QBrush(nc))

        ag = QRadialGradient(QPointF(0, 0), dr * 0.11)
        ag.setColorAt(0, C.BR_SHINE)
        ag.setColorAt(1, C.BR_DARK)
        p.setBrush(QBrush(ag))
        p.setPen(QPen(C.BR_SHADOW, 0.8))
        p.drawEllipse(QPointF(0, 0), dr * 0.11, dr * 0.11)
        p.restore()

        p.setPen(QPen(QColor("#1c0c04")))
        p.setFont(QFont("Georgia", max(5, int(R * 0.19)), QFont.Weight.Bold))
        p.drawText(QRectF(cx - R, cy + R * 0.28, R * 2, R * 0.24), Qt.AlignmentFlag.AlignCenter, self._title)

        p.setFont(QFont("Courier New", max(6, int(R * 0.22)), QFont.Weight.Bold))
        nc2 = C.LED_GREEN if self._v < 60 else (C.LED_AMBER if self._v < 80 else C.LED_HOT)
        p.setPen(QPen(nc2.darker(140)))
        p.drawText(QRectF(cx - R, cy + R * 0.5, R * 2, R * 0.28),
                   Qt.AlignmentFlag.AlignCenter, f"{self._v:.0f}{self._unit}")
        p.end()