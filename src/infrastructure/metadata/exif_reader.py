# -*- coding: utf-8 -*-
"""
Модуль: exif_reader.py
Слой: infrastructure.metadata
Назначение: Чтение EXIF и других метаданных из фото, видео, аудио файлов.
Улучшено: Потокобезопасный кэш с проверкой актуальности (mtime + size).
"""

import importlib.util
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
import logging
import threading
import time

from src.domain.interfaces.metadata_reader import MetadataReader
from src.shared.constants.categories import (
    AUDIO_EXTENSIONS, PHOTO_EXTENSIONS, VIDEO_EXTENSIONS,
)
from src.shared.utils.path_utils import ensure_max_path

logger = logging.getLogger(__name__)

PILLOW_AVAILABLE = importlib.util.find_spec("PIL") is not None
EXIFREAD_AVAILABLE = importlib.util.find_spec("exifread") is not None
MEDIAINFO_AVAILABLE = importlib.util.find_spec("pymediainfo") is not None
MUTAGEN_AVAILABLE = importlib.util.find_spec("mutagen") is not None

_image_cls: Any = None
_pillow_loaded = False
_exifread_mod: Any = None
_exifread_loaded = False
_mediainfo_cls: Any = None
_mediainfo_loaded = False
_mutagen_mod: Any = None
_mutagen_loaded = False


def _get_pil_image():
    global _image_cls, _pillow_loaded
    if not _pillow_loaded:
        _pillow_loaded = True
        try:
            from PIL import Image
            try:
                import pillow_heif
                pillow_heif.register_heif_opener()
            except Exception:
                pass
            _image_cls = Image
        except Exception:
            pass
    return _image_cls


def _get_exifread():
    global _exifread_mod, _exifread_loaded
    if not _exifread_loaded:
        _exifread_loaded = True
        try:
            import exifread
            _exifread_mod = exifread
        except Exception:
            pass
    return _exifread_mod


def _get_mediainfo():
    global _mediainfo_cls, _mediainfo_loaded
    if not _mediainfo_loaded:
        _mediainfo_loaded = True
        try:
            from pymediainfo import MediaInfo
            _mediainfo_cls = MediaInfo
        except Exception:
            pass
    return _mediainfo_cls


def _get_mutagen():
    global _mutagen_mod, _mutagen_loaded
    if not _mutagen_loaded:
        _mutagen_loaded = True
        try:
            import mutagen
            _mutagen_mod = mutagen
        except Exception:
            pass
    return _mutagen_mod


@dataclass
class CachedMetadata:
    """Кэшированные метаданные файла."""
    date_taken: Optional[datetime]
    mtime: float
    size: int
    timestamp: float


