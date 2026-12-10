# -*- coding: utf-8 -*-
"""
Модуль: src/infrastructure/logging/__init__.py
Назначение: Центральная настройка системы логирования.

Настраивает loguru:
  - Запись в файл с ротацией (10 МБ, хранение 30 дней)
  - Перехват стандартного logging через InterceptHandler
  - Кастомный sink для отправки логов в GUI (через pyqtSignal)
  - Форматирование с временем, модулем, функцией, строкой

Использование:
    from src.infrastructure.logging import setup_logging, gui_log_signal
    setup_logging()
    setup_gui_log_sink(gui_log_signal)
"""
import sys
import logging
from pathlib import Path
from typing import Optional

from loguru import logger

# ──────────────────────────────────────────────────────────────
# Перехватчик стандартного logging → loguru
# ──────────────────────────────────────────────────────────────
class InterceptHandler(logging.Handler):
    """Перенаправляет все сообщения стандартного logging в loguru."""

    def emit(self, record):
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


# ──────────────────────────────────────────────────────────────
# Конфигурация путей
# ──────────────────────────────────────────────────────────────
def _get_log_dir() -> Path:
    """Возвращает директорию для логов (создаёт при необходимости)."""
    from src.shared.utils.path_utils import get_app_data_dir
    base = get_app_data_dir(Path(__file__).resolve().parent.parent.parent.parent)
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


# ──────────────────────────────────────────────────────────────
# Основная настройка
# ──────────────────────────────────────────────────────────────
def setup_logging(
    log_dir: Optional[Path] = None,
    level: str = "DEBUG",
    rotation_mb: int = 10,
    retention_days: int = 30,
    stderr_level: str = "WARNING",
) -> None:
    """
    Настраивает систему логирования.

    Args:
        log_dir: Директория для файлов логов
        level: Минимальный уровень для записи в файл
        rotation_mb: Размер файла для ротации (МБ)
        retention_days: Сколько дней хранить логи
        stderr_level: Минимальный уровень для вывода в stderr
    """
    if log_dir is None:
        log_dir = _get_log_dir()

    log_file = log_dir / "app_{time:YYYY-MM-DD}.log"

    # Удаляем стандартный handler loguru (stderr)
    logger.remove()

    # ── Файловый handler с ротацией ──
    logger.add(
        str(log_file),
        rotation=f"{rotation_mb} MB",
        retention=f"{retention_days} days",
        compression="zip",
        level=level,
        format="{time:HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        encoding="utf-8",
        enqueue=True,  # Потокобезопасная очередь
    )

    # ── Stderr handler (только при наличии консоли, защита от pythonw.exe / --noconsole) ──
    if sys.stderr is not None:
        logger.add(
            sys.stderr,
            level=stderr_level,
            format="{time:HH:mm:ss} | {level: <8} | {message}",
            colorize=True,
        )

    # ── Перехват стандартного logging ──
    logging.basicConfig(
        handlers=[InterceptHandler()],
        level=0,
        force=True,
    )

    # Ограничиваем уровень сторонних библиотек (чтобы не засоряли лог)
    _NOISY_LIBS = [
        "PIL", "urllib3", "charset_normalizer", "requests",
        "PyQt6", "pyqtgraph", "fontTools",
    ]
    for lib_name in _NOISY_LIBS:
        lib_logger = logging.getLogger(lib_name)
        if lib_logger.level < logging.WARNING:
            lib_logger.setLevel(logging.WARNING)

    logger.debug(f"Логирование настроено. Файл: {log_file}")
