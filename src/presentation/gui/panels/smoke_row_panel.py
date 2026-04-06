# -*- coding: utf-8 -*-
"""
Модуль: smoke_row_panel.py
Слой: presentation.gui.panels
Назначение: Панель с двумя дымящими трубами (SmokeEmitter) и декоративной
           горизонтальной трубой. Активируется при выполнении операций.
Зависимости: PyQt6, виджеты (smoke_emitter), theme

РЕДИЗАЙН: Труба с более богатым медным градиентом, закруглёнными торцами,
улучшенными кольцами крепления и заклёпками с радиальным градиентом.
ИСПРАВЛЕНИЯ: добавлен setRenderHint(Antialiasing) в _HPipe.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import (
    QPainter, QBrush, QColor, QLinearGradient,
    QPen, QRadialGradient
)
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QSizePolicy

from src.presentation.gui.widgets.smoke_emitter import SmokeEmitter
from src.presentation.gui.theme import C


class SmokeRowPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(55)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Левый дымоход
        left_pipe = QWidget()
        left_pipe.setFixedWidth(42)
        left_pipe.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        ll = QVBoxLayout(left_pipe)
        ll.setContentsMargins(10, 0, 10, 0)
        ll.setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.smoke_left = SmokeEmitter(20)
        ll.addWidget(self.smoke_left)
        layout.addWidget(left_pipe)

        # Горизонтальная труба
        self.pipe_widget = _HPipe()
        self.pipe_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.pipe_widget.setFixedHeight(24)
        layout.addWidget(self.pipe_widget, 1, Qt.AlignmentFlag.AlignVCenter)

        # Правый дымоход
        right_pipe = QWidget()
        right_pipe.setFixedWidth(42)
        right_pipe.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        rl = QVBoxLayout(right_pipe)
        rl.setContentsMargins(10, 0, 10, 0)
        rl.setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.smoke_right = SmokeEmitter(20)
        rl.addWidget(self.smoke_right)
        layout.addWidget(right_pipe)

    def set_active(self, active: bool):
        self.smoke_left.set_active(active)
        self.smoke_right.set_active(active)


class _HPipe(QWidget):
    """Декоративная горизонтальная медная труба с кольцами и заклёпками."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)   # ИСПРАВЛЕНО: было отсутствует
        w, h = self.width(), self.height()
        cy = h // 2
        r = h // 2 - 2   # радиус трубы

        # ── Основной корпус трубы ────────────────────────
        g = QLinearGradient(0, cy - r, 0, cy + r)
        g.setColorAt(0.00, QColor("#0e0800"))
        g.setColorAt(0.10, QColor("#5a3808"))
        g.setColorAt(0.25, QColor("#a07020"))
        g.setColorAt(0.45, QColor("#d4a030"))
        g.setColorAt(0.50, QColor("#f0d060"))   # блик по центру
        g.setColorAt(0.60, QColor("#c09030"))
        g.setColorAt(0.78, QColor("#8a5a18"))
        g.setColorAt(0.90, QColor("#4a2e08"))
        g.setColorAt(1.00, QColor("#0e0800"))
        p.setBrush(QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(0, cy - r, w, r * 2, r, r)

        # Тени по краям трубы (тёмные полосы)
        p.setPen(QPen(QColor("#0a0600"), 1))
        p.drawLine(0, cy - r, w, cy - r)
        p.drawLine(0, cy + r, w, cy + r)

        # ── Кольца крепления ────────────────────────────
        for x in range(30, w - 20, 90):
            ring_g = QLinearGradient(0, cy - r - 1, 0, cy + r + 1)
            ring_g.setColorAt(0.0, QColor("#0e0800"))
            ring_g.setColorAt(0.3, QColor("#9a6818"))
            ring_g.setColorAt(0.5, QColor("#e0a830"))
            ring_g.setColorAt(0.7, QColor("#9a6818"))
            ring_g.setColorAt(1.0, QColor("#0e0800"))
            p.setBrush(QBrush(ring_g))
            p.setPen(QPen(QColor("#2a1800"), 0.5))
            p.drawRoundedRect(x, cy - r - 1, 12, r * 2 + 2, 2, 2)

            # Заклёпки на кольце
            for ry in (cy - r + 2, cy + r - 3):
                rg = QRadialGradient(x + 4, ry, 4)
                rg.setColorAt(0.0, QColor("#f8e878"))
                rg.setColorAt(0.6, QColor("#c89030"))
                rg.setColorAt(1.0, QColor("#5a3808"))
                p.setBrush(QBrush(rg))
                p.setPen(QPen(QColor("#2a1800"), 0.5))
                p.drawEllipse(x + 2, ry - 2, 5, 5)

        # ── Торцевые фланцы ──────────────────────────────
        for fx in (0, w - 10):
            flange_g = QLinearGradient(0, cy - r - 2, 0, cy + r + 2)
            flange_g.setColorAt(0.0, QColor("#0a0600"))
            flange_g.setColorAt(0.4, QColor("#b07820"))
            flange_g.setColorAt(0.6, QColor("#d4a030"))
            flange_g.setColorAt(1.0, QColor("#0a0600"))
            p.setBrush(QBrush(flange_g))
            p.setPen(QPen(QColor("#3a2008"), 0.5))
            p.drawRoundedRect(fx, cy - r - 2, 10, r * 2 + 4, 2, 2)

        p.end()
