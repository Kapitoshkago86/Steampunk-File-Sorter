# -*- coding: utf-8 -*-
"""
Модуль: format_utils.py
Слой: shared.utils
Назначение: Утилиты форматирования для ETA, размера и скорости.
Все функции поддерживают русский язык и человекочитаемый формат.
Зависимости: нет
"""

def format_eta(seconds: float) -> str:
    """
    Преобразует секунды в человекочитаемый формат ETA.

    Примеры:
        0.5 → "<1с"
        5.0 → "5с"
        150.0 → "2м 30с"
        3665.0 → "1ч 1м"

    Args:
        seconds: Время в секундах (может быть float)

    Returns:
        Строка в формате "<1с", "5с", "2м 30с", "1ч 15м"
    """
    if seconds < 0:
        return "—"

    if seconds < 1:
        return "<1с"

    if seconds < 60:
        return f"{int(seconds)}с"

    if seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}м {secs}с" if secs else f"{minutes}м"

    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)

    if minutes:
        return f"{hours}ч {minutes}м"
    return f"{hours}ч"

def format_size(bytes_: int) -> str:
    """
    Форматирует размер в байтах в человекочитаемый вид.

    Примеры:
        500 → "500 Б"
        1500 → "1.5 КБ"
        1500000 → "1.4 МБ"
        1500000000 → "1.40 ГБ"

    Args:
        bytes_: Размер в байтах

    Returns:
        Строка с единицами измерения (Б, КБ, МБ, ГБ)
    """
    if bytes_ < 0:
        return "0 Б"

    if bytes_ < 1024:
        return f"{bytes_} Б"

    if bytes_ < 1024 ** 2:
        return f"{bytes_ / 1024:.1f} КБ"

    if bytes_ < 1024 ** 3:
        return f"{bytes_ / 1024 ** 2:.1f} МБ"

    return f"{bytes_ / 1024 ** 3:.2f} ГБ"

def format_speed(bytes_per_sec: float) -> str:
    """
    Форматирует скорость в байтах/сек.

    Примеры:
        500.0 → "500 Б/с"
        1500.0 → "1.5 КБ/с"
        1500000.0 → "1.4 МБ/с"

    Args:
        bytes_per_sec: Скорость в байтах в секунду

    Returns:
        Строка со скоростью и единицами измерения
    """
    if bytes_per_sec < 0:
        return "0 Б/с"

    if bytes_per_sec < 1024:
        return f"{bytes_per_sec:.0f} Б/с"

    if bytes_per_sec < 1024 ** 2:
        return f"{bytes_per_sec / 1024:.1f} КБ/с"

    return f"{bytes_per_sec / 1024 ** 2:.1f} МБ/с"

def format_percent(value: float, total: float) -> str:
    """
    Форматирует процентное соотношение.

    Args:
        value: Текущее значение
        total: Общее значение

    Returns:
        Строка с процентом (например, "75%")
    """
    if total <= 0:
        return "0%"

    percent = (value / total) * 100
    return f"{percent:.0f}%"

def format_number(num: int, separator: str = " ") -> str:
    """
    Форматирует число с разделителями тысяч.

    Примеры:
        1000 → "1 000"
        1000000 → "1 000 000"

    Args:
        num: Число для форматирования
        separator: Разделитель (по умолчанию пробел)

    Returns:
        Строка с разделителями тысяч
    """
    return f"{num:,}".replace(",", separator)

__all__ = [
    'format_eta',
    'format_size',
    'format_speed',
    'format_percent',
    'format_number',
]