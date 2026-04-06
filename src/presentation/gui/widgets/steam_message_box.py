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
from PyQt6.QtWidgets import QMessageBox, QPushButton, QApplication, QLabel, QVBoxLayout, QWidget
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QBrush, QLinearGradient, QColor, QPen, QFont, QPainterPath, QRadialGradient
from src.presentation.gui.theme import C

class SteamMessageBox(QMessageBox):
    """
    Кастомный QMessageBox с текстурой меди, заклёпками и стимпанк-шрифтами.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(self._get_stylesheet())
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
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
        """

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()

        # Фоновый градиент (тёмное дерево)
        bg_grad = QLinearGradient(0, 0, 0, rect.height())
        bg_grad.setColorAt(0, C.BG_DEEP)
        bg_grad.setColorAt(1, C.BG_ABYSS)
        painter.fillRect(rect, bg_grad)

        # Металлическая рамка
        painter.setPen(QPen(C.BR_DARK, 2))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 8, 8)

        # Внутренняя декоративная рамка
        painter.setPen(QPen(C.BR_MID, 1))
        painter.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 6, 6)

        # Заклёпки по углам
        painter.setBrush(QBrush(C.BR_MID))
        painter.setPen(QPen(C.BR_DARK, 1))
        rivet_positions = [
            (12, 12),
            (rect.width()-12, 12),
            (12, rect.height()-12),
            (rect.width()-12, rect.height()-12)
        ]
        for x, y in rivet_positions:
            # Основная часть заклёпки
            painter.drawEllipse(x-4, y-4, 8, 8)
            # Блик на заклёпке
            painter.setPen(QPen(C.BR_SHINE, 1))
            painter.drawPoint(x-2, y-2)
            painter.setPen(QPen(C.BR_DARK, 1))

        # Декоративные линии по краям
        painter.setPen(QPen(C.BR_SHADOW, 1))
        margin = 20
        painter.drawLine(margin, margin, rect.width()-margin, margin)
        painter.drawLine(margin, rect.height()-margin, rect.width()-margin, rect.height()-margin)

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

        # Настройка иконок в стиле стимпанк
        if icon == QMessageBox.Icon.Critical:
            msg.setIconPixmap(msg._create_icon("❌", "#e83010"))
        elif icon == QMessageBox.Icon.Warning:
            msg.setIconPixmap(msg._create_icon("⚠️", "#e8a020"))
        elif icon == QMessageBox.Icon.Information:
            msg.setIconPixmap(msg._create_icon("ℹ️", "#4090e0"))
        elif icon == QMessageBox.Icon.Question:
            msg.setIconPixmap(msg._create_icon("❓", "#e8c848"))

        return msg.exec()

    def _create_icon(self, char: str, color: str) -> QPixmap:
        """Создаёт кастомную иконку в стиле стимпанк."""
        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Фоновый круг
        bg = QRadialGradient(QPointF(24, 24), 24)
        bg.setColorAt(0, QColor(color))
        bg.setColorAt(1, QColor(color).darker(200))
        painter.setBrush(QBrush(bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(24, 24), 22, 22)

        # Металлическая рамка
        painter.setPen(QPen(C.BR_MID, 2))
        painter.drawEllipse(QPointF(24, 24), 22, 22)

        # Символ
        painter.setFont(QFont("Segoe UI Symbol", 24, QFont.Weight.Bold))
        painter.setPen(QPen(QColor("#ffffff")))
        painter.drawText(QRectF(0, 0, 48, 48), Qt.AlignmentFlag.AlignCenter, char)

        painter.end()
        return pixmap