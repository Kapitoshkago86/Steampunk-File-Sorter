from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from src.domain.interfaces.file_processors import MediaProcessor as MediaProcessorInterface
from src.domain.entities.file_item import FileItem
from src.infrastructure.metadata.exif_reader import ExifReader
from src.shared.utils.path_utils import sanitize_filename, get_unique_destination
from src.shared.constants.months import MONTHS_RU_GENITIVE

class MediaProcessor(MediaProcessorInterface):
    def __init__(self, rename: bool = True, no_date_folder: str = "📅 Без даты",
                 month_names: Dict[int, str] = None, name_template: str = "%Y_%m_%d-%H_%M_%S"):
        self.rename = rename
        self.no_date_folder = no_date_folder
        self.month_names = month_names or MONTHS_RU_GENITIVE
        self.name_template = name_template
        self.exif_reader = ExifReader(enable_cache=True)

    def get_target_path(self, file_item: FileItem, dest_root: Path) -> Path:
        date_taken = self._get_date_taken(file_item)
        media_root = dest_root / "Фото и Видео"
        target_dir = self._build_target_directory(media_root, date_taken)
        new_name = self._build_filename(file_item.path, date_taken)
        safe_name = sanitize_filename(new_name)
        return get_unique_destination(target_dir, safe_name)

    def _get_date_taken(self, file_item: FileItem) -> Optional[datetime]:
        if file_item.date_taken is not None:
            return file_item.date_taken
        return self.exif_reader.read_date_taken(file_item.path)

    def _build_target_directory(self, media_root: Path, date_taken: Optional[datetime]) -> Path:
        if date_taken is None:
            year = datetime.now().year
            return media_root / str(year) / self.no_date_folder
        year = date_taken.year
        month = date_taken.month
        day = date_taken.day
        year_dir = media_root / str(year)
        if day is None or day == 0:
            return year_dir / self.no_date_folder
        if month is None or month == 0:
            return year_dir / self.no_date_folder
        month_name = self.month_names.get(month, f"{month:02d}")
        month_folder = f"{month:02d}_{month_name}"
        return year_dir / month_folder / f"{day:02d}"

    def _build_filename(self, original_path: Path, date_taken: Optional[datetime]) -> str:
        if not self.rename or date_taken is None:
            return original_path.name
        try:
            new_name = date_taken.strftime(self.name_template) + original_path.suffix
            return new_name
        except Exception as e:
            return original_path.name

    def update_settings(self, new_settings: Dict[str, Any]):
        """Обновляет параметры процессора из новых настроек."""
        self.rename = new_settings.get("rename_media", self.rename)