# -*- coding: utf-8 -*-
"""
Модуль: smoke_emitter.py
Слой: presentation.gui.widgets
Назначение: Виджет, эмулирующий тёплый пар/дым из медных паровых клапанов.
           Активируется через set_active(True).
Зависимости: PyQt6, particle
"""

import random
from typing import Optional

from PyQt6.QtCore import QPointF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QPainter, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .particle import Particle


class SmokeEmitter(QWidget):
    """Эмиттер частиц пара/дыма с настраиваемой точкой выхода из сопла."""

    def __init__(
        self,
        pipe_x: Optional[float] = None,
        parent: Optional[QWidget] = None,
        spawn_y: Optional[float] = None,
    ):
        super().__init__(parent)
        self._particles: list[Particle] = []
        self._pipe_x = pipe_x
        self._spawn_y = spawn_y
        self._active = False
        self._animations_enabled = True
        self.setFixedHeight(44)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if not self._animations_enabled:
            self._timer.stop()
            self._particles.clear()
            self.update()
        elif self._active and self.isVisible() and not self._timer.isActive():
            self._timer.start(50)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active and self._animations_enabled and self.isVisible() and not self._timer.isActive():
            self._timer.start(50)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._animations_enabled and (self._active or self._particles) and not self._timer.isActive():
            self._timer.start(50)

    def _tick(self) -> None:
        if self._active and random.random() < 0.45:
            center_x = self._pipe_x if self._pipe_x is not None else (self.width() / 2.0)
            spawn_y = self._spawn_y if self._spawn_y is not None else max(8.0, self.height() - 18.0)
            px = center_x + random.uniform(-3.0, 3.0)
            self._particles.append(Particle(
                x=px,
                y=spawn_y,
                vx=random.uniform(-0.38, 0.38),
                vy=random.uniform(-0.85, -0.42),
                life=1.0,
                size=random.uniform(4.5, 9.5),
            ))
        self._particles = [pt for pt in self._particles if pt.life > 0]
        for pt in self._particles:
            pt.update(0.05)
        if not self._active and not self._particles:
            self._timer.stop()
        self.update()

    def paintEvent(self, _) -> None:
        if not self._particles:
            return
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            for pt in self._particles:
                r = max(1.5, float(pt.size))
                alpha = max(0, min(255, int(pt.alpha)))
                g = QRadialGradient(QPointF(pt.x, pt.y), r)
                g.setColorAt(0.0, QColor(235, 218, 192, alpha))
                g.setColorAt(0.48, QColor(208, 188, 160, alpha // 2))
                g.setColorAt(1.0, QColor(185, 165, 140, 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(pt.x, pt.y), r, r)
        finally:
            if p.isActive():
                p.end()
