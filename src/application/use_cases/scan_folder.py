# -*- coding: utf-8 -*-
"""
Модуль: scan_folder.py
Слой: application.use_cases
Назначение: Use case для рекурсивного сканирования папки с многопоточной оптимизацией.

Версия 13.3 — ФИНАЛЬНАЯ ОПТИМИЗАЦИЯ
- Полная потокобезопасность при отмене
- Гарантированное освобождение ресурсов executor
- Устойчивость к повреждённым метаданным файлов
- Эффективная работа с памятью при больших директориях
"""
import os
import time
import threading
import concurrent.futures
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Dict, Tuple, Any, Iterator
import logging
from src.domain.entities.file_item import FileItem
from src.domain.services.categorizer import Categorizer, reset_debug_stats, save_debug_stats
from src.domain.interfaces.metadata_reader import MetadataReader
from src.domain.interfaces.file_operations import FileOperations
from src.domain.interfaces.scan_cache import ScanCacheManagerProtocol
from src.domain.interfaces.disk_detector import DiskDetectorProtocol
from src.shared.constants.categories import CATEGORY_OTHER, MEDIA_CATEGORIES
from src.shared.exceptions.error_codes import DomainError, ErrorCode

logger = logging.getLogger(__name__)

# ── Константы ───────────────────────────────────────────────────────
PROGRESS_INTERVAL_TIME_MS = 200    # Обновлять прогресс не чаще 200 мс
MIN_FILES_FOR_MULTITHREAD = 100    # Минимум файлов для многопоточности

# Папки, которые всегда пропускаются при обходе
SKIP_DIRS = frozenset({
    '.git', '.svn', '.hg', 'node_modules', '__pycache__',
    '.cache', '.trash', '$RECYCLE.BIN', 'System Volume Information',
    'Windows', 'Program Files', 'Program Files (x86)',
    '_BACKUP', '_BACKUP_DUPES',
})

# Служебные файлы ОС, которые всегда пропускаются
SKIP_FILES = frozenset({'.DS_Store', 'Thumbs.db'})


