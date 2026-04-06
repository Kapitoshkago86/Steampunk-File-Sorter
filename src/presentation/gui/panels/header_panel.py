# -*- coding: utf-8 -*-
"""
Модуль: header_panel.py
Слой: presentation.gui.panels
Назначение: Верхняя панель с заголовком (три строки), декоративными шестернями,
           мигающей лампой состояния и Nixie-дисплеями.

РЕДИЗАЙН: Латунный корпус с медными трубами сверху/снизу, заклёпками по углам,
пергаментный центр с гравированным заголовком.
"""

import math
import time
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import (
    QPainter, QBrush, QColor, QLinearGradient,
    QPen, QRadialGradient, QFont
)
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy

from src.presentation.gui.widgets.gear_widget import GearWidget
from src.presentation.gui.widgets.edison_lamp import EdisonLamp
from src.presentation.gui.widgets.nixie_display import NixieDisplay
from src.presentation.gui.theme import C
from src.version import __version__, __author__


class _CopperPipe(QWidget):
    """Горизонтальная медная труба — декоративная полоса сверху/снизу шапки."""
    def __init__(self, height: int = 8, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0.00, QColor("#1a0e00"))
        g.setColorAt(0.15, QColor("#8a5c10"))
        g.setColorAt(0.40, QColor("#d4a030"))
        g.setColorAt(0.55, QColor("#f0d060"))
        g.setColorAt(0.75, QColor("#b07820"))
        g.setColorAt(1.00, QColor("#1a0e00"))
        p.fillRect(0, 0, w, h, QBrush(g))

        # Кольца крепления
        ring_g = QLinearGradient(0, 0, 0, h)
        ring_g.setColorAt(0.0, QColor("#0d0700"))
        ring_g.setColorAt(0.5, QColor("#c89028"))
        ring_g.setColorAt(1.0, QColor("#0d0700"))
        p.setBrush(QBrush(ring_g))
        p.setPen(QPen(QColor("#3a2000"), 0.5))
        for x in range(50, w - 30, 80):
            p.drawRoundedRect(x, 0, 14, h, 2, 2)

        # Заклёпки
        for x in (16, w - 16):
            rg = QRadialGradient(x - 2, h // 2 - 2, h)
            rg.setColorAt(0.0, QColor("#f8e878"))
            rg.setColorAt(1.0, QColor("#6a4808"))
            p.setBrush(QBrush(rg))
            p.setPen(QPen(QColor("#2a1800"), 0.5))
            r = h // 2 - 1
            p.drawEllipse(x - r, 1, r * 2, h - 2)
        p.end()


class _TitleWidget(QWidget):
    """Центральный виджет заголовка с пергаментным фоном и гравированным текстом."""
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

        # Динамическая версия и автор из version.py
        self.title_sub = QLabel(
            f"ПАРОВАЯ ВЫЧИСЛИТЕЛЬНАЯ МАШИНА  ·  ВЕРСИЯ {__version__}  ·  {__author__}"
        )
        self.title_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_sub.setStyleSheet(
            "font-family: 'Courier New', monospace;"
            " font-size: 8px;"
            " color: #9a7030;"
            " letter-spacing: 3px;"
            " background: transparent;"
        )
        layout.addWidget(self.title_sub)

    def update_version(self, version: str, author: str):
        """Обновляет версию и автора динамически."""
        self.title_sub.setText(
            f"ПАРОВАЯ ВЫЧИСЛИТЕЛЬНАЯ МАШИНА  ·  ВЕРСИЯ {version}  ·  {author}"
        )

    def paintEvent(self, _):
        """Пергаментный фон с медной рамкой под заголовком."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Пергаментный градиент
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.00, QColor("#1e1204"))
        bg.setColorAt(0.30, QColor("#2c1a08"))
        bg.setColorAt(0.50, QColor("#2a1806"))
        bg.setColorAt(0.70, QColor("#261408"))
        bg.setColorAt(1.00, QColor("#1a0e04"))
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor("#7a5010"), 1))
        p.drawRoundedRect(1, 1, w - 2, h - 2, 4, 4)

        # Тонкая внутренняя рамка
        p.setPen(QPen(QColor("#3a2008"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(5, 5, w - 10, h - 10, 3, 3)

        # Угловые заклёпки
        for (x, y) in ((10, 10), (w - 10, 10), (10, h - 10), (w - 10, h - 10)):
            rg = QRadialGradient(x - 2, y - 2, 7)
            rg.setColorAt(0.0, QColor("#f0d878"))
            rg.setColorAt(0.6, QColor("#c89030"))
            rg.setColorAt(1.0, QColor("#5a3808"))
            p.setBrush(QBrush(rg))
            p.setPen(QPen(QColor("#2a1800"), 0.5))
            p.drawEllipse(x - 5, y - 5, 10, 10)

        p.end()


class HeaderPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(92)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Анимация: уровень активности для нагрева заклёпок (0.0-1.0)
        self._activity_level = 0.0
        self._pipe_phase = 0.0  # Фаза пульсации труб (0.0-1.0)

        # Таймер анимации (20 FPS для плавности)
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._update_animations)
        self._anim_timer.start(50)

        # Основной горизонтальный layout
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(8)

        # ── Левые шестерни ──────────────────────────────
        left_gears = QWidget()
        left_gears.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        lg_layout = QHBoxLayout(left_gears)
        lg_layout.setContentsMargins(0, 0, 0, 0)
        lg_layout.setSpacing(4)
        lg_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._gear_big_l   = GearWidget(52, 11, 2,   True,  C.BR_BASE, C.BR_DARK)
        self._gear_mid_l   = GearWidget(34,  8, 3,  False,  C.CU_MID,  C.CU_DARK)
        self._gear_small_l = GearWidget(22,  7, 4,   True,  C.BR_MID,  C.BR_DARK)
        for g in (self._gear_big_l, self._gear_mid_l, self._gear_small_l):
            lg_layout.addWidget(g)
        layout.addWidget(left_gears)

        # ── Nixie-дисплеи ЛЕВАЯ группа (ФАЙЛОВ, МБ ВСЕГО) ──
        nixie_left = QWidget()
        nixie_left.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        nl_layout = QHBoxLayout(nixie_left)
        nl_layout.setContentsMargins(4, 4, 4, 4)
        nl_layout.setSpacing(8)
        nl_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.nixie_files = NixieDisplay(title="КОЛИЧЕСТВО ФАЙЛОВ", tube_size=20, num_tubes=6, parent=self)
        self.nixie_size  = NixieDisplay(title="МБ ВСЕГО", tube_size=22, num_tubes=5, parent=self)

        self.nixie_files.set_value(0)
        self.nixie_size.set_value(0)
        nl_layout.addWidget(self.nixie_files)
        nl_layout.addWidget(self.nixie_size)
        layout.addWidget(nixie_left)

        # ── Заголовок (пергаментная карточка) ───────────
        self._title_widget = _TitleWidget()
        layout.addWidget(self._title_widget, 1)

        # ── Nixie-дисплеи ПРАВАЯ группа (ДУБЛИКАТ, КБ/С) ──
        nixie_right = QWidget()
        nixie_right.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        nr_layout = QHBoxLayout(nixie_right)
        nr_layout.setContentsMargins(4, 4, 4, 4)
        nr_layout.setSpacing(8)
        nr_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.nixie_dupes = NixieDisplay(title="ДУБЛИКАТ", tube_size=22, num_tubes=5, parent=self)
        self.nixie_speed = NixieDisplay(title="КБ/С",     tube_size=22, num_tubes=5, parent=self)

        self.nixie_dupes.set_value(0)
        self.nixie_speed.set_value(0)
        nr_layout.addWidget(self.nixie_dupes)
        nr_layout.addWidget(self.nixie_speed)
        layout.addWidget(nixie_right)

        # ── Правые шестерни ─────────────────────────────
        right_gears = QWidget()
        right_gears.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        rg_layout = QHBoxLayout(right_gears)
        rg_layout.setContentsMargins(0, 0, 0, 0)
        rg_layout.setSpacing(4)
        rg_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._gear_small_r = GearWidget(22,  7, 4,  False, C.BR_MID,  C.BR_DARK)
        self._gear_mid_r   = GearWidget(34,  8, 3,   True, C.CU_MID,  C.CU_DARK)
        self._gear_big_r   = GearWidget(52, 11, 2,  False, C.BR_BASE, C.BR_DARK)
        for g in (self._gear_small_r, self._gear_mid_r, self._gear_big_r):
            rg_layout.addWidget(g)
        layout.addWidget(right_gears)

    def paintEvent(self, _):
        """Латунный корпус шапки с медными трубами сверху и снизу."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Основной фон — тёмное дерево / кожа
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.00, QColor("#1a0e04"))
        bg.setColorAt(0.20, QColor("#2c1608"))
        bg.setColorAt(0.50, QColor("#251408"))
        bg.setColorAt(0.80, QColor("#200e06"))
        bg.setColorAt(1.00, QColor("#150a02"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Медная труба сверху (5px)
        pipe_h = 5
        top_g = QLinearGradient(0, 0, 0, pipe_h)
        top_g.setColorAt(0.0, QColor("#1a0e00"))
        top_g.setColorAt(0.4, QColor("#c89028"))
        top_g.setColorAt(0.6, QColor("#f0d060"))
        top_g.setColorAt(1.0, QColor("#7a5010"))
        p.fillRect(0, 0, w, pipe_h, QBrush(top_g))

        # Медная труба снизу (5px)
        bot_g = QLinearGradient(0, h - pipe_h, 0, h)
        bot_g.setColorAt(0.0, QColor("#9a6818"))
        bot_g.setColorAt(0.5, QColor("#d4a848"))
        bot_g.setColorAt(1.0, QColor("#1a0e00"))
        p.fillRect(0, h - pipe_h, w, pipe_h, QBrush(bot_g))

        # Боковые рамки — латунные полосы
        side_g = QLinearGradient(0, 0, 4, 0)
        side_g.setColorAt(0.0, QColor("#c89028"))
        side_g.setColorAt(1.0, QColor("#4a2e08"))
        p.fillRect(0, pipe_h, 4, h - pipe_h * 2, QBrush(side_g))
        side_g2 = QLinearGradient(w - 4, 0, w, 0)
        side_g2.setColorAt(0.0, QColor("#4a2e08"))
        side_g2.setColorAt(1.0, QColor("#c89028"))
        p.fillRect(w - 4, pipe_h, 4, h - pipe_h * 2, QBrush(side_g2))

        # Угловые заклёпки (4 угла) — с нагревом от активности
        heat = self._activity_level
        # Цвет от тёмного золотого до раскалённого оранжевого
        r = int(100 + heat * 155)  # 100 → 255
        g = int(80 + heat * 120)   # 80 → 200
        b = int(10 + heat * 20)    # 10 → 30
        rivet_cold = QColor("#f8e878")
        rivet_hot = QColor(r, g, b)

        for (x, y) in ((10, 10), (w - 10, 10), (10, h - 10), (w - 10, h - 10)):
            # Интерполяция между холодным и горячим цветом
            if heat > 0.1:
                center_color = QColor(
                    int(rivet_cold.red() * (1 - heat) + rivet_hot.red() * heat),
                    int(rivet_cold.green() * (1 - heat) + rivet_hot.green() * heat),
                    int(rivet_cold.blue() * (1 - heat) + rivet_hot.blue() * heat),
                )
            else:
                center_color = rivet_cold

            rg = QRadialGradient(x - 2, y - 2, 8)
            rg.setColorAt(0.0, center_color.lighter(120))
            rg.setColorAt(0.5, center_color)
            rg.setColorAt(1.0, center_color.darker(160))
            p.setBrush(QBrush(rg))
            p.setPen(QPen(QColor("#2a1800"), 0.5))
            p.drawEllipse(x - 6, y - 6, 12, 12)

        p.end()

    def _update_animations(self):
        """Обновляет анимации: пульсация труб и нагрев заклёпок."""
        # Пульсация медных труб (синусоида, период ~3 сек)
        self._pipe_phase = (math.sin(time.time() * 2.1) + 1) / 2  # 0.0-1.0
        self.update()

    def set_activity_level(self, level: float):
        """
        Устанавливает уровень активности (0.0-1.0) для нагрева заклёпок.

        Args:
            level: 0.0 = холодные, 1.0 = раскалённые
        """
        self._activity_level = max(0.0, min(1.0, level))

    # ──────────────────────────────────────────────────
    #  Публичный API
    # ──────────────────────────────────────────────────

    def set_files(self, count: int):
        self.nixie_files.set_value(count)

    def set_size(self, mb: int):
        self.nixie_size.set_value(mb)

    def set_dupes(self, count: int):
        self.nixie_dupes.set_value(count)

    def set_speed(self, kbps: int):
        self.nixie_speed.set_value(kbps)
