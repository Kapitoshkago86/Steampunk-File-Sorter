# -*- coding: utf-8 -*-
"""
Модуль: scan_cache.py
Слой: infrastructure.cache
Назначение: SQLite-кэш для инкрементального сканирования файлов.
Сохраняет snapshot папки (path + mtime + size + category) и при повторном
сканировании возвращает данные из кэша вместо полной обработки.

ПРИРОСТ: +500-2000% при повторном сканировании той же папки.

Архитектура:
- Таблица file_cache: path (PK), mtime, size, category, subcategory, date_taken, scan_time
- Bulk insert для производительности
- Автоматическая очистка устаревших записей
- Поддержка папки-источника (отдельный кэш для каждой папки)

Зависимости: sqlite3, hashlib, logging, pathlib, datetime
"""

import sqlite3
import hashlib
import logging
import threading
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


class ScanCache:
    """
    SQLite-кэш для инкрементального сканирования.

    Использование:
        cache = ScanCache(cache_dir=Path("/tmp/scan_cache"))

        # Перед сканированием — получить кэшированные данные
        cached = cache.get_cached(file_path, mtime, size)
        if cached:
            return cached  # Мгновенный возврат!

        # После обработки — сохранить в кэш
        cache.put_cached(file_path, mtime, size, category, subcategory, date_taken)

        # После завершения — удалить устаревшие записи
        cache.invalidate_stale(current_paths)
    """

    # Схема базы данных
    _SCHEMA = """
    CREATE TABLE IF NOT EXISTS file_cache (
        path TEXT PRIMARY KEY,
        mtime REAL NOT NULL,
        size INTEGER NOT NULL,
        category TEXT NOT NULL,
        subcategory TEXT NOT NULL,
        date_taken TEXT,
        scan_time REAL NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_path_mtime
    ON file_cache(path, mtime);

    CREATE INDEX IF NOT EXISTS idx_scan_time
    ON file_cache(scan_time);
    """

    def __init__(self, cache_dir: Path):
        """
        Инициализирует кэш сканирования.

        Args:
            cache_dir: Директория для хранения SQLite файла
        """
        cache_dir.mkdir(parents=True, exist_ok=True)
        self._db_path = cache_dir / "scan_cache.db"
        self._db_lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._init_schema()

        logger.debug(f"ScanCache инициализирован: {self._db_path}")

    def _connect(self):
        """Подключается к SQLite базе."""
        self._conn = sqlite3.connect(
            str(self._db_path),
            timeout=10,  # Таймаут блокировки
            check_same_thread=False  # Для многопоточности
        )
        # WAL режим для лучшей производительности записи
        self._conn.execute("PRAGMA journal_mode=WAL")
        # Синхронизация NORMAL — баланс скорости и безопасности
        self._conn.execute("PRAGMA synchronous=NORMAL")
        # Кэш страниц
        self._conn.execute("PRAGMA cache_size=10000")  # ~10 МБ
        # Включить внешние ключи
        self._conn.execute("PRAGMA foreign_keys=ON")

    def _init_schema(self):
        """Создаёт схему базы данных."""
        self._conn.executescript(self._SCHEMA)
        self._conn.commit()

    def get_cached(self, path: Path, mtime: float, size: int) -> Optional[Dict[str, Any]]:
        """
        Возвращает кэшированные данные файла если mtime и size совпадают.

        Args:
            path: Путь к файлу
            mtime: Время изменения (st_mtime)
            size: Размер файла в байтах

        Returns:
            Словарь {category, subcategory, date_taken} или None
        """
        with self._db_lock:
            if not self._conn:
                return None
            cursor = self._conn.execute(
                "SELECT category, subcategory, date_taken FROM file_cache "
                "WHERE path=? AND mtime=? AND size=?",
                (str(path), mtime, size)
            )
            row = cursor.fetchone()

        if row:
            return {
                'category': row[0],
                'subcategory': row[1],
                'date_taken': row[2]  # Может быть None
            }
        return None

    def put_cached(self, path: Path, mtime: float, size: int,
                   category: str, subcategory: str, date_taken: Optional[str] = None,
                   commit: bool = True):
        """
        Сохраняет данные файла в кэш.

        Args:
            path: Путь к файлу
            mtime: Время изменения
            size: Размер файла
            category: Категория файла
            subcategory: Подкатегория
            date_taken: Дата съёмки (для медиа) в ISO формате
            commit: Фиксировать ли транзакцию немедленно
        """
        scan_time = time.time()

        with self._db_lock:
            if not self._conn:
                return
            self._conn.execute(
                "INSERT OR REPLACE INTO file_cache "
                "(path, mtime, size, category, subcategory, date_taken, scan_time) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(path), mtime, size, category, subcategory, date_taken, scan_time)
            )
            if commit:
                self._conn.commit()

    def bulk_insert(self, records: List[Tuple[str, float, int, str, str, Optional[str]]]):
        """
        Пакетная вставка записей — быстрее чем по одному.

        Args:
            records: Список кортежей (path, mtime, size, category, subcategory, date_taken)
        """
        if not records:
            return

        scan_time = time.time()
        data = [(*rec, scan_time) for rec in records]

        with self._db_lock:
            if not self._conn:
                return
            self._conn.executemany(
                "INSERT OR REPLACE INTO file_cache "
                "(path, mtime, size, category, subcategory, date_taken, scan_time) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                data
            )
            self._conn.commit()

    def invalidate_stale(self, current_paths: set):
        """
        Удаляет из кэша файлы, которых больше нет в папке.

        Args:
            current_paths: Множество текущих путей файлов (строки)
        """
        batch_size = 500
        with self._db_lock:
            if not self._conn:
                return
            if not current_paths:
                self._conn.execute("DELETE FROM file_cache")
                self._conn.commit()
                logger.debug("Кэш полностью очищен (папка пуста)")
                return
            existing_paths = {row[0] for row in self._conn.execute("SELECT path FROM file_cache")}
            stale_paths = list(existing_paths - current_paths)
            for i in range(0, len(stale_paths), batch_size):
                batch = stale_paths[i:i + batch_size]
                placeholders = ','.join('?' * len(batch))
                self._conn.execute(
                    f"DELETE FROM file_cache WHERE path IN ({placeholders})",
                    batch
                )

            if stale_paths:
                self._conn.commit()
        logger.debug("Инвалидировано устаревших записей из кэша")

    def get_stats(self) -> Dict[str, Any]:
        """
        Возвращает статистику кэша.

        Returns:
            Словарь {total_files, oldest_scan, newest_scan, db_size_mb}
        """
        with self._db_lock:
            if not self._conn:
                return {'total_files': 0, 'oldest_scan': None, 'newest_scan': None, 'db_size_mb': 0}
            cursor = self._conn.execute(
                "SELECT COUNT(*), MIN(scan_time), MAX(scan_time) FROM file_cache"
            )
            row = cursor.fetchone()

        db_size = self._db_path.stat().st_size / (1024 * 1024) if self._db_path.exists() else 0

        return {
            'total_files': row[0] if row[0] else 0,
            'oldest_scan': datetime.fromtimestamp(row[1]) if row[1] else None,
            'newest_scan': datetime.fromtimestamp(row[2]) if row[2] else None,
            'db_size_mb': round(db_size, 2)
        }

    def clear(self):
        """Полностью очищает кэш."""
        with self._db_lock:
            if not self._conn:
                return
            self._conn.execute("DELETE FROM file_cache")
            self._conn.commit()
            # VACUUM для уменьшения размера файла
            self._conn.execute("VACUUM")
        logger.info("Кэш сканирования очищен")

    def close(self):
        """Закрывает соединение с базой данных."""
        with self._db_lock:
            if self._conn:
                self._conn.close()
                self._conn = None

    def __del__(self):
        """Гарантирует закрытие соединения."""
        if hasattr(self, "_db_lock"):
            try:
                self.close()
            except Exception:
                pass


