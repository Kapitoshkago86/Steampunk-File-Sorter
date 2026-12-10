# -*- coding: utf-8 -*-
"""
Модуль: steam_message_box.py
Слой: presentation.gui.widgets
Назначение: Кастомное окно сообщения в стиле стимпанк с металлической рамкой,
заклёпками и фоновым градиентом. Используется для всех информационных,
предупреждающих и критических сообщений.
Зависимости: PyQt6, theme
"""
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtWidgets import QMessageBox
from PyQt6.QtGui import QPixmap, QPainter, QBrush, QLinearGradient, QColor, QPen, QFont, QPainterPath, QRadialGradient
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steampunk_icons import draw_slotted_screw, draw_victorian_corners

class SteamMessageBox(QMessageBox):
    """
    Кастомный QMessageBox с текстурой меди, заклёпками и стимпанк-шрифтами.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos = None
        self.setStyleSheet(self._get_stylesheet())
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setContentsMargins(10, 28, 10, 10)
        self.setMinimumWidth(400)

    def _get_stylesheet(self) -> str:
        return f"""
        QMessageBox {{
            background-color: transparent;
        }}
        QMessageBox QLabel {{
            font-family: Georgia;
            font-size: 12px;
            color: {C.TXT_PARCH.name()};
            background: transparent;
            padding: 10px;
        }}
        QMessageBox QPushButton {{
            font-family: Georgia;
            font-size: 11px;
            font-weight: bold;
            color: {C.TXT_GOLD.name()};
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {C.BR_MID.name()},
                stop:0.4 {C.BR_BASE.name()},
                stop:1 {C.BR_DARK.name()});
            border: 1px solid {C.BR_SHADOW.name()};
            border-radius: 6px;
            padding: 6px 18px;
            min-width: 80px;
        }}
        QMessageBox QPushButton:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {C.BR_BASE.name()},
                stop:0.5 {C.BR_LIGHT.name()},
                stop:1 {C.BR_BASE.name()});
            color: {C.TXT_GOLD.lighter(120).name()};
        }}
        QMessageBox QPushButton:pressed {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {C.BR_DARK.name()},
                stop:1 {C.BR_MID.name()});
        }}
        QMessageBox QPushButton:focus {{
            border: 1.5px solid {C.BR_SHINE.name()};
        }}
        """

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()

        # Скруглённый фон (сохраняет WA_TranslucentBackground на углах)
        bg_path = QPainterPath()
        bg_path.addRoundedRect(QRectF(rect.adjusted(1, 1, -1, -1)), 8, 8)
        bg_grad = QLinearGradient(0, 0, 0, rect.height())
        bg_grad.setColorAt(0.0, QColor("#221307"))
        bg_grad.setColorAt(0.35, C.BG_DEEP)
        bg_grad.setColorAt(1.0, C.BG_ABYSS)
        painter.fillPath(bg_path, bg_grad)

        # Тиснёная латунная полоса заголовка
        head_grad = QLinearGradient(0, 2, 0, 29)
        head_grad.setColorAt(0.0, QColor("#361f0a"))
        head_grad.setColorAt(1.0, QColor("#1a0e04"))
        painter.save()
        painter.setClipPath(bg_path)
        painter.fillRect(QRectF(2, 2, rect.width() - 4, 27), QBrush(head_grad))
        painter.restore()

        # Металлическая рамка и викторианские уголки
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(C.BR_BASE, 2.0))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 8, 8)
        painter.setPen(QPen(C.BR_MID, 1.0))
        painter.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 6, 6)
        draw_victorian_corners(
            painter, QRectF(rect.adjusted(5, 5, -5, -5)), size=14.0, color=C.BR_BASE, accent=C.BR_SHINE
        )

        # Винты со шлицом по углам
        for x, y in (
            (13, 13), (rect.width() - 13, 13),
            (13, rect.height() - 13), (rect.width() - 13, rect.height() - 13),
        ):
            draw_slotted_screw(painter, x, y, 3.3)

        # Заголовок и медные разделители
        title = self.windowTitle()
        if title:
            painter.setFont(QFont("Georgia", 10, QFont.Weight.Bold))
            painter.setPen(QPen(QColor(0, 0, 0, 150)))
            painter.drawText(QRectF(25, 7, max(1, rect.width() - 48), 20), Qt.AlignmentFlag.AlignCenter, title)
            painter.setPen(QPen(C.TXT_GOLD))
            painter.drawText(QRectF(24, 6, max(1, rect.width() - 48), 20), Qt.AlignmentFlag.AlignCenter, title)
        painter.setPen(QPen(C.BR_MID, 1.2))
        margin = 20
        painter.drawLine(margin, 29, rect.width() - margin, 29)
        painter.setPen(QPen(C.BR_SHADOW, 1))
        painter.drawLine(margin, rect.height() - 15, rect.width() - margin, rect.height() - 15)

        painter.end()

    @staticmethod
    def show_message(parent, title: str, text: str, 
                    icon=QMessageBox.Icon.Information,
                    buttons=QMessageBox.StandardButton.Ok) -> QMessageBox.StandardButton:
        """Удобный статический метод для показа сообщения."""
        msg = SteamMessageBox(parent)
        msg.setWindowTitle(title)
        msg.setText(text)
        msg.setIcon(icon)
        msg.setStandardButtons(buttons)

        # Медальоны-печати в стиле стимпанк (без плоских эмодзи)
        if icon == QMessageBox.Icon.Critical:
            msg.setIconPixmap(msg._create_icon("✕", "#b82814"))
        elif icon == QMessageBox.Icon.Warning:
            msg.setIconPixmap(msg._create_icon("!", "#c87818"))
        elif icon == QMessageBox.Icon.Information:
            msg.setIconPixmap(msg._create_icon("i", "#1c7a68"))
        elif icon == QMessageBox.Icon.Question:
            msg.setIconPixmap(msg._create_icon("?", "#b8861c"))

        return msg.exec()

    def _create_icon(self, char: str, color: str) -> QPixmap:
        """Создаёт HiDPI-медальон-печать в стиле викторианской латуни."""
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        px = int(round(48 * dpr))
        pixmap = QPixmap(px, px)
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        if not painter.isActive():
            return pixmap
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            bg = QRadialGradient(QPointF(18, 16), 28)
            bg.setColorAt(0.0, QColor(color).lighter(145))
            bg.setColorAt(0.55, QColor(color))
            bg.setColorAt(1.0, QColor(color).darker(210))
            painter.setBrush(QBrush(bg))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(24, 24), 21, 21)

            # Двойное латунное кольцо-оправа
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(C.BR_SHINE, 2.2))
            painter.drawEllipse(QPointF(24, 24), 21, 21)
            painter.setPen(QPen(C.BR_DARK, 1.2))
            painter.drawEllipse(QPointF(24, 24), 17.5, 17.5)

            # Символ-гравировка
            painter.setFont(QFont("Georgia", 20, QFont.Weight.Bold))
            painter.setPen(QPen(QColor(0, 0, 0, 150)))
            painter.drawText(QRectF(1, 1, 48, 48), Qt.AlignmentFlag.AlignCenter, char)
            painter.setPen(QPen(QColor("#fff4cc")))
            painter.drawText(QRectF(0, 0, 48, 48), Qt.AlignmentFlag.AlignCenter, char)
        finally:
            if painter.isActive():
                painter.end()
        return pixmap