# -*- coding: utf-8 -*-
"""
Модуль: gnome_spotlight.py
Слой: presentation.gui.widgets
Назначение: Прозрачный click-through слой подсветки кнопок и приборов, о которых
            рассказывает гном-помощник (пульсирующая рамка, уголки и стрелка).
"""
import math
import time
from typing import List, Optional

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QScrollArea, QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_icons import draw_victorian_corners


class SpotlightHighlightOverlay(QWidget):
    """Пульсирующая латунная подсветка выбранных кнопок поверх окна (пропускает клики насквозь)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._targets: List[QWidget] = []
        self._accent = QColor(C.BR_SHINE)
        self._enabled = True
        self._animations_enabled = True
        self._phase = 0.0
        self._last_t = time.monotonic()
        self._dirty_bounds = QRect()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.sync_geometry()
        self.hide()

    def sync_geometry(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())

    def set_targets(self, widgets: List[QWidget], accent: Optional[QColor] = None) -> None:
        self._targets = [w for w in widgets if w is not None]
        if accent is not None:
            self._accent = QColor(accent)
        self.sync_geometry()
        if self._enabled and self._targets:
            self.show()
            self._sync_timer()
        else:
            self.hide()
            self._timer.stop()
        self.update()

    def clear(self) -> None:
        if not self._targets:
            return
        self._targets.clear()
        self._timer.stop()
        self.hide()
        self.update()

    def set_highlight_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if self._enabled and self._targets:
            self.sync_geometry()
            self.show()
            self._sync_timer()
        else:
            self._timer.stop()
            self.hide()
        self.update()

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        self._sync_timer()
        self.update()

    def _sync_timer(self) -> None:
        if self._enabled and self._animations_enabled and self._targets and self.isVisible():
            if not self._timer.isActive():
                self._last_t = time.monotonic()
                self._timer.start(150)
        else:
            self._timer.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def _compute_dirty_rect(self) -> QRect:
        parent = self.parentWidget()
        if parent is None or not self._targets:
            return QRect()
        combined = QRect()
        for target in self._targets:
            if target is None or not target.isVisible() or target.width() <= 0 or target.height() <= 0:
                continue
            tl = target.mapTo(parent, QPoint(0, 0))
            r = QRect(tl.x() - 22, tl.y() - 14, target.width() + 44, target.height() + 28)
            combined = r if combined.isEmpty() else combined.united(r)
        return combined.intersected(self.rect())

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.25, max(0.01, now - self._last_t))
        self._last_t = now
        self._phase += dt * 4.2
        cur_dirty = self._compute_dirty_rect()
        update_area = cur_dirty if self._dirty_bounds.isEmpty() else self._dirty_bounds.united(cur_dirty)
        self._dirty_bounds = cur_dirty
        if not update_area.isEmpty():
            self.update(update_area)
        else:
            self.update()

    def paintEvent(self, _event) -> None:
        if not self._enabled or not self._targets:
            return
        parent = self.parentWidget()
        if parent is None:
            return
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pulse = (0.5 + 0.5 * math.sin(self._phase)) if self._animations_enabled else 0.85
            parent_rect = self.rect()

            for target in self._targets:
                if target is None or not target.isVisible() or target.width() <= 0 or target.height() <= 0:
                    continue
                if target.visibleRegion().isEmpty():
                    continue
                tl = target.mapTo(parent, QPoint(0, 0))
                rect = QRectF(float(tl.x()), float(tl.y()), float(target.width()), float(target.height()))
                rect = self._clip_to_scroll_ancestors(target, rect, parent)
                if rect.isEmpty() or rect.height() < 6.0 or rect.width() < 6.0:
                    continue
                if not parent_rect.intersects(rect.toRect()):
                    continue

                # 1. Мягкий пульсирующий ореол вокруг элемента
                aura_pad = 4.0 + pulse * 3.0
                aura_rect = rect.adjusted(-aura_pad, -aura_pad, aura_pad, aura_pad)
                aura_col = QColor(self._accent)
                aura_col.setAlpha(max(0, min(255, int(28 + 42 * pulse))))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(aura_col))
                p.drawRoundedRect(aura_rect, 8.0, 8.0)

                # 2. Чёткая светящаяся рамка и кованые уголки прицела
                frame_rect = rect.adjusted(-2.0, -2.0, 2.0, 2.0)
                border_col = QColor(self._accent)
                border_col.setAlpha(max(0, min(255, int(175 + 75 * pulse))))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(border_col, 2.2))
                p.drawRoundedRect(frame_rect, 6.0, 6.0)
                draw_victorian_corners(p, frame_rect, size=10.0, color=border_col, accent=QColor("#fff2b0"))

                # 3. Указательная стрелочка-маячок сбоку от кнопки (там, где есть место)
                bob = (pulse - 0.5) * 4.5
                cy = frame_rect.center().y()
                arrow = QPainterPath()
                if parent.width() - frame_rect.right() >= 18:
                    ax = frame_rect.right() + 5.0 + bob
                    arrow.moveTo(ax, cy)
                    arrow.lineTo(ax + 9.0, cy - 5.5)
                    arrow.lineTo(ax + 9.0, cy + 5.5)
                elif frame_rect.left() >= 18:
                    ax = frame_rect.left() - 5.0 - bob
                    arrow.moveTo(ax, cy)
                    arrow.lineTo(ax - 9.0, cy - 5.5)
                    arrow.lineTo(ax - 9.0, cy + 5.5)
                if not arrow.isEmpty():
                    arrow.closeSubpath()
                    p.setPen(QPen(QColor("#2a1604"), 1.0))
                    p.setBrush(QBrush(border_col))
                    p.drawPath(arrow)
        finally:
            if p.isActive():
                p.end()

    @staticmethod
    def _clip_to_scroll_ancestors(target: QWidget, rect: QRectF, parent: QWidget) -> QRectF:
        clipped = QRectF(rect)
        ancestor = target.parentWidget()
        while ancestor is not None and ancestor is not parent:
            if isinstance(ancestor, QScrollArea):
                vp = ancestor.viewport()
                if vp is not None:
                    v_tl = vp.mapTo(parent, QPoint(0, 0))
                    v_rect = QRectF(float(v_tl.x()), float(v_tl.y()), float(vp.width()), float(vp.height()))
                    clipped = clipped.intersected(v_rect)
            ancestor = ancestor.parentWidget()
        return clipped
