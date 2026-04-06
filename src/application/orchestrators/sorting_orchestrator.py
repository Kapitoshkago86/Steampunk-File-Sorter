"""
Модуль: sorting_orchestrator.py
Слой: application.orchestrators
Назначение: Координация выполнения use case'ов сортировки (сканирование, дедупликация, сортировка).
           Управляет паузой, отменой, передачей настроек и обеспечивает единую точку доступа к
           операциям над файлами.
Зависимости: domain.entities, domain.interfaces, application.use_cases, threading, logging
"""

import time
import threading
from pathlib import Path
from typing import Optional, Callable, List, Dict, Any, Tuple
import logging
from src.domain.entities.file_item import FileItem
from src.domain.services.categorizer import Categorizer
from src.domain.interfaces.metadata_reader import MetadataReader
from src.domain.interfaces.file_processors import GenericProcessor, MediaProcessor, DuplicateRemover
from src.domain.interfaces.file_operations import FileOperations
from src.application.use_cases.scan_folder import ScanFolderUseCase
from src.application.use_cases.deduplicate import DeduplicateUseCase
from src.application.use_cases.sort_folder import SortFolderUseCase as SortUseCase
from src.application.dtos.sort_result import SortResult
from src.shared.exceptions.error_codes import DomainError, ErrorCode

logger = logging.getLogger(__name__)

class SortingOrchestrator:
    def __init__(self, categorizer: Categorizer, metadata_reader: MetadataReader,
                 media_processor: MediaProcessor, generic_processor: GenericProcessor,
                 file_ops: FileOperations, duplicate_remover: Optional[DuplicateRemover],
                 settings: Dict[str, Any]):
        self.settings = settings
        self.file_ops = file_ops
        self._scan_use_case = ScanFolderUseCase(categorizer, metadata_reader, file_ops, settings)
        self._dedup_use_case = DeduplicateUseCase(duplicate_remover, settings) if duplicate_remover else None
        self._sort_use_case = SortUseCase(media_processor, generic_processor, file_ops, settings)

        self._current_uc = None
        self._lock = threading.Lock()

    def _set_current(self, uc):
        with self._lock:
            self._current_uc = uc

    def _clear_current(self):
        with self._lock:
            self._current_uc = None

    def pause(self):
        with self._lock:
            if self._current_uc and hasattr(self._current_uc, 'pause'):
                self._current_uc.pause()

    def resume(self):
        with self._lock:
            if self._current_uc and hasattr(self._current_uc, 'resume'):
                self._current_uc.resume()

    def cancel(self):
        with self._lock:
            if self._current_uc and hasattr(self._current_uc, 'cancel'):
                self._current_uc.cancel()

    def get_current_category_stats(self) -> Dict[str, Tuple[int, int]]:
        try:
            result = self._scan_use_case.get_current_category_stats()
            if isinstance(result, dict):
                return result
        except (AttributeError, TypeError):
            pass
        return {}

    def execute_scan(self, source_path: Path,
                     progress_callback: Optional[Callable] = None) -> List[FileItem]:
        self._set_current(self._scan_use_case)
        try:
            return self._scan_use_case.execute(source_path, progress_callback)
        finally:
            self._clear_current()

    def execute_dedup(self, files: List[FileItem],
                      progress_callback: Optional[Callable] = None) -> Tuple[int, int, int, int]:
        if not self._dedup_use_case:
            return 0, 0, 0, 0
        self._set_current(self._dedup_use_case)
        try:
            paths = [f.path for f in files]
            return self._dedup_use_case.execute(paths, progress_callback)
        finally:
            self._clear_current()

    def execute_sort(self, files: List[FileItem], dest_root: Path,
                     progress_callback: Optional[Callable] = None) -> SortResult:
        if not self._check_total_free_space(files, dest_root):
            raise OSError("Недостаточно свободного места на целевом диске")

        self._set_current(self._sort_use_case)
        try:
            return self._sort_use_case.execute(files, dest_root, progress_callback)
        finally:
            self._clear_current()

    def _check_total_free_space(self, files: List[FileItem], dest_root: Path) -> bool:
        total_needed = sum(f.size for f in files) * 1.2
        free = self.file_ops.get_free_space(dest_root)
        if free is None:
            logger.warning("Не удалось определить свободное место на целевом диске")
            return False
        min_free_mb = self.settings.get("min_free_space_mb", 100)
        min_free_bytes = min_free_mb * 1024 * 1024
        if free < min_free_bytes:
            logger.error(
                f"Недостаточно свободного места: требуется минимум {min_free_mb} МБ, "
                f"доступно {free/1024**2:.1f} МБ"
            )
            return False
        if free < total_needed:
            logger.error(
                f"Недостаточно места для файлов: требуется {total_needed/1024**2:.1f} МБ, "
                f"доступно {free/1024**2:.1f} МБ"
            )
            return False
        return True

    def update_settings(self, new_settings: Dict[str, Any]):
        """Обновляет настройки во всех дочерних use case'ах."""
        with self._lock:
            self.settings.update(new_settings)
            if hasattr(self._scan_use_case, 'update_settings'):
                self._scan_use_case.update_settings(new_settings)
            if self._dedup_use_case and hasattr(self._dedup_use_case, 'update_settings'):
                self._dedup_use_case.update_settings(new_settings)
            if hasattr(self._sort_use_case, 'update_settings'):
                self._sort_use_case.update_settings(new_settings)