# -*- coding: utf-8 -*-
"""
Модуль: steampunk_dialog_widgets.py
Слой: presentation.gui.views
Назначение: Общие стимпанк-компоненты, стили и приборные карточки для диалогов
           «Паспорт машины (Сводка системы)» и «Мастерская механика (Экспертный режим)».
"""
from typing import Any, Dict

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QProgressBar, QSizePolicy, QVBoxLayout, QWidget,
)

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_icons import (
    draw_slotted_screw, draw_steampunk_icon, draw_victorian_corners,
)


STEAMPUNK_DIALOG_QSS = """
QDialog {
    background-color: #120904;
    border: 2px solid #7a5010;
}
QTabWidget::pane {
    border: 1.5px solid #6a4414;
    border-radius: 6px;
    background: #140a04;
    top: -1px;
}
QTabBar::tab {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #3a2410, stop:1 #1f1208);
    color: #b89860;
    border: 1px solid #5a3808;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 13px;
    margin-right: 3px;
    font-family: Georgia;
    font-size: 11px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #684214, stop:1 #361e0a);
    color: #ffe888;
    border: 1.5px solid #c89020;
    border-top: 3px solid #f8d850;
    border-bottom-color: #140a04;
}
QTabBar::tab:hover:!selected {
    background: #4e2e10;
    color: #f0c860;
}
QGroupBox {
    background-color: #190d06;
    border: 1.5px solid #6a4414;
    border-radius: 6px;
    margin-top: 14px;
    padding: 14px 12px 10px 12px;
    font-family: Georgia;
    font-size: 11px;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 2px 10px;
    background: #2b180a;
    border: 1px solid #8a5c14;
    border-radius: 4px;
    color: #f5d868;
}
QCheckBox {
    color: #e2caa0;
    font-family: Georgia;
    font-size: 11px;
    spacing: 10px;
    padding: 3px 4px;
}
QCheckBox[recommended="true"] {
    color: #ffe98a;
    font-weight: bold;
}
QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border: 1.5px solid #7a5010;
    border-radius: 4px;
    background: #0c0703;
}
QCheckBox::indicator:hover {
    border-color: #e8c030;
}
QCheckBox::indicator:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #f0c840, stop:1 #b87818);
    border: 1.5px solid #ffe880;
}
QCheckBox[recommended="true"]::indicator {
    border: 1.5px solid #f0b830;
}
QSpinBox, QComboBox, QLineEdit {
    background: #0c0703;
    border: 1.5px solid #6a4414;
    border-radius: 4px;
    color: #eed488;
    font-family: 'Courier New';
    font-size: 11px;
    padding: 5px 8px;
    min-height: 20px;
}
QSpinBox:focus, QComboBox:focus, QLineEdit:focus {
    border: 1.5px solid #f0c840;
}
QSpinBox[recommended="true"], QComboBox[recommended="true"], QLineEdit[recommended="true"] {
    border: 1.5px solid #e0b030;
    background: #1b1106;
    color: #fff0a8;
}
QScrollArea {
    background: transparent;
    border: none;
}
"""


class SteampunkDialogHeader(QFrame):
    """Клепаная латунно-бронзовая шапка диалога с винтами и викторианской филигранью."""

    def __init__(self, title: str, subtitle: str = "", icon_key: str = "gear", parent=None):
        super().__init__(parent)
        self._icon_key = icon_key
        self.setMinimumHeight(56)
        self.setFrameShape(QFrame.Shape.NoFrame)

        root = QHBoxLayout(self)
        root.setContentsMargins(52, 8, 16, 8)
        root.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(
            "color: #f8e070; font-family: Georgia; font-size: 14px; font-weight: bold; background: transparent;"
        )
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setStyleSheet(
            "color: #d0ae6a; font-family: Georgia; font-size: 10px; background: transparent;"
        )
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.subtitle_label)
        root.addLayout(text_col, 1)

        self.right_layout = QHBoxLayout()
        self.right_layout.setSpacing(8)
        root.addLayout(self.right_layout)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(1.0, 1.0, max(2.0, self.width() - 2.0), max(2.0, self.height() - 2.0))
            grad = QLinearGradient(0, 0, 0, self.height())
            grad.setColorAt(0.0, QColor("#3d220e"))
            grad.setColorAt(0.5, QColor("#281508"))
            grad.setColorAt(1.0, QColor("#180c04"))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(C.BR_BASE, 1.4))
            p.drawRoundedRect(rect, 7.0, 7.0)

            draw_victorian_corners(p, rect.adjusted(3, 3, -3, -3), size=13.0, color=C.BR_MID, accent=C.BR_SHINE)
            for sx, sy in ((11, 10), (self.width() - 11, 10), (11, self.height() - 10), (self.width() - 11, self.height() - 10)):
                draw_slotted_screw(p, sx, sy, 2.5)

            # Медальон с векторной иконкой слева
            cy = self.height() * 0.5
            p.setBrush(QBrush(QColor("#140a04")))
            p.setPen(QPen(C.BR_BASE, 1.4))
            p.drawEllipse(18, int(cy - 13), 26, 26)
            draw_steampunk_icon(p, self._icon_key, 31.0, cy, 16.0, C.BR_SHINE)
        finally:
            if p.isActive():
                p.end()
        super().paintEvent(event)


