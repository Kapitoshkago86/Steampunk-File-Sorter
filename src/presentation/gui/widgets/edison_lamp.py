# -*- coding: utf-8 -*-
"""
Модуль: edison_lamp.py
Слой: presentation.gui.widgets
Назначение: Детализированный стимпанк-виджет винтажной лампы Эдисона (ST64):
           - резьбовой латунный цоколь E27 с клёпаным основанием,
           - выдувная грушевидная колба с верхним носиком и оптическими бликами,
           - стеклянная ножка и беличье колесо вольфрамовой нити накаливания,
           - защитная латунная проволочная клетка,
           - гравированная латунная табличка состояния.
Зависимости: PyQt6, theme
"""

import random
from typing import Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C


class EdisonLamp(QWidget):
    """
    Виджет винтажной лампы Эдисона в стиле стимпанк с 5 состояниями.

    Состояния:
    - OFF (0): Выключена, дымчатое стекло с видимой холодной спиралью
    - IDLE (1): Ожидание, тёплый прогрев нити накаливания
    - ACTIVE (2): Активна, яркое мерцающее янтарное свечение
    - DONE (3): Завершено, изумрудное свечение с плавным затуханием
    - ERROR (4): Ошибка, тревожное рубиново-красное мигание
    """

    OFF = 0
    IDLE = 1
    ACTIVE = 2
    DONE = 3
    ERROR = 4

    clicked = pyqtSignal()

    def __init__(self, label: str = "", sz: int = 42, parent: QWidget | None = None):
        super().__init__(parent)

        if sz < 16:
            raise ValueError(f"Lamp size must be >= 16, got {sz}")

        self._label = label
        self._state = self.OFF
        self._flicker = 1.0
        self._done_fade = 1.0
        self._error_blink = 1.0
        self._error_tick = 0
        self._animations_enabled = True
        self._hovered = False

        self.setFixedSize(sz, sz + 20)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if label:
            self.setAccessibleName(f"Лампа {label}")

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_flicker)

    def set_state(self, state: int) -> None:
        """Устанавливает состояние лампы с валидацией."""
        valid_states = {self.OFF, self.IDLE, self.ACTIVE, self.DONE, self.ERROR}
        if state not in valid_states:
            state = self.OFF

        self._state = state
        if state == self.DONE:
            self._done_fade = 1.0
        elif state == self.ERROR:
            self._error_tick = 0
            self._error_blink = 1.0
        else:
            self._done_fade = 1.0
            self._error_blink = 1.0

        self._sync_timer()
        self.update()

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if not self._animations_enabled:
            self._flicker = 1.0
            self._error_blink = 1.0
            self._timer.stop()
            self.update()
        else:
            self._sync_timer()

    def _sync_timer(self) -> None:
        needs_anim = self._animations_enabled and (
            self._state in (self.ACTIVE, self.ERROR)
            or (self._state == self.DONE and self._done_fade > 0.3)
        )
        if needs_anim and self.isVisible():
            if not self._timer.isActive():
                self._timer.start(140)
        elif not needs_anim:
            self._timer.stop()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def _update_flicker(self) -> None:
        """Обновляет мерцание в зависимости от состояния."""
        if self._state == self.ACTIVE:
            self._flicker = random.uniform(0.85, 1.0)
        elif self._state == self.ERROR:
            self._error_tick = (self._error_tick + 1) % 10
            self._error_blink = 1.0 if self._error_tick < 5 else 0.2
        elif self._state == self.DONE:
            self._done_fade = max(0.3, self._done_fade - 0.03)
            if self._done_fade <= 0.3:
                self._timer.stop()
        else:
            self._flicker = 1.0
            self._timer.stop()
        self.update()

    def _state_palette(self) -> Tuple[QColor, QColor, QColor, int, float]:
        """Возвращает (цвет_свечения, цвет_нити, ядро_нити, alpha_ореола, интенсивность)."""
        if self._state == self.ERROR:
            inten = self._error_blink
            return (
                QColor(int(240 * inten + 15), int(38 * inten), int(18 * inten)),
                QColor(255, int(75 * inten), int(38 * inten)),
                QColor(255, 226, 214),
                int(155 * inten),
                inten,
            )
        if self._state == self.DONE:
            inten = self._done_fade
            return (
                QColor(int(48 * inten), int(228 * inten + 12), int(86 * inten)),
                QColor(int(90 * inten), 255, int(130 * inten)),
                QColor(232, 255, 238),
                int(138 * inten),
                inten,
            )
        if self._state == self.ACTIVE:
            inten = self._flicker
            return (
                QColor(255, int(154 * inten), int(28 * inten)),
                QColor(255, int(198 * inten), int(72 * inten)),
                QColor(255, 248, 218),
                int(150 * inten),
                inten,
            )
        if self._state == self.IDLE:
            return (
                QColor("#d07a18"),
                QColor("#e88c28"),
                QColor("#ffbe5c"),
                36,
                0.35,
            )
        return (
            QColor("#24170c"),
            QColor("#785e3c"),
            QColor("#92744e"),
            0,
            0.0,
        )

    @staticmethod
    def _build_bulb_path(cx: float, s: float, bulb_h: float, inflate: float = 0.0) -> QPainterPath:
        """Строит профиль ретро-колбы Эдисона (ST64) с характерным верхним носиком."""
        neck_y = bulb_h * 0.72 + inflate * 0.25
        neck_w = s * 0.145 + inflate * 0.55
        belly_y = bulb_h * 0.36
        belly_w = s * 0.355 + inflate
        shoulder_y = bulb_h * 0.16 - inflate * 0.45
        tip_y = bulb_h * 0.065 - inflate * 0.85
        crown_y = bulb_h * 0.105 - inflate * 0.65

        path = QPainterPath()
        path.moveTo(cx - neck_w, neck_y)
        path.cubicTo(
            cx - neck_w * 1.15, bulb_h * 0.58,
            cx - belly_w * 1.02, bulb_h * 0.48,
            cx - belly_w, belly_y,
        )
        path.cubicTo(
            cx - belly_w * 0.96, bulb_h * 0.22,
            cx - belly_w * 0.50, shoulder_y,
            cx - s * 0.055, crown_y,
        )
        path.quadTo(cx, tip_y, cx + s * 0.055, crown_y)
        path.cubicTo(
            cx + belly_w * 0.50, shoulder_y,
            cx + belly_w * 0.96, bulb_h * 0.22,
            cx + belly_w, belly_y,
        )
        path.cubicTo(
            cx + belly_w * 1.02, bulb_h * 0.48,
            cx + neck_w * 1.15, bulb_h * 0.58,
            cx + neck_w, neck_y,
        )
        path.closeSubpath()
        return path

    def _draw_socket(self, p: QPainter, cx: float, s: float, bulb_h: float, glow_col: QColor, glow_alpha: int) -> None:
        """Рисует резьбовой латунный цоколь E27, накатку горловины и клёпаную площадку."""
        top_y = bulb_h * 0.715
        bot_y = bulb_h * 0.965
        sock_w = s * 0.33
        sock_left = cx - sock_w / 2.0

        # Крепёжное кольцо-площадка у основания лампы с двумя заклёпками
        flange = QRectF(cx - sock_w * 0.72, bot_y - 3.5, sock_w * 1.44, 4.8)
        fg = QLinearGradient(flange.left(), 0, flange.right(), 0)
        fg.setColorAt(0.0, QColor("#1c0e04"))
        fg.setColorAt(0.32, QColor("#8e601a"))
        fg.setColorAt(0.50, QColor("#d8a644"))
        fg.setColorAt(0.75, QColor("#6e4610"))
        fg.setColorAt(1.0, QColor("#160a02"))
        p.setBrush(QBrush(fg))
        p.setPen(QPen(QColor("#140902"), 0.8))
        p.drawRoundedRect(flange, 1.8, 1.8)

        for rx in (flange.left() + 2.8, flange.right() - 2.8):
            p.setBrush(QBrush(QColor("#f2d06b")))
            p.setPen(QPen(QColor("#241204"), 0.45))
            p.drawEllipse(QPointF(rx, flange.center().y()), 1.05, 1.05)

        # Цилиндр резьбового патрона
        body = QRectF(sock_left, top_y + 2.5, sock_w, bot_y - top_y - 4.5)
        bg = QLinearGradient(body.left(), 0, body.right(), 0)
        bg.setColorAt(0.00, QColor("#2a1604"))
        bg.setColorAt(0.22, QColor("#8f5e18"))
        bg.setColorAt(0.42, QColor("#f2ce66"))
        bg.setColorAt(0.65, QColor("#b07822"))
        bg.setColorAt(1.00, QColor("#221003"))
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor("#180b02"), 0.85))
        p.drawRoundedRect(body, 2.0, 2.0)

        # Бакелитовое тёмно-бордовое изолирующее кольцо у низа цоколя
        bak_rect = QRectF(sock_left + 1.0, bot_y - 5.2, sock_w - 2.0, 2.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#3c1208")))
        p.drawRect(bak_rect)

        # Наклонные витки резьбы E27
        num_threads = 3
        thread_zone_top = top_y + 5.0
        thread_step = (body.height() - 4.0) / (num_threads + 0.5)
        for i in range(num_threads):
            ty = thread_zone_top + i * thread_step
            p.setPen(QPen(QColor("#2c1604"), 1.0))
            p.drawLine(QPointF(body.left() + 0.8, ty + 0.9), QPointF(body.right() - 0.8, ty - 0.4))
            p.setPen(QPen(QColor(255, 228, 145, 115), 0.75))
            p.drawLine(QPointF(body.left() + 1.2, ty + 0.1), QPointF(body.right() - 1.2, ty - 1.2))

        # Верхний буртик-коронка входа колбы + тёплый отсвет, когда лампа горит
        collar = QRectF(sock_left - 1.2, top_y, sock_w + 2.4, 4.2)
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor("#160a02"), 0.8))
        p.drawRoundedRect(collar, 1.8, 1.8)
        if glow_alpha > 20:
            refl = QColor(glow_col)
            refl.setAlpha(min(130, glow_alpha // 2))
            p.setPen(QPen(refl, 1.0))
            p.drawLine(QPointF(collar.left() + 1.5, collar.top() + 0.7), QPointF(collar.right() - 1.5, collar.top() + 0.7))

    def _draw_filament(
        self,
        p: QPainter,
        cx: float,
        s: float,
        bulb_h: float,
        glow_col: QColor,
        fil_col: QColor,
        core_col: QColor,
        glow_alpha: int,
    ) -> None:
        """Рисует внутреннюю стеклянную ножку, держатели и спираль нити Эдисона."""
        stem_bot = bulb_h * 0.715
        stem_top = bulb_h * 0.52

        # Стеклянная стойка-держатель внутри колбы
        p.setPen(QPen(QColor(210, 200, 185, 65 if self._state == self.OFF else 95), max(1.6, s * 0.048)))
        p.drawLine(QPointF(cx, stem_bot), QPointF(cx, stem_top))
        p.setPen(QPen(QColor(255, 255, 255, 55), 0.7))
        p.drawLine(QPointF(cx - 0.6, stem_bot - 1.0), QPointF(cx - 0.6, stem_top + 1.0))

        # Усы-подвесы вольфрамовой нити
        wire_top = bulb_h * 0.245
        wire_bot = bulb_h * 0.495
        spread_w = s * 0.175
        p.setPen(QPen(QColor(175, 160, 140, 145), 0.65))
        p.drawLine(QPointF(cx, stem_top), QPointF(cx - spread_w * 0.85, wire_bot))
        p.drawLine(QPointF(cx, stem_top), QPointF(cx + spread_w * 0.85, wire_bot))
        p.drawLine(QPointF(cx, stem_top + 1.0), QPointF(cx, wire_top))

        # Беличье колесо: 3 витка вольфрамовой нити
        fp = QPainterPath()
        fp.moveTo(cx - spread_w * 0.85, wire_bot)
        fp.lineTo(cx - spread_w * 0.92, wire_top + 2.5)
        fp.quadTo(cx - spread_w * 0.52, wire_top - 2.0, cx - spread_w * 0.25, wire_bot - 1.0)
        fp.quadTo(cx, wire_top - 3.5, cx + spread_w * 0.25, wire_bot - 1.0)
        fp.quadTo(cx + spread_w * 0.52, wire_top - 2.0, cx + spread_w * 0.92, wire_top + 2.5)
        fp.lineTo(cx + spread_w * 0.85, wire_bot)

        p.setBrush(Qt.BrushStyle.NoBrush)
        if self._state == self.OFF:
            p.setPen(QPen(fil_col, max(0.75, s * 0.018), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(fp)
            return

        # 3-проходное свечение накалённой нити
        c1 = QColor(glow_col)
        c1.setAlpha(min(130, max(30, glow_alpha // 2 + 20)))
        p.setPen(QPen(c1, max(3.0, s * 0.088), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(fp)

        c2 = QColor(fil_col)
        c2.setAlpha(min(235, max(80, glow_alpha + 40)))
        p.setPen(QPen(c2, max(1.5, s * 0.044), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(fp)

        c3 = QColor(core_col)
        c3.setAlpha(245 if self._state != self.IDLE else 160)
        p.setPen(QPen(c3, max(0.75, s * 0.020), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(fp)

    def _draw_wire_cage(self, p: QPainter, cx: float, s: float, bulb_h: float, glow_col: QColor, glow_alpha: int) -> None:
        """Рисует тонкую стимпанк-решётку защиты вокруг стеклянной колбы."""
        cage_tint = QColor("#8e6626") if self._hovered else QColor("#6d4c1c")
        if glow_alpha > 40:
            cage_tint = QColor(
                min(255, int(cage_tint.red() * 0.72 + glow_col.red() * 0.28)),
                min(255, int(cage_tint.green() * 0.72 + glow_col.green() * 0.28)),
                min(255, int(cage_tint.blue() * 0.72 + glow_col.blue() * 0.28)),
            )

        neck_y = bulb_h * 0.715
        belly_y = bulb_h * 0.36
        outer_w = s * 0.395
        top_ring_y = bulb_h * 0.095

        # Две изогнутые боковые латунные дуги защитной клетки
        cage_path = QPainterPath()
        for sign in (-1.0, 1.0):
            cage_path.moveTo(cx + sign * (s * 0.165), neck_y)
            cage_path.cubicTo(
                cx + sign * outer_w, bulb_h * 0.52,
                cx + sign * outer_w, bulb_h * 0.22,
                cx + sign * (s * 0.065), top_ring_y,
            )

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(12, 6, 2, 165), 1.6))
        p.drawPath(cage_path)
        p.setPen(QPen(cage_tint, 0.9))
        p.drawPath(cage_path)

        # Тонкий горизонтальный защитный пояс по экватору колбы
        belt_rect = QRectF(cx - outer_w * 0.94, belly_y - s * 0.04, outer_w * 1.88, s * 0.08)
        belt_col = QColor(cage_tint)
        belt_col.setAlpha(185)
        p.setPen(QPen(belt_col, 0.85))
        p.drawArc(belt_rect, 185 * 16, 170 * 16)

        # Мини-колечко венца клетки у носика
        p.setPen(QPen(cage_tint.lighter(120), 0.9))
        p.drawEllipse(QPointF(cx, top_ring_y), s * 0.065, s * 0.025)

    def _draw_nameplate(self, p: QPainter, w: float, h: float, bulb_h: float, glow_col: QColor) -> None:
        """Рисует гравированную латунную табличку с названием канала."""
        plate = QRectF(1.5, bulb_h + 1.5, w - 3.0, h - bulb_h - 3.0)
        bg = QLinearGradient(0, plate.top(), 0, plate.bottom())
        bg.setColorAt(0.0, QColor("#241508"))
        bg.setColorAt(0.5, QColor("#150b03"))
        bg.setColorAt(1.0, QColor("#0c0602"))

        border_cols = {
            self.OFF: QColor("#4d3314"),
            self.IDLE: QColor("#a06e20"),
            self.ACTIVE: QColor("#e09628"),
            self.DONE: QColor("#38b048"),
            self.ERROR: QColor("#d03420"),
        }
        border = border_cols.get(self._state, C.BR_MID)
        if self._hovered:
            border = border.lighter(128)

        p.setBrush(QBrush(bg))
        p.setPen(QPen(border, 0.95))
        p.drawRoundedRect(plate, 2.5, 2.5)

        # Микро-винты таблички по бокам
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#8c6222")))
        p.drawEllipse(QPointF(plate.left() + 3.0, plate.center().y()), 0.9, 0.9)
        p.drawEllipse(QPointF(plate.right() - 3.0, plate.center().y()), 0.9, 0.9)

        state_colors = {
            self.OFF: "#7b6548",
            self.IDLE: "#dba242",
            self.ACTIVE: "#ffae34",
            self.DONE: "#52ec58",
            self.ERROR: "#ff5038",
        }
        text_color = state_colors.get(self._state, "#b08a50")
        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.setPen(QPen(QColor(0, 0, 0, 170)))
        p.drawText(plate.translated(0.6, 0.7), Qt.AlignmentFlag.AlignCenter, self._label)
        p.setPen(QPen(QColor(text_color)))
        p.drawText(plate, Qt.AlignmentFlag.AlignCenter, self._label)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            lb_h = 18.0
            bulb_h = h - lb_h
            s = min(w, bulb_h)
            cx = w / 2.0
            core_y = bulb_h * 0.37

            glow_col, fil_col, core_col, glow_alpha, _ = self._state_palette()

            # 1. Объёмное внешнее свечение колбы (мягко затухает к краям виджета)
            if glow_alpha > 0:
                halo_r = max(s * 0.45, min(cx, core_y) - 0.5)
                gg = QRadialGradient(QPointF(cx, core_y), halo_r)
                gc0 = QColor(glow_col)
                gc0.setAlpha(int(glow_alpha * 0.72))
                gc1 = QColor(glow_col)
                gc1.setAlpha(int(glow_alpha * 0.25))
                gc2 = QColor(glow_col)
                gc2.setAlpha(0)
                gg.setColorAt(0.0, gc0)
                gg.setColorAt(0.55, gc1)
                gg.setColorAt(1.0, gc2)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(gg))
                p.drawEllipse(QPointF(cx, core_y), halo_r, halo_r)

            # 2. Латунный цоколь с резьбой E27
            self._draw_socket(p, cx, s, bulb_h, glow_col, glow_alpha)

            # 3. Профиль выдувной грушевидной стеклянной колбы
            bulb_path = self._build_bulb_path(cx, s, bulb_h)
            glass_r = s * 0.42
            lg = QRadialGradient(QPointF(cx, core_y), glass_r)
            if self._state == self.OFF:
                lg.setColorAt(0.00, QColor(54, 38, 22, 200))
                lg.setColorAt(0.60, QColor(28, 18, 10, 225))
                lg.setColorAt(1.00, QColor(12, 8, 4, 240))
                rim_col = QColor("#6e4c24") if self._hovered else QColor("#4d3316")
            else:
                g_center = QColor(glow_col).lighter(145 if glow_alpha > 80 else 115)
                g_center.setAlpha(205 if glow_alpha > 60 else 175)
                g_mid = QColor(glow_col)
                g_mid.setAlpha(185 if glow_alpha > 60 else 150)
                g_edge = QColor(glow_col).darker(185)
                g_edge.setAlpha(225)
                lg.setColorAt(0.00, g_center)
                lg.setColorAt(0.58, g_mid)
                lg.setColorAt(1.00, g_edge)
                rim_col = glow_col.darker(135)

            p.setBrush(QBrush(lg))
            p.setPen(QPen(rim_col, 1.05))
            p.drawPath(bulb_path)

            # 4. Внутренняя стеклянная ножка + беличье колесо нити накаливания (внутри clipPath)
            p.save()
            p.setClipPath(bulb_path)
            self._draw_filament(p, cx, s, bulb_h, glow_col, fil_col, core_col, glow_alpha)

            # Оптический левый серповидный блик на изогнутом стекле
            shine = QPainterPath()
            shine.moveTo(cx - s * 0.24, bulb_h * 0.24)
            shine.quadTo(cx - s * 0.30, bulb_h * 0.36, cx - s * 0.22, bulb_h * 0.49)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 248, 232, 95), max(1.1, s * 0.032), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(shine)

            # Вторичный мелкий блик на правом плече колбы
            p.setPen(QPen(QColor(255, 240, 210, 50), max(0.8, s * 0.018), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(cx + s * 0.10, bulb_h * 0.16, s * 0.16, s * 0.18), 20 * 16, 48 * 16)
            p.restore()

            # 5. Тонкая защитная латунная решётка поверх колбы
            self._draw_wire_cage(p, cx, s, bulb_h, glow_col, glow_alpha)

            # 6. Гравированная табличка канала
            self._draw_nameplate(p, w, h, bulb_h, glow_col)

            if self.hasFocus():
                p.setPen(QPen(C.BR_SHINE, 1.5, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 4.0, 4.0)
        finally:
            if p.isActive():
                p.end()
