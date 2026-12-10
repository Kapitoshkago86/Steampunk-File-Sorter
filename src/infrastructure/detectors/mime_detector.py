"""
Модуль: mime_detector.py
Слой: infrastructure.detectors
Назначение: Определение MIME-типа файла с использованием python-magic, filetype, puremagic
           или расширения. Поддерживает кэширование.
Зависимости: mimetypes, functools, python-magic (опционально), filetype (опционально),
           puremagic (опционально), logging
"""

import importlib.util
import mimetypes
import threading
from pathlib import Path
from typing import Any, Optional, Tuple
import logging

from src.domain.interfaces.detector import Detector

logger = logging.getLogger(__name__)

PYTHON_MAGIC_AVAILABLE = importlib.util.find_spec("magic") is not None
FILETYPE_AVAILABLE = importlib.util.find_spec("filetype") is not None
PUREMAGIC_AVAILABLE = importlib.util.find_spec("puremagic") is not None

_magic_mod: Any = None
_magic_loaded = False
_filetype_mod: Any = None
_filetype_loaded = False
_puremagic_mod: Any = None
_puremagic_loaded = False


def _get_magic():
    global _magic_mod, _magic_loaded
    if not _magic_loaded:
        _magic_loaded = True
        try:
            import magic
            _magic_mod = magic
        except Exception as exc:
            logger.debug("python-magic недоступен: %s", exc)
    return _magic_mod


def _get_filetype():
    global _filetype_mod, _filetype_loaded
    if not _filetype_loaded:
        _filetype_loaded = True
        try:
            import filetype
            _filetype_mod = filetype
        except Exception as exc:
            logger.debug("filetype недоступен: %s", exc)
    return _filetype_mod


def _get_puremagic():
    global _puremagic_mod, _puremagic_loaded
    if not _puremagic_loaded:
        _puremagic_loaded = True
        try:
            import puremagic
            _puremagic_mod = puremagic
        except Exception as exc:
            logger.debug("puremagic недоступен: %s", exc)
    return _puremagic_mod

_PHOTO_VIDEO_MIME_TYPES = {
    'image/jpeg', 'image/png', 'image/gif', 'image/bmp', 'image/tiff', 'image/webp',
    'image/heic', 'image/avif', 'video/mp4', 'video/x-msvideo', 'video/x-matroska',
    'video/quicktime', 'video/x-ms-wmv', 'video/webm', 'video/3gpp'
}

from collections import OrderedDict, namedtuple
from src.shared.utils.path_utils import ensure_max_path

_CacheInfo = namedtuple("CacheInfo", ["hits", "misses", "maxsize", "currsize"])


class MimeDetector(Detector):
    def __init__(self, allow_extension_fallback: bool = True, enable_cache: bool = True, cache_size: int = 1024):
        self.allow_extension_fallback = allow_extension_fallback
        self.enable_cache = enable_cache
        self._cache_size = max(1, int(cache_size or 1024))
        self._cache: "OrderedDict[Path, Optional[str]]" = OrderedDict()
        self._cache_lock = threading.Lock()
        self._hits = 0
        self._misses = 0

        import weakref

        class _CacheProxy:
            def __init__(self, owner_ref):
                self._owner_ref = owner_ref

            def cache_info(self):
                o = self._owner_ref()
                if o is None:
                    return _CacheInfo(0, 0, 0, 0)
                with o._cache_lock:
                    return _CacheInfo(o._hits, o._misses, o._cache_size, len(o._cache))

            def cache_clear(self):
                o = self._owner_ref()
                if o is not None:
                    o.clear_cache()

        self._cached_get_mime = _CacheProxy(weakref.ref(self))

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    def detect(self, file_path: Path) -> Optional[str]:
        ext_path = ensure_max_path(file_path)
        if not ext_path.exists() or not ext_path.is_file():
            return None
        if not self.enable_cache:
            return self._uncached_get_mime(file_path)
        with self._cache_lock:
            if file_path in self._cache:
                self._hits += 1
                self._cache.move_to_end(file_path)
                return self._cache[file_path]
            self._misses += 1
        result = self._uncached_get_mime(file_path)
        with self._cache_lock:
            self._cache[file_path] = result
            self._cache.move_to_end(file_path)
            if len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return result

    def _uncached_get_mime(self, file_path: Path) -> Optional[str]:
        long_path_str = str(ensure_max_path(file_path))
        if PYTHON_MAGIC_AVAILABLE:
            magic_mod = _get_magic()
            if magic_mod is not None:
                try:
                    mime = magic_mod.from_file(long_path_str, mime=True)
                    if mime and mime != 'application/octet-stream':
                        return mime.lower()
                except Exception:
                    pass

        if FILETYPE_AVAILABLE:
            ft_mod = _get_filetype()
            if ft_mod is not None:
                try:
                    kind = ft_mod.guess(long_path_str)
                    if kind:
                        return kind.mime.lower()
                except Exception:
                    pass

        if PUREMAGIC_AVAILABLE:
            pm_mod = _get_puremagic()
            if pm_mod is not None:
                try:
                    matches = pm_mod.magic_file(long_path_str)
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
        if mime and mime in _PHOTO_VIDEO_MIME_TYPES:
            return True
        return False

    def is_any_detector_available(self) -> bool:
        return PYTHON_MAGIC_AVAILABLE or FILETYPE_AVAILABLE or PUREMAGIC_AVAILABLE or self.allow_extension_fallback
