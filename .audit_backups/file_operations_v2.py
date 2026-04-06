import os
import shutil
import hashlib
import tempfile
import time
from pathlib import Path
from typing import Union, Optional, Dict, Tuple
import logging
from src.domain.interfaces.file_operations import FileOperations as FileOpsInterface, DiskUsage

try:
    import xxhash
    HAS_XXHASH = True
except ImportError:
    HAS_XXHASH = False

from src.shared.utils.path_utils import (
    ensure_max_path,
    sanitize_filename,
    validate_path,
    is_subpath,
    get_unique_destination,
    normalize_path
)

logger = logging.getLogger(__name__)

class FileOperations(FileOpsInterface):
    _free_space_cache: Dict[str, Tuple[float, int]] = {}
    _cache_ttl = 2.0

    def __init__(self, journal_path: Optional[Path] = None):
        self.journal_path = journal_path

    @classmethod
    def _get_cached_free_space(cls, path: Path) -> Optional[int]:
        key = str(path.absolute())
        now = time.time()
        if key in cls._free_space_cache:
            ts, free = cls._free_space_cache[key]
            if now - ts < cls._cache_ttl:
                return free
        try:
            free = shutil.disk_usage(path).free
            cls._free_space_cache[key] = (now, free)
            return free
        except Exception as e:
            logger.error(f"Ошибка получения свободного места для {path}: {e}")
            return None

    @classmethod
    def _quick_hash(cls, path: Path, use_secure: bool = False) -> str:
        if use_secure:
            hasher = hashlib.sha256()
        else:
            if HAS_XXHASH:
                hasher = xxhash.xxh64()
            else:
                hasher = hashlib.md5()
        try:
            with open(path, 'rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            logger.error(f"Ошибка хеширования {path}: {e}")
            return ""

    @classmethod
    def _verify_file_integrity(cls, src: Path, dst: Path, secure: bool = False) -> bool:
        if not src.exists() or not dst.exists():
            return False
        if src.stat().st_size != dst.stat().st_size:
            return False
        if src.stat().st_size == 0:
            return True
        return cls._quick_hash(src, secure) == cls._quick_hash(dst, secure)

    @classmethod
    def _is_safe_path(cls, src: Path, dest_parent: Path) -> bool:
        try:
            src_abs = src.resolve(strict=False)
            dest_abs = dest_parent.resolve(strict=False)

            if '..' in str(src_abs) or '..' in str(dest_abs):
                logger.warning(f"Обнаружены '..' в пути: {src} или {dest_parent}")
                return False

            if os.name == 'nt':
                system_dirs = {'WINDOWS', 'PROGRAM FILES', 'PROGRAM FILES (X86)',
                               'PROGRAMDATA', 'APPDATA', 'LOCAL SETTINGS'}
                dest_parts_upper = {p.upper() for p in dest_abs.parts}
                if dest_parts_upper & system_dirs:
                    temp_dir = Path(tempfile.gettempdir()).resolve()
                    if dest_abs == temp_dir or temp_dir in dest_abs.parents:
                        pass
                    else:
                        logger.warning(f"Попытка записи в системную папку: {dest_parent}")
                        return False

            try:
                dest_abs.relative_to(src_abs)
                return False
            except ValueError:
                pass

            return True
        except Exception as e:
            logger.error(f"Ошибка валидации пути {src} → {dest_parent}: {e}")
            return False

    def atomic_move(self, src: Union[str, Path], dst: Union[str, Path],
                    min_free_space_mb: int = 100,
                    secure_hash: bool = False,
                    preserve_metadata: bool = True,
                    base_dir: Optional[Path] = None) -> Optional[Path]:
        src = Path(src)
        dst = Path(dst)

        if not src.is_file():
            logger.error(f"Исходный файл не существует или не является файлом: {src}")
            return None

        if base_dir is not None:
            try:
                src.relative_to(base_dir)
                dst.relative_to(base_dir)
            except ValueError:
                logger.error(f"Путь выходит за пределы базовой директории {base_dir}: {src} -> {dst}")
                return None

        if not self._is_safe_path(src, dst.parent):
            logger.error(f"Небезопасная операция: {src} -> {dst}")
            return None

        if not self.create_directory(dst.parent):
            return None

        required_bytes = src.stat().st_size * 2
        free = self._get_cached_free_space(dst.parent)
        if free is None:
            logger.error(f"Не удалось определить свободное место на диске {dst.parent}")
            return None
        if free < required_bytes * 1.2:
            logger.warning(
                f"Недостаточно места для {src.name}: требуется {required_bytes*1.2/1024**2:.1f} МБ, "
                f"доступно {free/1024**2:.1f} МБ"
            )
            return None
        if free < min_free_space_mb * 1024 * 1024:
            logger.warning(f"Свободное место ниже критического порога ({min_free_space_mb} МБ)")
            return None

        temp_dst = None
        fd = None
        try:
            fd, temp_path = tempfile.mkstemp(
                dir=str(dst.parent),
                prefix=f'.tmp_{dst.name}_'
            )
            temp_dst = Path(temp_path)

            shutil.copy2(str(ensure_max_path(src)), str(ensure_max_path(temp_dst)))

            if not self._verify_file_integrity(src, temp_dst, secure_hash):
                temp_dst.unlink(missing_ok=True)
                raise RuntimeError("Контрольная сумма не совпадает")

            if preserve_metadata:
                shutil.copystat(str(ensure_max_path(src)), str(ensure_max_path(temp_dst)))

            os.replace(str(ensure_max_path(temp_dst)), str(ensure_max_path(dst)))
            src.unlink()
            logger.info(f"Атомарное перемещение успешно: {src} -> {dst}")
            return dst

        except Exception as e:
            if temp_dst and temp_dst.exists():
                try:
                    temp_dst.unlink(missing_ok=True)
                except Exception:
                    pass
            logger.error(f"Ошибка атомарного перемещения {src} -> {dst}: {e}")
            return None
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass

    def create_directory(self, path: Union[str, Path]) -> bool:
        path = Path(path)
        if not validate_path(str(path)):
            logger.error(f"Некорректный путь для создания директории: {path}")
            return False
        try:
            path.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Директория создана/существует: {path}")
            return True
        except Exception as e:
            logger.error(f"Ошибка создания директории {path}: {e}")
            return False

    def get_free_space(self, path: Union[str, Path]) -> Optional[int]:
        try:
            return shutil.disk_usage(path).free
        except Exception as e:
            logger.error(f"Не удалось получить свободное место для {path}: {e}")
            return None

    def get_disk_usage(self, path: Union[str, Path]) -> Optional[DiskUsage]:
        try:
            du = shutil.disk_usage(path)
            return DiskUsage(du.total, du.used, du.free)
        except Exception as e:
            logger.error(f"Не удалось получить информацию о диске для {path}: {e}")
            return None

    def file_exists(self, path: Union[str, Path]) -> bool:
        return Path(path).is_file()

    def directory_exists(self, path: Union[str, Path]) -> bool:
        return Path(path).is_dir()

    def is_subpath(self, parent: Union[str, Path], child: Union[str, Path]) -> bool:
        return is_subpath(Path(parent), Path(child))

    def sanitize_filename(self, filename: str) -> str:
        return sanitize_filename(filename)
