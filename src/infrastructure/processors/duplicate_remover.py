"""
Модуль: duplicate_remover.py
Слой: infrastructure.processors
Назначение: Реализация удаления дубликатов файлов с использованием хеширования.
           Поддерживает различные алгоритмы хеширования, использование корзины,
           стратегии сохранения и проверку отмены операции.
Зависимости: hashlib, pathlib, typing, logging, xxhash (опционально), send2trash (опционально)
"""

import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Callable, Any
import logging
from src.domain.interfaces.file_processors import DuplicateRemover

logger = logging.getLogger(__name__)

try:
    import xxhash
    XXHASH_AVAILABLE = True
except ImportError:
    XXHASH_AVAILABLE = False

try:
    from send2trash import send2trash
    SEND2TRASH_AVAILABLE = True
except ImportError:
    SEND2TRASH_AVAILABLE = False

class DuplicateRemoverImpl(DuplicateRemover):
    def __init__(self, hash_algo: str = 'xxhash', use_gpu: bool = False,
                 fast_compare_size: int = 1024, use_trash: bool = True,
                 treat_empty_as_unique: bool = True):
        self._fast_compare_size = fast_compare_size
        self._use_trash = use_trash and SEND2TRASH_AVAILABLE
        self._treat_empty_as_unique = treat_empty_as_unique
        self._hash_func = None
        self.hash_algo = None
        self.use_gpu = use_gpu
        self.set_hash_algorithm(hash_algo)

    def set_hash_algorithm(self, algo_name: str) -> bool:
        algo_name = algo_name.lower()
        if algo_name == 'xxhash' and XXHASH_AVAILABLE:
            self._hash_func = xxhash.xxh64
            self.hash_algo = 'xxhash'
            return True
        elif algo_name in ('sha256', 'sha1', 'md5'):
            self._hash_func = getattr(hashlib, algo_name)
            self.hash_algo = algo_name
            return True
        return False

    def _quick_hash(self, file_path: Path) -> Optional[Tuple[int, bytes]]:
        try:
            stat = file_path.stat()
            size = stat.st_size
            if size == 0 and self._treat_empty_as_unique:
                path_bytes = str(file_path).encode()[:self._fast_compare_size]
                return (size, path_bytes)
            with open(file_path, 'rb') as f:
                head = f.read(self._fast_compare_size)
            return (size, head)
        except Exception:
            return None

    def _full_hash(self, file_path: Path) -> Optional[str]:
        try:
            stat = file_path.stat()
            size = stat.st_size
            if size == 0 and self._treat_empty_as_unique:
                return hashlib.sha256(str(file_path).encode()).hexdigest()
            hasher = self._hash_func()
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception:
            return None

    def find_duplicates(self, files: List[Path]) -> Dict[str, List[Path]]:
        quick_groups = {}
        for path in files:
            key = self._quick_hash(path)
            if key is None:
                continue
            quick_groups.setdefault(key, []).append(path)

        full_groups = {}
        for key, group in quick_groups.items():
            if len(group) < 2:
                continue
            for path in group:
                h = self._full_hash(path)
                if h is None:
                    continue
                full_groups.setdefault(h, []).append(path)

        return {h: paths for h, paths in full_groups.items() if len(paths) >= 2}

    def remove_duplicates(self, duplicate_groups: Dict[str, List[Path]],
                          keep_strategy: str = 'first',
                          progress_callback: Optional[Callable[[int, int], None]] = None,
                          cancel_check: Optional[Callable[[], bool]] = None) -> Tuple[int, int, int]:
        removed = 0
        freed_bytes = 0
        errors = 0
        total_groups = len(duplicate_groups)
        processed = 0

        for h, paths in duplicate_groups.items():
            if cancel_check and cancel_check():
                logger.info("Операция удаления дубликатов отменена пользователем")
                break

            if len(paths) < 2:
                continue
            keep = self._select_keep_file(paths, keep_strategy)
            for path in paths:
                if path == keep:
                    continue
                try:
                    size = path.stat().st_size
                    if self._use_trash:
                        send2trash(str(path))
                    else:
                        path.unlink()
                    removed += 1
                    freed_bytes += size
                except Exception:
                    errors += 1
            processed += 1
            if progress_callback:
                progress_callback(processed, total_groups)

        return removed, freed_bytes, errors

    def _select_keep_file(self, paths: List[Path], strategy: str) -> Path:
        if strategy == 'newest':
            return max(paths, key=lambda p: p.stat().st_mtime)
        elif strategy == 'oldest':
            return min(paths, key=lambda p: p.stat().st_mtime)
        elif strategy == 'largest':
            return max(paths, key=lambda p: p.stat().st_size)
        else:
            return paths[0]

    def update_settings(self, new_settings: Dict[str, Any]):
        algo = new_settings.get("hash_algorithm", self.hash_algo)
        self.set_hash_algorithm(algo)
        self.use_gpu = new_settings.get("use_gpu", self.use_gpu)
        self._use_trash = new_settings.get("use_recycle_bin", self._use_trash) and SEND2TRASH_AVAILABLE
