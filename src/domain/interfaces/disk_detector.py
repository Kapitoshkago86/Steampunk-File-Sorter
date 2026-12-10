# -*- coding: utf-8 -*-
"""Протокол детектора типа диска и профиля производительности."""
from pathlib import Path
from typing import Any, Protocol


class PerformanceProfileProtocol(Protocol):
    """Профиль производительности для конкретного типа диска."""
    scan_threads: int
    hash_threads: int
    move_threads: int


class DiskDetectorProtocol(Protocol):
    """Интерфейс определения типа диска и рекомендаций."""

    def get_performance_profile(self, path: Path) -> PerformanceProfileProtocol:
        ...

    def detect_disk_type(self, path: Path) -> Any:
        ...
