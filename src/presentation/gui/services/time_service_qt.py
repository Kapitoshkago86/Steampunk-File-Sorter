# -*- coding: utf-8 -*-
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from datetime import datetime
from abc import ABCMeta

from src.domain.interfaces.time_service import TimeService as TimeServiceInterface

# Создаём метакласс, совместимый с QObject и ABCMeta
class QObjectABCMeta(type(QObject), ABCMeta):
    pass

class TimeService(QObject, TimeServiceInterface, metaclass=QObjectABCMeta):
    minute_changed = pyqtSignal(datetime)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(60000)
        self._tick()

    def _tick(self):
        self.minute_changed.emit(self.get_current_datetime())

    def get_current_datetime(self) -> datetime:
        return datetime.now()

    def format_datetime(self, dt: datetime) -> str:
        return dt.strftime("%d.%m.%Y · %H:%M")