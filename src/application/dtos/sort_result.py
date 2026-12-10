from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

@dataclass
class SortResult:
    total_files: int = 0
    total_size_mb: float = 0.0
    duplicates_found: int = 0
    duplicates_size_mb: float = 0.0
    duplicates_removed: int = 0
    space_saved_mb: float = 0.0
    folders_created: int = 0
    files_moved: int = 0
    files_skipped: int = 0
    files_overwritten: int = 0
    errors_count: int = 0
    error_files: List[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    average_speed_mb_per_sec: float = 0.0
    destination_path: str = ""
    category_stats: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    scanned_files: List[Any] = field(default_factory=list)
    rolled_back: int = 0  # Количество файлов, возвращённых при откате
    cancelled: bool = False  # Признак прерывания операции пользователем
