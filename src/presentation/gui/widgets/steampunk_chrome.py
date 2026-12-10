# -*- coding: utf-8 -*-
"""
Модуль: steampunk_chrome.py
Слой: presentation.gui.widgets
Назначение: Общие стимпанк-компоненты оформления панелей (единый источник правды):
  - RivetedSectionHeader: клёпаная табличка-заголовок секции;
  - CopperPipeDivider: медная труба-разделитель с фланцами;
  - BrassPanelFrame: приборная карточка/рамка с заклёпками и кэшем QPixmap;
  - StatusPlaque: светящаяся табличка состояния процесса;
  - LedFilterCheckBox: тумблер-фильтр со стеклянным LED-индикатором;
  - ChassisBackgroundCache: кэшированный фон корпуса (дерево, сетка, латунь).
"""
from typing import Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QCheckBox, QFrame, QLabel, QSizePolicy, QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw, draw_victorian_corners


def draw_brass_rivet(p: QPainter, cx: float, cy: float, r: float) -> None:
    """Рисует объёмную латунную заклёпку с бликом."""
    rg = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.3), r * 1.25)
    rg.setColorAt(0.0, QColor("#f0d878"))
    rg.setColorAt(0.5, QColor("#8a6020"))
    rg.setColorAt(1.0, QColor("#3a2008"))
    p.setPen(QPen(QColor("#5a3a10"), 0.8))
    p.setBrush(QBrush(rg))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(255, 240, 180, 95)))
    p.drawEllipse(QPointF(cx - r * 0.25, cy - r * 0.25), r * 0.38, r * 0.28)


