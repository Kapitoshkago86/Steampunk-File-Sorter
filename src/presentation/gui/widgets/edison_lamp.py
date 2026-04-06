"""
Модуль: edison_lamp.py
Слой: presentation.gui.widgets
Назначение: Кастомный виджет лампы Эдисона с состояниями: OFF, IDLE, ACTIVE, DONE, ERROR.
           Анимированное мерцание в активном состоянии.
           УЛУЧШЕНО: текстовая подпись состояния, ERROR-мигание, DONE-затухание,
           валидация входных данных.
Зависимости: PyQt6, theme
"""

import random
from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QRadialGradient, QFont, QPainterPath
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C


class EdisonLamp(QWidget):
    """
    Виджет лампы Эдисона с 5 состояниями и анимацией.

    Состояния:
    - OFF (0): Выключена, тёмная
    - IDLE (1): Ожидание, тёплый жёлтый
    - ACTIVE (2): Активна, оранжевое мерцание
    - DONE (3): Завершено, зелёное плавное затухание
    - ERROR (4): Ошибка, красное быстрое мигание
    """
    OFF = 0
    IDLE = 1
    ACTIVE = 2
    DONE = 3
    ERROR = 4

    def __init__(self, label="", sz=42, parent=None):
        super().__init__(parent)

        # Валидация размера
        if sz < 16:
            raise ValueError(f"Lamp size must be >= 16, got {sz}")

        self._label = label
        self._state = self.OFF
        self._flicker = 1.0
        self._done_fade = 1.0  # Для плавного затухания DONE
        self._error_blink = 1.0  # Для мигания ERROR

        self.setFixedSize(sz, sz + 20)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Таймер мерцания (80 мс)
        t = QTimer(self)
        t.timeout.connect(self._update_flicker)
        t.start(80)

    def set_state(self, state: int):
        """
        Устанавливает состояние лампы с валидацией.

        Args:
            state: Одно из OFF, IDLE, ACTIVE, DONE, ERROR
        """
        # Валидация состояния
        valid_states = {self.OFF, self.IDLE, self.ACTIVE, self.DONE, self.ERROR}
        if state not in valid_states:
            state = self.OFF  # Fallback по умолчанию

        self._state = state

        # Сброс анимаций при смене состояния
        if state == self.DONE:
            self._done_fade = 1.0
        elif state == self.ERROR:
            self._error_blink = 1.0
        else:
            self._done_fade = 1.0
            self._error_blink = 1.0

        self.update()

    def _update_flicker(self):
        """Обновляет мерцание в зависимости от состояния."""
        if self._state == self.ACTIVE:
            # Случайное мерцание (реалистичный эффект)
            self._flicker = random.uniform(0.85, 1.0)
        elif self._state == self.ERROR:
            # Быстрое тревожное мигание (каждые ~400 мс)
            self._error_blink = 1.0 if random.random() > 0.5 else 0.2
        elif self._state == self.DONE:
            # Плавное затухание за ~2 секунды (25 тиков * 80 мс)
            self._done_fade = max(0.3, self._done_fade - 0.03)
        else:
            self._flicker = 1.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        lb_h = 18
        bulb_h = h - lb_h
        cx = w / 2
        cy = bulb_h / 2

        # ── Цоколь лампы ─────────────────────────────
        p.setPen(Qt.PenStyle.NoPen)
        bg = QLinearGradient(0, bulb_h * 0.75, w, bulb_h)
        bg.setColorAt(0, C.BR_SHADOW)
        bg.setColorAt(0.5, C.BR_MID)
        bg.setColorAt(1, C.BR_SHADOW)
        p.setBrush(QBrush(bg))
        base = QPainterPath()
        base.moveTo(cx - 7, bulb_h * 0.75)
        base.lineTo(cx - 5, bulb_h)
        base.lineTo(cx + 5, bulb_h)
        base.lineTo(cx + 7, bulb_h * 0.75)
        base.closeSubpath()
        p.fillPath(base, QBrush(bg))

        # ── Цвета в зависимости от состояния ─────────
        bulb_r = min(cx, cy) * 0.88

        # Определяем цвета с учётом анимаций
        if self._state == self.ERROR:
            # ERROR: быстрое мигание красным
            intensity = self._error_blink
            inner_col = QColor(int(255 * intensity), int(30 * intensity), int(10 * intensity))
            border_col = inner_col.darker(160) if intensity > 0.5 else QColor("#1c1008")
            glow_alpha = int(160 * intensity)
        elif self._state == self.DONE:
            # DONE: плавное зелёное затухание
            intensity = self._done_fade
            inner_col = QColor(int(64 * intensity), int(232 * intensity), int(32 * intensity))
            border_col = inner_col.darker(160) if intensity > 0.5 else QColor("#1c1008")
            glow_alpha = int(140 * intensity)
        elif self._state == self.ACTIVE:
            # ACTIVE: оранжевое мерцание
            intensity = self._flicker
            inner_col = QColor(255, int(140 * intensity), int(20 * intensity))
            border_col = QColor(200, int(80 * intensity), 0)
            glow_alpha = int(160 * intensity)
        elif self._state == self.IDLE:
            # IDLE: тёплый жёлтый
            inner_col = QColor("#3a2808")
            border_col = C.BR_DARK
            glow_alpha = 20
        else:
            # OFF: тёмная
            inner_col = QColor("#0a0604")
            border_col = QColor("#1c1008")
            glow_alpha = 0

        # ── Внешнее свечение (Glow) ──────────────────
        if glow_alpha > 0:
            gg = QRadialGradient(QPointF(cx, cy), bulb_r * 1.5)
            gc = QColor(inner_col)
            gc.setAlpha(glow_alpha // 2)
            gc2 = QColor(inner_col)
            gc2.setAlpha(0)
            gg.setColorAt(0, gc)
            gg.setColorAt(1, gc2)
            p.setBrush(QBrush(gg))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy), bulb_r * 1.5, bulb_r * 1.5)

        # ── Стекло лампы ─────────────────────────────
        lg = QRadialGradient(QPointF(cx - bulb_r * 0.2, cy - bulb_r * 0.2), bulb_r * 1.1)
        lg.setColorAt(0, inner_col.lighter(130) if glow_alpha > 0 else inner_col)
        lg.setColorAt(0.6, inner_col)
        lg.setColorAt(1, inner_col.darker(150))
        p.setBrush(QBrush(lg))
        p.setPen(QPen(border_col, 1.2))
        p.drawEllipse(QPointF(cx, cy), bulb_r, bulb_r)

        # ── Нить накаливания (только ACTIVE) ─────────
        if self._state == self.ACTIVE and self._flicker > 0.9:
            fp = QPainterPath()
            fp.moveTo(cx - 4, cy + 2)
            fp.quadTo(cx, cy - 5, cx + 4, cy + 2)
            p.setPen(QPen(QColor(255, 200, 100, int(self._flicker * 200)), 0.8))
            p.drawPath(fp)

        # ── Блик на стекле ───────────────────────────
        sg = QLinearGradient(cx - bulb_r * 0.5, cy - bulb_r * 0.7, cx, cy)
        sg.setColorAt(0, QColor(255, 255, 255, 45))
        sg.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(sg))
        p.setPen(Qt.PenStyle.NoPen)
        shine = QPainterPath()
        shine.addEllipse(QPointF(cx - bulb_r * 0.28, cy - bulb_r * 0.32), bulb_r * 0.34, bulb_r * 0.22)
        p.fillPath(shine, QBrush(sg))

        # ── Подпись состояния ────────────────────────
        # Цвет текста зависит от состояния
        state_colors = {
            self.OFF:    "#666666",
            self.IDLE:   "#c89020",
            self.ACTIVE: "#ff8c00",
            self.DONE:   "#40e820",
            self.ERROR:  "#e83010",
        }
        text_color = state_colors.get(self._state, "#a08050")

        p.setPen(QPen(QColor(text_color)))
        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.drawText(QRectF(0, bulb_h + 1, w, lb_h), Qt.AlignmentFlag.AlignCenter, self._label)
        p.end()
