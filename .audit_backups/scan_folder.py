# -*- coding: utf-8 -*-
"""
Модуль: scan_folder.py
Слой: application.use_cases
Назначение: Use case для рекурсивного сканирования папки, создания объектов FileItem,
категоризации файлов, извлечения метаданных и сбора статистики.
Поддерживает паузу, отмену и фильтрацию (системные файлы, глубина, исключения).
Быстрая версия с предварительным подсчётом (один проход).
Зависимости: domain.entities, domain.services, domain.interfaces, threading, logging
"""
import threading
from pathlib import Path
from typing import Callable, List, Optional, Dict, Tuple, Any
import logging
from src.domain.entities.file_item import FileItem
from src.domain.services.categorizer import Categorizer
from src.domain.interfaces.metadata_reader import MetadataReader
from src.domain.interfaces.file_operations import FileOperations
from src.shared.constants.categories import MEDIA_CATEGORIES
from src.shared.exceptions.error_codes import DomainError, ErrorCode

logger = logging.getLogger(__name__)


class ScanFolderUseCase:
    def __init__(self, categorizer: Categorizer, metadata_reader: MetadataReader,
                 file_ops: FileOperations, settings: Dict[str, Any]):
        self.categorizer = categorizer
        self.metadata_reader = metadata_reader
        self.file_ops = file_ops
        self.settings = settings
        self._cancelled = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stats_lock = threading.Lock()
        self._stats = {'files_skipped': 0}
        self._category_stats = {}

    def _should_skip_file(self, file_path: Path) -> bool:
        if self.settings.get("skip_system_files", False):
            if file_path.name.startswith('.'):
                return True
            try:
                stat = file_path.stat()
                if stat.st_file_attributes & 2:  # HIDDEN
                    return True
                if stat.st_file_attributes & 4:  # SYSTEM
                    return True
            except Exception:
                pass
        excluded = self.settings.get("excluded_extensions", "").strip()
        if excluded:
            exts = [ext.strip().lower() for ext in excluded.split()]
            if file_path.suffix.lower().lstrip('.') in exts:
                return True
        return False

    def _filter_by_depth(self, path: Path, base_path: Path, max_depth: int) -> bool:
        if max_depth <= 0:
            return True
        try:
            rel = path.relative_to(base_path)
            depth = len(rel.parts)
            return depth <= max_depth
        except Exception:
            return False

    def _quick_count(self, source_path: Path) -> int:
        """Быстрый подсчёт количества файлов, подлежащих обработке."""
        count = 0
        max_depth = self.settings.get("max_scan_depth", 0)
        for file_path in source_path.rglob("*"):
            if self._cancelled:
                raise DomainError(ErrorCode.OPERATION_CANCELLED, "Сканирование отменено пользователем")
            if not self._filter_by_depth(file_path, source_path, max_depth):
                continue
            if file_path.is_symlink() or not file_path.is_file():
                continue
            if self._should_skip_file(file_path):
                continue
            count += 1
        return count

    def execute(self, source_path: Path,
                progress_callback: Optional[Callable[[int, int, str, str], None]] = None) -> List[FileItem]:
        self._cancelled = False
        self._pause_event.set()
        with self._stats_lock:
            self._stats = {'files_skipped': 0}
            self._category_stats = {}
        
        # Быстрый подсчёт
        logger.debug("Начинаем подсчёт файлов...")
        total = self._quick_count(source_path)
        logger.debug(f"Подсчёт завершён, всего файлов: {total}")
        
        items = []
        processed = 0
        
        # Сообщаем о начале с реальным общим количеством
        if progress_callback:
            progress_callback(0, total, "Сканирование файлов", "")
        
        for file_path in source_path.rglob("*"):
            if self._cancelled:
                raise DomainError(ErrorCode.OPERATION_CANCELLED, "Сканирование отменено пользователем")
            self._wait_if_paused()
            
            if not self._filter_by_depth(file_path, source_path, self.settings.get("max_scan_depth", 0)):
                continue
            if file_path.is_symlink() or not file_path.is_file():
                continue
            if self._should_skip_file(file_path):
                with self._stats_lock:
                    self._stats['files_skipped'] += 1
                continue
            
            file_item = FileItem.from_path(file_path, base_dir=source_path)
            category, subcategory = self.categorizer.categorize(file_item)
            object.__setattr__(file_item, 'category', category)
            object.__setattr__(file_item, 'subcategory', subcategory)
            
            if category in MEDIA_CATEGORIES:
                date_taken = self.metadata_reader.read_date_taken(file_path)
                object.__setattr__(file_item, 'date_taken', date_taken)
            
            items.append(file_item)
            
            with self._stats_lock:
                if category not in self._category_stats:
                    self._category_stats[category] = [0, 0]
                self._category_stats[category][0] += 1
                self._category_stats[category][1] += file_item.size
            
            processed += 1
            if progress_callback and (processed % 500 == 0 or processed == total):
                progress_callback(processed, total, "Сканирование файлов", str(file_path))
        
        # Финальный вызов
        if progress_callback and processed != total:
            progress_callback(total, total, "Сканирование файлов", "")
        
        return items

    def _wait_if_paused(self):
        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.2)

    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def cancel(self):
        self._cancelled = True
        self._pause_event.set()

    def get_current_category_stats(self) -> Dict[str, Tuple[int, int]]:
        with self._stats_lock:
            return dict(self._category_stats)

    def update_settings(self, new_settings: Dict[str, Any]):
        self.settings.update(new_settings)
