# -*- coding: utf-8 -*-
"""Протоколы кэша сканирования (для независимости application от infrastructure)."""
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Set, Tuple


class ScanCacheProtocol(Protocol):
    """Интерфейс кэша одной директории."""

    def get_cached(self, file_path: Path, mtime: float, size: int) -> Optional[Dict[str, Any]]:
        ...

    def put_cached(
        self,
        file_path: Path,
        mtime: float,
        size: int,
        category: str,
        subcategory: str,
        date_taken: Optional[str] = None,
    ) -> None:
        ...

    def bulk_insert(
        self,
        records: List[Tuple[str, float, int, str, str, Optional[str]]],
    ) -> None:
        ...

    def invalidate_stale(self, current_paths: Set[str]) -> None:
        ...


class ScanCacheManagerProtocol(Protocol):
    """Интерфейс менеджера кэшей сканирования."""

    def get_cache(self, folder_path: Path) -> ScanCacheProtocol:
        ...
