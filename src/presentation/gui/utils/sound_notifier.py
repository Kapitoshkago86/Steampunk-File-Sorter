# -*- coding: utf-8 -*-
"""
Модуль: sound_notifier.py
Слой: presentation.gui.utils
Назначение: Звуковые уведомления о завершении операций и ошибках (sound_notifications).
"""
import sys
from PyQt6.QtWidgets import QApplication


def play_notification(enabled: bool, is_error: bool = False) -> None:
    """Воспроизводит короткий системный сигнал, если включено sound_notifications."""
    if not enabled:
        return
    if sys.platform == "win32":
        try:
            import winsound
            sound_type = winsound.MB_ICONHAND if is_error else winsound.MB_ICONASTERISK
            winsound.MessageBeep(sound_type)
            return
        except Exception:
            pass
    try:
        QApplication.beep()
    except Exception:
        pass
