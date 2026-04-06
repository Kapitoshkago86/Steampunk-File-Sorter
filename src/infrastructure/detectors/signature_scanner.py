"""
Модуль: signature_scanner.py
Слой: infrastructure.detectors
Назначение: Определение MIME-типа файла по его сигнатуре (первые байты).
           Использует встроенную таблицу сигнатур для распространённых форматов.
Зависимости: functools, logging
"""

from pathlib import Path
from typing import Optional
from functools import lru_cache
import logging

from src.domain.interfaces.detector import Detector

logger = logging.getLogger(__name__)

class SignatureScanner(Detector):
    def __init__(self, enable_cache: bool = True, cache_size: int = 1024):
        self.enable_cache = enable_cache
        if enable_cache:
            self._cached_get_mime = lru_cache(maxsize=cache_size)(self._uncached_get_mime)
        else:
            self._cached_get_mime = self._uncached_get_mime

    def detect(self, file_path: Path) -> Optional[str]:
        if not file_path.is_file():
            return None
        if self.enable_cache:
            return self._cached_get_mime(str(file_path.resolve()))
        else:
            return self._uncached_get_mime(file_path)

    def _uncached_get_mime(self, file_path: Path) -> Optional[str]:
        if isinstance(file_path, str):
            file_path = Path(file_path)
        signature = self._get_file_signature(file_path)
        if not signature:
            return None
        return self._match_signature(signature)

    def _get_file_signature(self, file_path: Path, max_bytes: int = 32) -> Optional[bytes]:
        try:
            with open(file_path, 'rb') as f:
                return f.read(max_bytes)
        except Exception:
            return None

    def _match_signature(self, signature: bytes) -> Optional[str]:
        sig_hex = signature.hex().upper()
        signatures = [
            ('FFD8FF', 'image/jpeg'),
            ('89504E47', 'image/png'),
            ('47494638', 'image/gif'),
            ('424D', 'image/bmp'),
            ('49492A00', 'image/tiff'),
            ('4D4D002A', 'image/tiff'),
            ('00000018667479706D703432', 'video/mp4'),
            ('1A45DFA3', 'video/x-matroska'),
            ('52494646', 'video/avi'),
            ('25504446', 'application/pdf'),
            ('504B0304', 'application/zip'),
            ('526172211A0700', 'application/x-rar-compressed'),
        ]
        for magic_hex, mime in signatures:
            if sig_hex.startswith(magic_hex):
                return mime
        return None

    def get_extension(self, file_path: Path) -> Optional[str]:
        mime = self.detect(file_path)
        ext_map = {
            'image/jpeg': 'jpg',
            'image/png': 'png',
            'image/gif': 'gif',
            'image/bmp': 'bmp',
            'image/tiff': 'tiff',
            'video/mp4': 'mp4',
            'video/x-matroska': 'mkv',
            'video/avi': 'avi',
            'application/pdf': 'pdf',
            'application/zip': 'zip',
            'application/x-rar-compressed': 'rar',
        }
        return ext_map.get(mime) if mime else None

    def get_mime_and_extension(self, file_path: Path) -> tuple[Optional[str], Optional[str]]:
        mime = self.detect(file_path)
        ext = self.get_extension(file_path)
        return mime, ext

    def is_photo_or_video(self, file_path: Path) -> bool:
        mime = self.detect(file_path)
        if mime and (mime.startswith('image/') or mime.startswith('video/')):
            return True
        return False