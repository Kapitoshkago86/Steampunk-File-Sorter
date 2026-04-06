from pathlib import Path
from src.shared.utils.path_utils import is_subpath

def are_paths_nested(path1: Path, path2: Path) -> bool:
    """Проверяет, вложены ли пути друг в друга."""
    return is_subpath(path1, path2) or is_subpath(path2, path1)