# -*- coding: utf-8 -*-
"""
Модуль: ui_timing.py
Слой: shared.constants
Назначение: Централизованные константы для троттлинга UI-обновлений.
Устраняет рассогласование между разными компонентами.

Все значения в миллисекундах.
"""

# ── Частоты обновления UI ─────────────────────────────────────────
UI_REFRESH_FAST_MS = 200       # Ticker, имя файла, Nixie debounce
UI_REFRESH_MEDIUM_MS = 500     # Статус, stage прогресс
UI_REFRESH_SLOW_MS = 2000      # Категории, статистика

# ── Прогресс сканирования ─────────────────────────────────────────
PROGRESS_INTERVAL_FILES = 50   # Обновлять прогресс каждые N файлов
PROGRESS_INTERVAL_TIME_MS = UI_REFRESH_FAST_MS  # Синхронизировано с Nixie

# ── Nixie-дисплей ─────────────────────────────────────────────────
NIXIE_DEBOUNCE_MS = UI_REFRESH_FAST_MS  # Должен совпадать с PROGRESS_INTERVAL_TIME_MS
NIXIE_FLICKER_INTERVAL_MS = 80  # Частота мерцания ламп

# ── Анимации ──────────────────────────────────────────────────────
ANIMATION_FPS = 30             # Частота анимаций (паровоз, шестерни)
ANIMATION_FRAME_MS = 1000 // ANIMATION_FPS  # ~33 мс

# ── Таймауты ──────────────────────────────────────────────────────
THREAD_CANCEL_TIMEOUT_MS = 10000  # Таймаут отмены потока
FILE_OPERATION_TIMEOUT_S = 30     # Таймаут операции с файлом
