from pathlib import Path
from typing import Any, Dict, Optional

from src.domain.entities.file_item import FileItem
from src.domain.interfaces.file_processors import GenericProcessor as GenericProcessorInterface
from src.infrastructure.file_system.file_operations import FileOperations
from src.shared.constants.categories import CATEGORY_OTHER
from src.shared.utils.path_utils import ensure_max_path, get_unique_destination, sanitize_filename


class GenericProcessor(GenericProcessorInterface):
    def __init__(
        self,
        file_ops: Optional[FileOperations] = None,
        preserve_subfolders: bool = False,
        conflict_strategy: str = "suffix",
        min_free_space_mb: int = 100,
        enable_cache: bool = False,
        keep_subfolders: Optional[bool] = None,
        group_unknown_by_extension: bool = False,
    ):
        self.file_ops = file_ops or FileOperations()
        self.keep_subfolders = keep_subfolders if keep_subfolders is not None else preserve_subfolders
        self.conflict_strategy = conflict_strategy
        self.min_free_space_mb = min_free_space_mb
        self.enable_cache = enable_cache
        self.group_unknown_by_extension = group_unknown_by_extension

    def get_target_path(
        self, file_item: FileItem, dest_root: Path, category: str, subcategory: str
    ) -> Optional[Path]:
        target_dir = self._build_target_directory(file_item, dest_root, category, subcategory)
        return self._resolve_destination(target_dir, file_item.name)

    def _build_target_directory(
        self, file_item: FileItem, dest_root: Path, category: str, subcategory: str
    ) -> Path:
        target = dest_root / category
        if category == CATEGORY_OTHER and self.group_unknown_by_extension:
            ext = (file_item.extension or "").strip().lstrip(".").upper()
            if ext:
                target = target / "По_расширению" / sanitize_filename(ext, max_length=32)
            else:
                target = target / "Без_расширения"
        elif subcategory and subcategory != "Прочее":
            target = target / subcategory
        if self.keep_subfolders and file_item.relative_path:
            target = target / file_item.relative_path.parent
        return target

    def _resolve_destination(self, target_dir: Path, filename: str) -> Optional[Path]:
        dest_path = target_dir / filename
        if not ensure_max_path(dest_path).exists():
            return dest_path
        if self.conflict_strategy == "overwrite":
            return dest_path
        if self.conflict_strategy == "skip":
            return None
        return get_unique_destination(target_dir, filename)

    def update_settings(self, new_settings: Dict[str, Any]) -> None:
        """Обновляет параметры процессора из новых настроек."""
        if "keep_subfolders" in new_settings:
            self.keep_subfolders = new_settings["keep_subfolders"]
        elif "preserve_subfolders" in new_settings:
            self.keep_subfolders = new_settings["preserve_subfolders"]
        self.conflict_strategy = new_settings.get("conflict_strategy", self.conflict_strategy)
        self.min_free_space_mb = new_settings.get("min_free_space_mb", self.min_free_space_mb)
        self.enable_cache = new_settings.get("enable_cache", self.enable_cache)
        if "group_unknown_by_extension" in new_settings:
            self.group_unknown_by_extension = bool(new_settings["group_unknown_by_extension"])
