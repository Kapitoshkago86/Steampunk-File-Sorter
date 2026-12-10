# -*- coding: utf-8 -*-
"""
Модуль: gear_widget.py
Слой: presentation.gui.widgets
Назначение: Реалистичная викторианская часовая шестерня с эвольвентными зубьями,
           фиксированным мировым освещением металла, токарной фаской, спицами/окнами
           и рубиновым/стальным камнем на оси.
Зависимости: PyQt6, theme
"""

import math
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from src.presentation.gui.theme import C


class GearWidget(QWidget):
    """
    Кастомный виджет — детализированная часовая шестерня с анимацией вращения
    и сигналом clicked.
    """

    clicked = pyqtSignal()

    def __init__(
        self,
        size: int = 40,
        num_teeth: int = 8,
        rpm: float = 1.5,
        reverse: bool = False,
        col1: Optional[QColor] = None,
        col2: Optional[QColor] = None,
        parent: Optional[QWidget] = None,
        style: str = "auto",
        jewel_color: Optional[QColor] = None,
    ):
        super().__init__(parent)

        if size < 10:
            raise ValueError(f"Gear size must be >= 10, got {size}")
        if num_teeth < 4:
            raise ValueError(f"Gear must have >= 4 teeth, got {num_teeth}")

        self.num_teeth = int(num_teeth)
        self.rpm = float(rpm)
        self._rpm_multiplier = 1.0
        self._paused = False
        self.reverse = bool(reverse)
        self.col1 = col1 or C.BR_BASE
        self.col2 = col2 or C.BR_DARK
        self.style = style
        self.jewel_color = jewel_color or QColor("#a82228")
        self._angle = 0.0

        self._is_pressed = False
        self._is_hovered = False
        self._interval_ms = 100
        self._cached_sz = -1.0
        self._cached_wheel_path: Optional[QPainterPath] = None
        self._cached_holes_path: Optional[QPainterPath] = None

        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName("Механическая шестерня")

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._press_timer = QTimer(self)
        self._press_timer.setSingleShot(True)
        self._press_timer.timeout.connect(self._release_press)

    def set_angle(self, angle: float) -> None:
        """Устанавливает угол поворота напрямую (для внешнего привода)."""
        self._angle = angle % 360.0
        self.update()

    def _sync_interval(self) -> int:
        self._interval_ms = 55 if self._rpm_multiplier > 1.2 else 100
        return self._interval_ms

    def set_rpm_multiplier(self, multiplier: float) -> None:
        """Задаёт множитель скорости вращения (например, ускорение при работе)."""
        self._rpm_multiplier = max(0.0, float(multiplier))
        new_ms = self._sync_interval()
        if self._timer.isActive() and self._timer.interval() != new_ms:
            self._timer.start(new_ms)

    def set_paused(self, paused: bool) -> None:
        """Ставит или снимает шестерню с паузы."""
        self._paused = bool(paused)
        if self._paused or self.rpm <= 0:
            self._timer.stop()
        elif self.isVisible():
            self._timer.start(self._sync_interval())

    def _tick(self) -> None:
        if self._paused or self.rpm <= 0:
            return
        delta = (self.rpm * self._rpm_multiplier) * 360.0 * self._interval_ms / 60_000.0
        self._angle = (self._angle + (-delta if self.reverse else delta)) % 360.0
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_pressed = True
            self.update()
            self.clicked.emit()
            self._press_timer.start(150)
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._is_pressed = True
            self.update()
            self.clicked.emit()
            self._press_timer.start(150)
            event.accept()
            return
        super().keyPressEvent(event)

    def _release_press(self) -> None:
        self._is_pressed = False
        self.update()

    def set_animations_enabled(self, enabled: bool) -> None:
        self.set_paused(not enabled)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._is_hovered = True
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._is_hovered = False
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.rpm > 0 and not self._paused:
            self._timer.start(self._sync_interval())

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def _resolved_style(self, sz: float) -> str:
        if self.style in ("spokes", "holes", "pinion"):
            return self.style
        if sz >= 42.0:
            return "spokes"
        if sz >= 26.0:
            return "holes"
        return "pinion"

    def _build_tooth_wheel_path(self, root_r: float, outer_r: float) -> QPainterPath:
        """Строит единый контур шестерни с реальными сужающимися эвольвентными зубьями."""
        path = QPainterPath()
        n = self.num_teeth
        step = (2.0 * math.pi) / n
        root_half = step * 0.285
        tip_half = step * 0.148
        pitch_r = root_r + (outer_r - root_r) * 0.55

        for i in range(n):
            ang = i * step
            a_r1 = ang - root_half
            a_p1 = ang - (root_half + tip_half) * 0.48
            a_t1 = ang - tip_half
            a_t2 = ang + tip_half
            a_p2 = ang + (root_half + tip_half) * 0.48
            a_r2 = ang + root_half

            p_r1 = QPointF(math.cos(a_r1) * root_r, math.sin(a_r1) * root_r)
            p_p1 = QPointF(math.cos(a_p1) * pitch_r, math.sin(a_p1) * pitch_r)
            p_t1 = QPointF(math.cos(a_t1) * outer_r, math.sin(a_t1) * outer_r)
            p_t2 = QPointF(math.cos(a_t2) * outer_r, math.sin(a_t2) * outer_r)
            p_p2 = QPointF(math.cos(a_p2) * pitch_r, math.sin(a_p2) * pitch_r)
            p_r2 = QPointF(math.cos(a_r2) * root_r, math.sin(a_r2) * root_r)

            if i == 0:
                path.moveTo(p_r1)
            else:
                path.lineTo(p_r1)
            path.quadTo(p_p1, p_t1)
            path.lineTo(p_t2)
            path.quadTo(p_p2, p_r2)

        path.closeSubpath()
        return path

    def _world_metal_brush(self, radius: float) -> QBrush:
        """Металлическая заливка, остающаяся неподвижной в мировых координатах (свет сверху слева)."""
        world_light_rad = math.radians(-135.0 - self._angle)
        dx = math.cos(world_light_rad) * radius * 1.15
        dy = math.sin(world_light_rad) * radius * 1.15

        lg = QLinearGradient(QPointF(dx, dy), QPointF(-dx, -dy))
        boost = 114 if self._is_hovered else (92 if self._is_pressed else 100)
        hi = self.col1.lighter(int(162 * boost / 100.0))
        mid = self.col1.lighter(int(114 * boost / 100.0))
        base = self.col1.lighter(boost) if boost >= 100 else self.col1.darker(int(10000 / max(50, boost)))
        sh = self.col2
        deep = self.col2.darker(175)

        lg.setColorAt(0.00, hi)
        lg.setColorAt(0.24, mid)
        lg.setColorAt(0.54, base)
        lg.setColorAt(0.80, sh)
        lg.setColorAt(1.00, deep)
        return QBrush(lg)

    def _draw_spokes_web(
        self,
        p: QPainter,
        rim_inner: float,
        hub_r: float,
        metal_brush: QBrush,
    ) -> None:
        """Рисует 5 кованых фигурных часовых спиц поверх глубокого внутреннего выреза."""
        # Тёмная полость за спицами
        cav_g = QRadialGradient(QPointF(0, 0), rim_inner)
        cav_g.setColorAt(0.0, QColor(8, 4, 2, 165))
        cav_g.setColorAt(0.8, QColor(12, 6, 2, 195))
        cav_g.setColorAt(1.0, QColor(24, 12, 4, 215))
        p.setBrush(QBrush(cav_g))
        p.setPen(QPen(self.col2.darker(180), 1.0))
        p.drawEllipse(QPointF(0, 0), rim_inner, rim_inner)

        # 5 конических викторианских спиц с плавными галтелями у ступицы и обода
        num_spokes = 5
        w_hub = max(1.9, hub_r * 0.44)
        w_rim = max(1.4, hub_r * 0.30)
        r_start = max(1.5, hub_r * 0.85)
        r_end = rim_inner + 0.8

        for k in range(num_spokes):
            p.save()
            p.rotate(k * (360.0 / num_spokes))

            spoke = QPainterPath()
            spoke.moveTo(-w_hub * 1.15, -r_start)
            spoke.quadTo(-w_hub * 0.72, -(r_start + r_end) * 0.46, -w_rim * 1.25, -r_end)
            spoke.lineTo(w_rim * 1.25, -r_end)
            spoke.quadTo(w_hub * 0.72, -(r_start + r_end) * 0.46, w_hub * 1.15, -r_start)
            spoke.closeSubpath()

            # Тень под спицей
            p.save()
            p.translate(0.9, 1.1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(0, 0, 0, 120)))
            p.drawPath(spoke)
            p.restore()

            p.setBrush(metal_brush)
            p.setPen(QPen(self.col2.darker(155), 0.75))
            p.drawPath(spoke)

            # Тонкая снятая фаска на ребре спицы
            p.setPen(QPen(QColor(255, 232, 170, 75), 0.65))
            p.drawLine(QPointF(-w_hub * 0.4, -r_start - 1.5), QPointF(-w_rim * 0.4, -r_end + 1.5))
            p.restore()

    def _ensure_geometry_cache(self, sz: float, root_r: float, outer_r: float, rim_inner: float, hub_r: float) -> None:
        if self._cached_wheel_path is not None and abs(self._cached_sz - sz) < 0.1:
            return
        self._cached_sz = sz
        self._cached_wheel_path = self._build_tooth_wheel_path(root_r, outer_r)
        web_r = root_r * 0.86
        hole_orbit = (rim_inner + hub_r) * 0.56
        hole_r = max(2.0, (rim_inner - hub_r) * 0.40)
        web = QPainterPath()
        web.addEllipse(QPointF(0, 0), web_r, web_r)
        holes = QPainterPath()
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0)
            hc = QPointF(math.cos(ang) * hole_orbit, math.sin(ang) * hole_orbit)
            holes.addEllipse(hc, hole_r, hole_r)
        self._cached_holes_path = web.subtracted(holes)

    def _draw_holes_web(
        self,
        p: QPainter,
        root_r: float,
        rim_inner: float,
        hub_r: float,
        metal_brush: QBrush,
    ) -> None:
        """Рисует точёный диск с 5 круглыми облегчающими окнами и фаской."""
        hole_orbit = (rim_inner + hub_r) * 0.56
        hole_r = max(2.0, (rim_inner - hub_r) * 0.40)
        p.setBrush(metal_brush)
        p.setPen(QPen(self.col2.darker(150), 0.75))
        if self._cached_holes_path is not None:
            p.drawPath(self._cached_holes_path)

        # Тёмная глубина + латунная фаска вокруг каждого окна
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0)
            hc = QPointF(math.cos(ang) * hole_orbit, math.sin(ang) * hole_orbit)
            p.setPen(QPen(self.col2.darker(175), 0.8))
            p.setBrush(QBrush(QColor(10, 5, 2, 160)))
            p.drawEllipse(hc, hole_r, hole_r)

    def _draw_center_boss(self, p: QPainter, hub_r: float, sz: float) -> None:
        """Рисует ступицу, шестигранную гайку и часовой камень/штифт."""
        # Внешний точёный буртик ступицы
        hg = QRadialGradient(QPointF(-hub_r * 0.3, -hub_r * 0.3), hub_r * 1.45)
        hg.setColorAt(0.0, self.col1.lighter(170))
        hg.setColorAt(0.5, self.col1)
        hg.setColorAt(1.0, self.col2.darker(160))
        p.setBrush(QBrush(hg))
        p.setPen(QPen(self.col2.darker(170), 0.85))
        p.drawEllipse(QPointF(0, 0), hub_r, hub_r)

        # Стальная воронёная шестигранная гайка на крупных/средних шестернях
        if sz >= 24.0:
            hex_r = hub_r * 0.68
            poly = QPolygonF([
                QPointF(math.cos(k * math.pi / 3.0) * hex_r, math.sin(k * math.pi / 3.0) * hex_r)
                for k in range(6)
            ])
            ng = QRadialGradient(QPointF(-hex_r * 0.25, -hex_r * 0.25), hex_r * 1.4)
            ng.setColorAt(0.0, QColor("#747d86"))
            ng.setColorAt(0.55, QColor("#363c44"))
            ng.setColorAt(1.0, QColor("#181c20"))
            p.setBrush(QBrush(ng))
            p.setPen(QPen(QColor("#101214"), 0.7))
            p.drawPolygon(poly)

        # Полированный рубиновый или латунный часовой подшипник в центре
        jr = max(1.6, sz * 0.052)
        jg = QRadialGradient(QPointF(-jr * 0.28, -jr * 0.28), jr * 1.3)
        jg.setColorAt(0.0, self.jewel_color.lighter(180))
        jg.setColorAt(0.55, self.jewel_color)
        jg.setColorAt(1.0, self.jewel_color.darker(190))
        p.setBrush(QBrush(jg))
        p.setPen(QPen(QColor("#201008"), 0.6))
        p.drawEllipse(QPointF(0, 0), jr, jr)

        # Точечный стеклянный блик на камне
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(255, 245, 235, 195)))
        p.drawEllipse(QPointF(-jr * 0.28, -jr * 0.30), max(0.55, jr * 0.32), max(0.45, jr * 0.24))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)

            sz = float(min(self.width(), self.height()))
            outer_r = sz * 0.465
            root_r = sz * 0.355
            rim_inner = sz * 0.248
            hub_r = max(2.8, sz * 0.132)

            if self._is_pressed:
                p.translate(1.5, 1.5)

            p.translate(self.width() / 2.0, self.height() / 2.0)

            # Ореол при наведении (в мировых координатах)
            if self._is_hovered:
                aura = QRadialGradient(QPointF(0, 0), outer_r * 1.08)
                aura.setColorAt(0.65, QColor(255, 210, 95, 0))
                aura.setColorAt(0.88, QColor(255, 215, 110, 52))
                aura.setColorAt(1.0, QColor(255, 215, 110, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(aura))
                p.drawEllipse(QPointF(0, 0), outer_r * 1.08, outer_r * 1.08)

            # Строим/берём из кэша геометрию колеса и рисуем тень в мировых координатах
            self._ensure_geometry_cache(sz, root_r, outer_r, rim_inner, hub_r)
            wheel_path = self._cached_wheel_path

            p.save()
            p.translate(1.8, 2.3)
            p.rotate(self._angle)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(0, 0, 0, 120)))
            p.drawPath(wheel_path)
            p.restore()

            # Основная металлическая шестерня с неподвижным световым градиентом
            p.save()
            p.rotate(self._angle)

            metal_brush = self._world_metal_brush(outer_r)
            p.setBrush(metal_brush)
            p.setPen(QPen(self.col2.darker(165), max(0.7, sz * 0.018)))
            p.drawPath(wheel_path)

            # Тонкая токарная проточка у основания зубьев
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(self.col2.darker(155), max(0.6, sz * 0.016)))
            p.drawEllipse(QPointF(0, 0), root_r * 0.94, root_r * 0.94)

            # Ступенчатый внутренний обод и конструктив полотна
            style = self._resolved_style(sz)
            if style == "spokes":
                self._draw_spokes_web(p, rim_inner, hub_r, metal_brush)
            elif style == "holes":
                self._draw_holes_web(p, root_r, rim_inner, hub_r, metal_brush)
            else:
                # Точёный малый триб с концентрической канавкой
                pinion_g = QRadialGradient(QPointF(0, 0), root_r * 0.8)
                pinion_g.setColorAt(0.0, self.col1.lighter(115))
                pinion_g.setColorAt(0.65, self.col2)
                pinion_g.setColorAt(1.0, self.col1)
                p.setBrush(QBrush(pinion_g))
                p.setPen(QPen(self.col2.darker(155), 0.7))
                p.drawEllipse(QPointF(0, 0), root_r * 0.72, root_r * 0.72)

            # Декоративные заклёпки на внешнем ободе крупных шестерён
            if sz >= 36.0:
                rivet_orbit = (root_r * 0.92 + rim_inner) * 0.50
                rivet_count = 6 if style == "holes" else 5
                rivet_r = max(1.0, sz * 0.022)
                for k in range(rivet_count):
                    ang = k * (2.0 * math.pi / rivet_count) + (math.pi / rivet_count)
                    rx = math.cos(ang) * rivet_orbit
                    ry = math.sin(ang) * rivet_orbit
                    p.setPen(QPen(QColor("#241204"), 0.45))
                    p.setBrush(QBrush(QColor("#f6dc7a")))
                    p.drawEllipse(QPointF(rx, ry), rivet_r, rivet_r)

            # Центральная ступица и камень оси
            self._draw_center_boss(p, hub_r, sz)
            p.restore()

            # Мировой верхне-левый блик кромки и легчайший конический отблеск брашировки
            cg = QConicalGradient(QPointF(0, 0), 135.0)
            cg.setColorAt(0.00, QColor(255, 240, 190, 38 if self._is_hovered else 22))
            cg.setColorAt(0.22, QColor(0, 0, 0, 0))
            cg.setColorAt(0.50, QColor(0, 0, 0, 32))
            cg.setColorAt(0.78, QColor(0, 0, 0, 0))
            cg.setColorAt(1.00, QColor(255, 240, 190, 38 if self._is_hovered else 22))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(cg))
            p.drawEllipse(QPointF(0, 0), root_r * 0.94, root_r * 0.94)

            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 242, 195, 110 if self._is_hovered else 72), max(0.7, sz * 0.02)))
            arc_r = root_r * 0.89
            p.drawArc(QRectF(-arc_r, -arc_r, arc_r * 2.0, arc_r * 2.0), 75 * 16, 130 * 16)

            if self.hasFocus():
                p.setPen(QPen(C.BR_SHINE, 1.5, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QRectF(-outer_r, -outer_r, outer_r * 2.0, outer_r * 2.0))
        finally:
            if p.isActive():
                p.end()
