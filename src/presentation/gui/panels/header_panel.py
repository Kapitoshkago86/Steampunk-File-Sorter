# -*- coding: utf-8 -*-
"""
Модуль: header_panel.py
Слой: presentation.gui.panels
Назначение: Верхняя панель с заголовком, сцепленными часовыми кластерами шестерён
           в утопленных отсеках, заводской шильдой и Nixie-дисплеями.
Зависимости: PyQt6, gear_widget, nixie_display, theme, steampunk_icons
"""

import math
import time
from typing import Optional

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLayout, QLayoutItem, QVBoxLayout, QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.gear_widget import GearWidget
from src.presentation.gui.widgets.nixie_display import NixieDisplay
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw, draw_victorian_corners
from src.version import __author__, __version__


class _ClockworkClusterLayout(QLayout):
    """Абсолютный QLayout для плотно сцепленного треугольного кластера из 3 шестерён."""

    def __init__(self, parent: Optional[QWidget] = None, fixed_size: QSize = QSize(112, 76)):
        super().__init__(parent)
        self._items: list[tuple[QLayoutItem, QPoint]] = []
        self._fixed_size = fixed_size
        self.setContentsMargins(0, 0, 0, 0)

    def add_gear_at(self, widget: QWidget, pos: QPoint) -> None:
        self.addChildWidget(widget)
        from PyQt6.QtWidgets import QWidgetItem

        self._items.append((QWidgetItem(widget), QPoint(pos)))

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append((item, QPoint(0, 0)))

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            return self._items[index][0]
        return None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:
        if 0 <= index < len(self._items):
            item, _ = self._items.pop(index)
            return item
        return None

    def sizeHint(self) -> QSize:
        return QSize(self._fixed_size)

    def minimumSize(self) -> QSize:
        return QSize(self._fixed_size)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        for item, pos in self._items:
            hint = item.sizeHint()
            item.setGeometry(QRect(rect.left() + pos.x(), rect.top() + pos.y(), hint.width(), hint.height()))


