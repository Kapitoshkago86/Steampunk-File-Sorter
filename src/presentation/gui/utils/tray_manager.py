# -*- coding: utf-8 -*-
"""
Модуль: tray_manager.py
Слой: presentation.gui.utils
Назначение: Управление значком приложения в системном трее (minimize_to_tray, close_to_tray).
"""
from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import QAction, QBrush, QIcon, QPainter, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from src.presentation.gui.theme import C


def _build_steampunk_tray_icon() -> QIcon:
    """Генерирует латунную шестерню-иконку для системного трея."""
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QRadialGradient(QPointF(14, 14), 15)
    g.setColorAt(0.0, C.BR_SHINE)
    g.setColorAt(0.6, C.BR_MID)
    g.setColorAt(1.0, C.BR_DARK)
    p.setBrush(QBrush(g))
    p.setPen(QPen(C.BG_DEEP, 1.5))
    p.drawEllipse(QPointF(16, 16), 13, 13)
    p.setBrush(QBrush(C.BG_DEEP))
    p.drawEllipse(QPointF(16, 16), 5, 5)
    p.end()
    return QIcon(pix)


class TrayManager:
    """Инкапсулирует QSystemTrayIcon и контекстное меню для главного окна."""

    def __init__(self, window: QWidget, on_quit):
        self._window = window
        self._on_quit = on_quit
        self._tray: QSystemTrayIcon | None = None

    def ensure_tray(self) -> bool:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return False
        if self._tray is None:
            tray = QSystemTrayIcon(_build_steampunk_tray_icon(), self._window)
            tray.setToolTip("Механический Сортировщик Файлов")
            menu = QMenu(self._window)
            show_action = QAction("Показать окно", self._window)
            show_action.triggered.connect(self.restore_window)
            quit_action = QAction("Выход", self._window)
            quit_action.triggered.connect(self._on_quit)
            menu.addAction(show_action)
            menu.addSeparator()
            menu.addAction(quit_action)
            tray.setContextMenu(menu)
            tray.activated.connect(self._on_activated)
            self._tray = tray
        if not self._tray.isVisible():
            self._tray.show()
        return True

    def hide_to_tray(self, message: str = "") -> bool:
        if not self.ensure_tray():
            return False
        self._window.hide()
        if message and self._tray is not None:
            self._tray.showMessage(
                "Механический Сортировщик Файлов",
                message,
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
        return True

    def restore_window(self) -> None:
        self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def _on_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.restore_window()

    def cleanup(self) -> None:
        if self._tray is not None:
            self._tray.hide()
            self._tray.deleteLater()
            self._tray = None