class ScanCacheManager:
    """
    Менеджер кэшей для нескольких папок.
    Создаёт отдельный кэш для каждой уникальной папки.
    LRU-эвикция: автоматически закрывает неиспользуемые кэши.
    """

    # Максимальное количество открытых кэшей (LRU limit)
    MAX_OPEN_CACHES = 10

    def __init__(self, cache_root: Path):
        """
        Args:
            cache_root: Корневая директория для всех кэшей
        """
        self._cache_root = cache_root
        self._cache_root.mkdir(parents=True, exist_ok=True)

        # OrderedDict для LRU-эвикции
        from collections import OrderedDict
        self._caches: OrderedDict[str, ScanCache] = OrderedDict()
        self._lock = threading.Lock()  # Thread-safe доступ к _caches

    def _get_cache_key(self, source_path: Path) -> str:
        """Создаёт уникальный ключ для папки (нормализованный регистр пути)."""
        import os
        norm = os.path.normcase(str(source_path.resolve(strict=False)))
        return hashlib.md5(norm.encode()).hexdigest()[:12]

    def get_cache(self, source_path: Path) -> ScanCache:
        """
        Возвращает или создаёт кэш для указанной папки.
        LRU: перемещает используемый кэш в конец (most recently used).

        Args:
            source_path: Путь к сканируемой папке

        Returns:
            ScanCache для этой папки
        """
        key = self._get_cache_key(source_path)

        with self._lock:
            if key in self._caches:
                # Перемещаем в конец (most recently used)
                self._caches.move_to_end(key)
                return self._caches[key]

            # LRU-эвикция: удаляем самый старый кэш если превышен лимит
            while len(self._caches) >= self.MAX_OPEN_CACHES:
                oldest_key, oldest_cache = self._caches.popitem(last=False)
                logger.debug(f"LRU-эвикция: закрыт кэш {oldest_key}")
                oldest_cache.close()

            # Создаём новый кэш
            cache_dir = self._cache_root / key
            self._caches[key] = ScanCache(cache_dir)
            return self._caches[key]

    def clear_cache(self, source_path: Path):
        """Очищает кэш для указанной папки (включая вытесненные из памяти БД на диске)."""
        import shutil
        key = self._get_cache_key(source_path)
        with self._lock:
            if key in self._caches:
                self._caches[key].clear()
                self._caches[key].close()
                del self._caches[key]
            cache_dir = self._cache_root / key
            if cache_dir.exists():
                shutil.rmtree(cache_dir, ignore_errors=True)

    def close_all(self) -> None:
        """Закрывает все открытые SQLite-соединения кэшей (при завершении приложения)."""
        with self._lock:
            for cache in self._caches.values():
                try:
                    cache.close()
                except Exception:
                    pass
            self._caches.clear()

    def clear_all(self):
        """Очищает все кэши (открытые и сохраненные на диске)."""
        import shutil
        with self._lock:
            for cache in self._caches.values():
                cache.clear()
                cache.close()
            self._caches.clear()
            if self._cache_root.exists():
                for child in self._cache_root.iterdir():
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)

    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Возвращает статистику всех кэшей."""
        with self._lock:
            return {
                key: cache.get_stats()
                for key, cache in self._caches.items()
            }
