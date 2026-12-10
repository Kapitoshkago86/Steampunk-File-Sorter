# -*- coding: utf-8 -*-
"""
Модуль: bottom_bar.py
Слой: presentation.gui.panels
Назначение: Нижняя панель с паровозом (90% места) и тремя стимпанк-виджетами справа.
Виджеты расположены горизонтально, высота 80px.

РЕДИЗАЙН: Медная труба сверху, тёмный латунный фон, заклёпки по углам.
ИСПРАВЛЕНИЯ: reset_all теперь сбрасывает percent_display; защита от падений в set_time.
"""
import time
from datetime import datetime
from loguru import logger

from PyQt6.QtCore import Qt, pyqtSlot, QTimer
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QBrush, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget, QHBoxLayout

from src.presentation.gui.widgets.detailed_train_progress import DetailedSteamLocomotive
from src.presentation.gui.widgets.steampunk_percent_widget import SteampunkPercentWidget
from src.presentation.gui.widgets.steampunk_eta_widget import SteampunkEtaWidget
from src.presentation.gui.widgets.steampunk_datetime_widget import SteampunkDateTimeWidget


class BottomBar(QWidget):
    """
    Нижняя панель: Прогресс (паровоз 90%) + 3 стимпанк-виджета справа (горизонтально).
    Высота 100px. Медная труба сверху, тёмный корпус, угловые заклёпки.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(100)

        # Троттлинг ETA
        self._last_eta_update: float = 0.0
        self._eta_update_interval: float = 1.0
        self._current_eta_seconds: int = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 6, 4, 4)   # отступ сверху 6px — под медную трубу
        layout.setSpacing(6)

        # ── 1. ПАРОВОЗ (90%) ────────────────────────────
        self.progress = DetailedSteamLocomotive()
        layout.addWidget(self.progress, 90)
        layout.setAlignment(self.progress, Qt.AlignmentFlag.AlignBottom)

        # ── 2. ПРАВАЯ ПАНЕЛЬ с тремя виджетами ──────────
        right_panel = QWidget()
        right_panel.setFixedHeight(84)
        right_panel.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        right_layout = QHBoxLayout(right_panel)
        right_layout.setContentsMargins(4, 2, 4, 2)
        right_layout.setSpacing(6)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.percent_display  = SteampunkPercentWidget()
        self.eta_display      = SteampunkEtaWidget()
        self.datetime_display = SteampunkDateTimeWidget()

        for w in (self.percent_display, self.eta_display, self.datetime_display):
            right_layout.addWidget(w)

        layout.addWidget(right_panel)
        layout.setAlignment(right_panel, Qt.AlignmentFlag.AlignVCenter)

        # Инициализация значений
        self.set_overall_progress(0)
        self.set_eta_seconds(0)

        # Таймер часов — раз в секунду
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._current_time = datetime.now()

    # ──────────────────────────────────────────────────
    #  paintEvent — медная труба сверху + тёмный корпус
    # ──────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Тёмный фон корпуса
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.00, QColor("#180a02"))
        bg.setColorAt(0.40, QColor("#221004"))
        bg.setColorAt(1.00, QColor("#120802"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Медная труба сверху (5px)
        pipe_h = 5
        pg = QLinearGradient(0, 0, 0, pipe_h)
        pg.setColorAt(0.0, QColor("#f0d060"))
        pg.setColorAt(0.5, QColor("#c89028"))
        pg.setColorAt(1.0, QColor("#5a3808"))
        p.fillRect(0, 0, w, pipe_h, QBrush(pg))

        # Кольца на трубе
        rg_brush = QLinearGradient(0, 0, 0, pipe_h)
        rg_brush.setColorAt(0.0, QColor("#0d0600"))
        rg_brush.setColorAt(0.5, QColor("#b07020"))
        rg_brush.setColorAt(1.0, QColor("#0d0600"))
        p.setBrush(QBrush(rg_brush))
        p.setPen(QPen(QColor("#3a2000"), 0.5))
        for x in range(60, w - 40, 100):
            p.drawRoundedRect(x, 0, 14, pipe_h, 1, 1)

        # Боковые латунные полосы
        side = QLinearGradient(0, 0, 3, 0)
        side.setColorAt(0.0, QColor("#c89028"))
        side.setColorAt(1.0, QColor("#3a2008"))
        p.fillRect(0, pipe_h, 3, h - pipe_h, QBrush(side))
        side2 = QLinearGradient(w - 3, 0, w, 0)
        side2.setColorAt(0.0, QColor("#3a2008"))
        side2.setColorAt(1.0, QColor("#c89028"))
        p.fillRect(w - 3, pipe_h, 3, h - pipe_h, QBrush(side2))

        # Угловые заклёпки
        for (x, y) in ((10, 12), (w - 10, 12), (10, h - 8), (w - 10, h - 8)):
            rivet = QRadialGradient(x - 2, y - 2, 7)
            rivet.setColorAt(0.0, QColor("#f8e878"))
            rivet.setColorAt(0.6, QColor("#c89030"))
            rivet.setColorAt(1.0, QColor("#4a2e08"))
            p.setBrush(QBrush(rivet))
            p.setPen(QPen(QColor("#2a1800"), 0.5))
            p.drawEllipse(x - 5, y - 5, 10, 10)

        p.end()

    # ──────────────────────────────────────────────────
    #  Публичный API
    # ──────────────────────────────────────────────────

    def _update_clock(self):
        self._current_time = datetime.now()
        try:
            self.datetime_display.set_time(self._current_time)
        except Exception as e:
            logger.debug(f"BottomBar clock error: {e}")

    def showEvent(self, event):
        super().showEvent(event)
        if not self._clock_timer.isActive():
            self._clock_timer.start(1000)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._clock_timer.stop()

    def set_overall_progress(self, percent: int):
        """Устанавливает процент выполнения (0–100)."""
        try:
            percent = max(0, min(100, int(percent)))
            self.progress.set_value(percent)
            self.percent_display.set_value(percent)
        except Exception as e:
            logger.debug(f"BottomBar progress error: {e}")

    def set_eta_seconds(self, seconds: int):
        """Устанавливает ETA в секундах. Сброс на 0 выполняется без троттлинга."""
        seconds = max(0, int(seconds))
        now = time.time()
        if seconds > 0 and (
            seconds == self._current_eta_seconds
            or now - self._last_eta_update < self._eta_update_interval
        ):
            return
        if seconds == 0 and self._current_eta_seconds == 0:
            return
        self._last_eta_update = now
        self._current_eta_seconds = seconds
        try:
            self.eta_display.set_eta_seconds(seconds)
        except Exception as e:
            logger.debug(f"BottomBar ETA error: {e}")

    @pyqtSlot(datetime)
    def set_time(self, dt: datetime):
        """Устанавливает время из внешнего источника."""
        try:
            self._current_time = dt
            self.datetime_display.set_time(dt)
        except Exception as e:
            logger.debug(f"BottomBar set_time error: {e}")

    def reset_eta(self):
        """Сбрасывает ETA на 0."""
        self._last_eta_update = 0.0
        self._current_eta_seconds = 0
        try:
            self.eta_display.set_eta_seconds(0)
        except Exception as e:
            logger.debug(f"BottomBar reset_eta error: {e}")

    def reset_all(self):
        """Сбрасывает все индикаторы (включая паровоз) в начальное состояние."""
        self.progress.reset()
        self.reset_eta()
        try:
            self.percent_display.set_value(0)
        except Exception as e:
            logger.debug(f"BottomBar reset_all error: {e}")

    def set_engine_state(self, mode: str) -> None:
        """Управляет двигателем паровоза ('running', 'paused', 'stopping', 'completed', 'idle')."""
        if hasattr(self.progress, "set_engine_state"):
            self.progress.set_engine_state(mode)

    def set_animations_enabled(self, enabled: bool) -> None:
        if hasattr(self.progress, "set_animations_enabled"):
            self.progress.set_animations_enabled(enabled)
        elif hasattr(self.progress, "pause") and hasattr(self.progress, "resume"):
            if enabled:
                self.progress.resume()
            else:
                self.progress.pause()
