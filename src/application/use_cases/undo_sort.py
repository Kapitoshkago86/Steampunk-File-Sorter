# -*- coding: utf-8 -*-
"""
Модуль: undo_sort.py
Слой: application.use_cases
Назначение: Откат последней сессии сортировки файлов по JSONL-журналу FileOperations.
"""
import logging
from pathlib import Path
from typing import Tuple

from src.domain.interfaces.file_operations import FileOperations

logger = logging.getLogger(__name__)


class UndoSortUseCase:
    """Возвращает файлы из последней зафиксированной сессии сортировки на исходные места."""

    def __init__(self, file_ops: FileOperations):
        self.file_ops = file_ops

    def has_undo_history(self) -> bool:
        """Проверяет, есть ли в журнале записи последней сессии для отката."""
        if not hasattr(self.file_ops, "read_last_session"):
            return False
        return bool(self.file_ops.read_last_session())

    def execute(self) -> Tuple[int, int, int]:
        """
        Выполняет откат последней сессии перемещений в обратном порядке.

        Returns:
            (restored, skipped, errors)
        """
        if not hasattr(self.file_ops, "read_last_session"):
            return 0, 0, 0

        records = self.file_ops.read_last_session()
        if not records:
            return 0, 0, 0

        restored = 0
        skipped = 0
        errors = 0

        for src, dst in reversed(records):
            try:
                if not self.file_ops.file_exists(dst):
                    skipped += 1
                    continue
                self.file_ops.create_directory(Path(src).parent)
                moved = self.file_ops.atomic_move(dst, src, min_free_space_mb=0, record_journal=False)
                if moved is not None:
                    restored += 1
                else:
                    errors += 1
            except Exception as exc:
                logger.error("Ошибка отката %s -> %s: %s", dst, src, exc)
                errors += 1

        if restored > 0 and hasattr(self.file_ops, "record_undo_marker"):
            self.file_ops.record_undo_marker(restored)

        logger.info(
            "Откат сортировки завершён: восстановлено=%d, пропущено=%d, ошибок=%d",
            restored, skipped, errors,
        )
        return restored, skipped, errors
