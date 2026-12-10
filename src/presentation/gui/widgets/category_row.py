# -*- coding: utf-8 -*-
"""
Модуль: category_row.py
Слой: presentation.gui.widgets
Назначение: Строка категории для правой панели.
REDESIGN v2.0 — Индикатор давления в стиле манометра, LED-лампа, латунный фон.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSignal
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor,
    QLinearGradient, QRadialGradient,
    QPainterPath, QFont, QFontMetrics
)
from src.shared.constants.categories import human_size
from src.presentation.gui.theme import C


class CategoryRow(QWidget):
    """Строка категории с манометрическим прогресс-баром, LED-индикатором и кликом."""

    clicked = pyqtSignal(str)

    # Высота строки
    ROW_H = 20

    def __init__(self, name: str, info: dict, parent=None, display_name: str = ""):
        super().__init__(parent)
        self._name = name
        self._display_name = display_name or name
        self._info = info
        self._count = 0
        self._size_b = 0
        self._progress = 0.0          # 0.0 … 1.0
        self._target_progress = 0.0
        self._hover = False

        # Цвет категории (поддерживаем как QColor, так и hex-строки из shared)
        raw_color = info.get('color', C.BR_BASE)
        self._cat_color: QColor = raw_color if isinstance(raw_color, QColor) else QColor(raw_color)

        self.setFixedHeight(self.ROW_H)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(f"Категория {name}")

    # ──────────────────────────────────────────────────────────────────────
    #  Обновление данных
    # ──────────────────────────────────────────────────────────────────────

    def update_data(self, count: int, max_count: int, size_b: int):
        self._count = count
        self._size_b = size_b
        self._target_progress = (count / max_count) if max_count > 0 else 0.0
        self._target_progress = min(1.0, max(0.0, self._target_progress))
        # Плавное обновление
        self._progress = self._target_progress
        self.update()
        label = f"{self._display_name} ({self._name})" if self._display_name != self._name else self._name
        self.setToolTip(
            f"{label}: {count} шт.  |  {human_size(size_b)}"
        )

    # ──────────────────────────────────────────────────────────────────────
    #  Hover
    # ──────────────────────────────────────────────────────────────────────

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._name)
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit(self._name)
            e.accept()
            return
        super().keyPressEvent(e)

    # ──────────────────────────────────────────────────────────────────────
    #  Отрисовка
    # ──────────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # ── Фон строки ──────────────────────────────────────────────────
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 1, w, h - 2), 3, 3)

        if self._hover:
            bg = QLinearGradient(0, 0, 0, h)
            bg.setColorAt(0, QColor("#2a1a08"))
            bg.setColorAt(1, QColor("#1a0e04"))
        else:
            bg = QLinearGradient(0, 0, 0, h)
            bg.setColorAt(0, QColor("#1e1208"))
            bg.setColorAt(1, QColor("#120a02"))
        p.fillPath(path, QBrush(bg))

        if self.hasFocus():
            p.setPen(QPen(C.BR_SHINE, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        elif self._hover:
            p.setPen(QPen(QColor(self._cat_color).darker(140), 0.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)

        # ── LED-индикатор (левый) ───────────────────────────────────────
        led_x, led_cy = 9, h / 2
        self._draw_led(p, led_x, led_cy, 3.5)

        # ── Адаптивные ширины без наложения ─────────────────────────────
        name_x = 19
        stats_w = min(98, max(78, w - 95))
        right_area_x = w - stats_w - 5
        name_w = max(56, min(92, right_area_x - name_x - 6))

        name_font = QFont("Georgia", 8, QFont.Weight.Bold)
        p.setFont(name_font)
        elided_name = QFontMetrics(name_font).elidedText(self._display_name, Qt.TextElideMode.ElideRight, name_w)
        # Тень
        p.setPen(QPen(QColor(0, 0, 0, 100)))
        p.drawText(
            QRectF(name_x + 1, 1, name_w, h - 2),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_name
        )
        p.setPen(QPen(self._cat_color))
        p.drawText(
            QRectF(name_x, 0, name_w, h - 2),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            elided_name
        )

        # ── Манометрический прогресс-бар ────────────────────────────────
        bar_x = name_x + name_w + 5
        bar_w = right_area_x - bar_x - 6
        bar_h = 6
        bar_y = (h - bar_h) / 2
        if bar_w > 16:
            self._draw_pressure_bar(p, bar_x, bar_y, bar_w, bar_h)

        # ── Счётчик файлов и размер (чётко без наложения) ─────────────
        count_str = str(self._count)
        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(QColor("#d4b060")))
        p.drawText(
            QRectF(right_area_x, 0, 32, h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            count_str
        )

        p.setFont(QFont("Georgia", 7))
        p.setPen(QPen(QColor("#6a4828")))
        p.drawText(
            QRectF(right_area_x + 34, 0, 16, h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "шт."
        )

        size_font = QFont("Courier New", 8)
        size_box_w = max(22, stats_w - 50)
        size_str = QFontMetrics(size_font).elidedText(
            human_size(self._size_b), Qt.TextElideMode.ElideRight, size_box_w
        )
        p.setFont(size_font)
        p.setPen(QPen(QColor("#9a7840" if self._size_b > 0 else "#5a3d20")))
        p.drawText(
            QRectF(right_area_x + 50, 0, size_box_w, h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            size_str
        )

        # ── Нижний разделитель ──────────────────────────────────────────
        sep_g = QLinearGradient(0, h - 1, w, h - 1)
        sep_g.setColorAt(0, QColor(0, 0, 0, 0))
        sep_g.setColorAt(0.3, QColor("#2a1808"))
        sep_g.setColorAt(0.7, QColor("#2a1808"))
        sep_g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(QPen(QBrush(sep_g), 0.8))
        p.drawLine(QPointF(10, h - 1), QPointF(w - 10, h - 1))

        p.end()

    def _draw_led(self, p: QPainter, cx: float, cy: float, r: float):
        """Рисует LED-лампочку в цвете категории."""
        active = self._count > 0
        cat_c = QColor(self._cat_color)

        if active:
            # Внешнее свечение
            glow = QRadialGradient(QPointF(cx, cy), r * 2.2)
            gc = QColor(cat_c)
            gc.setAlpha(60)
            gc2 = QColor(cat_c)
            gc2.setAlpha(0)
            glow.setColorAt(0, gc)
            glow.setColorAt(1, gc2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(glow))
            p.drawEllipse(QPointF(cx, cy), r * 2.2, r * 2.2)

            # Основная лампа
            lg = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.3), r)
            lg.setColorAt(0, cat_c.lighter(160))
            lg.setColorAt(0.6, cat_c)
            lg.setColorAt(1, cat_c.darker(180))
        else:
            # Выключена
            lg = QRadialGradient(QPointF(cx, cy), r)
            lg.setColorAt(0, QColor("#2a1808"))
            lg.setColorAt(1, QColor("#0d0604"))

        p.setPen(QPen(QColor("#1a0c04"), 0.8))
        p.setBrush(QBrush(lg))
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Блик
        if active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(255, 255, 255, 100)))
            p.drawEllipse(QPointF(cx - r * 0.3, cy - r * 0.3), r * 0.35, r * 0.28)

    def _draw_pressure_bar(
        self, p: QPainter,
        x: float, y: float, bw: float, bh: float
    ):
        """Рисует горизонтальный манометрический бар."""
        # Внешняя рамка бара
        outer_path = QPainterPath()
        outer_path.addRoundedRect(QRectF(x, y, bw, bh), 2, 2)

        frame_g = QLinearGradient(0, y, 0, y + bh)
        frame_g.setColorAt(0, QColor("#3a2008"))
        frame_g.setColorAt(1, QColor("#1a0c04"))
        p.fillPath(outer_path, QBrush(frame_g))
        p.setPen(QPen(QColor("#4a2e0a"), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(outer_path)

        fill_w = max(0.0, (bw - 2) * self._progress)
        if fill_w < 1:
            return

        # Заполнение — градиент от зелёного к красному в зависимости от заполнения
        cat_c = QColor(self._cat_color)
        fill_path = QPainterPath()
        fill_path.addRoundedRect(QRectF(x + 1, y + 1, fill_w, bh - 2), 1.5, 1.5)

        fill_g = QLinearGradient(x + 1, 0, x + 1 + fill_w, 0)
        c_start = cat_c.darker(120)
        c_end = cat_c
        fill_g.setColorAt(0, c_start)
        fill_g.setColorAt(0.6, c_end)
        fill_g.setColorAt(1, c_end.lighter(130))
        p.fillPath(fill_path, QBrush(fill_g))

        # Блик сверху
        shine_path = QPainterPath()
        shine_path.addRoundedRect(QRectF(x + 1, y + 1, fill_w, (bh - 2) * 0.45), 1, 1)
        p.fillPath(shine_path, QBrush(QColor(255, 255, 255, 45)))

        # Сегментные риски (деления манометра)
        tick_col = QColor(0, 0, 0, 80)
        p.setPen(QPen(tick_col, 0.8))
        segments = 5
        for i in range(1, segments):
            tx = x + (bw / segments) * i
            p.drawLine(QPointF(tx, y + 1), QPointF(tx, y + bh - 1))
