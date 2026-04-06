"""
Модуль: sort_folder.py
Слой: application.use_cases
Назначение: Use case для сортировки файлов по категориям и датам. Перемещает файлы в целевые папки,
           поддерживает многопоточность, паузу, отмену, создание резервных копий и сохранение статистики.
           ТРАНЗАКЦИОННОСТЬ: При ошибке происходит откат (файлы возвращаются обратно).
Зависимости: domain.entities, domain.interfaces.file_processors, domain.interfaces.file_operations,
           threading, concurrent.futures, logging, shutil
"""

import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional, Callable, Dict, Any, Tuple
import logging
import time
from src.domain.entities.file_item import FileItem
from src.domain.interfaces.file_processors import GenericProcessor, MediaProcessor
from src.domain.interfaces.file_operations import FileOperations
from src.shared.constants.categories import MEDIA_CATEGORIES
from src.application.dtos.sort_result import SortResult
from src.shared.exceptions.error_codes import DomainError, ErrorCode

logger = logging.getLogger(__name__)

class SortFolderUseCase:
    def __init__(self, media_processor: MediaProcessor, generic_processor: GenericProcessor,
                 file_ops: FileOperations, settings: Dict[str, Any]):
        self.media_processor = media_processor
        self.generic_processor = generic_processor
        self.file_ops = file_ops
        self.settings = settings
        self._cancelled = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stats_lock = threading.Lock()
        self._stats = {'files_moved': 0, 'files_skipped': 0, 'errors': 0}
        self._executor = None

        # Для транзакционности: храним пары (source, dest) для отката
        # КРИТ-2: Thread-safe доступ через отдельный lock
        self._moved_files_lock = threading.Lock()
        self._moved_files: List[Tuple[Path, Path]] = []
        self._backup_dir: Optional[Path] = None

        # Аккумулятор для общего размера (КРИТ-3: замена O(N²) sum())
        self._total_size_accumulator: int = 0

    def _create_backup_dir(self, dest_root: Path) -> Path:
        """Создаёт директорию для резервных копий."""
        backup_dir = dest_root / "_BACKUP"
        backup_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Директория резервных копий создана: {backup_dir}")
        return backup_dir

    def _backup_file(self, source: Path) -> Optional[Path]:
        """Создаёт резервную копию файла."""
        if not self._backup_dir:
            return None
        try:
            backup_path = self._backup_dir / f"{source.stem}_{source.name}_{source.stat().st_mtime_ns}{source.suffix}"
            shutil.copy2(source, backup_path)
            logger.debug(f"Резервная копия создана: {source} -> {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Ошибка создания резервной копии {source}: {e}")
            return None

    def _rollback_moved_files(self) -> int:
        """Возвращает перемещённые файлы обратно при ошибке. Thread-safe."""
        rolled_back = 0
        with self._moved_files_lock:
            files_to_rollback = list(self._moved_files)

        logger.warning(f"Откат {len(files_to_rollback)} перемещённых файлов...")
        for dest_path, source_path in reversed(files_to_rollback):
            try:
                if dest_path.exists():
                    source_path.parent.mkdir(parents=True, exist_ok=True)
                    self.file_ops.atomic_move(dest_path, source_path, base_dir=source_path.parent.parent)
                    rolled_back += 1
                    logger.debug(f"Откат: {dest_path} -> {source_path}")
            except Exception as e:
                logger.error(f"Ошибка отката {dest_path} -> {source_path}: {e}")
        return rolled_back

    def _record_moved_file(self, source: Path, dest: Path):
        """
        Записывает перемещённый файл для возможного отката. Thread-safe.
        КРИТ-2: Вызывается из потоков ThreadPoolExecutor.
        """
        with self._moved_files_lock:
            self._moved_files.append((source, dest))

    def execute(self, files: List[FileItem], dest_root: Path,
                progress_callback: Optional[Callable[[int, int, str, str], None]] = None) -> SortResult:
        self._cancelled = False
        self._pause_event.set()
        with self._stats_lock:
            self._stats = {'files_moved': 0, 'files_skipped': 0, 'errors': 0}

        # Thread-safe очистка
        with self._moved_files_lock:
            self._moved_files.clear()

        # Сброс аккумулятора (КРИТ-3)
        self._total_size_accumulator = 0

        # Создаём директорию резервных копий, если включено
        if self.settings.get("backup_before_processing", False):
            self._backup_dir = self._create_backup_dir(dest_root)

        total = len(files)
        processed = 0
        use_threads = self.settings.get("thread_count", 1) > 1 and len(files) > 100
        error_occurred = False

        if use_threads:
            self._executor = ThreadPoolExecutor(max_workers=self.settings.get("thread_count", 2))
            futures = []
        else:
            self._executor = None

        def safe_stats_update(key: str, value: int = 1):
            with self._stats_lock:
                self._stats[key] += value

        for file_item in files:
            if self._cancelled:
                logger.debug("Сортировка отменена, прекращаем добавление новых задач")
                break
            self._wait_if_paused()

            if not file_item.path.exists():
                logger.debug(f"Файл {file_item.path} не существует, пропускаем")
                safe_stats_update('files_skipped')
                processed += 1
                continue

            # Создаём резервную копию, если включено
            if self._backup_dir:
                self._backup_file(file_item.path)

            if use_threads:
                if file_item.category in MEDIA_CATEGORIES:
                    future = self._executor.submit(self._move_media_file, file_item, dest_root)
                else:
                    future = self._executor.submit(
                        self._move_generic_file, file_item, dest_root,
                        file_item.category, file_item.subcategory
                    )
                futures.append(future)
            else:
                try:
                    if file_item.category in MEDIA_CATEGORIES:
                        move_result = self._move_media_file(file_item, dest_root)
                    else:
                        move_result = self._move_generic_file(
                            file_item, dest_root, file_item.category, file_item.subcategory
                        )
                    if move_result:
                        source_path, dest_path = move_result
                        # КРИТ-2: Thread-safe запись для отката
                        self._record_moved_file(source_path, dest_path)
                        # КРИТ-3: Аккумулятор вместо sum()
                        self._total_size_accumulator += source_path.stat().st_size
                        safe_stats_update('files_moved')
                    else:
                        safe_stats_update('files_skipped')
                except Exception as e:
                    error_occurred = True
                    self._handle_move_error(file_item, e)
                    safe_stats_update('errors')
                    # При ошибке — откат
                    if self.settings.get("rollback_on_error", True):
                        logger.warning("Ошибка при сортировке, выполняется откат...")
                        rolled_back = self._rollback_moved_files()
                        safe_stats_update('errors')  # дополнительная запись
                        result = SortResult()
                        with self._stats_lock:
                            result.files_moved = self._stats['files_moved'] - rolled_back
                            result.files_skipped = self._stats['files_skipped']
                            result.errors_count = self._stats['errors']
                            result.rolled_back = rolled_back
                        return result

            processed += 1
            if progress_callback and total > 0:
                progress_callback(processed, total, "Сортировка файлов", str(file_item.path))

        if use_threads and self._executor:
            logger.debug("Ожидание завершения задач в executor'е...")
            # Если операция отменена, даём executor'у небольшой таймаут на завершение
            timeout = 2.0 if self._cancelled else None
            for future in as_completed(futures, timeout=timeout):
                if self._cancelled and timeout is not None:
                    # Если таймаут истёк, прерываем ожидание
                    logger.debug("Таймаут ожидания задач при отмене, продолжаем")
                    break
                try:
                    move_result = future.result()  # (source, dest) или None
                    if move_result:
                        # КРИТ-2: Thread-safe запись для отката
                        source_path, dest_path = move_result
                        self._record_moved_file(source_path, dest_path)
                        # КРИТ-3: Аккумулятор размера
                        self._total_size_accumulator += source_path.stat().st_size
                        safe_stats_update('files_moved')
                    else:
                        safe_stats_update('files_skipped')
                except Exception as e:
                    safe_stats_update('errors')
                    logger.error(f"Ошибка в потоке: {e}")
            self._executor.shutdown(wait=False)  # Не ждём завершения уже запущенных задач
            self._executor = None

        result = SortResult()
        with self._stats_lock:
            result.files_moved = self._stats['files_moved']
            result.files_skipped = self._stats['files_skipped']
            result.errors_count = self._stats['errors']
        return result

    def _move_media_file(self, file_item: FileItem, dest_root: Path) -> Optional[Tuple[Path, Path]]:
        """
        Перемещает медиа-файл и возвращает (source, dest) для отката.
        КРИТ-2: Возвращает кортеж для thread-safe записи в _moved_files.
        """
        try:
            dest_path = self.media_processor.get_target_path(file_item, dest_root)
            self.file_ops.atomic_move(file_item.path, dest_path, base_dir=dest_root.parent)
            return (file_item.path, dest_path)
        except Exception as e:
            logger.error(f"Ошибка перемещения медиа {file_item.path}: {e}")
            raise

    def _move_generic_file(self, file_item: FileItem, dest_root: Path,
                           category: str, subcategory: str) -> Optional[Tuple[Path, Path]]:
        """
        Перемещает обычный файл и возвращает (source, dest) для отката.
        КРИТ-2: Возвращает кортеж для thread-safe записи в _moved_files.
        """
        try:
            dest_path = self.generic_processor.get_target_path(file_item, dest_root, category, subcategory)
            self.file_ops.atomic_move(file_item.path, dest_path, base_dir=dest_root.parent)
            return (file_item.path, dest_path)
        except Exception as e:
            logger.error(f"Ошибка перемещения файла {file_item.path}: {e}")
            raise

    def _handle_move_error(self, file_item: FileItem, error: Exception):
        logger.error(f"Ошибка перемещения {file_item.path}: {error}")

    def _wait_if_paused(self):
        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.1)

    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def cancel(self):
        logger.debug("SortFolderUseCase.cancel вызван")
        self._cancelled = True
        self._pause_event.set()
        if self._executor:
            self._executor.shutdown(wait=False, cancel_futures=True)
            logger.debug("Executor shutdown вызван")

    def update_settings(self, new_settings: Dict[str, Any]):
        self.settings.update(new_settings)
        if hasattr(self.media_processor, 'update_settings'):
            self.media_processor.update_settings(new_settings)
        if hasattr(self.generic_processor, 'update_settings'):
            self.generic_processor.update_settings(new_settings)
