# -*- coding: utf-8 -*-
"""
Модуль: window_state.py
Слой: presentation.gui.utils
Назначение: Утилиты для сохранения и восстановления состояния окна
(размер, позиция, состояние панелей) с использованием QSettings.
Зависимости: PyQt6
"""
from PyQt6.QtCore import QSettings, QByteArray, QPoint, QSize
from PyQt6.QtWidgets import QMainWindow, QSplitter
from typing import Optional, Dict, Any
from loguru import logger

def save_window_state(window: QMainWindow, settings_group: str = "MainWindow",
                      extra_data: Optional[Dict[str, Any]] = None) -> bool:
    """
    Сохраняет геометрию и состояние окна в настройки.

    Args:
        window: Окно для сохранения
        settings_group: Группа в QSettings
        extra_data: Дополнительные данные для сохранения

    Returns:
        True если сохранение успешно
    """
    try:
        settings = QSettings("FileSorterPro", "Steampunk")
        settings.beginGroup(settings_group)

        # Геометрия окна
        settings.setValue("geometry", window.saveGeometry())
        settings.setValue("windowState", window.saveState())
        settings.setValue("pos", window.pos())
        settings.setValue("size", window.size())
        settings.setValue("isMaximized", window.isMaximized())

        # Сохраняем размеры сплиттеров если есть
        for i, child in enumerate(window.findChildren(QSplitter)):
            if child.objectName():
                settings.setValue(f"splitter_{child.objectName()}", child.saveState())
            else:
                settings.setValue(f"splitter_{i}", child.saveState())

        # Дополнительные данные
        if extra_data:
            for key, value in extra_data.items():
                settings.setValue(key, value)

        settings.endGroup()
        settings.sync()

        logger.debug(f"Window state saved to group '{settings_group}'")
        return True

    except Exception as e:
        logger.error(f"Failed to save window state: {e}")
        return False

def restore_window_state(window: QMainWindow, settings_group: str = "MainWindow",
                         extra_keys: Optional[list] = None) -> Dict[str, Any]:
    """
    Восстанавливает геометрию и состояние окна из настроек.
    ИСПРАВЛЕНО: Проверка что позиция в пределах видимого экрана.
    """
    extra_data = {}

    try:
        settings = QSettings("FileSorterPro", "Steampunk")
        settings.beginGroup(settings_group)

        # Восстанавливаем геометрию
        geometry = settings.value("geometry")
        if geometry is not None and isinstance(geometry, QByteArray):
            window.restoreGeometry(geometry)
            logger.debug("Window geometry restored")

        # Восстанавливаем состояние (панели, тулбары)
        state = settings.value("windowState")
        if state is not None and isinstance(state, QByteArray):
            window.restoreState(state)
            logger.debug("Window state restored")

        # Восстанавливаем позицию и размер с ПРОВЕРКОЙ видимости
        pos = settings.value("pos")
        size = settings.value("size")

        if pos and isinstance(pos, QPoint):
            # Проверяем что позиция в пределах экрана
            from PyQt6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                # Если окно за пределами экрана — центрируем
                if pos.x() < -200 or pos.x() > geo.right() or \
                   pos.y() < -200 or pos.y() > geo.bottom():
                    logger.warning(f"Window position {pos} out of screen, centering")
                    pos = QPoint(
                        max(0, (geo.width() - (size.width() if size and isinstance(size, QSize) else 1200)) // 2),
                        max(0, (geo.height() - (size.height() if size and isinstance(size, QSize) else 900)) // 2)
                    )
            window.move(pos)

        if size and isinstance(size, QSize):
            window.resize(size)

        # Восстанавливаем maximized состояние
        is_maximized = settings.value("isMaximized", False)
        if is_maximized:
            window.showMaximized()

        # Восстанавливаем сплиттеры
        for i, child in enumerate(window.findChildren(QSplitter)):
            key = f"splitter_{child.objectName()}" if child.objectName() else f"splitter_{i}"
            state = settings.value(key)
            if state and isinstance(state, QByteArray):
                child.restoreState(state)

        # Восстанавливаем дополнительные данные
        if extra_keys:
            for key in extra_keys:
                value = settings.value(key)
                if value is not None:
                    extra_data[key] = value

        settings.endGroup()
        logger.debug(f"Window state restored from group '{settings_group}'")

    except Exception as e:
        logger.error(f"Failed to restore window state: {e}")

    return extra_data

def clear_window_state(settings_group: str = "MainWindow") -> bool:
    """
    Очищает сохранённое состояние окна.

    Args:
        settings_group: Группа в QSettings для очистки

    Returns:
        True если очистка успешна
    """
    try:
        settings = QSettings("FileSorterPro", "Steampunk")
        settings.remove(settings_group)
        settings.sync()
        logger.debug(f"Window state cleared for group '{settings_group}'")
        return True
    except Exception as e:
        logger.error(f"Failed to clear window state: {e}")
        return False

__all__ = [
    'save_window_state',
    'restore_window_state',
    'clear_window_state',
]
