# -*- coding: utf-8 -*-
"""
Модуль: gnome_bubble.py
Слой: presentation.gui.widgets
Назначение: Пергаментное облачко-подсказка гномика с вопросами/ответами и кнопками тура.
"""
from typing import Optional

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.gnome_guide import GnomeMood
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw, draw_victorian_corners


def mood_color(mood: GnomeMood) -> QColor:
    """Возвращает акцентный цвет стимпанк-палитры для настроения гнома."""
    return {
        GnomeMood.GUIDE: C.BR_SHINE,
        GnomeMood.WORKING: C.CU_BRIGHT,
        GnomeMood.PAUSED: C.LED_AMBER,
        GnomeMood.SUCCESS: C.LED_GREEN,
        GnomeMood.ERROR: C.LED_HOT,
    }.get(mood, C.BR_BASE)


_MINI_BTN_QSS = (
    "QPushButton { background: #2c1708; color: #f0d470; border: 1px solid #8a6018;"
    " border-radius: 4px; font-family: Georgia, serif; font-size: 9px; font-weight: bold; padding: 3px 7px; }"
    "QPushButton:hover { background: #5a3210; color: #fff6c0; border-color: #f8e040; }"
)


class GnomeSpeechBubble(QWidget):
    """Пергаментное стимпанк-облачко с вопросами/ответами, кнопками тура и хвостом к гному."""

    closed_clicked = pyqtSignal()
    question_asked = pyqtSignal(str)
    tour_requested = pyqtSignal()
    tour_next_requested = pyqtSignal()
    tour_prev_requested = pyqtSignal()
    contextual_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(324)
        self._mood = GnomeMood.GUIDE
        self._tour_index = -1

        lo = QVBoxLayout(self)
        lo.setContentsMargins(14, 10, 14, 16)
        lo.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(6)
        self._title_lbl = QLabel("Привет, командир!")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setStyleSheet(
            "font-family: Georgia, serif; font-size: 11px; font-weight: bold;"
            " color: #f8e060; background: transparent;"
        )
        top.addWidget(self._title_lbl, 1)

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(18, 18)
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setToolTip("Скрыть подсказку")
        self._close_btn.setStyleSheet(
            "QPushButton { background: #2c1708; color: #d8b460; border: 1px solid #8a6018;"
            " border-radius: 9px; font-size: 9px; font-weight: bold; padding: 0; }"
            "QPushButton:hover { background: #5a2e0e; color: #fff2a8; border-color: #f8e040; }"
        )
        self._close_btn.clicked.connect(self._on_close)
        top.addWidget(self._close_btn, 0, Qt.AlignmentFlag.AlignTop)
        lo.addLayout(top)

        self._body_lbl = QLabel("")
        self._body_lbl.setWordWrap(True)
        self._body_lbl.setStyleSheet(
            "font-family: Georgia, serif; font-size: 10px; line-height: 1.28;"
            " color: #efe0bc; background: transparent;"
        )
        lo.addWidget(self._body_lbl)

        ask_row = QHBoxLayout()
        ask_row.setSpacing(4)
        self._ask_edit = QLineEdit()
        self._ask_edit.setPlaceholderText("Спроси гнома (напр. как откатить?)...")
        self._ask_edit.setStyleSheet(
            "QLineEdit { background: #0f0703; border: 1px solid #6b4512; border-radius: 4px;"
            " color: #efe0bc; font-family: Georgia, serif; font-size: 9px; padding: 3px 6px; }"
            "QLineEdit:focus { border-color: #f8e040; }"
        )
        self._ask_edit.returnPressed.connect(self._submit_question)
        ask_row.addWidget(self._ask_edit, 1)

        self._ask_btn = QPushButton("→")
        self._ask_btn.setFixedSize(24, 22)
        self._ask_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ask_btn.setToolTip("Задать вопрос гномику")
        self._ask_btn.setStyleSheet(_MINI_BTN_QSS)
        self._ask_btn.clicked.connect(self._submit_question)
        ask_row.addWidget(self._ask_btn)
        lo.addLayout(ask_row)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(4)
        self._prev_btn = QPushButton("←")
        self._prev_btn.setFixedWidth(26)
        self._prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._prev_btn.setToolTip("Предыдущий шаг тура")
        self._prev_btn.setStyleSheet(_MINI_BTN_QSS)
        self._prev_btn.clicked.connect(self.tour_prev_requested.emit)
        self._prev_btn.hide()
        ctrl_row.addWidget(self._prev_btn)

        self._tour_btn = QPushButton("🎓 Тур по программе")
        self._tour_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tour_btn.setToolTip("Пошаговый обзор всех кнопок и приборов с подсветкой")
        self._tour_btn.setStyleSheet(_MINI_BTN_QSS)
        self._tour_btn.clicked.connect(self._on_tour_btn_clicked)
        ctrl_row.addWidget(self._tour_btn, 1)

        self._tip_btn = QPushButton("💡 Совет")
        self._tip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tip_btn.setToolTip("Показать актуальный шаг для текущей операции")
        self._tip_btn.setStyleSheet(_MINI_BTN_QSS)
        self._tip_btn.clicked.connect(self.contextual_requested.emit)
        ctrl_row.addWidget(self._tip_btn)
        lo.addLayout(ctrl_row)
        self.hide()

    def _on_close(self) -> None:
        self.hide()
        self.closed_clicked.emit()

    def _submit_question(self) -> None:
        q = self._ask_edit.text().strip()
        if q:
            self._ask_edit.clear()
            self.question_asked.emit(q)

    def _on_tour_btn_clicked(self) -> None:
        if self._tour_index < 0:
            self.tour_requested.emit()
        else:
            self.tour_next_requested.emit()

    def set_tour_progress(self, index: int, total: int) -> None:
        self._tour_index = index
        if index < 0:
            self._prev_btn.hide()
            self._tour_btn.setText("🎓 Тур по программе")
        elif index + 1 >= total:
            self._prev_btn.show()
            self._tour_btn.setText("Готово ✓")
        else:
            self._prev_btn.show()
            self._tour_btn.setText(f"Далее ({index + 1}/{total}) →")
        self.adjustSize()

    def set_content(self, title: str, text: str, mood: GnomeMood) -> None:
        self._mood = mood
        self._title_lbl.setText(title)
        self._body_lbl.setText(text)
        accent = mood_color(mood).name()
        self._title_lbl.setStyleSheet(
            f"font-family: Georgia, serif; font-size: 11px; font-weight: bold; color: {accent}; background: transparent;"
        )
        self.adjustSize()
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = float(self.width()), float(self.height())
            tail_h = 9.0
            box = QRectF(2.0, 2.0, max(10.0, w - 4.0), max(20.0, h - tail_h - 4.0))

            sh = QPainterPath()
            sh.addRoundedRect(box.translated(1.5, 2.5), 8.0, 8.0)
            p.fillPath(sh, QBrush(QColor(0, 0, 0, 145)))

            bubble = QPainterPath()
            bubble.addRoundedRect(box, 8.0, 8.0)
            tail = QPainterPath()
            tx = max(box.left() + 30.0, box.right() - 28.0)
            tail.moveTo(tx - 8.0, box.bottom() - 1.0)
            tail.lineTo(tx + 8.0, box.bottom() + tail_h)
            tail.lineTo(tx + 12.0, box.bottom() - 1.0)
            tail.closeSubpath()
            full_path = bubble.united(tail)

            bg = QLinearGradient(0, box.top(), 0, box.bottom())
            bg.setColorAt(0.0, QColor("#2a1708"))
            bg.setColorAt(0.55, QColor("#1b0e04"))
            bg.setColorAt(1.0, QColor("#130902"))
            p.fillPath(full_path, QBrush(bg))

            accent = mood_color(self._mood)
            border_col = QColor(accent)
            border_col.setAlpha(210)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(border_col, 1.6))
            p.drawPath(full_path)

            inner = box.adjusted(3.5, 3.5, -3.5, -3.5)
            p.setPen(QPen(QColor(138, 94, 24, 130), 0.9))
            p.drawRoundedRect(inner, 5.0, 5.0)
            draw_victorian_corners(p, inner, size=10.0, color=C.BR_MID, accent=accent)
            draw_slotted_screw(p, box.left() + 7.5, box.top() + 7.5, 2.2)
            draw_slotted_screw(p, box.left() + 7.5, box.bottom() - 7.5, 2.2)
            draw_slotted_screw(p, box.right() - 7.5, box.bottom() - 7.5, 2.2)
        finally:
            if p.isActive():
                p.end()
