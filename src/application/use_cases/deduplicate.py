"""
Модуль: deduplicate.py
Слой: application.use_cases
Назначение: Use case для поиска и удаления дубликатов файлов.
           Использует DuplicateRemover для хеширования и удаления.
           Поддерживает настройки, dry-run режим и отмену.
Зависимости: domain.interfaces.file_processors, logging, typing
"""

import inspect
import logging
import shutil
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.domain.interfaces.file_processors import DuplicateRemover
from src.shared.constants.categories import (
    ALL_KNOWN_EXTENSIONS, SPECIAL_FILENAMES_TO_CATEGORY, parse_custom_extension_rules,
)
from src.shared.utils.path_utils import get_unique_destination, split_extension

logger = logging.getLogger(__name__)


class DeduplicateUseCase:
    def __init__(self, duplicate_remover: Optional[DuplicateRemover], settings: Dict[str, Any]):
        self.duplicate_remover = duplicate_remover
        self.settings = settings
        self._cancelled = False
        self._pause_event = threading.Event()
        self._pause_event.set()

    def execute(
        self,
        files: List[Path],
        progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
    ) -> Tuple[int, int, int, int]:
        if not self.duplicate_remover:
            return 0, 0, 0, 0

        self._cancelled = False
        self._pause_event.set()
        if hasattr(self.duplicate_remover, '_cancelled'):
            self.duplicate_remover._cancelled = False
        if progress_callback:
            progress_callback(0, 1, "Поиск дубликатов", "")

        paths: List[Path] = []
        for f in files:
            if self._cancelled:
                return 0, 0, 0, 0
            try:
                if f.exists():
                    paths.append(f)
            except OSError:
                continue
        cancel_check = lambda: self._cancelled  # noqa: E731

        # Совместимость с моками и реализациями с расширенной сигнатурой
        def _find_progress(cur: int, tot: int) -> None:
            self._wait_if_paused()
            if progress_callback and tot > 0:
                progress_callback(cur, tot, "Поиск дубликатов", "")

        try:
            sig = inspect.signature(self.duplicate_remover.find_duplicates)
            kwargs: Dict[str, Any] = {}
            if "cancel_check" in sig.parameters:
                kwargs["cancel_check"] = cancel_check
            if "progress_callback" in sig.parameters:
                kwargs["progress_callback"] = _find_progress
            groups = self.duplicate_remover.find_duplicates(paths, **kwargs)
        except (TypeError, ValueError):
            groups = self.duplicate_remover.find_duplicates(paths)

        duplicates_found = sum(max(0, len(g) - 1) for g in groups.values())

        if progress_callback:
            progress_callback(1, 1, "Поиск дубликатов завершён", "")

        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.1)

        if self._cancelled or not groups:
            return duplicates_found, 0, 0, 0

        if self.settings.get("remove_duplicates", True) and not self.settings.get("read_only_mode", False):
            groups_to_process = groups
            if self.settings.get("protect_unknown_from_dedup", True):
                groups_to_process, protected_count = self._filter_protected_unknown_groups(groups)
                if protected_count > 0:
                    logger.info(
                        "Защита редких форматов: %d дубликат(ов) неизвестных форматов сохранены без удаления",
                        protected_count,
                    )
            if not groups_to_process:
                return duplicates_found, 0, 0, 0

            if progress_callback:
                progress_callback(0, len(groups_to_process), "Удаление дубликатов", "")

            keep_strategy = self.settings.get("duplicate_keep_strategy", "best_quality")
            simulate = bool(self.settings.get("preview_mode", False))
            if not simulate and self.settings.get("backup_before_duplicate_removal", False):
                if not self._backup_duplicate_groups(groups_to_process, keep_strategy):
                    logger.error("Удаление дубликатов прервано: не удалось создать резервную копию")
                    return duplicates_found, 0, 0, 1

            def _wrapped_progress(cur: int, tot: int) -> None:
                self._wait_if_paused()
                if progress_callback:
                    progress_callback(cur, tot, "Удаление дубликатов", "")

            removed, space, errors = self.duplicate_remover.remove_duplicates(
                groups_to_process,
                keep_strategy=keep_strategy,
                progress_callback=_wrapped_progress,
                cancel_check=cancel_check,
                simulate=simulate,
            )
            if progress_callback:
                progress_callback(len(groups_to_process), len(groups_to_process), "Удаление дубликатов завершено", "")
            return duplicates_found, removed, space, errors

        return duplicates_found, 0, 0, 0

    def _is_unknown_format(self, path: Path) -> bool:
        """Возвращает True, если формат файла отсутствует в известных и пользовательских правилах."""
        name_lower = path.name.lower()
        if name_lower in SPECIAL_FILENAMES_TO_CATEGORY:
            return False
        _, raw_suffix = split_extension(path.name)
        ext = raw_suffix.lower().lstrip('.')
        if not ext:
            return True
        if ext in ALL_KNOWN_EXTENSIONS:
            return False
        if '.' in ext and ext.rsplit('.', 1)[-1] in ALL_KNOWN_EXTENSIONS:
            return False
        custom = parse_custom_extension_rules(str(self.settings.get("custom_extension_rules", "") or ""))
        return ext not in custom

    def _filter_protected_unknown_groups(
        self, groups: Dict[str, List[Path]]
    ) -> Tuple[Dict[str, List[Path]], int]:
        """Исключает файлы неизвестных/редких форматов из групп удаления дубликатов."""
        filtered: Dict[str, List[Path]] = {}
        protected = 0
        for h, paths in groups.items():
            known_paths = [p for p in paths if not self._is_unknown_format(p)]
            protected += max(0, len(paths) - len(known_paths))
            if len(known_paths) >= 2:
                filtered[h] = known_paths
        return filtered, protected

    def _backup_duplicate_groups(self, groups: Dict[str, List[Path]], keep_strategy: str = "best_quality") -> bool:
        """Копирует файлы, предназначенные к удалению (с учётом keep_strategy), в резервную папку."""
        custom_backup = str(self.settings.get("backup_folder", "") or "").strip()
        sample_path = next((p for g in groups.values() for p in g), None)
        if sample_path is None:
            return True
        backup_dir = Path(custom_backup) / "_BACKUP_DUPES" if custom_backup else (sample_path.parent / "_BACKUP_DUPES")
        selector = getattr(self.duplicate_remover, "_select_keep_file", None)
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            for paths in groups.values():
                if self._cancelled:
                    return False
                if len(paths) < 2:
                    continue
                keep = selector(paths, keep_strategy) if callable(selector) else paths[0]
                for path in paths:
                    if self._cancelled:
                        return False
                    if path == keep:
                        continue
                    if path.exists():
                        dst = get_unique_destination(backup_dir, path.name)
                        shutil.copy2(path, dst)
            return True
        except Exception as exc:
            logger.warning("Ошибка резервного копирования дубликатов: %s", exc)
            return False

    def _wait_if_paused(self) -> None:
        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.1)

    def pause(self) -> None:
        self._pause_event.clear()

    def resume(self) -> None:
        self._pause_event.set()

    def cancel(self) -> None:
        self._cancelled = True
        self._pause_event.set()
        if hasattr(self.duplicate_remover, '_cancelled'):
            self.duplicate_remover._cancelled = True

    def update_settings(self, new_settings: Dict[str, Any]) -> None:
        self.settings.update(new_settings)
        if hasattr(self.duplicate_remover, 'update_settings'):
            self.duplicate_remover.update_settings(new_settings)