class HardwareBannerCard(QFrame):
    """Паспорт мощности ПК: класс машины, шкала тяги (0..100) и статус оптимизации."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("hardwareBannerCard")
        self.setStyleSheet(
            "QFrame#hardwareBannerCard {"
            "  background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2b1809, stop:1 #160c05);"
            "  border: 1.5px solid #b8821e; border-radius: 7px;"
            "}"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.tier_label = QLabel("⚡ ПРОФИЛЬ МАШИНЫ")
        self.tier_label.setStyleSheet(
            "color: #ffe270; font-family: Georgia; font-size: 12px; font-weight: bold; background: transparent;"
        )
        top_row.addWidget(self.tier_label)
        top_row.addStretch()

        self.status_pill = QLabel("Анализ...")
        self.status_pill.setStyleSheet(
            "background: #243818; color: #b8f88a; border: 1px solid #56a832;"
            "border-radius: 10px; padding: 3px 10px; font-family: Georgia; font-size: 10px; font-weight: bold;"
        )
        top_row.addWidget(self.status_pill)
        layout.addLayout(top_row)

        self.specs_label = QLabel("—")
        self.specs_label.setWordWrap(True)
        self.specs_label.setStyleSheet(
            "color: #d6ba84; font-family: 'Courier New'; font-size: 10px; background: transparent;"
        )
        layout.addWidget(self.specs_label)

        bar_row = QHBoxLayout()
        bar_lbl = QLabel("Индекс тяги ПК:")
        bar_lbl.setStyleSheet("color: #b89860; font-size: 10px; background: transparent;")
        self.score_bar = QProgressBar()
        self.score_bar.setRange(0, 100)
        self.score_bar.setFixedHeight(16)
        self.score_bar.setFormat("%v / 100")
        bar_row.addWidget(bar_lbl)
        bar_row.addWidget(self.score_bar, 1)
        layout.addLayout(bar_row)

    def update_profile(self, hw_info: Any, rec: Dict[str, Any], matched_count: int = 0, total_count: int = 0) -> None:
        score = int(rec.get("power_score", 60))
        tier_title = str(rec.get("tier_title", rec.get("recommended_mode", "СТАНДАРТ")))
        self.tier_label.setText(f"★ {tier_title}")
        self.score_bar.setValue(score)

        sys_disk = next((d for d in (hw_info.disks or []) if d.is_system), None)
        if sys_disk is None and getattr(hw_info, "disks", None):
            sys_disk = hw_info.disks[0]
        disk_str = f"{sys_disk.type} ({sys_disk.drive})" if sys_disk else "Диск неизвестен"
        gpu_name = getattr(hw_info.gpu, "model", "Не обнаружена")
        cores = getattr(hw_info, "cpu_logical_cores", 0)
        ram_gb = float(getattr(hw_info, "ram_total_gb", 0.0) or 0.0)
        self.specs_label.setText(
            f"CPU: {cores} потоков · ОЗУ: {ram_gb:.1f} ГБ · Накопитель: {disk_str} · GPU: {gpu_name}"
        )

        if total_count > 0 and matched_count >= total_count:
            self.status_pill.setText(f"✓ Оптимизировано ({matched_count}/{total_count})")
            self.status_pill.setStyleSheet(
                "background: #18361a; color: #9cf878; border: 1px solid #48b838;"
                "border-radius: 10px; padding: 3px 10px; font-family: Georgia; font-size: 10px; font-weight: bold;"
            )
        elif total_count > 0:
            diff = total_count - matched_count
            self.status_pill.setText(f"★ Доступно улучшений: {diff}")
            self.status_pill.setStyleSheet(
                "background: #3d2408; color: #ffd458; border: 1px solid #e0a828;"
                "border-radius: 10px; padding: 3px 10px; font-family: Georgia; font-size: 10px; font-weight: bold;"
            )
        else:
            self.status_pill.setText(str(rec.get("recommended_mode", "Оптимум")))
            self.status_pill.setStyleSheet(
                "background: #2f200a; color: #f5d868; border: 1px solid #b8821e;"
                "border-radius: 10px; padding: 3px 10px; font-family: Georgia; font-size: 10px; font-weight: bold;"
            )


class RecommendationMetricCard(QFrame):
    """Приборная карточка одного рекомендуемого параметра с бейджем статуса."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("recMetricCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumHeight(88)
        self.setStyleSheet(
            "QFrame#recMetricCard {"
            "  background: #1a0f07; border: 1px solid #6a4414; border-radius: 6px;"
            "}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        head = QHBoxLayout()
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(
            "color: #c8a868; font-family: Georgia; font-size: 10px; font-weight: bold; background: transparent;"
        )
        head.addWidget(self.title_label)
        head.addStretch()

        self.badge_label = QLabel("★ РЕК.")
        head.addWidget(self.badge_label)
        layout.addLayout(head)

        self.value_label = QLabel("—")
        self.value_label.setStyleSheet(
            "color: #ffe87a; font-family: 'Courier New'; font-size: 15px; font-weight: bold; background: transparent;"
        )
        layout.addWidget(self.value_label)

        self.reason_label = QLabel("")
        self.reason_label.setWordWrap(True)
        self.reason_label.setStyleSheet(
            "color: #a68854; font-family: Georgia; font-size: 9px; background: transparent;"
        )
        layout.addWidget(self.reason_label)

    def set_data(self, value_text: str, reason_text: str, is_applied: bool) -> None:
        self.value_label.setText(value_text)
        self.reason_label.setText(reason_text)
        if is_applied:
            self.setStyleSheet(
                "QFrame#recMetricCard { background: #141e0d; border: 1px solid #4c9a32; border-radius: 6px; }"
            )
            self.badge_label.setText("✓ ПРИМЕНЕНО")
            self.badge_label.setStyleSheet(
                "background: #1b3b18; color: #9ef87a; border: 1px solid #4ca832;"
                "border-radius: 8px; padding: 1px 7px; font-family: Georgia; font-size: 9px; font-weight: bold;"
            )
        else:
            self.setStyleSheet(
                "QFrame#recMetricCard { background: #211207; border: 1px solid #c89020; border-radius: 6px; }"
            )
            self.badge_label.setText("★ РЕКОМЕНДОВАНО")
            self.badge_label.setStyleSheet(
                "background: #3d2408; color: #ffd458; border: 1px solid #e0a828;"
                "border-radius: 8px; padding: 1px 7px; font-family: Georgia; font-size: 9px; font-weight: bold;"
            )


def make_rec_badge(text: str = "", matched: bool = False) -> QLabel:
    """Создаёт компактную латунную плашку рекомендации рядом с полем настройки."""
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    update_rec_badge(lbl, text, matched)
    return lbl


def update_rec_badge(badge: QLabel, text: str, matched: bool) -> None:
    """Обновляет текст и подсветку плашки рекомендации."""
    badge.setText(text)
    if matched:
        badge.setStyleSheet(
            "background: #173416; color: #9af878; border: 1px solid #48a832;"
            "border-radius: 9px; padding: 2px 8px; font-family: Georgia; font-size: 9px; font-weight: bold;"
        )
    else:
        badge.setStyleSheet(
            "background: #3a2208; color: #ffd660; border: 1px solid #e0a828;"
            "border-radius: 9px; padding: 2px 8px; font-family: Georgia; font-size: 9px; font-weight: bold;"
        )


def set_recommended_highlight(widget: QWidget, active: bool) -> None:
    """Переключает динамическое QSS-свойство [recommended=true] на виджете."""
    if widget.property("recommended") != active:
        widget.setProperty("recommended", active)
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)
