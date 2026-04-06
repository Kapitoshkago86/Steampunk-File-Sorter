from pathlib import Path
from datetime import datetime
from typing import Optional
from functools import lru_cache
from src.domain.interfaces.metadata_reader import MetadataReader

# Попытка импорта
try:
    from PIL import Image, ExifTags
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False
try:
    import exifread
    EXIFREAD_AVAILABLE = True
except ImportError:
    EXIFREAD_AVAILABLE = False
try:
    from pymediainfo import MediaInfo
    MEDIAINFO_AVAILABLE = True
except ImportError:
    MEDIAINFO_AVAILABLE = False
try:
    import mutagen
    MUTAGEN_AVAILABLE = True
except ImportError:
    MUTAGEN_AVAILABLE = False

class ExifReader(MetadataReader):
    def __init__(self, enable_cache: bool = True, cache_size: int = 1024):
        self.enable_cache = enable_cache
        if enable_cache:
            self._cached_get_date_taken = lru_cache(maxsize=cache_size)(self._uncached_get_date_taken)
        else:
            self._cached_get_date_taken = self._uncached_get_date_taken

    def read_date_taken(self, file_path: Path) -> Optional[datetime]:
        if not file_path.is_file():
            return None
        if self.enable_cache:
            return self._cached_get_date_taken(str(file_path.resolve()))
        else:
            return self._uncached_get_date_taken(file_path)

    def _uncached_get_date_taken(self, file_path: Path) -> Optional[datetime]:
        if isinstance(file_path, str):
            file_path = Path(file_path)

        # 1. Pillow
        if PILLOW_AVAILABLE:
            try:
                with Image.open(file_path) as img:
                    exif = img.getexif()
                    if exif:
                        for tag in (36867, 36868, 306):
                            if tag in exif:
                                date_str = exif[tag]
                                if date_str:
                                    return self._parse_exif_date(str(date_str))
            except Exception:
                pass

        # 2. exifread
        if EXIFREAD_AVAILABLE:
            try:
                with open(file_path, 'rb') as f:
                    tags = exifread.process_file(f, details=False)
                for tag in ('EXIF DateTimeOriginal', 'EXIF DateTimeDigitized'):
                    if tag in tags:
                        return self._parse_exif_date(str(tags[tag]))
            except Exception:
                pass

        # 3. видео
        if MEDIAINFO_AVAILABLE:
            try:
                media_info = MediaInfo.parse(file_path)
                for track in media_info.tracks:
                    if track.track_type == 'General':
                        for field in ('encoded_date', 'tagged_date'):
                            date_str = getattr(track, field, None)
                            if date_str:
                                clean = date_str.replace('UTC ', '').replace('Z', '').strip()
                                try:
                                    return datetime.strptime(clean, "%Y-%m-%d %H:%M:%S")
                                except Exception as e:
                                    pass
            except Exception:
                pass

        # 4. аудио
        if MUTAGEN_AVAILABLE:
            try:
                audio = mutagen.File(file_path)
                if audio:
                    for key in ('©day', 'date', 'TDRC'):
                        if key in audio:
                            val = str(audio[key])
                            if len(val) == 4 and val.isdigit():
                                return datetime(int(val), 1, 1)
                            try:
                                return datetime.strptime(val[:10], '%Y-%m-%d')
                            except Exception as e:
                                pass
            except Exception:
                pass

        # 5. файловая система
        try:
            stat = file_path.stat()
            if stat.st_mtime:
                return datetime.fromtimestamp(stat.st_mtime)
        except Exception as e:
            pass
        return None

    def _parse_exif_date(self, date_str: str) -> Optional[datetime]:
        try:
            normalized = date_str.replace(':', '-', 2)
            return datetime.strptime(normalized, '%Y-%m-%d %H:%M:%S')
        except Exception as e:
            try:
                return datetime.strptime(date_str.split()[0], '%Y:%m:%d')
            except Exception as e:
                return None