"""
Модуль: mime_detector.py
Слой: infrastructure.detectors
Назначение: Определение MIME-типа файла с использованием python-magic, filetype, puremagic
           или расширения. Поддерживает кэширование.
Зависимости: mimetypes, functools, python-magic (опционально), filetype (опционально),
           puremagic (опционально), logging
"""

import sys
import os
import mimetypes
from pathlib import Path
from typing import Optional, Tuple
from functools import lru_cache
import logging

from src.domain.interfaces.detector import Detector

logger = logging.getLogger(__name__)

try:
    import magic
    PYTHON_MAGIC_AVAILABLE = True
except ImportError:
    PYTHON_MAGIC_AVAILABLE = False
try:
    import filetype
    FILETYPE_AVAILABLE = True
except ImportError:
    FILETYPE_AVAILABLE = False
try:
    import puremagic
    PUREMAGIC_AVAILABLE = True
except ImportError:
    PUREMAGIC_AVAILABLE = False

USE_LONG_PATHS = sys.platform == 'win32'

def _ensure_win32_long_path(path: Path) -> str:
    if not USE_LONG_PATHS:
        return str(path)
    path_str = str(path)
    if path_str.startswith('\\\\?\\'):
        return path_str
    if path_str.startswith('\\\\'):
        return '\\\\?\\UNC\\' + path_str[2:]
    if os.path.isabs(path_str):
        return '\\\\?\\' + path_str
    abs_path = os.path.abspath(path_str)
    return '\\\\?\\' + abs_path

_PHOTO_VIDEO_MIME_TYPES = {
    'image/jpeg', 'image/png', 'image/gif', 'image/bmp', 'image/tiff', 'image/webp',
    'image/heic', 'image/avif', 'video/mp4', 'video/x-msvideo', 'video/x-matroska',
    'video/quicktime', 'video/x-ms-wmv', 'video/webm', 'video/3gpp'
}

class MimeDetector(Detector):
    def __init__(self, allow_extension_fallback: bool = True, enable_cache: bool = True, cache_size: int = 1024):
        self.allow_extension_fallback = allow_extension_fallback
        self.enable_cache = enable_cache
        if enable_cache:
            self._cached_get_mime = lru_cache(maxsize=cache_size)(self._uncached_get_mime)
        else:
            self._cached_get_mime = self._uncached_get_mime

    def detect(self, file_path: Path) -> Optional[str]:
        if not file_path.exists() or not file_path.is_file():
            return None
        if self.enable_cache:
            return self._cached_get_mime(str(file_path.resolve()))
        else:
            return self._uncached_get_mime(file_path)

    def _uncached_get_mime(self, file_path: Path) -> Optional[str]:
        if isinstance(file_path, str):
            file_path = Path(file_path)

        if PYTHON_MAGIC_AVAILABLE:
            try:
                path_str = _ensure_win32_long_path(file_path)
                mime = magic.from_file(path_str, mime=True)
                if mime and mime != 'application/octet-stream':
                    return mime.lower()
            except Exception:
                pass

        if FILETYPE_AVAILABLE:
            try:
                kind = filetype.guess(str(file_path))
                if kind:
                    return kind.mime.lower()
            except Exception:
                pass

        if PUREMAGIC_AVAILABLE:
            try:
                matches = puremagic.magic_file(str(file_path))
                if matches and matches[0].mime_type:
                    return matches[0].mime_type.lower()
            except Exception:
                pass

        if self.allow_extension_fallback:
            mime, _ = mimetypes.guess_type(str(file_path))
            if mime:
                return mime.lower()
        return None

    def get_extension(self, file_path: Path) -> Optional[str]:
        mime = self.detect(file_path)
        return self.guess_extension(mime) if mime else None

    def get_mime_and_extension(self, file_path: Path) -> Tuple[Optional[str], Optional[str]]:
        mime = self.detect(file_path)
        ext = self.guess_extension(mime) if mime else None
        return mime, ext

    @staticmethod
    def guess_extension(mime_type: str) -> Optional[str]:
        ext = mimetypes.guess_extension(mime_type)
        if ext:
            return ext.lstrip('.')
        fallback = {
            'image/jpeg': 'jpg',
            'image/png': 'png',
            'image/gif': 'gif',
            'image/webp': 'webp',
            'video/mp4': 'mp4',
            'audio/mpeg': 'mp3',
            'application/pdf': 'pdf',
            'application/zip': 'zip',
        }
        return fallback.get(mime_type)

    def is_photo_or_video(self, file_path: Path) -> bool:
        ext = file_path.suffix.lower()
        photo_video_exts = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp',
                            '.heic', '.mp4', '.avi', '.mkv', '.mov', '.wmv'}
        if ext in photo_video_exts:
            return True
        mime = self.detect(file_path)
        if mime and (mime.startswith('image/') or mime.startswith('video/')):
            return True
        return False

    def is_any_detector_available(self) -> bool:
        return PYTHON_MAGIC_AVAILABLE or FILETYPE_AVAILABLE or PUREMAGIC_AVAILABLE or self.allow_extension_fallback

    def clear_cache(self):
        if self.enable_cache:
            self._cached_get_mime.cache_clear()
            logger.debug("Кэш MimeDetector очищен")