class ScanFolderUseCase:
    """
    Сканирование папки с многопоточной обработкой.

    Фазы:
      1. Обход дерева через os.scandir (1 поток)
      2. Параллельная категоризация + извлечение метаданных (N потоков)
    """

    def __init__(self, categorizer: Categorizer, metadata_reader: MetadataReader,
                 file_ops: FileOperations, settings: Dict[str, Any],
                 cache_manager: Optional[ScanCacheManagerProtocol] = None,
                 disk_detector: Optional[DiskDetectorProtocol] = None):
        self.categorizer = categorizer
        self.metadata_reader = metadata_reader
        self.file_ops = file_ops
        self.settings = settings
        self._cancelled = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stats_lock = threading.Lock()
        self._executor_lock = threading.Lock()   # для защиты _shutting_down
        self._stats = {'files_skipped': 0}
        self._category_stats = {}
        self._executor: Optional[concurrent.futures.ThreadPoolExecutor] = None
        self._total_size_accumulator = 0
        self._shutting_down = False

        self._cache_manager = cache_manager
        self._disk_detector = disk_detector
        self._excluded_exts_cache: frozenset = self._parse_excluded_extensions()

    def _parse_excluded_extensions(self) -> frozenset:
        excluded = self.settings.get("excluded_extensions", "")
        if isinstance(excluded, str):
            return frozenset(e.strip().lower().lstrip('.') for e in excluded.split() if e.strip())
        if isinstance(excluded, (list, set, tuple, frozenset)):
            return frozenset(str(e).strip().lower().lstrip('.') for e in excluded if str(e).strip())
        return frozenset()

    # ------------------------------------------------------------------
    # Обход файловой системы
    # ------------------------------------------------------------------
    def _walk_scandir(self, source_path: Path, max_depth: int = 0) -> Iterator[Tuple[Path, List[os.DirEntry], List[os.DirEntry]]]:
        """Рекурсивный обход через os.scandir — DirEntry даёт stat() бесплатно."""
        stack: List[Tuple[Path, int]] = [(source_path, 0)]
        while stack and not self._cancelled:
            dir_path, depth = stack.pop()
            if max_depth > 0 and depth >= max_depth:
                continue
            try:
                with os.scandir(str(dir_path)) as it:
                    entries = list(it)
            except PermissionError:
                continue
            except OSError as e:
                logger.debug(f"Не удалось сканировать {dir_path}: {e}")
                continue

            skip_dot_dirs = bool(self.settings.get("skip_system_files", False))
            dir_entries, file_entries = [], []
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name in SKIP_DIRS or (skip_dot_dirs and entry.name.startswith('.')):
                            continue
                        dir_entries.append(entry)
                    elif entry.is_file(follow_symlinks=False):
                        file_entries.append(entry)
                except OSError:
                    continue

            for d in reversed(dir_entries):
                stack.append((Path(d.path), depth + 1))
            yield dir_path, dir_entries, file_entries

    # ------------------------------------------------------------------
    # Фильтрация одного файла
    # ------------------------------------------------------------------
    def _should_skip_file(self, entry: os.DirEntry) -> bool:
        """Проверяет, нужно ли пропустить файл по настройкам."""
        if entry.name in SKIP_FILES:
            return True

        # Исключённые расширения
        if self._excluded_exts_cache:
            dot = entry.name.rfind('.')
            if dot > 0 and entry.name[dot+1:].lower() in self._excluded_exts_cache:
                return True

        # Системные / скрытые
        if self.settings.get("skip_system_files", False):
            if entry.name.startswith('.'):
                return True
            if os.name == 'nt':
                try:
                    st = entry.stat(follow_symlinks=False)
                    if hasattr(st, 'st_file_attributes'):
                        if st.st_file_attributes & 2 or st.st_file_attributes & 4:
                            return True
                except OSError:
                    pass

        # Максимальный размер
        max_mb = self.settings.get("max_file_size_mb", 0)
        if max_mb > 0:
            try:
                if entry.stat(follow_symlinks=False).st_size > max_mb * 1024 * 1024:
                    return True
            except OSError:
                return True
        return False

    # ------------------------------------------------------------------
    # Обработка одного файла (вызывается в потоках)
    # ------------------------------------------------------------------
    def _process_single_file(self, entry: os.DirEntry, base_dir: Path,
                             use_cache: bool = True,
                             cache_records: Optional[List[Tuple[str, float, int, str, str, Optional[str]]]] = None,
                             cache_lock: Optional[threading.Lock] = None) -> Optional[FileItem]:
        if self._cancelled:
            return None
        self._wait_if_paused()
        if self._cancelled:
            return None

        file_path = Path(entry.path)
        try:
            st = entry.stat(follow_symlinks=False)
        except OSError:
            return None

        mtime, size = st.st_mtime, st.st_size

        # Попытка взять из кэша
        if use_cache and self._cache_manager is not None:
            cache = self._cache_manager.get_cache(base_dir)
            cached = cache.get_cached(file_path, mtime, size)
            if cached:
                item = FileItem.from_path_with_stat(file_path, st, base_dir)
                object.__setattr__(item, 'category', cached['category'])
                object.__setattr__(item, 'subcategory', cached['subcategory'])
                raw_dt = cached.get('date_taken')
                if raw_dt:
                    if isinstance(raw_dt, str):
                        try:
                            raw_dt = datetime.fromisoformat(raw_dt)
                        except ValueError:
                            raw_dt = None
                    object.__setattr__(item, 'date_taken', raw_dt)
                return item

        # Полная обработка
        item = FileItem.from_path_with_stat(file_path, st, base_dir)
        cat, sub = self.categorizer.categorize(item)
        object.__setattr__(item, 'category', cat)
        object.__setattr__(item, 'subcategory', sub)

        if cat in MEDIA_CATEGORIES:
            try:
                date_taken = self.metadata_reader.read_date_taken(file_path)
                object.__setattr__(item, 'date_taken', date_taken)
            except Exception:
                logger.debug(f"Ошибка чтения EXIF: {file_path}", exc_info=True)
                object.__setattr__(item, 'error', 'EXIF read error')
                object.__setattr__(item, 'date_taken', None)

        # Буферизуем запись в кэш для пакетной вставки (или пишем сразу, если буфер не передан)
        if use_cache and self._cache_manager is not None:
            dt_iso = item.date_taken.isoformat() if isinstance(item.date_taken, datetime) else None
            if cache_records is not None and cache_lock is not None:
                with cache_lock:
                    cache_records.append((str(file_path), mtime, size, cat, sub, dt_iso))
            else:
                cache = self._cache_manager.get_cache(base_dir)
                cache.put_cached(file_path, mtime, size, cat, sub, dt_iso)
        return item

    # ------------------------------------------------------------------
    # Сбор всех файлов (фаза 1)
    # ------------------------------------------------------------------
    def _collect_all_files(self, source_path: Path, max_depth: int) -> List[os.DirEntry]:
        all_files: List[os.DirEntry] = []
        for _, _, file_entries in self._walk_scandir(source_path, max_depth):
            self._wait_if_paused()
            if self._cancelled:
                raise DomainError(ErrorCode.OPERATION_CANCELLED, "Сканирование отменено")
            for entry in file_entries:
                if self._should_skip_file(entry):
                    with self._stats_lock:
                        self._stats['files_skipped'] += 1
                    continue
                all_files.append(entry)
        return all_files

    # ------------------------------------------------------------------
    # Главный метод
    # ------------------------------------------------------------------
    def execute(self, source_path: Path,
                progress_callback: Optional[Callable[[int, int, str, str], None]] = None) -> List[FileItem]:
        reset_debug_stats()
        self._cancelled = False
        self._shutting_down = False
        self._pause_event.set()
        with self._stats_lock:
            self._stats = {'files_skipped': 0}
            self._category_stats = {}
        self._total_size_accumulator = 0
        self._excluded_exts_cache = self._parse_excluded_extensions()

        max_depth = self.settings.get("max_scan_depth", 0)
        use_cache = (
            self.settings.get("enable_cache", self.settings.get("use_incremental_scan", True))
            and self._cache_manager is not None
        )

        logger.debug(f"Сканирование: {source_path}, кэш={'вкл' if use_cache else 'выкл'}")

        if progress_callback:
            progress_callback(0, 0, "Сканирование файлов", "Обнаружение...")

        # Фаза 1 – сбор путей
        try:
            all_files = self._collect_all_files(source_path, max_depth)
        except DomainError:
            return []

        total_files = len(all_files)
        logger.debug(f"Обнаружено {total_files} файлов")

        # Инвалидация кэша (ЭТАП 3)
        if use_cache:
            current_paths = {str(Path(e.path)) for e in all_files}
            cache = self._cache_manager.get_cache(source_path)
            cache.invalidate_stale(current_paths)

        if progress_callback:
            progress_callback(0, total_files, "Сканирование файлов", f"Обработка {total_files} файлов...")

        if total_files == 0:
            if progress_callback:
                progress_callback(0, 0, "Сканирование файлов", "Файлы не найдены")
            return []

        items: List[FileItem] = []
        processed = 0
        pending_cache: List[Tuple[str, float, int, str, str, Optional[str]]] = []
        cache_lock = threading.Lock()
        last_progress_emit = time.monotonic()
        emit_interval = PROGRESS_INTERVAL_TIME_MS / 1000.0

        # Настройка числа потоков (при авто=0 учитываем тип диска, если доступен DiskDetector)
        cpu_count = os.cpu_count() or 4
        thread_count = self.settings.get("thread_count", 0)
        if thread_count > 0:
            max_workers = min(thread_count, 16)
        elif self._disk_detector is not None:
            try:
                profile = self._disk_detector.get_performance_profile(source_path)
                max_workers = max(2, min(int(profile.scan_threads), 16))
            except Exception:
                max_workers = max(2, min(int(cpu_count * 0.75), 16))
        else:
            max_workers = max(2, min(int(cpu_count * 0.75), 16))
        use_multithread = total_files >= MIN_FILES_FOR_MULTITHREAD
        logger.info(f"Обработка: {'многопоточная' if use_multithread else 'однопоточная'}, "
                    f"потоков={max_workers}")

        # Фаза 2 – обработка
        if use_multithread:
            self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
            futures = {}   # Future -> entry
            try:
                # Отправка задач
                for entry in all_files:
                    if self._cancelled:
                        break
                    fut = self._executor.submit(
                        self._process_single_file, entry, source_path, use_cache, pending_cache, cache_lock
                    )
                    futures[fut] = entry

                # Сбор результатов
                for fut in concurrent.futures.as_completed(futures):
                    if self._cancelled:
                        self._shutdown_executor_graceful(wait=False)
                        break
                    entry = futures.pop(fut, None)   # сразу освобождаем память
                    if entry is None:
                        continue
                    try:
                        item = fut.result(timeout=30)
                        if item is not None:
                            items.append(item)
                            self._total_size_accumulator += item.size
                            with self._stats_lock:
                                cat = item.category
                                if cat not in self._category_stats:
                                    self._category_stats[cat] = [0, 0]
                                self._category_stats[cat][0] += 1
                                self._category_stats[cat][1] += item.size
                    except concurrent.futures.TimeoutError:
                        logger.warning(f"Таймаут: {entry.name}")
                    except Exception:
                        logger.debug(f"Ошибка: {entry.name}", exc_info=True)
                        continue

                    processed += 1
                    now = time.monotonic()
                    if progress_callback and (now - last_progress_emit >= emit_interval or processed == total_files):
                        last_progress_emit = now
                        progress_callback(processed, total_files, "Сканирование файлов", str(entry.path))

            finally:
                self._shutdown_executor_graceful(wait=True)
                futures.clear()
        else:
            # Однопоточный режим
            for entry in all_files:
                if self._cancelled:
                    break
                item = self._process_single_file(entry, source_path, use_cache, pending_cache, cache_lock)
                processed += 1
                if item is not None:
                    items.append(item)
                    self._total_size_accumulator += item.size
                    with self._stats_lock:
                        cat = item.category
                        if cat not in self._category_stats:
                            self._category_stats[cat] = [0, 0]
                        self._category_stats[cat][0] += 1
                        self._category_stats[cat][1] += item.size

                now = time.monotonic()
                if progress_callback and (now - last_progress_emit >= emit_interval or processed == total_files):
                    last_progress_emit = now
                    progress_callback(processed, total_files, "Сканирование файлов", str(entry.path))

        if use_cache and self._cache_manager is not None and pending_cache:
            try:
                self._cache_manager.get_cache(source_path).bulk_insert(pending_cache)
            except Exception as e:
                logger.warning(f"Ошибка пакетной записи в кэш: {e}")

        if progress_callback:
            progress_callback(processed, total_files, "Сканирование файлов", "")

        try:
            save_debug_stats()
        except Exception as e:
            logger.debug(f"save_debug_stats failed: {e}")

        skipped_by_filter = self._stats.get('files_skipped', 0)
        other_count = self._category_stats.get(CATEGORY_OTHER, [0, 0])[0]
        if skipped_by_filter > 0:
            logger.info(f"Пропущено по фильтрам и исключениям: {skipped_by_filter} файлов")
        if other_count > 0:
            logger.info(f"Обнаружено редких/неизвестных форматов (категория «Прочее»): {other_count} файлов")
        logger.info(f"Сканирование завершено: {processed} файлов обработано")
        return items

    def _wait_if_paused(self):
        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.1)

    def _shutdown_executor_graceful(self, wait: bool = True):
        """Потокобезопасное завершение пула (без удержания лока во время ожидания)."""
        with self._executor_lock:
            if self._executor is None or (self._shutting_down and not wait):
                return
            self._shutting_down = True
            executor = self._executor
            if wait:
                self._executor = None
        try:
            executor.shutdown(wait=wait, cancel_futures=self._cancelled or not wait)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Управление
    # ------------------------------------------------------------------
    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def cancel(self):
        self._cancelled = True
        self._pause_event.set()
        self._shutdown_executor_graceful(wait=False)

    def get_current_category_stats(self) -> Dict[str, Tuple[int, int]]:
        with self._stats_lock:
            return {cat: (vals[0], vals[1]) for cat, vals in self._category_stats.items()}

    def update_settings(self, new_settings: Dict[str, Any]):
        self.settings.update(new_settings)
        self._excluded_exts_cache = self._parse_excluded_extensions()
        if hasattr(self.categorizer, "update_settings"):
            self.categorizer.update_settings(new_settings)
