# -*- coding: utf-8 -*-
"""
Модуль: optimizer_tips_text_widget.py
Слой: presentation.gui.widgets
Назначение: Текстовый виджет советов оптимизатора (стиль бортового журнала парохода).
REDESIGN v2.0 — Полный стимпанк оверхол: журнал-логбук, латунные заклёпки, телеграфный шрифт.
"""
import html as html_lib
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QColor, QBrush, QLinearGradient, QPen, QPainterPath
)
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextEdit
from src.presentation.gui.theme import C


class OptimizerTipsTextWidget(QWidget):
    """Виджет советов оптимизатора в стиле бортового журнала. REDESIGN v2.0"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tips = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Текстовое поле (стиль лога телеграфа)
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet(self._text_style())
        self.text_edit.setMinimumHeight(54)
        self.text_edit.setMaximumHeight(88)
        layout.addWidget(self.text_edit, 1)

        self.setMinimumHeight(58)
        self.setMaximumHeight(94)

    @staticmethod
    def _text_style() -> str:
        return """
QTextEdit {
    background: transparent;
    color: #c8a848;
    font-family: 'Courier New';
    font-size: 9px;
    border: none;
    padding: 3px 6px;
    line-height: 1.25;
    selection-background-color: #2a1a08;
}
QScrollBar:vertical {
    background: #0d0804;
    width: 8px;
    border: none;
}
QScrollBar::handle:vertical {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #2a1806, stop:0.5 #6a4810, stop:1 #2a1806);
    border-radius: 3px;
    min-height: 20px;
    margin: 1px;
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical { height: 0; }
"""

    # ──────────────────────────────────────────────────────────────────────
    #  Публичный API
    # ──────────────────────────────────────────────────────────────────────

    def set_tips(self, tips: list):
        self._tips = tips
        self._update_display()

    def add_tip(self, tip: str):
        self._tips.append(tip)
        self._update_display()

    def clear_tips(self):
        self._tips = []
        self._update_display()

    def _update_display(self):
        if not self._tips:
            html = (
                '<span style="color:#6a4820; font-style:italic;">'
                '— — — — — — — — — — — — — — — — —<br>'
                '  Записей нет. Механизмы работают<br>'
                '  в штатном режиме.<br>'
                '— — — — — — — — — — — — — — — — —'
                '</span>'
            )
        else:
            lines = []
            for i, tip in enumerate(self._tips):
                # Тип сообщения
                if any(k in tip for k in ("КРИТИЧНО", "МАЛО МЕСТА", "ОШИБКА")):
                    col = "#e83010"
                    prefix = "⚠ ТРЕВОГА"
                    border = "#8a1a04"
                elif any(k in tip for k in ("ВНИМАНИЕ", "ЗАПОЛНЕНИЕ", "ПРЕДУПРЕЖДЕНИЕ")):
                    col = "#e89010"
                    prefix = "⚡ ВНИМАНИЕ"
                    border = "#7a5008"
                else:
                    col = "#40d828"
                    prefix = "✔ НОРМА"
                    border = "#205810"

                num = f"{i + 1:02d}"
                safe_tip = html_lib.escape(str(tip))
                lines.append(
                    f'<div style="border-left:2px solid {border}; '
                    f'padding-left:6px; margin-bottom:4px;">'
                    f'<span style="color:#5a4020; font-size:8px;">ЗАП-{num} │ </span>'
                    f'<span style="color:{col}; font-weight:bold;">[{prefix}]</span>'
                    f'<br>'
                    f'<span style="color:#c8a040;">{safe_tip}</span>'
                    f'</div>'
                )
            html = "".join(lines)

        self.text_edit.setHtml(html)
        sb = self.text_edit.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ──────────────────────────────────────────────────────────────────────
    #  Отрисовка рамки
    # ──────────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон — тёмный пергамент
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 4, 4)

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#100804"))
        bg.setColorAt(0.5, QColor("#0d0702"))
        bg.setColorAt(1, QColor("#100804"))
        p.fillPath(path, QBrush(bg))

        # Тонкие вертикальные царапины-текстура
        p.setPen(QPen(QColor(180, 120, 30, 8), 0.5))
        for x in range(0, w, 18):
            p.drawLine(x, 0, x, h)

        # Рамка
        border_g = QLinearGradient(0, 0, 0, h)
        border_g.setColorAt(0, QColor("#5a3a10"))
        border_g.setColorAt(0.5, QColor("#3a2408"))
        border_g.setColorAt(1, QColor("#4a2e0a"))
        p.setPen(QPen(QBrush(border_g), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Верхняя янтарная полоска
        line_g = QLinearGradient(0, 0, w, 0)
        line_g.setColorAt(0, QColor(0, 0, 0, 0))
        line_g.setColorAt(0.2, C.LED_AMBER)
        line_g.setColorAt(0.8, C.LED_AMBER)
        line_g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(QPen(QBrush(line_g), 1.2))
        p.drawLine(QPointF(0, 0), QPointF(w, 0))

        p.end()
