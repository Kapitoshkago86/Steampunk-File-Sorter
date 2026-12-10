# -*- coding: utf-8 -*-
"""
Модуль: throttle.py
Слой: shared.utils
Назначение: Утилиты для ограничения частоты вызовов (rate limiting).
Зависимости: time, functools, threading
"""

import time
import threading
from typing import Callable, Optional, Any


def throttle(
    fps: int = 30,
    leading: bool = True,
    trailing: bool = True
) -> Callable:
    """
    Декоратор для ограничения частоты вызова функции.

    Args:
        fps: Максимальное количество вызовов в секунду
        leading: Вызывать ли функцию в начале интервала
        trailing: Вызывать ли функцию в конце интервала

    Returns:
        Декорированная функция

    Пример:
        @throttle(fps=30)
        def update_progress(current, total):
            # Будет вызываться не чаще 30 раз в секунду
            pass
    """
    interval = 1.0 / max(1, int(fps or 1))

    def decorator(func: Callable) -> Callable:
        last_call_time = [0.0]
        pending_args = [None]
        pending_kwargs = [None]
        timer = [None]
        lock = threading.Lock()

        def invoke_func(args, kwargs):
            last_call_time[0] = time.monotonic()
            return func(*args, **kwargs)

        def throttled(*args, **kwargs) -> Optional[Any]:
            with lock:
                now = time.monotonic()
                time_since_last = now - last_call_time[0]

                # Сохраняем аргументы для trailing вызова
                pending_args[0] = args
                pending_kwargs[0] = kwargs

                # Достаточно времени прошло?
                if time_since_last >= interval:
                    if leading:
                        if timer[0] is not None:
                            timer[0].cancel()
                            timer[0] = None
                        pending_args[0] = None
                        pending_kwargs[0] = None
                        return invoke_func(args, kwargs)
                    elif trailing and timer[0] is None:
                        def delayed_call():
                            with lock:
                                a, kw = pending_args[0], pending_kwargs[0]
                                pending_args[0] = None
                                pending_kwargs[0] = None
                                timer[0] = None
                                if a is not None:
                                    invoke_func(a, kw)

                        t = threading.Timer(interval, delayed_call)
                        t.daemon = True
                        timer[0] = t
                        t.start()
                else:
                    # Слишком рано, планируем trailing вызов
                    if trailing and timer[0] is None:
                        remaining = max(0.0, interval - time_since_last)

                        def delayed_call():
                            with lock:
                                a, kw = pending_args[0], pending_kwargs[0]
                                pending_args[0] = None
                                pending_kwargs[0] = None
                                timer[0] = None
                                if a is not None:
                                    invoke_func(a, kw)

                        t = threading.Timer(remaining, delayed_call)
                        t.daemon = True
                        timer[0] = t
                        t.start()

                return None

        return throttled

    return decorator


class ThrottledCallback:
    """
    Класс для создания throttled callback-ов.

    Пример:
        callback = ThrottledCallback(original_callback, fps=30)
        # Теперь можно вызывать callback так часто, как нужно
        for i in range(10000):
            callback(i, 10000, "Processing", f"file_{i}")
    """

    def __init__(
        self,
        callback: Callable,
        fps: int = 30,
        guarantee_final: bool = True
    ):
        """
        Инициализация ThrottledCallback.

        Args:
            callback: Исходная callback-функция
            fps: Максимальная частота вызовов в секунду
            guarantee_final: Гарантировать ли финальный вызов с последними аргументами
        """
        self.callback = callback
        self.fps = max(1, int(fps or 1))
        self.guarantee_final = guarantee_final
        self.interval = 1.0 / self.fps

        self._last_call_time = 0.0
        self._pending_args = None
        self._pending_kwargs = None
        self._lock = threading.Lock()
        self._timer = None

    def __call__(self, *args, **kwargs) -> Optional[Any]:
        """Вызывает callback с rate limiting."""
        with self._lock:
            now = time.monotonic()
            time_since_last = now - self._last_call_time

            if time_since_last >= self.interval:
                if self._timer is not None:
                    self._timer.cancel()
                    self._timer = None
                self._pending_args = None
                self._pending_kwargs = None
                self._last_call_time = now
                return self.callback(*args, **kwargs)

            self._pending_args = args
            self._pending_kwargs = kwargs
            if self.guarantee_final and self._timer is None:
                remaining = max(0.0, self.interval - time_since_last)

                def delayed_call():
                    with self._lock:
                        a, kw = self._pending_args, self._pending_kwargs
                        self._pending_args = None
                        self._pending_kwargs = None
                        self._timer = None
                        if a is not None:
                            self._last_call_time = time.monotonic()
                            self.callback(*a, **kw)

                t = threading.Timer(remaining, delayed_call)
                t.daemon = True
                self._timer = t
                t.start()

            return None

    def flush(self):
        """Принудительно вызывает callback с последними аргументами."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

            if self._pending_args is not None:
                a, kw = self._pending_args, self._pending_kwargs
                self._pending_args = None
                self._pending_kwargs = None
                self._last_call_time = time.monotonic()
                return self.callback(*a, **kw)

        return None

    def cancel(self):
        """Отменяет все отложенные вызовы."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            self._pending_args = None
            self._pending_kwargs = None


def create_progress_callback(
    callback: Optional[Callable],
    fps: int = 30
) -> Optional[Callable]:
    """
    Создаёт throttled progress callback.

    Args:
        callback: Исходный callback или None
        fps: Частота обновления

    Returns:
        ThrottledCallback или None
    """
    if callback is None:
        return None
    return ThrottledCallback(callback, fps=fps, guarantee_final=True)
