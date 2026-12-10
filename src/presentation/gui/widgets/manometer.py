# -*- coding: utf-8 -*-
"""
Модуль: manometer.py
Слой: presentation.gui.widgets
Назначение: Детализированный викторианский паровозный манометр Бурдона.
           Литой латунный корпус со штуцером и шестигранной гайкой,
           высококонтрастный эмалевый циферблат цвета старой слоновой кости,
           крупные цифры шкалы (0, 20, 40, 60, 80, 100), фигурная стрелка-пика
           и выпуклое защитное стекло.
Зависимости: PyQt6, theme, steampunk_icons
"""

import math
import random
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    pyqtProperty,
    pyqtSignal,
)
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
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw


class Manometer(QWidget):
    """Паровозный стрелочный манометр с латунным штуцером и живой анимацией стрелки."""

    clicked = pyqtSignal()

    _START_DEG = 216.0
    _SWEEP_DEG = 252.0

    def __init__(
        self,
        title: str = "",
        value: float = 0,
        unit: str = "%",
        sz: int = 95,
        color: Optional[QColor] = None,
        drift: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._title = title
        self._v = float(value)
        self._unit = unit
        self._col = color or C.LED_AMBER
        self._sz = int(sz)
        self.setFixedSize(self._sz, self._sz)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QPropertyAnimation(self, b"angle")
        self._anim.setDuration(300)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._target_value = float(value)
        self._animations_enabled = True
        self._drift_enabled = bool(drift)
        self._drift_timer: Optional[QTimer] = None
        self._hovered = False
        self._dial_cache: Optional[object] = None
        self._dial_cache_key: Optional[tuple] = None

        if self._drift_enabled:
            self._drift_timer = QTimer(self)
            self._drift_timer.timeout.connect(self._drift)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._drift_timer is not None and self._animations_enabled and not self._drift_timer.isActive():
            self._drift_timer.start(900)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if self._drift_timer is not None:
            self._drift_timer.stop()
        self._anim.stop()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if self._drift_timer is not None:
            if self._animations_enabled and self.isVisible():
                self._drift_timer.start(900)
            else:
                self._drift_timer.stop()
        if not self._animations_enabled:
            self._anim.stop()
            self._v = self._target_value
            self.update()

    def _drift(self) -> None:
        new_val = max(2.0, min(98.0, self._v + random.uniform(-1.2, 1.2)))
        self._target_value = new_val
        self._v = new_val
        self.update()

    def get_angle(self) -> float:
        return self._v

    def set_angle(self, v: float) -> None:
        self._v = float(v)
        self.update()

    angle = pyqtProperty(float, get_angle, set_angle)

    def set_value(self, v: float) -> None:
        self._target_value = max(0.0, min(100.0, float(v)))
        self._anim.stop()
        if not self._animations_enabled:
            self._v = self._target_value
            self.update()
            return
        self._anim.setStartValue(self._v)
        self._anim.setEndValue(self._target_value)
        self._anim.start()

    def _zone_color(self) -> QColor:
        if self._v < 60.0:
            return QColor("#36d858")
        if self._v < 80.0:
            return QColor("#ffb432")
        return QColor("#ff4228")

    def _draw_steam_fitting(self, p: QPainter, cx: float, cy: float, r: float, s: float) -> None:
        """Рисует нижний латунный резьбовой штуцер и шестигранную гайку врезки в котёл."""
        top_y = cy + r - 3.5
        bot_y = s - 1.0
        if bot_y - top_y < 4.0:
            return

        # Резьбовой хвостовик вниз
        stem_w = r * 0.28
        stem_rect = QRectF(cx - stem_w * 0.5, top_y, stem_w, bot_y - top_y)
        sg = QLinearGradient(stem_rect.left(), 0, stem_rect.right(), 0)
        sg.setColorAt(0.0, QColor("#2a1605"))
        sg.setColorAt(0.32, QColor("#e8b650"))
        sg.setColorAt(0.55, QColor("#b87c20"))
        sg.setColorAt(1.0, QColor("#241104"))
        p.setBrush(QBrush(sg))
        p.setPen(QPen(QColor("#140902"), 0.8))
        p.drawRoundedRect(stem_rect, 1.2, 1.2)

        # Шестигранная латунная накидная гайка посередине штуцера
        nut_w = r * 0.44
        nut_h = max(3.5, (bot_y - top_y) * 0.58)
        nut_top = top_y + (bot_y - top_y - nut_h) * 0.35
        nut = QRectF(cx - nut_w * 0.5, nut_top, nut_w, nut_h)
        ng = QLinearGradient(nut.left(), 0, nut.right(), 0)
        ng.setColorAt(0.00, QColor("#341b06"))
        ng.setColorAt(0.24, QColor("#b68026"))
        ng.setColorAt(0.45, QColor("#fae07a"))
        ng.setColorAt(0.75, QColor("#8e5814"))
        ng.setColorAt(1.00, QColor("#261204"))
        p.setBrush(QBrush(ng))
        p.setPen(QPen(QColor("#180a02"), 0.85))
        p.drawRoundedRect(nut, 1.3, 1.3)

        # Вертикальные грани шестигранника
        p.setPen(QPen(QColor("#3c2008"), 0.7))
        for frac in (0.28, 0.72):
            fx = nut.left() + nut.width() * frac
            p.drawLine(QPointF(fx, nut.top() + 0.6), QPointF(fx, nut.bottom() - 0.6))

    def _draw_brass_housing(self, p: QPainter, cx: float, cy: float, r: float) -> float:
        """Рисует литой латунный корпус с винтами крепления и ступенчатым медным ободом."""
        # Мягкая тень под корпусом (свет сверху-слева)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(0, 0, 0, 125)))
        p.drawEllipse(QPointF(cx + 1.8, cy + 2.3), r, r)

        # Лёгкая тревожная аура при критическом давлении >= 85%
        if self._v >= 85.0:
            aura_r = r + 3.0
            ag = QRadialGradient(QPointF(cx, cy), aura_r)
            ag.setColorAt(0.78, QColor(255, 50, 20, 0))
            ag.setColorAt(0.92, QColor(255, 55, 25, 85))
            ag.setColorAt(1.00, QColor(255, 45, 20, 0))
            p.setBrush(QBrush(ag))
            p.drawEllipse(QPointF(cx, cy), aura_r, aura_r)

        # Внешний точёный латунный фланец
        boost = 112 if self._hovered else 100
        outer_g = QLinearGradient(QPointF(cx - r * 0.75, cy - r * 0.75), QPointF(cx + r * 0.75, cy + r * 0.75))
        outer_g.setColorAt(0.00, QColor("#fff2ab").lighter(boost))
        outer_g.setColorAt(0.28, QColor("#d49b2e").lighter(boost))
        outer_g.setColorAt(0.65, QColor("#865314"))
        outer_g.setColorAt(1.00, QColor("#2a1605"))
        p.setBrush(QBrush(outer_g))
        p.setPen(QPen(QColor("#140902"), 1.3))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Внутренняя ступенька из красной меди
        copper_r = r * 0.885
        cg = QLinearGradient(QPointF(cx + copper_r * 0.7, cy + copper_r * 0.7), QPointF(cx - copper_r * 0.7, cy - copper_r * 0.7))
        cg.setColorAt(0.0, QColor("#ea964a"))
        cg.setColorAt(0.45, QColor("#9a4618"))
        cg.setColorAt(1.0, QColor("#2a1004"))
        p.setBrush(QBrush(cg))
        p.setPen(QPen(QColor("#1a0a02"), 0.9))
        p.drawEllipse(QPointF(cx, cy), copper_r, copper_r)

        # 6 винтов со шлицом на фланце (низ на 270° свободен под штуцер)
        screw_orbit = r * 0.942
        screw_r = max(1.45, r * 0.052)
        for deg in (0.0, 52.0, 128.0, 180.0, 232.0, 308.0):
            rad = math.radians(deg)
            sx = cx + math.cos(rad) * screw_orbit
            sy = cy - math.sin(rad) * screw_orbit
            draw_slotted_screw(p, sx, sy, screw_r)

        return r * 0.825

    def _draw_dial_face(self, p: QPainter, cx: float, cy: float, dr: float) -> None:
        """Рисует высококонтрастный винтажный эмалевый циферблат слоновой кости."""
        dg = QRadialGradient(QPointF(cx - dr * 0.14, cy - dr * 0.18), dr * 1.15)
        dg.setColorAt(0.00, QColor("#fbf2d6"))
        dg.setColorAt(0.55, QColor("#efe0b4"))
        dg.setColorAt(0.86, QColor("#d6b97c"))
        dg.setColorAt(1.00, QColor("#9e793e"))
        p.setBrush(QBrush(dg))
        p.setPen(QPen(QColor("#2c1806"), 1.0))
        p.drawEllipse(QPointF(cx, cy), dr, dr)

        # Глубокая тень обода по верхнему краю стекла циферблата
        p.save()
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), dr - 0.5, dr - 0.5)
        p.setClipPath(clip)
        sh = QRadialGradient(QPointF(cx + dr * 0.08, cy + dr * 0.12), dr * 1.02)
        sh.setColorAt(0.00, QColor(0, 0, 0, 0))
        sh.setColorAt(0.84, QColor(0, 0, 0, 0))
        sh.setColorAt(1.00, QColor(18, 8, 2, 130))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(sh))
        p.drawEllipse(QPointF(cx, cy), dr, dr)
        p.restore()

    def _draw_scale_and_numbers(self, p: QPainter, cx: float, cy: float, dr: float) -> None:
        """Рисует дуговые зоны давления, штрихи, чёткие цифры (0..100) и гравировку заголовка."""
        # 1. Изящные цветные дуги рабочих зон вдоль внешней шкалы
        arc_r = dr * 0.885
        arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0)
        arc_w = max(2.4, dr * 0.082)
        p.setBrush(Qt.BrushStyle.NoBrush)

        zones = (
            (self._START_DEG, -self._SWEEP_DEG * 0.60, QColor(34, 138, 58, 195)),
            (self._START_DEG - self._SWEEP_DEG * 0.60, -self._SWEEP_DEG * 0.20, QColor(216, 130, 18, 210)),
            (self._START_DEG - self._SWEEP_DEG * 0.80, -self._SWEEP_DEG * 0.20, QColor(196, 28, 22, 225)),
        )
        for start_a, span_a, col in zones:
            p.setPen(QPen(col, arc_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(arc_rect, int(round(start_a * 16)), int(round(span_a * 16)))

        # Тонкие железнодорожные дуги шкалы
        for mult, lw in ((0.935, 0.9), (0.815, 0.7)):
            rr = dr * mult
            p.setPen(QPen(QColor("#2c1806"), lw))
            p.drawArc(
                QRectF(cx - rr, cy - rr, rr * 2.0, rr * 2.0),
                int((self._START_DEG - self._SWEEP_DEG) * 16),
                int(self._SWEEP_DEG * 16),
            )

        # 2. Деления шкалы 0..100 (21 штрих через каждые 5%)
        p.save()
        p.translate(cx, cy)
        r_outer = dr * 0.93
        for i in range(21):
            val = i * 5
            a = math.radians(self._START_DEG - (i / 20.0) * self._SWEEP_DEG)
            is_major = (i % 4 == 0)
            is_mid = (i % 2 == 0) and not is_major
            tick_len = dr * (0.145 if is_major else (0.098 if is_mid else 0.058))
            tick_col = QColor("#8f140e") if val >= 80 else QColor("#180c04")
            tick_w = 1.65 if is_major else (1.0 if is_mid else 0.65)
            p.setPen(QPen(tick_col, tick_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(
                QPointF(math.cos(a) * r_outer, -math.sin(a) * r_outer),
                QPointF(math.cos(a) * (r_outer - tick_len), -math.sin(a) * (r_outer - tick_len)),
            )

        # 3. Крупные контрастные цифры (0, 20, 40, 60, 80, 100)
        num_r = dr * 0.635
        num_px = max(8, int(round(dr * 0.225)))
        num_font = QFont("Georgia")
        num_font.setPixelSize(num_px)
        num_font.setBold(True)
        p.setFont(num_font)

        box_w = max(22.0, num_px * 2.2)
        box_h = max(12.0, num_px * 1.25)
        for v_num in (0, 20, 40, 60, 80, 100):
            a = math.radians(self._START_DEG - (v_num / 100.0) * self._SWEEP_DEG)
            nx = math.cos(a) * num_r
            ny = -math.sin(a) * num_r
            txt_rect = QRectF(nx - box_w * 0.5, ny - box_h * 0.5, box_w, box_h)
            ink = QColor("#98140e") if v_num >= 80 else QColor("#160b04")
            p.setPen(QPen(QColor(255, 248, 225, 165)))
            p.drawText(txt_rect.translated(0.5, 0.5), Qt.AlignmentFlag.AlignCenter, str(v_num))
            p.setPen(QPen(ink))
            p.drawText(txt_rect, Qt.AlignmentFlag.AlignCenter, str(v_num))

        # 4. Заголовок прибора на верхней половине циферблата
        if self._title:
            tf = QFont("Georgia")
            tf.setPixelSize(max(7, int(round(dr * 0.21))))
            tf.setBold(True)
            tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
            p.setFont(tf)
            t_rect = QRectF(-dr * 0.52, -dr * 0.34, dr * 1.04, dr * 0.24)
            p.setPen(QPen(QColor("#221206")))
            p.drawText(t_rect, Qt.AlignmentFlag.AlignCenter, self._title)

        p.restore()

    def _draw_readout_plaque(self, p: QPainter, cx: float, cy: float, dr: float) -> None:
        """Рисует нижнюю утопленную латунную табличку точного цифрового значения."""
        pw = dr * 0.78
        ph = max(12.0, dr * 0.31)
        plaque = QRectF(cx - pw * 0.5, cy + dr * 0.48, pw, ph)

        bg = QLinearGradient(0, plaque.top(), 0, plaque.bottom())
        bg.setColorAt(0.0, QColor("#0b0502"))
        bg.setColorAt(0.6, QColor("#180d05"))
        bg.setColorAt(1.0, QColor("#100803"))
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor("#8c5e1e"), 0.95))
        p.drawRoundedRect(plaque, 2.5, 2.5)

        val_col = self._zone_color()
        vf = QFont("Courier New")
        vf.setPixelSize(max(8, int(round(ph * 0.78))))
        vf.setBold(True)
        p.setFont(vf)
        txt = f"{self._v:.0f}{self._unit}"
        p.setPen(QPen(QColor(0, 0, 0, 180)))
        p.drawText(plaque.translated(0.5, 0.5), Qt.AlignmentFlag.AlignCenter, txt)
        p.setPen(QPen(val_col))
        p.drawText(plaque, Qt.AlignmentFlag.AlignCenter, txt)

    def _draw_needle(self, p: QPainter, cx: float, cy: float, dr: float) -> None:
        """Рисует фигурную паровозную стрелку-пику с противовесом и тенью."""
        ang_deg = self._START_DEG - (max(0.0, min(100.0, self._v)) / 100.0) * self._SWEEP_DEG
        tip_l = dr * 0.79
        spade_l = dr * 0.56
        spade_w = max(1.6, dr * 0.072)
        base_w = max(1.4, dr * 0.056)
        tail_l = dr * 0.25
        tail_w = max(2.0, dr * 0.095)

        needle = QPainterPath()
        needle.moveTo(tip_l, 0.0)
        needle.lineTo(spade_l, -spade_w)
        needle.lineTo(spade_l * 0.78, -base_w * 0.72)
        needle.lineTo(0.0, -base_w)
        needle.lineTo(-tail_l * 0.75, -tail_w * 0.75)
        needle.quadTo(-tail_l * 1.20, 0.0, -tail_l * 0.75, tail_w * 0.75)
        needle.lineTo(0.0, base_w)
        needle.lineTo(spade_l * 0.78, base_w * 0.72)
        needle.lineTo(spade_l, spade_w)
        needle.closeSubpath()

        p.save()
        p.translate(cx, cy)

        # Тень стрелки на светлой эмали
        p.save()
        p.translate(1.5, 1.8)
        p.rotate(-ang_deg)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(0, 0, 0, 90)))
        p.drawPath(needle)
        p.restore()

        # Воронёная сталь (в красной зоне остриё окрашено в алый сигнал опасности)
        p.rotate(-ang_deg)
        ng = QLinearGradient(-tail_l, 0, tip_l, 0)
        if self._v >= 80.0:
            ng.setColorAt(0.0, QColor("#2a1608"))
            ng.setColorAt(0.55, QColor("#3a1a0e"))
            ng.setColorAt(0.75, QColor("#c42216"))
            ng.setColorAt(1.0, QColor("#ff3a24"))
        else:
            ng.setColorAt(0.0, QColor("#2c221a"))
            ng.setColorAt(0.45, QColor("#181e28"))
            ng.setColorAt(1.0, QColor("#0d1118"))
        p.setBrush(QBrush(ng))
        p.setPen(QPen(QColor("#0a0602"), 0.75))
        p.drawPath(needle)

        # Латунный центральный колпачок оси со шлицом винта
        cap_r = max(3.2, dr * 0.135)
        cg = QRadialGradient(QPointF(-cap_r * 0.3, -cap_r * 0.3), cap_r * 1.4)
        cg.setColorAt(0.0, QColor("#fff0a2"))
        cg.setColorAt(0.55, C.BR_BASE)
        cg.setColorAt(1.0, QColor("#3e2408"))
        p.setBrush(QBrush(cg))
        p.setPen(QPen(QColor("#1a0c02"), 0.85))
        p.drawEllipse(QPointF(0, 0), cap_r, cap_r)

        p.setPen(QPen(QColor("#2c1806"), max(0.7, cap_r * 0.22)))
        p.drawLine(QPointF(-cap_r * 0.55, 0.0), QPointF(cap_r * 0.55, 0.0))
        p.restore()

    @staticmethod
    def _draw_watch_crystal(p: QPainter, cx: float, cy: float, dr: float) -> None:
        """Рисует выпуклое часовое стекло с бликами поверх стрелки и циферблата."""
        # Верхне-левый серповидный блик выпуклого стекла
        sheen = QPainterPath()
        sheen.addEllipse(QPointF(cx - dr * 0.16, cy - dr * 0.24), dr * 0.64, dr * 0.42)
        cut = QPainterPath()
        cut.addEllipse(QPointF(cx + dr * 0.02, cy - dr * 0.04), dr * 0.72, dr * 0.56)
        crescent = sheen.subtracted(cut)

        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), dr - 1.0, dr - 1.0)
        crescent = crescent.intersected(clip)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(255, 252, 240, 62)))
        p.drawPath(crescent)

        # Тонкий ответный стеклянный блик внизу справа
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 246, 215, 58), max(0.8, dr * 0.028), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arc_r = dr * 0.88
        p.drawArc(QRectF(cx - arc_r, cy - arc_r, arc_r * 2.0, arc_r * 2.0), -62 * 16, 44 * 16)

    def _get_dial_pixmap(self, s: float, cx: float, cy: float, r: float):
        from PyQt6.QtGui import QPixmap
        key = (self.width(), self.height(), self._hovered, self._v >= 85.0, self._title)
        if self._dial_cache is not None and self._dial_cache_key == key:
            return self._dial_cache
        dpr = max(1.0, float(self.devicePixelRatioF()))
        pm = QPixmap(int(round(self.width() * dpr)), int(round(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        cp = QPainter(pm)
        if cp.isActive():
            try:
                cp.setRenderHint(QPainter.RenderHint.Antialiasing)
                self._draw_steam_fitting(cp, cx, cy, r, s)
                dr = self._draw_brass_housing(cp, cx, cy, r)
                self._draw_dial_face(cp, cx, cy, dr)
                self._draw_scale_and_numbers(cp, cx, cy, dr)
            finally:
                cp.end()
        self._dial_cache = pm
        self._dial_cache_key = key
        return pm

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            s = float(min(self.width(), self.height()))
            cx = s * 0.5
            cy = s * 0.472
            r = s * 0.448
            dr = r * 0.825

            p.drawPixmap(0, 0, self._get_dial_pixmap(s, cx, cy, r))
            self._draw_readout_plaque(p, cx, cy, dr)
            self._draw_needle(p, cx, cy, dr)
            self._draw_watch_crystal(p, cx, cy, dr)
        finally:
            if p.isActive():
                p.end()
