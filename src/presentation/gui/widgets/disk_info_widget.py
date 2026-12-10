# -*- coding: utf-8 -*-
"""
Модуль: disk_info_widget.py
Слой: presentation.gui.widgets
Назначение: Виджет отображения информации обо всех дисках системы.
REDESIGN v2.0 — Полный стимпанк оверхол: gauge-style, латунные рамки, медные трубы.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor,
    QLinearGradient, QRadialGradient,
    QPainterPath, QFont, QFontMetrics
)
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_chrome import draw_brass_rivet
from typing import List
from dataclasses import dataclass


@dataclass
class DiskData:
    """Данные о диске."""
    drive: str
    label: str
    type: str
    total_gb: float
    used_gb: float
    free_gb: float
    used_percent: float
    is_system: bool = False


class DiskCard(QWidget):
    """
    Карточка одного диска в стиле паровой машины:
    — горизонтальный pressure-gauge бар с делениями,
    — латунная рамка с заклёпками,
    — цветовой индикатор состояния и открытие сводки при клике.
    """

    clicked = pyqtSignal(str)
    CARD_H = 50

    def __init__(self, disk: DiskData, parent=None):
        super().__init__(parent)
        self._disk = disk
        self._hover = False
        self.setFixedHeight(self.CARD_H)
        self.setMinimumWidth(215)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(f"Диск {disk.drive}")
        self.setToolTip(f"Нажмите для подробной сводки диска {disk.drive}")

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._disk.drive)
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit(self._disk.drive)
            event.accept()
            return
        super().keyPressEvent(event)

    # ──────────────────────────────────────────────────────────────────────
    #  Цвет по загруженности
    # ──────────────────────────────────────────────────────────────────────

    def _gauge_color(self) -> QColor:
        pct = self._disk.used_percent
        if pct >= 90:
            return C.LED_HOT
        elif pct >= 75:
            return C.LED_WARM
        elif pct >= 50:
            return C.LED_AMBER
        else:
            return C.LED_GREEN

    # ──────────────────────────────────────────────────────────────────────
    #  Отрисовка
    # ──────────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        m = 2  # margin

        # ── Фон карточки ────────────────────────────────────────────────
        card_path = QPainterPath()
        card_path.addRoundedRect(QRectF(m, m, w - m * 2, h - m * 2), 5, 5)

        bg = QLinearGradient(0, m, 0, h - m)
        bg.setColorAt(0, QColor("#1e1208"))
        bg.setColorAt(0.5, QColor("#170e04"))
        bg.setColorAt(1, QColor("#120a02"))
        p.fillPath(card_path, QBrush(bg))

        # ── Боковая цветная полоса (статус) ─────────────────────────────
        status_c = self._gauge_color()
        stripe_path = QPainterPath()
        stripe_path.addRoundedRect(QRectF(m, m, 5, h - m * 2), 2, 2)
        stripe_g = QLinearGradient(m, m, m, h - m)
        sc_top = QColor(status_c)
        sc_top.setAlpha(200)
        sc_bot = QColor(status_c)
        sc_bot.setAlpha(80)
        stripe_g.setColorAt(0, sc_top)
        stripe_g.setColorAt(1, sc_bot)
        p.fillPath(stripe_path, QBrush(stripe_g))

        # ── Рамка карточки ───────────────────────────────────────────────
        border_g = QLinearGradient(0, m, 0, h - m)
        if self.hasFocus():
            border_g.setColorAt(0, C.BR_GLOW)
            border_g.setColorAt(0.5, C.BR_SHINE)
            border_g.setColorAt(1, C.BR_LIGHT)
        elif self._hover:
            border_g.setColorAt(0, QColor("#e8c030"))
            border_g.setColorAt(0.5, QColor("#c89020"))
            border_g.setColorAt(1, QColor("#7a5010"))
        else:
            border_g.setColorAt(0, QColor("#4a2e08"))
            border_g.setColorAt(0.5, QColor("#7a5010"))
            border_g.setColorAt(1, QColor("#3a2008"))
        p.setPen(QPen(QBrush(border_g), 1.8 if self.hasFocus() else (1.5 if self._hover else 1.2)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(card_path)

        # ── Угловые заклёпки (правые + смещённые левые за статусной полосой) ──
        for (bx, by) in [(m + 9, m + 5), (w - m - 6, m + 5),
                          (m + 9, h - m - 5), (w - m - 6, h - m - 5)]:
            draw_brass_rivet(p, bx, by, 2.1)

        # ── Строка 1: Имя диска + тип ────────────────────────────────────
        content_x = m + 9
        content_w = w - content_x - m - 5
        y1 = m + 2

        name_font = QFont("Georgia", 8, QFont.Weight.Bold)
        p.setFont(name_font)
        sys_mark = " ★" if self._disk.is_system else ""
        drive_clean = str(self._disk.drive).rstrip(":")
        raw_name = f"  {drive_clean}: {self._disk.label or 'Без метки'}{sys_mark}"
        disk_type = f"[{self._disk.type}]"

        fm_type = QFontMetrics(QFont("Courier New", 8))
        type_w = fm_type.horizontalAdvance(disk_type)
        max_name_w = max(40, int(content_w - type_w - 14))
        disk_name = QFontMetrics(name_font).elidedText(raw_name, Qt.TextElideMode.ElideRight, max_name_w)

        # Тень
        p.setPen(QPen(QColor(0, 0, 0, 120)))
        p.drawText(QRectF(content_x + 1, y1 + 1, max_name_w, 14),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   disk_name)

        p.setPen(QPen(C.TXT_PARCH))
        p.drawText(QRectF(content_x, y1, max_name_w, 14),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   disk_name)

        p.setFont(QFont("Courier New", 8))
        p.setPen(QPen(QColor("#8a6030")))
        p.drawText(QRectF(w - m - type_w - 10, y1, type_w + 6, 14),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   disk_type)

        # ── Манометрический бар ──────────────────────────────────────────
        bar_x = content_x
        bar_y = y1 + 16
        bar_w = content_w
        bar_h = 9
        self._draw_disk_gauge(p, bar_x, bar_y, bar_w, bar_h, status_c)

        # ── Строка 3: Статистика (адаптивная, без наложения) ─────────────
        stats_y = bar_y + bar_h + 3
        stats_h = 14

        pct_font = QFont("Courier New", 9, QFont.Weight.Bold)
        pct_str = f"{self._disk.used_percent:.0f}%"
        pct_w = max(34, QFontMetrics(pct_font).horizontalAdvance(pct_str) + 4)

        stats_font = QFont("Courier New", 8)
        summary_raw = (
            f"{self._disk.used_gb:.0f} / {self._disk.total_gb:.0f} ГБ · "
            f"Своб. {self._disk.free_gb:.0f} ГБ"
        )
        summary_w = max(40, int(content_w - pct_w - 6))
        summary_text = QFontMetrics(stats_font).elidedText(
            summary_raw, Qt.TextElideMode.ElideRight, summary_w
        )
        p.setFont(stats_font)
        p.setPen(QPen(C.TXT_CREAM))
        p.drawText(QRectF(content_x, stats_y, summary_w, stats_h),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   summary_text)

        p.setFont(pct_font)
        p.setPen(QPen(status_c))
        p.drawText(QRectF(w - m - pct_w - 6, stats_y, pct_w, stats_h),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   pct_str)

        p.end()

    def _draw_disk_gauge(
        self, p: QPainter,
        x: float, y: float, bw: float, bh: float,
        color: QColor
    ):
        """Горизонтальный gauge-бар с делениями и накладками."""
        # Внешний желоб
        outer = QPainterPath()
        outer.addRoundedRect(QRectF(x, y, bw, bh), 3, 3)
        trough_g = QLinearGradient(0, y, 0, y + bh)
        trough_g.setColorAt(0, QColor("#0a0604"))
        trough_g.setColorAt(1, QColor("#1a0e04"))
        p.fillPath(outer, QBrush(trough_g))
        p.setPen(QPen(QColor("#3a2008"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(outer)

        fill_pct = min(1.0, max(0.0, self._disk.used_percent / 100.0))
        fill_w = max(0.0, (bw - 2) * fill_pct)
        if fill_w < 1:
            return

        # Заполнение
        fill_path = QPainterPath()
        fill_path.addRoundedRect(QRectF(x + 1, y + 1, fill_w, bh - 2), 2, 2)

        fill_g = QLinearGradient(x + 1, 0, x + 1 + fill_w, 0)
        fill_g.setColorAt(0, QColor("#204010"))
        if fill_pct > 0.5:
            mid_c = C.LED_AMBER
            fill_g.setColorAt(0.5, mid_c)
        fill_g.setColorAt(0.85, color)
        fill_g.setColorAt(1, color.lighter(150))
        p.fillPath(fill_path, QBrush(fill_g))

        # Блик
        shine_path = QPainterPath()
        shine_path.addRoundedRect(QRectF(x + 1, y + 1, fill_w, (bh - 2) * 0.45), 1.5, 1.5)
        p.fillPath(shine_path, QBrush(QColor(255, 255, 255, 55)))

        # Деления
        p.setPen(QPen(QColor(0, 0, 0, 100), 0.8))
        steps = 10
        for i in range(1, steps):
            tx = x + (bw / steps) * i
            p.drawLine(QPointF(tx, y + 1), QPointF(tx, y + bh - 1))

    @staticmethod
    def _draw_bolt(p: QPainter, cx: float, cy: float, r: float):
        rg = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.3), r * 1.2)
        rg.setColorAt(0, QColor("#c8902a"))
        rg.setColorAt(0.5, QColor("#7a5012"))
        rg.setColorAt(1, QColor("#2a1806"))
        p.setPen(QPen(QColor("#3a2008"), 0.6))
        p.setBrush(QBrush(rg))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(255, 240, 180, 70)))
        p.drawEllipse(QPointF(cx - r * 0.25, cy - r * 0.25), r * 0.4, r * 0.3)


# ─────────────────────────────────────────────────────────────────────────────
#  Виджет списка дисков
# ─────────────────────────────────────────────────────────────────────────────

class DiskInfoWidget(QWidget):
    """Виджет отображения информации обо всех дисках системы. REDESIGN v2.0"""

    disk_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._disks: List[DiskData] = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.cards_container = QWidget()
        self.cards_container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(3)
        layout.addWidget(self.cards_container)

        self.empty_label = QLabel("⊘  Накопители не обнаружены")
        self.empty_label.setStyleSheet(
            "font-family:'Courier New'; font-size:9px; font-style:italic; "
            "color:#5a3820; padding:10px; background:transparent; "
            "letter-spacing:2px;"
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label)

        self.setMinimumHeight(50)
        self.setMaximumHeight(500)

    def set_disks(self, disks: List[DiskData]):
        self._disks = disks
        self._rebuild_cards()
        self._update_height()

    def _rebuild_cards(self):
        while self.cards_layout.count() > 0:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._disks:
            self.empty_label.setVisible(True)
            self.cards_container.setVisible(False)
            return

        self.empty_label.setVisible(False)
        self.cards_container.setVisible(True)

        for disk in self._disks:
            card = DiskCard(disk)
            card.clicked.connect(self.disk_clicked.emit)
            self.cards_layout.addWidget(card)

    def _update_height(self):
        if not self._disks:
            self.setFixedHeight(34)
        else:
            n = len(self._disks)
            total = n * DiskCard.CARD_H + (n - 1) * 3 + 2
            self.setFixedHeight(min(500, total))

    def clear_disks(self):
        self._disks.clear()
        self._rebuild_cards()
        self._update_height()
