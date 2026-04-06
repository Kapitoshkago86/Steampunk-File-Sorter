"""
Модуль: smoke_emitter.py
Слой: presentation.gui.widgets
Назначение: Виджет, эмулирующий дым из трубы. Создаёт и обновляет частицы дыма.
           Активируется через set_active(True).
Зависимости: PyQt6, particle
"""

import random
from PyQt6.QtCore import Qt, QTimer, QPointF
from PyQt6.QtGui import QPainter, QColor, QBrush, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .particle import Particle

class SmokeEmitter(QWidget):
    def __init__(self, pipe_x=None, parent=None):
        super().__init__(parent)
        self._particles: list[Particle] = []
        self._pipe_x = pipe_x or 0
        self._active = False
        self.setFixedHeight(55)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(50)

    def set_active(self, active: bool):
        self._active = active

    def _tick(self):
        if self._active and random.random() < 0.45:
            px = self._pipe_x + random.uniform(-4, 4)
            self._particles.append(Particle(
                x=px, y=self.height() - 5,
                vx=random.uniform(-0.4, 0.4),
                vy=random.uniform(-1.0, -0.5),
                life=1.0, size=random.uniform(6, 12)
            ))
        self._particles = [p for p in self._particles if p.life > 0]
        for p in self._particles:
            p.update()
        self.update()

    def paintEvent(self, _):
        if not self._particles:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for pt in self._particles:
            r = int(pt.size)
            g = QRadialGradient(QPointF(pt.x, pt.y), r)
            g.setColorAt(0.0, QColor(220, 200, 175, pt.alpha))
            g.setColorAt(0.5, QColor(190, 170, 150, pt.alpha // 2))
            g.setColorAt(1.0, QColor(160, 140, 120, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(pt.x, pt.y), r, r)
        p.end()