class _GearBayWidget(QWidget):
    """Утопленный чугунный отсек с латунной окантовкой для часового кластера."""

    def __init__(self, width: int = 112, height: int = 76, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            frame = QRectF(1.5, 1.5, w - 3.0, h - 3.0)

            # Глубокая ниша механизма
            bg = QRadialGradient(QPointF(w * 0.5, h * 0.45), max(w, h) * 0.72)
            bg.setColorAt(0.00, QColor("#1b1007"))
            bg.setColorAt(0.65, QColor("#110903"))
            bg.setColorAt(1.00, QColor("#080401"))
            p.setBrush(QBrush(bg))
            p.setPen(QPen(QColor("#8c5e1c"), 1.3))
            p.drawRoundedRect(frame, 6.0, 6.0)

            # Внутренние монтажные планки/риски часового отсека
            p.setPen(QPen(QColor(190, 138, 52, 32), 0.7))
            p.drawLine(QPointF(8.0, h * 0.5), QPointF(w - 8.0, h * 0.5))
            p.drawLine(QPointF(w * 0.5, 8.0), QPointF(w * 0.5, h - 8.0))

            # Внутренняя кромка скоса
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#2c1808"), 1.0))
            p.drawRoundedRect(QRectF(4.0, 4.0, w - 8.0, h - 8.0), 4.0, 4.0)

            # Угловые мини-винты со шлицом
            for sx, sy in ((7.0, 7.0), (w - 7.0, 7.0), (7.0, h - 7.0), (w - 7.0, h - 7.0)):
                draw_slotted_screw(p, sx, sy, 2.2)
        finally:
            if p.isActive():
                p.end()


class _TitleWidget(QWidget):
    """Центральная заводская латунная шильда с гравированным заголовком."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_main = QLabel("МЕХАНИЧЕСКИЙ СОРТИРОВЩИК ФАЙЛОВ")
        self.title_main.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_main.setStyleSheet(
            "font-family: Georgia, serif;"
            " font-size: 22px;"
            " font-weight: bold;"
            " color: #f8e040;"
            " letter-spacing: 6px;"
            " background: transparent;"
        )
        layout.addWidget(self.title_main)

        self.title_sub = QLabel(
            f"ПАРОВАЯ АНАЛИТИЧЕСКАЯ МАШИНА  ·  ОБРАЗЕЦ № 427  ·  v{__version__}  ·  {__author__}"
        )
        self.title_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_sub.setStyleSheet(
            "font-family: 'Courier New', monospace;"
            " font-size: 9px;"
            " font-weight: bold;"
            " color: #c89c4e;"
            " letter-spacing: 2px;"
            " background: transparent;"
        )
        layout.addWidget(self.title_sub)

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()

            bg = QLinearGradient(0, 0, 0, h)
            bg.setColorAt(0.00, QColor("#2d1a08"))
            bg.setColorAt(0.28, QColor("#1f1105"))
            bg.setColorAt(0.75, QColor("#281607"))
            bg.setColorAt(1.00, QColor("#160b03"))
            p.setBrush(QBrush(bg))
            p.setPen(QPen(C.BR_BASE, 1.8))
            p.drawRoundedRect(QRectF(1.5, 1.5, max(1, w - 3), max(1, h - 3)), 6, 6)

            glow = QLinearGradient(0, 0, w, 0)
            glow.setColorAt(0.0, QColor(255, 210, 90, 0))
            glow.setColorAt(0.5, QColor(255, 215, 105, 32))
            glow.setColorAt(1.0, QColor(255, 210, 90, 0))
            p.fillRect(QRectF(4, 3, max(1, w - 8), max(1, h - 6)), QBrush(glow))

            p.setPen(QPen(C.BR_MID, 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(5.5, 5.5, max(1, w - 11), max(1, h - 11)), 4, 4)
            draw_victorian_corners(
                p,
                QRectF(5, 5, max(1, w - 10), max(1, h - 10)),
                size=14.0,
                color=C.BR_BASE,
                accent=C.BR_SHINE,
            )

            for x, y in ((12, 12), (w - 12, 12), (12, h - 12), (w - 12, h - 12)):
                draw_slotted_screw(p, x, y, 3.6)
        finally:
            if p.isActive():
                p.end()


class HeaderPanel(QWidget):
    """Верхняя приборная панель с часовыми отсеками шестерён, Nixie и шильдой."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(92)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._activity_level = 0.0
        self._pipe_phase = 0.0
        self._animations_enabled = True

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._update_animations)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        # ── Левый часовой отсек со сцепленными шестернями ──
        bay_w, bay_h = 112, 76
        left_bay = _GearBayWidget(bay_w, bay_h, self)
        lg_layout = _ClockworkClusterLayout(left_bay, QSize(bay_w, bay_h))
        self._gear_big_l = GearWidget(
            56, 14, 1.6, True, QColor("#d49b2a"), QColor("#5c3a0a"),
            left_bay, style="spokes", jewel_color=QColor("#b82028"),
        )
        self._gear_mid_l = GearWidget(
            38, 10, 2.24, False, QColor("#c86628"), QColor("#58240a"),
            left_bay, style="holes", jewel_color=QColor("#2c6e68"),
        )
        self._gear_small_l = GearWidget(
            26, 8, 2.8, True, QColor("#b89246"), QColor("#4a3412"),
            left_bay, style="pinion", jewel_color=QColor("#e0aa3a"),
        )
        lg_layout.add_gear_at(self._gear_big_l, QPoint(4, 14))
        lg_layout.add_gear_at(self._gear_mid_l, QPoint(47, 5))
        lg_layout.add_gear_at(self._gear_small_l, QPoint(66, 35))
        layout.addWidget(left_bay)

        # ── Nixie-дисплеи ЛЕВАЯ группа (ФАЙЛОВ, МБ ВСЕГО) ──
        nixie_left = QWidget()
        nixie_left.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        nl_layout = QHBoxLayout(nixie_left)
        nl_layout.setContentsMargins(2, 4, 2, 4)
        nl_layout.setSpacing(8)
        nl_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.nixie_files = NixieDisplay(title="ПЕРФОКАРТ", tube_size=20, num_tubes=6, parent=self)
        self.nixie_size = NixieDisplay(title="ТОННАЖ · МБ", tube_size=22, num_tubes=5, parent=self)

        self.nixie_files.set_value(0)
        self.nixie_size.set_value(0)
        nl_layout.addWidget(self.nixie_files)
        nl_layout.addWidget(self.nixie_size)
        layout.addWidget(nixie_left)

        # ── Заголовок ─────────────────────────────────────
        self._title_widget = _TitleWidget()
        layout.addWidget(self._title_widget, 1)

        # ── Nixie-дисплеи ПРАВАЯ группа (ДУБЛИКАТЫ, КБ/С) ──
        nixie_right = QWidget()
        nixie_right.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        nr_layout = QHBoxLayout(nixie_right)
        nr_layout.setContentsMargins(2, 4, 2, 4)
        nr_layout.setSpacing(8)
        nr_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.nixie_dupes = NixieDisplay(title="ДВОЙНИКИ", tube_size=22, num_tubes=5, parent=self)
        self.nixie_speed = NixieDisplay(title="ТЯГА · КБ/С", tube_size=22, num_tubes=5, parent=self)

        self.nixie_dupes.set_value(0)
        self.nixie_speed.set_value(0)
        nr_layout.addWidget(self.nixie_dupes)
        nr_layout.addWidget(self.nixie_speed)
        layout.addWidget(nixie_right)

        # ── Правый часовой отсек (зеркальная раскладка, сохраняет порядок [3..5]) ──
        right_bay = _GearBayWidget(bay_w, bay_h, self)
        rg_layout = _ClockworkClusterLayout(right_bay, QSize(bay_w, bay_h))
        self._gear_small_r = GearWidget(
            26, 8, 2.8, False, QColor("#b89246"), QColor("#4a3412"),
            right_bay, style="pinion", jewel_color=QColor("#e0aa3a"),
        )
        self._gear_mid_r = GearWidget(
            38, 10, 2.24, True, QColor("#c86628"), QColor("#58240a"),
            right_bay, style="holes", jewel_color=QColor("#2c6e68"),
        )
        self._gear_big_r = GearWidget(
            56, 14, 1.6, False, QColor("#d49b2a"), QColor("#5c3a0a"),
            right_bay, style="spokes", jewel_color=QColor("#b82028"),
        )
        rg_layout.add_gear_at(self._gear_small_r, QPoint(bay_w - 66 - 26, 35))
        rg_layout.add_gear_at(self._gear_mid_r, QPoint(bay_w - 47 - 38, 5))
        rg_layout.add_gear_at(self._gear_big_r, QPoint(bay_w - 4 - 56, 14))
        layout.addWidget(right_bay)

    def paintEvent(self, _):
        """Латунный корпус шапки с медными трубками, фаской и винтами по краям."""
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()

            bg = QLinearGradient(0, 0, 0, h)
            bg.setColorAt(0.00, QColor("#180d04"))
            bg.setColorAt(0.22, QColor("#2a1507"))
            bg.setColorAt(0.52, QColor("#221207"))
            bg.setColorAt(0.84, QColor("#1b0d04"))
            bg.setColorAt(1.00, QColor("#120802"))
            p.fillRect(0, 0, w, h, QBrush(bg))

            pipe_h = 5
            shine_shift = 0.38 + 0.22 * self._pipe_phase * self._activity_level
            top_g = QLinearGradient(0, 0, 0, pipe_h)
            top_g.setColorAt(0.0, QColor("#180a02"))
            top_g.setColorAt(0.32, QColor("#bc6828"))
            top_g.setColorAt(shine_shift, QColor("#f2c872"))
            top_g.setColorAt(1.0, QColor("#64340e"))
            p.fillRect(0, 0, w, pipe_h, QBrush(top_g))

            bot_g = QLinearGradient(0, h - pipe_h, 0, h)
            bot_g.setColorAt(0.0, QColor("#6e3a12"))
            bot_g.setColorAt(0.45, QColor("#d68e42"))
            bot_g.setColorAt(1.0, QColor("#160902"))
            p.fillRect(0, h - pipe_h, w, pipe_h, QBrush(bot_g))

            side_g = QLinearGradient(0, 0, 5, 0)
            side_g.setColorAt(0.0, QColor("#c88430"))
            side_g.setColorAt(1.0, QColor("#442608"))
            p.fillRect(0, pipe_h, 5, h - pipe_h * 2, QBrush(side_g))

            side_g2 = QLinearGradient(w - 5, 0, w, 0)
            side_g2.setColorAt(0.0, QColor("#442608"))
            side_g2.setColorAt(1.0, QColor("#c88430"))
            p.fillRect(w - 5, pipe_h, 5, h - pipe_h * 2, QBrush(side_g2))

            # Тепловой отблеск по краям отсеков при активности + аккуратные винты по углам
            heat = self._activity_level
            if heat > 0.05:
                glow_col = QColor(255, int(120 + 60 * heat), 25, int(45 * heat))
                for gx, gy in ((6, 8), (w - 6, 8), (6, h - 8), (w - 6, h - 8)):
                    rg = QRadialGradient(QPointF(gx, gy), 18.0)
                    rg.setColorAt(0.0, glow_col)
                    rg.setColorAt(1.0, QColor(0, 0, 0, 0))
                    p.fillRect(QRectF(gx - 18.0, gy - 18.0, 36.0, 36.0), QBrush(rg))

            for sx, sy in ((5.5, 9.0), (w - 5.5, 9.0), (5.5, h - 9.0), (w - 5.5, h - 9.0)):
                draw_slotted_screw(p, sx, sy, 2.4)
        finally:
            if p.isActive():
                p.end()

    def _update_animations(self):
        self._pipe_phase = (math.sin(time.time() * 2.1) + 1) / 2
        self.update()

    def set_activity_level(self, level: float):
        self._activity_level = max(0.0, min(1.0, level))
        if getattr(self, "_animations_enabled", True) and self._activity_level > 0.01 and self.isVisible():
            if not self._anim_timer.isActive():
                self._anim_timer.start(50)
        else:
            self._anim_timer.stop()
        self.update()

    def set_operation_state(self, active: bool, paused: bool = False):
        """Синхронизирует скорость всех 6 шестерёнок и тепловую подсветку с работой машины."""
        anim_on = getattr(self, "_animations_enabled", True)
        gears = (
            self._gear_big_l, self._gear_mid_l, self._gear_small_l,
            self._gear_small_r, self._gear_mid_r, self._gear_big_r,
        )
        if active and not paused:
            for g in gears:
                g.set_rpm_multiplier(2.2)
                g.set_paused(not anim_on)
            self.set_activity_level(0.85)
        elif active and paused:
            for g in gears:
                g.set_paused(True)
            self.set_activity_level(0.25)
        else:
            for g in gears:
                g.set_rpm_multiplier(1.0)
                g.set_paused(not anim_on)
            self.set_activity_level(0.0)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        gears = (
            self._gear_big_l, self._gear_mid_l, self._gear_small_l,
            self._gear_small_r, self._gear_mid_r, self._gear_big_r,
        )
        for g in gears:
            g.set_paused(not self._animations_enabled)
        for nixie in (self.nixie_files, self.nixie_size, self.nixie_dupes, self.nixie_speed):
            if hasattr(nixie, "set_animations_enabled"):
                nixie.set_animations_enabled(self._animations_enabled)
        if not self._animations_enabled:
            self._anim_timer.stop()
        elif self._activity_level > 0.01 and self.isVisible():
            self._anim_timer.start(50)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_animations_enabled", True) and self._activity_level > 0.01 and not self._anim_timer.isActive():
            self._anim_timer.start(50)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._anim_timer.stop()

    def set_files(self, count: int, force: bool = False):
        self.nixie_files.set_value(count, force=force)

    def set_size(self, mb: int, force: bool = False):
        self.nixie_size.set_value(mb, force=force)

    def set_dupes(self, count: int, force: bool = False):
        self.nixie_dupes.set_value(count, force=force)

    def set_speed(self, kbps: int, force: bool = False):
        self.nixie_speed.set_value(kbps, force=force)
