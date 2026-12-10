import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from src.domain.interfaces.file_processors import MediaProcessor as MediaProcessorInterface
from src.domain.entities.file_item import FileItem
from src.infrastructure.metadata.exif_reader import ExifReader
from src.shared.utils.path_utils import ensure_max_path, sanitize_filename, get_unique_destination
from src.shared.constants.months import MONTHS_RU_GENITIVE

logger = logging.getLogger(__name__)


class MediaProcessor(MediaProcessorInterface):
    def __init__(self, rename: bool = True, no_date_folder: str = "📅 Без даты",
                 month_names: Optional[Dict[int, str]] = None, name_template: str = "%Y_%m_%d-%H_%M_%S",
                 conflict_strategy: str = "suffix"):
        self.rename = rename
        self.no_date_folder = no_date_folder
        self.month_names = month_names or MONTHS_RU_GENITIVE
        self.name_template = name_template
        self.conflict_strategy = conflict_strategy
        self.exif_reader = ExifReader(enable_cache=True)

    def get_target_path(self, file_item: FileItem, dest_root: Path) -> Optional[Path]:
        date_taken = self._get_valid_date(file_item)
        media_root = dest_root / "Фото и Видео"
        target_dir = self._build_target_directory(media_root, date_taken)
        new_name = self._build_filename(file_item.path, date_taken)
        safe_name = sanitize_filename(new_name)
        candidate = target_dir / safe_name
        if self.conflict_strategy == "overwrite":
            return candidate
        if self.conflict_strategy == "skip" and ensure_max_path(candidate).exists():
            return None
        return get_unique_destination(target_dir, safe_name)

    def _get_valid_date(self, file_item: FileItem) -> Optional[datetime]:
        """Возвращает дату съёмки, если год находится в разумных пределах (1970..текущий+1)."""
        raw_date = self._get_date_taken(file_item)
        if raw_date is None:
            return None
        current_year = datetime.now().year
        if raw_date.year < 1970 or raw_date.year > current_year + 1:
            logger.debug(f"Невалидная дата {raw_date} для {file_item.path}, помещаем в '{self.no_date_folder}'")
            return None
        return raw_date

    def _get_date_taken(self, file_item: FileItem) -> Optional[datetime]:
        if file_item.date_taken is not None:
            return file_item.date_taken
        try:
            return self.exif_reader.read_date_taken(file_item.path)
        except Exception as e:
            logger.debug(f"Не удалось прочитать дату из {file_item.path}: {e}")
            return None

    def _build_target_directory(self, media_root: Path, date_taken: Optional[datetime]) -> Path:
        if date_taken is None:
            year = datetime.now().year
            return media_root / str(year) / self.no_date_folder
        year = date_taken.year
        month = date_taken.month
        day = date_taken.day
        year_dir = media_root / str(year)
        month_name = self.month_names.get(month, f"{month:02d}")
        month_folder = f"{month:02d}_{month_name}"
        return year_dir / month_folder / f"{day:02d}"

    def _build_filename(self, original_path: Path, date_taken: Optional[datetime]) -> str:
        if not self.rename or date_taken is None:
            return original_path.name
        try:
            return date_taken.strftime(self.name_template) + original_path.suffix
        except Exception as e:
            logger.debug(f"Ошибка форматирования имени по шаблону '{self.name_template}': {e}")
            return original_path.name

    def preview_rename(self, file_item: FileItem, dest_root: Path) -> Dict[str, Any]:
        """Предпросмотр целевого пути и имени без перемещения файла."""
        date_taken = self._get_valid_date(file_item)
        media_root = dest_root / "Фото и Видео"
        target_dir = self._build_target_directory(media_root, date_taken)
        new_name = self._build_filename(file_item.path, date_taken)
        return {
            "original_path": str(file_item.path),
            "original_name": file_item.path.name,
            "target_directory": str(target_dir),
            "new_name": new_name,
            "full_target_path": str(target_dir / sanitize_filename(new_name)),
            "date_taken": date_taken.isoformat() if date_taken else None,
            "will_rename": file_item.path.name != new_name,
            "category": file_item.category,
            "size": file_item.size,
        }

    def update_settings(self, new_settings: Dict[str, Any]):
        """Обновляет параметры процессора из новых настроек."""
        self.rename = new_settings.get("rename_media", self.rename)
        if "name_template" in new_settings:
            self.name_template = new_settings["name_template"]
        if "no_date_folder" in new_settings:
            self.no_date_folder = new_settings["no_date_folder"]
        if "conflict_strategy" in new_settings:
            self.conflict_strategy = new_settings["conflict_strategy"]
