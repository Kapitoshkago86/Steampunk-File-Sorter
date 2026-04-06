# -*- coding: utf-8 -*-
"""
Модуль: time_service.py
Слой: infrastructure.time
Назначение: Сервис получения текущего времени и даты.
"""
from datetime import datetime
from typing import Optional

class TimeService:
    """Сервис времени."""

    def __init__(self):
        pass

    def get_current_datetime(self) -> datetime:
        """Получить текущие дату и время."""
        return datetime.now()

    def format_datetime(
        self, 
        dt: Optional[datetime] = None, 
        format_str: str = "%Y-%m-%d %H:%M:%S"
    ) -> str:
        """Форматировать дату и время."""
        if dt is None:
            dt = self.get_current_datetime()
        return dt.strftime(format_str)

    def get_timestamp(self) -> float:
        """Получить текущий timestamp."""
        return datetime.now().timestamp()