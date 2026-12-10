# -*- coding: utf-8 -*-
"""
Модуль: steam_button.py
Слой: presentation.gui.widgets
Назначение: Механическая стимпанк-кнопка с объёмной латунной фаской,
            накаткой, микро-винтами, тёплым свечением при наведении и
            векторными стимпанк-иконками вместо системных эмодзи.
"""
from PyQt6.QtCore import Qt, QRectF, QPointF, QSize
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetrics,
    QLinearGradient, QPainterPath, QRadialGradient,
)
from PyQt6.QtWidgets import QPushButton

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_icons import (
    draw_slotted_screw,
    draw_steampunk_icon,
    has_vector_icon,
)


class SteamButton(QPushButton):
    BRASS = "b"
    GREEN = "g"
    RED = "r"
    DARK = "d"
    TEAL = "t"
    ORANGE = "o"

    def __init__(self, text="", style=BRASS, icon_char="", min_h=36, parent=None):
        super().__init__(parent)
        self.setText(text)
        self._sty = style
        self._ico = icon_char
        self._hover = False
        self._press = False
        self.setMinimumHeight(min_h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if text:
            self.setAccessibleName(text)

    def set_icon(self, icon_char: str) -> None:
        """Обновляет символ/ключ иконки кнопки."""
        if self._ico != icon_char:
            self._ico = icon_char
            self.updateGeometry()
            self.update()

    def sizeHint(self) -> QSize:
        h = max(self.minimumHeight(), 32)
        font = QFont("Georgia", 9 if h <= 34 else 10, QFont.Weight.Bold)
        fm = QFontMetrics(font)
        raw_text = self.text() or ""
        vec_key = self._ico if has_vector_icon(self._ico) else (raw_text if has_vector_icon(raw_text) else "")
        label_text = "" if (not self._ico and vec_key and raw_text.strip() == vec_key) else raw_text
        icon_sz = min(15.0, h * 0.48)

        if vec_key and label_text:
            w = int(icon_sz + 8.0 + fm.horizontalAdvance(label_text) + 40)
        elif vec_key:
            w = int(icon_sz + 20)
        else:
            txt = (self._ico + "  " if self._ico else "") + label_text
            w = int(fm.horizontalAdvance(txt) + 38) if txt else 60
        return QSize(max(w, self.minimumWidth()), h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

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
            self._press = True
            self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if self._press:
            self._press = False
            self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            r = min(h * 0.34, 8.0)
            pressed = (self._press or self.isDown()) and self.isEnabled()
            ofs = 1.0 if pressed else 0.0

            # Внешняя тень объёмной металлической клавиши
            if not pressed:
                sh = QPainterPath()
                sh.addRoundedRect(QRectF(1.0, 2.0, max(1.0, w - 2.0), max(1.0, h - 2.0)), r, r)
                p.fillPath(sh, QBrush(QColor(0, 0, 0, 125)))

            body_rect = QRectF(0.75, 0.75 + ofs, max(1.0, w - 1.5), max(1.0, h - 2.2))
            path = QPainterPath()
            path.addRoundedRect(body_rect, r, r)

            # Определяем, рисуем ли векторную иконку
            raw_text = self.text() or ""
            vec_key = self._ico if has_vector_icon(self._ico) else (raw_text if has_vector_icon(raw_text) else "")
            label_text = "" if (not self._ico and vec_key and raw_text.strip() == vec_key) else raw_text

            if not self.isEnabled():
                # Потухший чугун с лёгкой медной патиной
                g = QLinearGradient(0, 0, 0, h)
                g.setColorAt(0.0, QColor("#241914"))
                g.setColorAt(0.5, QColor("#1b130f"))
                g.setColorAt(1.0, QColor("#130d0a"))
                p.fillPath(path, QBrush(g))
                p.setPen(QPen(QColor("#3d2a18"), 1.3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
                self._draw_content(p, w, h, ofs, vec_key, label_text, QColor("#5d4834"))
                return

            schemes = {
                self.BRASS:  ((C.BR_GLOW, C.BR_LIGHT, C.BR_BASE, C.BR_MID),
                              C.BR_GLOW if self._hover else C.BR_BASE, QColor("#fff2b8")),
                self.GREEN:  ((QColor("#4ec838"), QColor("#329422"), QColor("#1d6414"), QColor("#10380b")),
                              QColor("#78e848") if self._hover else QColor("#42a82a"), QColor("#dcffbe")),
                self.RED:    ((QColor("#d84020"), QColor("#9e2210"), QColor("#6b140a"), QColor("#3c0a06")),
                              QColor("#ff6840") if self._hover else QColor("#b83018"), QColor("#ffd0b0")),
                self.TEAL:   ((QColor("#2ac4a0"), QColor("#16866e"), QColor("#0d5848"), QColor("#06332a")),
                              QColor("#48e8c0") if self._hover else QColor("#229c82"), QColor("#c0fff0")),
                self.ORANGE: ((QColor("#f47c28"), QColor("#bf4c18"), QColor("#822c0e"), QColor("#461808")),
                              QColor("#ffa048") if self._hover else QColor("#d06020"), QColor("#ffe2b8")),
                self.DARK:   ((QColor("#4e2f16"), QColor("#3a200c"), QColor("#261408"), QColor("#160b04")),
                              C.BR_LIGHT if self._hover else C.BR_MID, C.TXT_CREAM),
            }
            stops, border, tc = schemes.get(self._sty, schemes[self.BRASS])

            g = QLinearGradient(0, ofs, 0, h)
            if self._hover:
                g.setColorAt(0.0, stops[0])
                g.setColorAt(0.28, stops[1])
                g.setColorAt(0.72, stops[2])
                g.setColorAt(1.0, stops[3])
            else:
                g.setColorAt(0.0, stops[1] if not pressed else stops[3])
                g.setColorAt(0.45, stops[2])
                g.setColorAt(1.0, stops[3])
            p.fillPath(path, QBrush(g))

            # Тёплое ламповое свечение из центра при наведении
            if self._hover and not pressed:
                glow = QRadialGradient(QPointF(w * 0.5, h * 0.45), w * 0.55)
                glow.setColorAt(0.0, QColor(255, 232, 140, 42))
                glow.setColorAt(1.0, QColor(255, 210, 90, 0))
                p.fillPath(path, QBrush(glow))

            # Верхний металлический блик-фаска
            hl = QPainterPath()
            hl.addRoundedRect(QRectF(2.5, 2.2 + ofs, max(1.0, w - 5.0), (h - 4) * 0.42), max(1.0, r - 2), max(1.0, r - 2))
            hg = QLinearGradient(0, 2 + ofs, 0, h * 0.46 + ofs)
            hg.setColorAt(0.0, QColor(255, 248, 220, 62 if not pressed else 12))
            hg.setColorAt(1.0, QColor(255, 248, 220, 0))
            p.fillPath(hl, QBrush(hg))

            # Внутренняя тонкая рамка-фаска и внешняя латунная окантовка
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 90), 1.0))
            p.drawRoundedRect(body_rect.adjusted(1.5, 1.5, -1.5, -1.5), max(1.0, r - 1.5), max(1.0, r - 1.5))
            p.setPen(QPen(C.BR_SHINE if self.hasFocus() else border, 2.0 if self.hasFocus() else 1.5))
            p.drawPath(path)

            # Накатка (knurling) по бокам и микро-винты на широких клавишах
            if w >= 90:
                p.setPen(QPen(border.darker(135), 0.9))
                for yy in (h * 0.30, h * 0.50, h * 0.70):
                    p.drawLine(QPointF(4.5, yy + ofs), QPointF(8.0, yy + ofs))
                    p.drawLine(QPointF(w - 8.0, yy + ofs), QPointF(w - 4.5, yy + ofs))
            if w >= 150 and h >= 32:
                for sx, sy in ((11, 7 + ofs), (w - 11, 7 + ofs), (11, h - 8 + ofs), (w - 11, h - 8 + ofs)):
                    draw_slotted_screw(p, sx, sy, 2.0)

            self._draw_content(p, w, h, ofs, vec_key, label_text, tc.darker(115) if pressed else tc)
        finally:
            if p.isActive():
                p.end()

    def _draw_content(
        self,
        p: QPainter,
        w: int,
        h: int,
        ofs: float,
        vec_key: str,
        label_text: str,
        tc: QColor,
    ) -> None:
        font = QFont("Georgia", 9 if h <= 34 else 10, QFont.Weight.Bold)
        p.setFont(font)
        fm = p.fontMetrics()
        icon_sz = min(15.0, h * 0.48)
        cy = h * 0.5 + ofs - 0.5

        if vec_key and label_text:
            text_w = fm.horizontalAdvance(label_text)
            gap = 8.0
            total_w = icon_sz + gap + text_w
            start_x = max(12.0, (w - total_w) * 0.5)
            icon_cx = start_x + icon_sz * 0.5
            draw_steampunk_icon(p, vec_key, icon_cx + 0.8, cy + 0.9, icon_sz, QColor(0, 0, 0, 120))
            draw_steampunk_icon(p, vec_key, icon_cx, cy, icon_sz, tc)
            avail_text_w = max(20.0, w - (start_x + icon_sz + gap) - 8.0)
            text_rect = QRectF(start_x + icon_sz + gap, ofs, avail_text_w, h - 1)
            p.setPen(QPen(QColor(0, 0, 0, 140)))
            p.drawText(text_rect.translated(1, 1), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label_text)
            p.setPen(QPen(tc))
            p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label_text)
        elif vec_key:
            draw_steampunk_icon(p, vec_key, w * 0.5 + 0.8, cy + 0.9, icon_sz + 1.0, QColor(0, 0, 0, 120))
            draw_steampunk_icon(p, vec_key, w * 0.5, cy, icon_sz + 1.0, tc)
        else:
            txt = (self._ico + "  " if self._ico else "") + label_text
            rect = QRectF(0, ofs, w, h - 1)
            p.setPen(QPen(QColor(0, 0, 0, 130)))
            p.drawText(rect.translated(1, 1), Qt.AlignmentFlag.AlignCenter, txt)
            p.setPen(QPen(tc))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, txt)
