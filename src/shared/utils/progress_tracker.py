# -*- coding: utf-8 -*-
"""
Модуль: progress_tracker.py
Слой: shared.utils
Назначение: Отслеживание прогресса сканирования с расчётом скорости и ETA.
Использует скользящее окно для точного расчёта текущей скорости.

УЛУЧШЕНИЯ:
- Скользящее окно (последние 20 измерений) вместо средней скорости
- Расчёт ETA на основе текущей скорости, а не средней с начала
- Поддержка разных единиц (файлы, байты)
- Throttle для предотвращения слишком частых обновлений UI
"""

import time
from collections import deque
from typing import Optional, Callable, Tuple


class ProgressTracker:
    """
    Отслеживает прогресс, скорость и ETA.
    
    Использование:
        tracker = ProgressTracker(callback, min_interval_ms=250)
        for i, file in enumerate(files):
            process(file)
            tracker.update(i + 1, total_files, file.name)
    
    Attributes:
        callback: Функция для вызова при обновлении
        min_interval_ms: Минимальный интервал между обновлениями (мс)
    """
    
    def __init__(self, callback: Optional[Callable], min_interval_ms: int = 250):
        self.callback = callback
        self.min_interval = min_interval_ms / 1000.0
        self._samples: deque = deque(maxlen=20)  # Скользящее окно
        self._last_emit: float = 0.0
        self._start_time: float = time.time()
        self._last_processed: int = 0
        self._last_total_size: int = 0

    def update(self, processed: int, estimated: int, filename: str = "",
               total_size: int = 0):
        """
        Обновляет прогресс и вызывает callback если прошло достаточно времени.
        
        Args:
            processed: Количество обработанных элементов
            estimated: Общее количество элементов (оценка)
            filename: Имя текущего файла (для ticker)
            total_size: Общий размер в байтах (опционально)
        """
        now = time.time()
        
        # Добавляем точку в скользящее окно
        self._samples.append((now, processed, total_size))
        
        # Throttle: не чаще чем min_interval_ms
        if now - self._last_emit < self.min_interval:
            return
        
        self._last_emit = now
        
        # ── Расчёт скорости (файлов/сек) ──
        speed_files = 0.0
        speed_bytes = 0.0
        eta_seconds = 0.0
        
        if len(self._samples) >= 2:
            t0, c0, s0 = self._samples[0]
            t1, c1, s1 = self._samples[-1]
            dt = t1 - t0
            
            if dt > 0:
                # Скорость в файлах/сек
                speed_files = (c1 - c0) / dt
                
                # Скорость в байтах/сек
                if total_size > 0:
                    speed_bytes = (s1 - s0) / dt if s1 > s0 else 0
                
                # ETA = оставшиеся / скорость
                remaining = max(0, estimated - processed)
                if speed_files > 0:
                    eta_seconds = remaining / speed_files
                else:
                    eta_seconds = 0
        else:
            # Недостаточно данных для расчёта скорости
            speed_files = 0.0
            eta_seconds = 0.0

        # ── Вызов callback ──
        if self.callback:
            self.callback(processed, estimated, speed_files, speed_bytes, eta_seconds, filename)

    def reset(self):
        """Сбрасывает трекер для нового сканирования."""
        self._samples.clear()
        self._last_emit = 0.0
        self._start_time = time.time()
        self._last_processed = 0
        self._last_total_size = 0

    def get_elapsed_seconds(self) -> float:
        """Возвращает прошедшее время с начала сканирования."""
        return time.time() - self._start_time

    @staticmethod
    def format_eta(seconds: float) -> str:
        """
        Форматирует ETA в читаемый вид.
        
        Args:
            seconds: Секунды
            
        Returns:
            Строка вида "1ч 23м", "45м 12с", "5с"
        """
        if seconds <= 0:
            return "—"
        
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours}ч {minutes:02d}м"
        elif minutes > 0:
            return f"{minutes}м {secs:02d}с"
        else:
            return f"{secs}с"

    @staticmethod
    def format_speed_files(speed: float) -> str:
        """Форматирует скорость в файлах/сек."""
        if speed < 1000:
            return f"{speed:.0f} ф/с"
        elif speed < 1_000_000:
            return f"{speed / 1000:.1f}K ф/с"
        else:
            return f"{speed / 1_000_000:.1f}M ф/с"

    @staticmethod
    def format_speed_bytes(speed: float) -> str:
        """Форматирует скорость в МБ/сек."""
        if speed <= 0:
            return "—"
        mb = speed / (1024 * 1024)
        if mb >= 1:
            return f"{mb:.1f} МБ/с"
        else:
            return f"{speed / 1024:.0f} КБ/с"
