"""
Модуль: hotkeys.py
Слой: presentation.gui.utils
Назначение: Менеджер горячих клавиш для главного окна. Позволяет легко добавлять
           сочетания клавиш и подключать их к методам окна.
Зависимости: PyQt6
"""

from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMainWindow

class HotkeyManager:
    """Менеджер для создания и подключения горячих клавиш."""

    def __init__(self, window: QMainWindow):
        self.window = window
        self.shortcuts = []

    def add_shortcut(self, key_sequence: str, callback, *args, **kwargs):
        """Создаёт QShortcut и подключает callback."""
        shortcut = QShortcut(QKeySequence(key_sequence), self.window)
        shortcut.activated.connect(lambda: callback(*args, **kwargs))
        self.shortcuts.append(shortcut)
        return shortcut

    def setup_defaults(self, integrated_window):
        """
        Настраивает горячие клавиши по умолчанию для IntegratedSorterWindow.
        Ожидается, что integrated_window имеет методы:
        - _choose_source()
        - _start_sort()
        - _cancel_all()
        - _show_about_dialog()
        """
        self.add_shortcut("Ctrl+O", integrated_window._choose_source)
        self.add_shortcut("Ctrl+S", integrated_window._start_sort)
        self.add_shortcut("Ctrl+C", integrated_window._cancel_all)
        self.add_shortcut("F1", integrated_window._show_about_dialog)