class ChassisBackgroundCache:
    """Кэширует статический фон панели в QPixmap (перестройка только при resize/DPR)."""

    def __init__(self) -> None:
        self._pixmap: Optional[QPixmap] = None
        self._key: Tuple[int, int, float, bool, bool] = (0, 0, 0.0, False, False)

    def draw(
        self,
        widget: QWidget,
        painter: QPainter,
        left_pipe: bool = False,
        right_pipe: bool = False,
    ) -> None:
        w, h = widget.width(), widget.height()
        if w <= 0 or h <= 0:
            return
        dpr = max(1.0, widget.devicePixelRatioF())
        key = (w, h, round(dpr, 2), left_pipe, right_pipe)
        if self._pixmap is None or self._key != key:
            pix = QPixmap(int(w * dpr), int(h * dpr))
            pix.setDevicePixelRatio(dpr)
            pix.fill(Qt.GlobalColor.transparent)
            cp = QPainter(pix)
            if cp.isActive():
                cp.setRenderHint(QPainter.RenderHint.Antialiasing)
                self._render_chassis(cp, w, h, left_pipe, right_pipe)
                cp.end()
            self._pixmap = pix
            self._key = key
        painter.drawPixmap(0, 0, self._pixmap)

    @staticmethod
    def _render_chassis(
        p: QPainter,
        w: int,
        h: int,
        left_pipe: bool,
        right_pipe: bool,
    ) -> None:
        # Богатый фон тёмного махагона + тёплый газовый отсвет сверху
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor("#211307"))
        bg.setColorAt(0.45, QColor("#150b04"))
        bg.setColorAt(1.0, QColor("#120903"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Тёплый отсвет газовой лампы сверху панели
        top_glow = QLinearGradient(0, 0, 0, min(140, h))
        top_glow.setColorAt(0.0, QColor(255, 190, 85, 22))
        top_glow.setColorAt(1.0, QColor(255, 160, 50, 0))
        p.fillRect(0, 0, w, min(140, h), QBrush(top_glow))

        # Лёгкая фактура брашированного металла и викторианская сетка
        p.setPen(QPen(QColor(210, 155, 60, 9), 0.6))
        for y in range(2, h, 6):
            p.drawLine(4, y, w - 4, y)
        p.setPen(QPen(QColor(180, 120, 30, 12), 0.5))
        step = 32
        for x in range(0, w, step):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, step):
            p.drawLine(0, y, w, y)

        # Мягкая медная патина (verdigris) в нижних углах — благородный контраст к золоту
        for px, py in ((0, h), (w, h)):
            pat = QRadialGradient(QPointF(px, py), min(w, h) * 0.35)
            pat.setColorAt(0.0, QColor(42, 118, 96, 22))
            pat.setColorAt(1.0, QColor(42, 118, 96, 0))
            p.fillRect(0, 0, w, h, QBrush(pat))

        # Двойная латунная рамка + викторианские кованые уголки
        p.setPen(QPen(QColor(138, 94, 24, 120), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 5, 5)
        draw_victorian_corners(p, QRectF(4, 4, w - 8, h - 8), size=16.0, color=C.BR_MID, accent=C.BR_LIGHT)

        # Медные боковые трубы на стыках панелей
        tube_w = 5
        for side_x in ([0] if left_pipe else []) + ([w - tube_w] if right_pipe else []):
            pipe_g = QLinearGradient(side_x, 0, side_x + tube_w, 0)
            pipe_g.setColorAt(0.0, QColor("#1a0c04"))
            pipe_g.setColorAt(0.4, QColor("#c87030"))
            pipe_g.setColorAt(0.6, QColor("#e89a48"))
            pipe_g.setColorAt(1.0, QColor("#5a3010"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(pipe_g))
            p.drawRect(side_x, 0, tube_w, h)
            p.setBrush(QBrush(QColor(255, 215, 130, 48)))
            p.drawRect(side_x + 2, 0, 1, h)

        # Угловые винты со шлицом
        margin = 10
        for rx, ry in ((margin, margin), (w - margin, margin), (margin, h - margin), (w - margin, h - margin)):
            draw_slotted_screw(p, rx, ry, 3.2)


class RivetedSectionHeader(QWidget):
    """Металлическая табличка-заголовок секции с заклёпками и гравировкой."""

    def __init__(self, title: str, icon: str = "⊛", color: Optional[QColor] = None, parent=None):
        super().__init__(parent)
        self._title = title
        self._icon = icon
        self._color = color or C.TXT_GOLD
        self.setFixedHeight(22)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#2a1a06"))
        bg.setColorAt(0.45, QColor("#1e1204"))
        bg.setColorAt(1.0, QColor("#120a02"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Верхний латунный блик
        shine = QLinearGradient(0, 0, w, 0)
        shine.setColorAt(0.0, QColor(0, 0, 0, 0))
        shine.setColorAt(0.2, self._color)
        shine.setColorAt(0.8, self._color)
        shine.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(shine))
        p.drawRect(0, 0, w, 1)

        # Нижняя медная полоса
        bot_g = QLinearGradient(0, 0, w, 0)
        bot_g.setColorAt(0.0, QColor(0, 0, 0, 0))
        bot_g.setColorAt(0.15, C.CU_MID)
        bot_g.setColorAt(0.85, C.CU_MID)
        bot_g.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(bot_g))
        p.drawRect(0, h - 2, w, 2)

        for rx in (8, 20, w - 20, w - 8):
            if 0 < rx < w:
                draw_brass_rivet(p, rx, h / 2, 2.9)

        dot_color = QColor(self._color)
        dot_color.setAlpha(75)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(dot_color))
        if w > 180:
            for i in range(4):
                p.drawEllipse(QPointF(30 + i * 5.5, h / 2), 1.0, 1.0)
                p.drawEllipse(QPointF(w - 30 - i * 5.5, h / 2), 1.0, 1.0)

        full = f"{self._icon}  {self._title}" if self._icon else self._title
        p.setFont(QFont("Georgia", 8, QFont.Weight.Bold))
        p.setPen(QPen(QColor(0, 0, 0, 140)))
        p.drawText(QRectF(1, 1, w, h), Qt.AlignmentFlag.AlignCenter, full)
        p.setPen(QPen(self._color))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, full)
        p.end()


class CopperPipeDivider(QWidget):
    """Горизонтальный разделитель в виде медной трубы с фланцами."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(9)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cy = h / 2.0
        if w <= 32:
            p.end()
            return

        pipe_g = QLinearGradient(0, cy - 2.0, 0, cy + 2.0)
        pipe_g.setColorAt(0.0, QColor("#e07830"))
        pipe_g.setColorAt(0.3, QColor("#b85820"))
        pipe_g.setColorAt(0.7, QColor("#7a3a10"))
        pipe_g.setColorAt(1.0, QColor("#4a2008"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(pipe_g))
        p.drawRect(QRectF(12, cy - 2.0, w - 24, 4))

        p.setBrush(QBrush(QColor(255, 200, 120, 55)))
        p.drawRect(QRectF(16, cy - 2.0, w - 32, 1.2))

        for fx in (12, w - 12):
            flange_g = QLinearGradient(0, cy - 3.8, 0, cy + 3.8)
            flange_g.setColorAt(0.0, QColor("#c87020"))
            flange_g.setColorAt(1.0, QColor("#5a3010"))
            p.setBrush(QBrush(flange_g))
            p.setPen(QPen(QColor("#3a2008"), 0.8))
            p.drawEllipse(QPointF(fx, cy), 3.8, 3.8)
            p.setBrush(QBrush(QColor("#2a1004")))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(fx, cy), 1.5, 1.5)
        p.end()


class BrassPanelFrame(QFrame):
    """Контейнер приборного отсека с клёпаной латунной рамкой."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#1a0f05"))
        bg.setColorAt(0.5, QColor("#100802"))
        bg.setColorAt(1.0, QColor("#150b03"))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.75, 0.75, max(1.0, w - 1.5), max(1.0, h - 1.5)), 6, 6)
        p.fillPath(path, QBrush(bg))

        # Внутренняя тень утопленной приборной ниши
        inner_sh = QLinearGradient(0, 1, 0, 14)
        inner_sh.setColorAt(0.0, QColor(0, 0, 0, 115))
        inner_sh.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.save()
        p.setClipPath(path)
        p.fillRect(QRectF(1, 1, w - 2, 14), QBrush(inner_sh))
        p.restore()

        border_g = QLinearGradient(0, 0, 0, h)
        border_g.setColorAt(0.0, QColor("#9a6a1c"))
        border_g.setColorAt(0.5, QColor("#c89028"))
        border_g.setColorAt(1.0, QColor("#4a2a08"))
        p.setPen(QPen(QBrush(border_g), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        draw_victorian_corners(p, QRectF(3, 3, max(1.0, w - 6), max(1.0, h - 6)), size=11.0, color=C.BR_MID, accent=C.BR_SHINE)
        for cx, cy in ((8, 8), (w - 8, 8), (8, h - 8), (w - 8, h - 8)):
            draw_slotted_screw(p, cx, cy, 2.7)
        p.end()


def draw_brass_plaque_frame(p: QPainter, w: int, h: int, radius: float = 5.0) -> None:
    """Рисует скруглённую тёмно-деревянную плашку с двойной латунной рамкой и 3D-заклёпками."""
    outer = QPainterPath()
    outer.addRoundedRect(QRectF(1.0, 1.0, max(1.0, w - 2.0), max(1.0, h - 2.0)), radius, radius)

    bg = QLinearGradient(0, 0, 0, h)
    bg.setColorAt(0.0, QColor("#1c0e05"))
    bg.setColorAt(0.5, QColor("#2a1708"))
    bg.setColorAt(1.0, QColor("#140902"))
    p.fillPath(outer, QBrush(bg))

    p.setPen(QPen(C.BR_DARK, 1.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(outer)

    p.setPen(QPen(C.BR_MID, 1.0))
    p.drawRoundedRect(QRectF(3.0, 3.0, max(1.0, w - 6.0), max(1.0, h - 6.0)), max(1.0, radius - 1.5), max(1.0, radius - 1.5))

    for cx, cy in ((8, 8), (w - 8, 8), (8, h - 8), (w - 8, h - 8)):
        draw_brass_rivet(p, cx, cy, 3.0)


class StatusPlaque(QLabel):
    """Светящаяся табличка состояния процесса в стиле стимпанк."""

    def __init__(self, text: str = "НА СТОЯНКЕ", parent=None):
        super().__init__(text, parent)
        self._accent = QColor("#e8c848")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumWidth(170)
        self.setFixedHeight(24)
        self.setStyleSheet("background: transparent; font-family: 'Courier New'; font-size: 10px; font-weight: bold;")
        self._update_accent(text)

    def setText(self, text: str):
        super().setText(text)
        self._update_accent(text)
        self.update()

    def _update_accent(self, text: str) -> None:
        up = (text or "").upper()
        if any(k in up for k in ("ОШИБ", "ОСТАНОВ", "ОТМЕН", "СТОП", "АВАР")):
            self._accent = C.LED_HOT
        elif any(k in up for k in ("ПАУЗ", "МАЛЫЙ ХОД")):
            self._accent = C.LED_AMBER
        elif any(k in up for k in ("ЗАВЕРШ", "ПРИБЫЛ")):
            self._accent = C.LED_GREEN
        elif any(k in up for k in ("ВЫПОЛН", "РАБОТ", "ХОД")):
            self._accent = C.CU_BRIGHT
        else:
            self._accent = QColor("#e8c848")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#1f1206"))
        bg.setColorAt(1.0, QColor("#0d0702"))
        rect = QRectF(1, 1, w - 2, h - 2)
        p.setBrush(QBrush(bg))
        border = QColor(self._accent)
        border.setAlpha(180)
        p.setPen(QPen(border, 1.3))
        p.drawRoundedRect(rect, 4, 4)

        glow = QColor(self._accent)
        glow.setAlpha(28)
        glow_path = QPainterPath()
        glow_path.addRoundedRect(QRectF(3, 3, max(1.0, w - 6), max(1.0, h - 6)), 3, 3)
        p.fillPath(glow_path, QBrush(glow))

        p.setPen(QPen(self._accent))
        p.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


class LedFilterCheckBox(QCheckBox):
    """Тумблер-фильтр со светящейся цветной LED-лампочкой."""

    def __init__(self, text: str, color: QColor, parent=None):
        super().__init__(text, parent)
        self._led_color = QColor(color)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        col_hex = self._led_color.name()
        self.setStyleSheet(
            f"QCheckBox {{ color: {col_hex}; font-family: Georgia; font-size: 10px; font-weight: bold;"
            f" background: #140b03; border: 1px solid #4a2e08; border-radius: 4px; padding: 3px 7px; spacing: 6px; }}"
            f"QCheckBox:hover {{ border-color: {col_hex}; background: #221306; }}"
            f"QCheckBox:focus {{ border: 1.5px solid #f8e040; }}"
            f"QCheckBox::indicator {{ width: 12px; height: 12px; border-radius: 6px; border: 1.5px solid #5a3808; background: #0a0602; }}"
            f"QCheckBox::indicator:checked {{ background: {col_hex}; border-color: #ffe878; }}"
        )
