import json
import os
import shutil
import hashlib
import stat
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Union, Optional, Dict, List, Tuple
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
)

logger = logging.getLogger(__name__)

class FileOperations(FileOpsInterface):
    _free_space_cache: Dict[str, Tuple[float, int]] = {}
    _cache_lock = threading.Lock()
    _cache_ttl = 2.0

    def __init__(self, journal_path: Optional[Path] = None, buffer_size_kb: int = 64):
        self.journal_path = journal_path
        self._buffer_bytes = max(4, int(buffer_size_kb or 64)) * 1024
        self._journal_lock = threading.Lock()
        self._session_id: Optional[str] = None

    def begin_session(self, session_id: Optional[str] = None) -> str:
        """Начинает новую сессию журналирования перемещений."""
        sid = session_id or uuid.uuid4().hex[:12]
        with self._journal_lock:
            self._session_id = sid
        return sid

    def end_session(self) -> None:
        """Завершает текущую сессию журналирования."""
        with self._journal_lock:
            self._session_id = None

    def update_buffer_size(self, buffer_size_kb: int) -> None:
        """Обновляет размер буфера ввода-вывода (в КБ)."""
        self._buffer_bytes = max(4, int(buffer_size_kb or 64)) * 1024

    def _record_journal(self, src: Path, dst: Path, mode: str) -> None:
        """Записывает выполненное перемещение в JSONL-журнал (best-effort)."""
        if not self.journal_path:
            return
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "session_id": self._session_id or "default",
            "op": "move",
            "mode": mode,
            "src": str(src),
            "dst": str(dst),
        }
        try:
            with self._journal_lock:
                self.journal_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.journal_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.debug(f"Не удалось записать журнал перемещения {self.journal_path}: {e}")

    def read_last_session(self) -> List[Tuple[Path, Path]]:
        """Возвращает список (src, dst) последней неоткатанной сессии перемещений из JSONL-журнала."""
        if not self.journal_path or not self.journal_path.exists():
            return []
        entries = []
        try:
            with self._journal_lock:
                with open(self.journal_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                            op = obj.get("op")
                            if op == "undo":
                                # Маркер отката закрывает предыдущую сессию
                                entries.clear()
                            elif op == "move" and obj.get("src") and obj.get("dst"):
                                entries.append(obj)
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            logger.error(f"Ошибка чтения журнала {self.journal_path}: {e}")
            return []
        if not entries:
            return []
        last_sid = entries[-1].get("session_id")
        return [
            (Path(e["src"]), Path(e["dst"]))
            for e in entries
            if e.get("session_id") == last_sid
        ]

    def record_undo_marker(self, restored_count: int) -> None:
        """Фиксирует факт отката в журнале, чтобы не откатывать одну сессию дважды."""
        if not self.journal_path:
            return
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "session_id": f"undo_{uuid.uuid4().hex[:8]}",
            "op": "undo",
            "restored": restored_count,
        }
        try:
            with self._journal_lock:
                self.journal_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.journal_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.debug(f"Не удалось записать маркер отката: {e}")

    @staticmethod
    def _find_existing_ancestor(path: Path) -> Path:
        """Возвращает ближайший существующий каталог (для ещё не созданных папок)."""
        cur = path
        while not cur.exists():
            parent = cur.parent
            if parent == cur:
                break
            cur = parent
        return cur

    @classmethod
    def _get_cached_free_space(cls, path: Path) -> Optional[int]:
        probe = cls._find_existing_ancestor(Path(path))
        key = str(probe.resolve(strict=False))
        now = time.time()
        with cls._cache_lock:
            if key in cls._free_space_cache:
                ts, free = cls._free_space_cache[key]
                if now - ts < cls._cache_ttl:
                    return free
        try:
            free = shutil.disk_usage(probe).free
            with cls._cache_lock:
                cls._free_space_cache[key] = (now, free)
            return free
        except Exception as e:
            logger.error(f"Ошибка получения свободного места для {path}: {e}")
            return None

    @classmethod
    def _quick_hash(cls, path: Path, use_secure: bool = False, buffer_size: int = 65536) -> str:
        if use_secure:
            hasher = hashlib.sha256()
        else:
            if HAS_XXHASH:
                hasher = xxhash.xxh64()
            else:
                hasher = hashlib.md5()
        buf = max(4096, int(buffer_size or 65536))
        try:
            with open(ensure_max_path(path), 'rb') as f:
                for chunk in iter(lambda: f.read(buf), b''):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            logger.error(f"Ошибка хеширования {path}: {e}")
            return ""

    @classmethod
    def _verify_file_integrity(
        cls, src: Path, dst: Path, secure: bool = False, buffer_size: int = 65536
    ) -> bool:
        src_ext = ensure_max_path(src)
        dst_ext = ensure_max_path(dst)
        if not src_ext.exists() or not dst_ext.exists():
            return False
        src_size = src_ext.stat().st_size
        if src_size != dst_ext.stat().st_size:
            return False
        if src_size == 0:
            return True
        src_hash = cls._quick_hash(src_ext, secure, buffer_size=buffer_size)
        if not src_hash:
            return False
        dst_hash = cls._quick_hash(dst_ext, secure, buffer_size=buffer_size)
        if not dst_hash:
            return False
        return src_hash == dst_hash

    @classmethod
    def _is_safe_path(cls, src: Path, dest_parent: Path) -> bool:
        try:
            src_abs = src.resolve(strict=False)
            dest_abs = dest_parent.resolve(strict=False)

            if '..' in src_abs.parts or '..' in dest_abs.parts:
                logger.warning(f"Обнаружены '..' в пути: {src} или {dest_parent}")
                return False

            if os.name == 'nt':
                temp_dir = Path(tempfile.gettempdir()).resolve(strict=False)
                if dest_abs != temp_dir and temp_dir not in dest_abs.parents:
                    win_protected = [
                        os.environ.get('SystemRoot'),
                        os.environ.get('ProgramFiles'),
                        os.environ.get('ProgramFiles(x86)'),
                        os.environ.get('ProgramData'),
                    ]
                    for raw_root in win_protected:
                        if not raw_root:
                            continue
                        sys_root = Path(raw_root).resolve(strict=False)
                        if dest_abs == sys_root or sys_root in dest_abs.parents:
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
                    base_dir: Optional[Path] = None,
                    record_journal: bool = True) -> Optional[Path]:
        src = Path(src)
        dst = Path(dst)
        src_ext = ensure_max_path(src)
        dst_ext = ensure_max_path(dst)

        if not src_ext.is_file():
            logger.error(f"Исходный файл не существует или не является файлом: {src}")
            return None

        src_res = src.resolve(strict=False)
        dst_res = dst.resolve(strict=False)
        if src_res == dst_res:
            logger.debug(f"Исходный и целевой пути совпадают, перемещение не требуется: {src}")
            return dst

        if base_dir is not None:
            base_res = base_dir.resolve(strict=False)
            try:
                src_res.relative_to(base_res)
                dst_res.relative_to(base_res)
            except ValueError:
                logger.error(f"Путь выходит за пределы базовой директории {base_dir}: {src} -> {dst}")
                return None

        if not self._is_safe_path(src, dst.parent):
            logger.error(f"Небезопасная операция: {src} -> {dst}")
            return None

        if not self.create_directory(dst.parent):
            return None

        dst_parent_ext = ensure_max_path(dst.parent)
        src_stat = src_ext.stat()
        dst_stat = dst_parent_ext.stat()
        if src_stat.st_dev and dst_stat.st_dev:
            same_volume = src_stat.st_dev == dst_stat.st_dev
        elif os.name == 'nt' and src.drive and dst.drive:
            same_volume = src.drive.upper() == dst.drive.upper()
        else:
            same_volume = src_stat.st_dev == dst_stat.st_dev

        free = self._get_cached_free_space(dst.parent)
        if free is None:
            logger.error(f"Не удалось определить свободное место на диске {dst.parent}")
            return None
        if free < min_free_space_mb * 1024 * 1024:
            logger.warning(f"Свободное место ниже критического порога ({min_free_space_mb} МБ)")
            return None
        if not same_volume:
            required_bytes = int(src_stat.st_size * 1.2)
            if free < required_bytes:
                logger.warning(
                    f"Недостаточно места для {src.name}: требуется {required_bytes/1024**2:.1f} МБ, "
                    f"доступно {free/1024**2:.1f} МБ"
                )
                return None

        temp_dst = None
        try:
            if same_volume:
                os.replace(str(src_ext), str(dst_ext))
                if record_journal:
                    self._record_journal(src, dst, mode="same_volume")
                logger.info(f"Быстрое перемещение в пределах тома: {src} -> {dst}")
                return dst

            fd, temp_path = tempfile.mkstemp(
                dir=str(dst_parent_ext),
                prefix=f'.tmp_{dst.name}_'
            )
            os.close(fd)  # Закрываем дескриптор сразу — запись при открытом fd на Windows может не сработать
            temp_dst = Path(temp_path)
            temp_ext = ensure_max_path(temp_dst)

            with open(src_ext, 'rb') as f_src, open(temp_ext, 'wb') as f_dst:
                shutil.copyfileobj(f_src, f_dst, length=self._buffer_bytes)
            if preserve_metadata:
                shutil.copystat(str(src_ext), str(temp_ext))

            if not self._verify_file_integrity(
                src_ext, temp_ext, secure_hash, buffer_size=self._buffer_bytes
            ):
                temp_ext.unlink(missing_ok=True)
                raise RuntimeError("Контрольная сумма не совпадает")

            os.replace(str(temp_ext), str(dst_ext))
            temp_dst = None  # Переименовано в dst_ext, временный файл больше не существует
            try:
                src_ext.unlink()
            except PermissionError:
                os.chmod(str(src_ext), stat.S_IWRITE | stat.S_IREAD)
                src_ext.unlink()
            if record_journal:
                self._record_journal(src, dst, mode="cross_volume")
            logger.info(f"Атомарное перемещение успешно: {src} -> {dst}")
            return dst

        except Exception as e:
            if temp_dst is not None:
                try:
                    ensure_max_path(temp_dst).unlink(missing_ok=True)
                except Exception as cleanup_err:
                    logger.debug(f"Не удалось удалить временный файл {temp_dst}: {cleanup_err}")
            logger.error(f"Ошибка атомарного перемещения {src} -> {dst}: {e}")
            return None

    def create_directory(self, path: Union[str, Path]) -> bool:
        path = Path(path)
        if not validate_path(str(path)):
            logger.error(f"Некорректный путь для создания директории: {path}")
            return False
        try:
            ensure_max_path(path).mkdir(parents=True, exist_ok=True)
            logger.debug(f"Директория создана/существует: {path}")
            return True
        except Exception as e:
            logger.error(f"Ошибка создания директории {path}: {e}")
            return False

    def get_free_space(self, path: Union[str, Path]) -> Optional[int]:
        try:
            probe = self._find_existing_ancestor(Path(path))
            return shutil.disk_usage(probe).free
        except Exception as e:
            logger.error(f"Не удалось получить свободное место для {path}: {e}")
            return None

    def get_disk_usage(self, path: Union[str, Path]) -> Optional[DiskUsage]:
        try:
            probe = self._find_existing_ancestor(Path(path))
            du = shutil.disk_usage(probe)
            return DiskUsage(du.total, du.used, du.free)
        except Exception as e:
            logger.error(f"Не удалось получить информацию о диске для {path}: {e}")
            return None

    def file_exists(self, path: Union[str, Path]) -> bool:
        return ensure_max_path(path).is_file()

    def directory_exists(self, path: Union[str, Path]) -> bool:
        return ensure_max_path(path).is_dir()

    def is_subpath(self, parent: Union[str, Path], child: Union[str, Path]) -> bool:
        return is_subpath(Path(parent), Path(child))

    def sanitize_filename(self, filename: str) -> str:
        return sanitize_filename(filename)
