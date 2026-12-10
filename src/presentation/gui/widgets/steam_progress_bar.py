# -*- coding: utf-8 -*-
"""
Модуль: steam_progress_bar.py
Слой: presentation.gui.widgets
Назначение: Стимпанк-индикатор прогресса в виде стеклянной лабораторной трубки
            с латунными колпачками по краям, шкалой делений и светящейся жидкостью.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QPainterPath
from PyQt6.QtWidgets import QWidget, QSizePolicy

from src.presentation.gui.theme import C


class SteamProgressBar(QWidget):
    def __init__(self, color=None, h=16, parent=None):
        super().__init__(parent)
        self._v = 0
        self._col = color or C.LED_LIME
        self.setFixedHeight(h)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_value(self, v):
        old = self._v
        self._v = max(0, min(100, v))
        if self._v != old:
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            cap_w = min(8.0, w * 0.12)
            tube_x = cap_w - 2.0
            tube_w = max(4.0, w - (cap_w - 2.0) * 2.0)
            r = (h - 2.0) * 0.5

            # Стеклянная колба-основа (тёмное дымчатое стекло)
            tube_rect = QRectF(tube_x, 1.0, tube_w, h - 2.0)
            track = QPainterPath()
            track.addRoundedRect(tube_rect, r, r)
            tg = QLinearGradient(0, 1, 0, h - 1)
            tg.setColorAt(0.0, QColor("#080503"))
            tg.setColorAt(0.45, QColor("#18100a"))
            tg.setColorAt(1.0, QColor("#0b0603"))
            p.fillPath(track, QBrush(tg))

            # Светящаяся жидкость внутри трубки
            if self._v > 0 and tube_w > 4:
                fw = max(4.0, (tube_w - 2.0) * self._v / 100.0)
                fill_rect = QRectF(tube_x + 1.0, 2.0, min(tube_w - 2.0, fw), h - 4.0)
                fill = QPainterPath()
                fill.addRoundedRect(fill_rect, max(1.0, r - 1.5), max(1.0, r - 1.5))

                fg = QLinearGradient(0, 2, 0, h - 2)
                fg.setColorAt(0.0, self._col.lighter(155))
                fg.setColorAt(0.35, self._col)
                fg.setColorAt(0.75, self._col.darker(115))
                fg.setColorAt(1.0, self._col.darker(150))
                p.fillPath(fill, QBrush(fg))

                # Мениск и лёгкие пузырьки давления внутри жидкости
                p.save()
                p.setClipPath(fill)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(QColor(255, 255, 255, 70)))
                for bx in range(int(tube_x + 8), int(tube_x + fw - 4), 18):
                    p.drawEllipse(QPointF(bx, h * 0.58), 1.6, 1.6)
                    p.drawEllipse(QPointF(bx + 7, h * 0.36), 1.0, 1.0)
                p.restore()

            # Выпуклый стеклянный блик вдоль всей колбы
            glass_hl = QPainterPath()
            glass_hl.addRoundedRect(QRectF(tube_x + 2.0, 2.0, max(1.0, tube_w - 4.0), (h - 4.0) * 0.40), r * 0.6, r * 0.6)
            ghg = QLinearGradient(0, 2, 0, h * 0.48)
            ghg.setColorAt(0.0, QColor(255, 250, 235, 62))
            ghg.setColorAt(1.0, QColor(255, 250, 235, 0))
            p.fillPath(glass_hl, QBrush(ghg))

            # Гравированные деления на стекле (25%, 50%, 75%)
            p.setPen(QPen(QColor(240, 205, 120, 90), 1.0))
            for i in range(1, 4):
                tx = tube_x + tube_w * i / 4.0
                p.drawLine(QPointF(tx, 2.0), QPointF(tx, h * 0.42))
                p.drawLine(QPointF(tx, h * 0.68), QPointF(tx, h - 2.0))

            # Стеклянный контур
            p.setPen(QPen(QColor(160, 120, 55, 145), 1.1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(track)

            # Латунные торцевые колпачки по бокам трубки
            for cx in (0.5, w - cap_w - 0.5):
                cap_rect = QRectF(cx, 0.5, cap_w, h - 1.0)
                cg = QLinearGradient(0, 0.5, 0, h - 0.5)
                cg.setColorAt(0.0, C.BR_SHINE)
                cg.setColorAt(0.35, C.BR_BASE)
                cg.setColorAt(0.8, C.BR_MID)
                cg.setColorAt(1.0, C.BR_DARK)
                p.setBrush(QBrush(cg))
                p.setPen(QPen(C.BR_SHADOW, 1.0))
                p.drawRoundedRect(cap_rect, 2.2, 2.2)
        finally:
            if p.isActive():
                p.end()
