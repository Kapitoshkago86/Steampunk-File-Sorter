"""
Модуль: deduplicate.py
Слой: application.use_cases
Назначение: Use case для поиска и удаления дубликатов файлов.
           Использует DuplicateRemover для хеширования и удаления.
           Поддерживает настройки и отмену.
Зависимости: domain.interfaces.file_processors, logging, typing
"""

from pathlib import Path
from typing import List, Optional, Callable, Dict, Tuple, Any
from src.domain.interfaces.file_processors import DuplicateRemover
from src.shared.exceptions.error_codes import DomainError, ErrorCode
import logging

logger = logging.getLogger(__name__)

class DeduplicateUseCase:
    def __init__(self, duplicate_remover: DuplicateRemover, settings: Dict):
        self.duplicate_remover = duplicate_remover
        self.settings = settings
        self._cancelled = False

    def execute(self, files: List[Path],
                progress_callback: Optional[Callable[[int, int, str, str], None]] = None) -> Tuple[int, int, int, int]:
        if not self.duplicate_remover:
            return 0, 0, 0, 0

        if progress_callback:
            progress_callback(0, 1, "Поиск дубликатов", "")

        paths = [f for f in files if f.exists()]
        groups = self.duplicate_remover.find_duplicates(paths)

        all_dup_paths = set()
        for group_paths in groups.values():
            if len(group_paths) > 1:
                all_dup_paths.update(group_paths)

        duplicates_found = sum(len(g) - 1 for g in groups.values())
        duplicates_size = sum(p.stat().st_size for p in all_dup_paths)

        if progress_callback:
            progress_callback(1, 1, "Поиск дубликатов завершён", "")

        if self.settings.get("remove_duplicates", True):
            if progress_callback:
                progress_callback(0, 1, "Удаление дубликатов", "")

            def cancel_check():
                return self._cancelled

            removed, space, errors = self.duplicate_remover.remove_duplicates(
                groups,
                keep_strategy=self.settings.get("duplicate_keep_strategy", "first"),
                progress_callback=lambda cur, tot: progress_callback(cur, tot, "Удаление дубликатов", "") if progress_callback else None,
                cancel_check=cancel_check
            )
            if progress_callback:
                progress_callback(1, 1, "Удаление дубликатов завершено", "")
            return duplicates_found, removed, space, errors
        else:
            return duplicates_found, 0, 0, 0

    def cancel(self):
        self._cancelled = True

    def update_settings(self, new_settings: Dict[str, Any]):
        self.settings.update(new_settings)
        if hasattr(self.duplicate_remover, 'update_settings'):
            self.duplicate_remover.update_settings(new_settings)