class ExifReader(MetadataReader):
    """
    Класс для чтения даты съёмки/создания из метаданных файлов.

    Поддерживает:
    - EXIF из фото (Pillow, exifread)
    - Метаданные видео (MediaInfo)
    - Метаданные аудио (mutagen)
    - Потокобезопасное кэширование с проверкой актуальности (mtime + size)
    """

    def __init__(self, enable_cache: bool = True, cache_size: int = 1024):
        self.enable_cache = enable_cache
        self._cache_size = max(1, int(cache_size or 1024))
        self._cache: "OrderedDict[str, CachedMetadata]" = OrderedDict()
        self._cache_lock = threading.Lock()

    def _is_cache_valid(self, file_path: Path, cached: CachedMetadata) -> bool:
        try:
            stat = ensure_max_path(file_path).stat()
            return stat.st_mtime == cached.mtime and stat.st_size == cached.size
        except OSError:
            return False

    def _get_from_cache(self, file_path: Path) -> Optional[CachedMetadata]:
        if not self.enable_cache:
            return None
        cache_key = str(file_path.resolve(strict=False))
        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                self._cache.move_to_end(cache_key)
        if cached and self._is_cache_valid(file_path, cached):
            return cached
        return None

    def _save_to_cache(self, file_path: Path, date_taken: Optional[datetime]) -> None:
        if not self.enable_cache:
            return
        try:
            stat = ensure_max_path(file_path).stat()
            cache_key = str(file_path.resolve(strict=False))
            with self._cache_lock:
                self._cache[cache_key] = CachedMetadata(
                    date_taken=date_taken,
                    mtime=stat.st_mtime,
                    size=stat.st_size,
                    timestamp=time.monotonic(),
                )
                self._cache.move_to_end(cache_key)
                while len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)
        except OSError:
            pass

    def read_date_taken(self, file_path: Path) -> Optional[datetime]:
        if isinstance(file_path, str):
            file_path = Path(file_path)
        if not ensure_max_path(file_path).is_file():
            return None

        cached = self._get_from_cache(file_path)
        if cached is not None:
            return cached.date_taken

        date_taken = self._uncached_get_date_taken(file_path)
        self._save_to_cache(file_path, date_taken)
        return date_taken

    _IMAGE_EXTS = frozenset(f".{e}" for e in PHOTO_EXTENSIONS)
    _VIDEO_EXTS = frozenset(f".{e}" for e in VIDEO_EXTENSIONS)
    _AUDIO_EXTS = frozenset(f".{e}" for e in AUDIO_EXTENSIONS)

    def _uncached_get_date_taken(self, file_path: Path) -> Optional[datetime]:
        if isinstance(file_path, str):
            file_path = Path(file_path)
        ext_path = ensure_max_path(file_path)
        suffix = file_path.suffix.lower()
        try_images = suffix in self._IMAGE_EXTS or not suffix or (suffix not in self._VIDEO_EXTS and suffix not in self._AUDIO_EXTS)
        try_video = suffix in self._VIDEO_EXTS or not suffix or (suffix not in self._IMAGE_EXTS and suffix not in self._AUDIO_EXTS)
        try_audio = suffix in self._AUDIO_EXTS or not suffix or (suffix not in self._IMAGE_EXTS and suffix not in self._VIDEO_EXTS)

        # 1. Pillow (EXIF Sub-IFD 0x8769 для DateTimeOriginal/Digitized + IFD0 DateTime)
        if PILLOW_AVAILABLE and try_images:
            img_cls = _get_pil_image()
            if img_cls is not None:
                try:
                    with img_cls.open(ext_path) as img:
                        exif = img.getexif()
                        if exif:
                            exif_ifd = exif.get_ifd(0x8769) if hasattr(exif, "get_ifd") else {}
                            for tag in (36867, 36868):
                                date_str = exif_ifd.get(tag) if exif_ifd else exif.get(tag)
                                if date_str:
                                    parsed = self._parse_exif_date(str(date_str))
                                    if parsed:
                                        return parsed
                            date_str = exif.get(306)
                            if date_str:
                                parsed = self._parse_exif_date(str(date_str))
                                if parsed:
                                    return parsed
                except Exception as e:
                    logger.debug(f"Pillow EXIF skip {file_path}: {e}")

        # 2. exifread
        if EXIFREAD_AVAILABLE and try_images:
            exif_mod = _get_exifread()
            if exif_mod is not None:
                try:
                    with open(ext_path, 'rb') as f:
                        tags = exif_mod.process_file(f, details=False)
                    for tag in ('EXIF DateTimeOriginal', 'EXIF DateTimeDigitized', 'Image DateTime'):
                        if tag in tags:
                            parsed = self._parse_exif_date(str(tags[tag]))
                            if parsed:
                                return parsed
                except Exception as e:
                    logger.debug(f"exifread skip {file_path}: {e}")

        # 3. Видео (MediaInfo)
        if MEDIAINFO_AVAILABLE and try_video:
            mi_cls = _get_mediainfo()
            if mi_cls is not None:
                try:
                    media_info = mi_cls.parse(str(ext_path))
                    for track in media_info.tracks:
                        if track.track_type == 'General':
                            for field in ('encoded_date', 'tagged_date', 'recorded_date'):
                                date_str = getattr(track, field, None)
                                if date_str:
                                    clean = str(date_str).replace('UTC ', '').replace('Z', '').strip()
                                    try:
                                        return datetime.strptime(clean[:19], "%Y-%m-%d %H:%M:%S")
                                    except ValueError:
                                        continue
                except Exception as e:
                    logger.debug(f"MediaInfo skip {file_path}: {e}")

        # 4. Аудио (mutagen)
        if MUTAGEN_AVAILABLE and try_audio:
            mut_mod = _get_mutagen()
            if mut_mod is not None:
                try:
                    audio = mut_mod.File(ext_path)
                    if audio:
                        for key in ('©day', 'date', 'TDRC', 'YEAR', 'year'):
                            if key in audio:
                                raw_val = audio[key]
                                if isinstance(raw_val, (list, tuple)) and raw_val:
                                    raw_val = raw_val[0]
                                val = str(raw_val).strip()
                                if len(val) == 4 and val.isdigit():
                                    return datetime(int(val), 1, 1)
                                for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y'):
                                    try:
                                        return datetime.strptime(val[:10], fmt)
                                    except ValueError:
                                        continue
                except Exception as e:
                    logger.debug(f"mutagen skip {file_path}: {e}")

        # 5. Файловая система (fallback)
        try:
            stat = ext_path.stat()
            if stat.st_mtime:
                return datetime.fromtimestamp(stat.st_mtime)
        except OSError:
            pass
        return None

    def _parse_exif_date(self, date_str: str) -> Optional[datetime]:
        if not date_str or not date_str.strip():
            return None
        date_str = date_str.strip()
        try:
            normalized = date_str.replace(':', '-', 2)
            return datetime.strptime(normalized, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
        try:
            return datetime.strptime(date_str.split()[0], '%Y:%m:%d')
        except (ValueError, IndexError):
            pass
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00')).replace(tzinfo=None)
        except ValueError:
            return None

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()

    def get_cache_stats(self) -> Dict[str, Any]:
        with self._cache_lock:
            return {
                "enabled": self.enable_cache,
                "size": len(self._cache),
                "max_size": self._cache_size,
            }
