"""
Модуль: sort_folder.py
Слой: application.use_cases
Назначение: Use case для сортировки файлов по категориям и датам. Перемещает файлы в целевые папки,
           поддерживает многопоточность, паузу, отмену и сохранение статистики.
Зависимости: domain.entities, domain.interfaces.file_processors, domain.interfaces.file_operations,
           threading, concurrent.futures, logging
"""

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from pathlib import Path
from typing import List, Optional, Callable, Dict, Any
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

    def execute(self, files: List[FileItem], dest_root: Path,
                progress_callback: Optional[Callable[[int, int, str, str], None]] = None) -> SortResult:
        self._cancelled = False
        self._pause_event.set()
        with self._stats_lock:
            self._stats = {'files_moved': 0, 'files_skipped': 0, 'errors': 0}

        total = len(files)
        processed = 0
        use_threads = self.settings.get("thread_count", 1) > 1 and len(files) > 100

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
                        dest_path = self._move_media_file(file_item, dest_root)
                    else:
                        dest_path = self._move_generic_file(
                            file_item, dest_root, file_item.category, file_item.subcategory
                        )
                    if dest_path:
                        safe_stats_update('files_moved')
                    else:
                        safe_stats_update('files_skipped')
                except Exception as e:
                    self._handle_move_error(file_item, e)
                    safe_stats_update('errors')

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
                    result_path = future.result()
                    if result_path:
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

    def _move_media_file(self, file_item: FileItem, dest_root: Path) -> Optional[Path]:
        try:
            dest_path = self.media_processor.get_target_path(file_item, dest_root)
            return self.file_ops.atomic_move(file_item.path, dest_path, base_dir=dest_root.parent)
        except Exception as e:
            logger.error(f"Ошибка перемещения медиа {file_item.path}: {e}")
            raise

    def _move_generic_file(self, file_item: FileItem, dest_root: Path,
                           category: str, subcategory: str) -> Optional[Path]:
        try:
            dest_path = self.generic_processor.get_target_path(file_item, dest_root, category, subcategory)
            return self.file_ops.atomic_move(file_item.path, dest_path, base_dir=dest_root.parent)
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