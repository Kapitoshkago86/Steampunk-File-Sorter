"""
Модуль: signature_scanner.py
Слой: infrastructure.detectors
Назначение: Определение MIME-типа файла по его сигнатуре (первые байты).
           Использует встроенную таблицу сигнатур для распространённых форматов.
Зависимости: functools, logging
"""

from collections import OrderedDict, namedtuple
from pathlib import Path
from typing import Optional
import logging
import threading
import zipfile

from src.domain.interfaces.detector import Detector
from src.shared.utils.path_utils import ensure_max_path

logger = logging.getLogger(__name__)
_CacheInfo = namedtuple("CacheInfo", ["hits", "misses", "maxsize", "currsize"])


class SignatureScanner(Detector):
    def __init__(self, enable_cache: bool = True, cache_size: int = 1024):
        self.enable_cache = enable_cache
        self._cache_size = max(1, int(cache_size or 1024))
        self._cache: "OrderedDict[str, Optional[str]]" = OrderedDict()
        self._cache_lock = threading.Lock()
        self._hits = 0
        self._misses = 0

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

        import weakref
        self._cached_get_mime = _CacheProxy(weakref.ref(self))

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    def detect(self, file_path: Path) -> Optional[str]:
        ext_path = ensure_max_path(file_path)
        if not ext_path.is_file():
            return None
        if not self.enable_cache:
            return self._uncached_get_mime(ext_path)
        key = str(file_path.resolve(strict=False))
        with self._cache_lock:
            if key in self._cache:
                self._hits += 1
                self._cache.move_to_end(key)
                return self._cache[key]
            self._misses += 1
        result = self._uncached_get_mime(ext_path)
        with self._cache_lock:
            self._cache[key] = result
            self._cache.move_to_end(key)
            if len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return result

    def _uncached_get_mime(self, file_path: Path) -> Optional[str]:
        if isinstance(file_path, str):
            file_path = Path(file_path)
        signature = self._get_file_signature(file_path)
        if not signature:
            return None
        mime = self._match_signature(signature)
        if mime == 'application/zip':
            return self._refine_zip_mime(file_path)
        return mime

    @staticmethod
    def _refine_zip_mime(file_path: Path) -> str:
        """Различает ZIP-архив и офисные/книжные/мобильные контейнеры внутри ZIP."""
        try:
            with zipfile.ZipFile(ensure_max_path(file_path), 'r') as zf:
                names = set(zf.namelist()[:64])
                if 'mimetype' in names:
                    mt = zf.read('mimetype')[:64].decode('ascii', errors='ignore').strip().lower()
                    if 'epub' in mt:
                        return 'application/epub+zip'
                    if 'opendocument.text' in mt:
                        return 'application/vnd.oasis.opendocument.text'
                    if 'opendocument.spreadsheet' in mt:
                        return 'application/vnd.oasis.opendocument.spreadsheet'
                    if 'opendocument.presentation' in mt:
                        return 'application/vnd.oasis.opendocument.presentation'
                if 'word/document.xml' in names:
                    return 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                if 'xl/workbook.xml' in names:
                    return 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                if 'ppt/presentation.xml' in names:
                    return 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
                if 'AndroidManifest.xml' in names:
                    return 'application/vnd.android.package-archive'
                if 'META-INF/MANIFEST.MF' in names and any(n.endswith('.class') for n in names):
                    return 'application/java-archive'
        except Exception:
            pass
        return 'application/zip'

    def _get_file_signature(self, file_path: Path, max_bytes: int = 32) -> Optional[bytes]:
        try:
            with open(ensure_max_path(file_path), 'rb') as f:
                return f.read(max_bytes)
        except Exception as e:
            logger.debug(f"Не удалось прочитать сигнатуру {file_path}: {e}")
            return None

    def _match_signature(self, signature: bytes) -> Optional[str]:
        if len(signature) >= 12:
            if signature[:4] == b'RIFF':
                sub = signature[8:12]
                if sub == b'AVI ':
                    return 'video/avi'
                if sub == b'WAVE':
                    return 'audio/wav'
                if sub == b'WEBP':
                    return 'image/webp'
                return None
            if signature[4:8] == b'ftyp':
                brand = signature[8:12]
                if brand in (b'heic', b'heix', b'hevc', b'mif1', b'msf1'):
                    return 'image/heic'
                if brand in (b'avif', b'avis'):
                    return 'image/avif'
                if brand == b'qt  ':
                    return 'video/quicktime'
                if brand in (b'3gp4', b'3gp5', b'3gp6'):
                    return 'video/3gpp'
                if brand in (b'M4A ', b'M4B ', b'mp4a'):
                    return 'audio/mp4'
                if brand in (b'mp41', b'mp42', b'isom', b'avc1', b'M4V '):
                    return 'video/mp4'

        sig_hex = signature.hex().upper()
        signatures = [
            ('FFD8FF', 'image/jpeg'),
            ('89504E47', 'image/png'),
            ('47494638', 'image/gif'),
            ('424D', 'image/bmp'),
            ('49492A00', 'image/tiff'),
            ('4D4D002A', 'image/tiff'),
            ('38425053', 'image/vnd.adobe.photoshop'),
            ('716F6966', 'image/qoi'),
            ('1A45DFA3', 'video/x-matroska'),
            ('464C5601', 'video/x-flv'),
            ('494433', 'audio/mpeg'),
            ('FFFB', 'audio/mpeg'),
            ('FFF3', 'audio/mpeg'),
            ('FFF2', 'audio/mpeg'),
            ('664C6143', 'audio/flac'),
            ('4F676753', 'audio/ogg'),
            ('4D546864', 'audio/midi'),
            ('25504446', 'application/pdf'),
            ('41542654464F524D', 'image/vnd.djvu'),
            ('53514C69746520666F726D6174203300', 'application/x-sqlite3'),
            ('424C454E444552', 'application/x-blender'),
            ('676C5446', 'model/gltf-binary'),
            ('504B0304', 'application/zip'),
            ('526172211A070100', 'application/x-rar-compressed'),
            ('526172211A0700', 'application/x-rar-compressed'),
            ('377ABCAF271C', 'application/x-7z-compressed'),
            ('1F8B', 'application/gzip'),
            ('425A68', 'application/x-bzip2'),
            ('FD377A585A00', 'application/x-xz'),
            ('28B52FFD', 'application/zstd'),
            ('04224D18', 'application/x-lz4'),
            ('4D5A', 'application/x-msdownload'),
            ('7F454C46', 'application/x-elf'),
            ('774F4646', 'font/woff'),
            ('774F4632', 'font/woff2'),
            ('4F54544F', 'font/otf'),
            ('0001000000', 'font/ttf'),
        ]
        for magic_hex, mime in signatures:
            if sig_hex.startswith(magic_hex):
                return mime
        return None

    _EXT_MAP = {
        'image/jpeg': 'jpg', 'image/png': 'png', 'image/gif': 'gif',
        'image/bmp': 'bmp', 'image/tiff': 'tiff', 'image/webp': 'webp',
        'image/heic': 'heic', 'image/avif': 'avif', 'image/qoi': 'qoi',
        'image/vnd.adobe.photoshop': 'psd', 'image/vnd.djvu': 'djvu',
        'video/mp4': 'mp4', 'video/quicktime': 'mov', 'video/3gpp': '3gp',
        'video/x-matroska': 'mkv', 'video/avi': 'avi', 'video/x-flv': 'flv',
        'audio/mp4': 'm4a', 'audio/wav': 'wav', 'audio/mpeg': 'mp3',
        'audio/flac': 'flac', 'audio/ogg': 'ogg', 'audio/midi': 'mid',
        'application/pdf': 'pdf', 'application/epub+zip': 'epub',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
        'application/vnd.android.package-archive': 'apk',
        'application/java-archive': 'jar',
        'application/x-sqlite3': 'sqlite', 'application/x-blender': 'blend',
        'model/gltf-binary': 'glb',
        'application/zip': 'zip', 'application/x-rar-compressed': 'rar',
        'application/x-7z-compressed': '7z', 'application/gzip': 'gz',
        'application/x-bzip2': 'bz2', 'application/x-xz': 'xz',
        'application/zstd': 'zst', 'application/x-lz4': 'lz4',
        'application/x-msdownload': 'exe', 'application/x-elf': 'elf',
        'font/woff': 'woff', 'font/woff2': 'woff2', 'font/otf': 'otf', 'font/ttf': 'ttf',
    }

    def get_extension(self, file_path: Path) -> Optional[str]:
        mime = self.detect(file_path)
        return self._EXT_MAP.get(mime) if mime else None

    def get_mime_and_extension(self, file_path: Path) -> tuple[Optional[str], Optional[str]]:
        mime = self.detect(file_path)
        ext = self._EXT_MAP.get(mime) if mime else None
        return mime, ext

    def is_photo_or_video(self, file_path: Path) -> bool:
        mime = self.detect(file_path)
        if mime and (mime.startswith('image/') or mime.startswith('video/')):
            return True
        return False