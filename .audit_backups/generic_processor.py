from pathlib import Path
from typing import Optional, Dict, Any
from src.domain.interfaces.file_processors import GenericProcessor as GenericProcessorInterface
from src.domain.entities.file_item import FileItem
from src.infrastructure.file_system.file_operations import FileOperations
from src.shared.utils.path_utils import get_unique_destination

class GenericProcessor(GenericProcessorInterface):
    def __init__(self, file_ops: Optional[FileOperations] = None, preserve_subfolders: bool = False,
                 conflict_strategy: str = "suffix", enable_cache: bool = False,
                 min_free_space_mb: int = 100):
        self.file_ops = file_ops or FileOperations()
        self.keep_subfolders = preserve_subfolders  # внутреннее имя
        self.conflict_strategy = conflict_strategy
        self.enable_cache = enable_cache
        self.min_free_space_mb = min_free_space_mb
        self._cache = {} if enable_cache else None

    def get_target_path(self, file_item: FileItem, dest_root: Path, category: str, subcategory: str) -> Path:
        target_dir = self._build_target_directory(file_item, dest_root, category, subcategory)
        dest_path = self._resolve_destination(target_dir, file_item.name)
        return dest_path

    def _build_target_directory(self, file_item: FileItem, dest_root: Path, category: str, subcategory: str) -> Path:
        target = dest_root / category
        if subcategory and subcategory != "Прочее":
            target = target / subcategory
        if self.keep_subfolders and file_item.relative_path:
            target = target / file_item.relative_path.parent
        return target

    def _resolve_destination(self, target_dir: Path, filename: str) -> Path:
        dest_path = target_dir / filename
        if not dest_path.exists():
            return dest_path
        if self.conflict_strategy == "overwrite":
            return dest_path
        return get_unique_destination(target_dir, filename)

    def update_settings(self, new_settings: Dict[str, Any]):
        """Обновляет параметры процессора из новых настроек."""
        self.keep_subfolders = new_settings.get("keep_subfolders", self.keep_subfolders)
        self.conflict_strategy = new_settings.get("conflict_strategy", self.conflict_strategy)
        self.min_free_space_mb = new_settings.get("min_free_space_mb", self.min_free_space_mb)
        self.enable_cache = new_settings.get("enable_cache", self.enable_cache)
        # При изменении enable_cache можно сбросить кэш, но оставим как есть