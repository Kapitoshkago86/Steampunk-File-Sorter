# -*- coding: utf-8 -*-
"""
Модуль: duplicate_remover.py
Слой: infrastructure.processors
Назначение: Поиск и удаление дубликатов файлов с поддержкой xxhash/SHA-256,
           многопоточности, опционального GPU-ускорения (OpenCL),
           корзины Windows и журнала удалённых дубликатов.
"""
import hashlib
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.domain.interfaces.file_processors import DuplicateRemover as DuplicateRemoverInterface
from src.shared.utils.path_utils import ensure_max_path, get_app_data_dir

logger = logging.getLogger(__name__)

try:
    import xxhash
    XXHASH_AVAILABLE = True
except Exception:
    XXHASH_AVAILABLE = False

try:
    from send2trash import send2trash
    SEND2TRASH_AVAILABLE = True
except Exception:
    SEND2TRASH_AVAILABLE = False

import importlib.util as _importlib_util
GPU_HASHER_AVAILABLE = _importlib_util.find_spec("src.infrastructure.processors.gpu_hasher") is not None
OPENCL_AVAILABLE = _importlib_util.find_spec("pyopencl") is not None


def _create_gpu_hasher(chunk_size: int):
    try:
        from src.infrastructure.processors.gpu_hasher import GPUHasher
        return GPUHasher(use_gpu=True, chunk_size=chunk_size)
    except Exception as exc:
        logger.warning(f"GPUHasher недоступен: {exc}")
        return None


@dataclass
class DuplicateGroup:
    """Информация о группе дубликатов."""
    hash_value: str
    files: List[Path]
    total_size: int
    wasted_space: int


class DuplicateRemoverImpl(DuplicateRemoverInterface):
    """Реализация поиска и удаления дубликатов файлов."""

    DEFAULT_CHUNK_SIZE = 256 * 1024
    DEFAULT_FAST_COMPARE_SIZE = 64 * 1024

    def __init__(
        self,
        hash_algo: str = 'xxhash',
        use_gpu: bool = False,
        fast_compare_size: int = 1024,
        use_trash: bool = True,
        treat_empty_as_unique: bool = True,
        max_workers: int = 4,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
    ):
        self._fast_compare_size = fast_compare_size or self.DEFAULT_FAST_COMPARE_SIZE
        self._chunk_size = chunk_size or self.DEFAULT_CHUNK_SIZE
        self._use_trash = use_trash and SEND2TRASH_AVAILABLE
        self._treat_empty_as_unique = treat_empty_as_unique
        self._hash_func = None
        self.hash_algo: Optional[str] = None
        self.use_gpu = use_gpu
        self._max_workers = max_workers
        self._gpu_hasher = None
        self._gpu_init_attempted = False
        self._cancelled = False
        self._stats_lock = threading.Lock()
        self._deleted_log_path = (
            get_app_data_dir(Path(__file__).resolve().parent.parent.parent.parent)
            / "logs" / "deleted_duplicates.log"
        )

        if not self.set_hash_algorithm(hash_algo):
            self.set_hash_algorithm('sha256')

    def set_hash_algorithm(self, algo_name: str) -> bool:
        algo_name = algo_name.lower()
        if algo_name == 'xxhash' and XXHASH_AVAILABLE:
            self._hash_func = xxhash.xxh64
            self.hash_algo = 'xxhash'
            return True
        if algo_name in ('sha256', 'sha1', 'md5'):
            self._hash_func = getattr(hashlib, algo_name)
            self.hash_algo = algo_name
            return True
        return False

    def _ensure_gpu_hasher(self):
        """Лениво инициализирует GPUHasher только при реальной работе дедупликации."""
        if not self.use_gpu or not GPU_HASHER_AVAILABLE:
            return None
        if self._gpu_hasher is None and not self._gpu_init_attempted:
            self._gpu_init_attempted = True
            self._gpu_hasher = _create_gpu_hasher(self._chunk_size)
        return self._gpu_hasher

    def is_gpu_active(self) -> bool:
        return self.use_gpu and self._gpu_hasher is not None and self._gpu_hasher.is_gpu_available()

    def get_gpu_info(self) -> Optional[Dict[str, str]]:
        gh = self._ensure_gpu_hasher()
        if gh:
            return gh.get_device_info()
        return None

    def _quick_hash(self, file_path: Path) -> Optional[Tuple[int, bytes]]:
        try:
            ext_path = ensure_max_path(file_path)
            stat = ext_path.stat()
            size = stat.st_size
            if size == 0 and self._treat_empty_as_unique:
                path_bytes = str(file_path).encode()[:self._fast_compare_size]
                return (size, path_bytes)
            with open(ext_path, 'rb') as f:
                head = f.read(self._fast_compare_size)
            return (size, head)
        except OSError as e:
            logger.debug(f"Не удалось прочитать {file_path}: {e}")
            return None

    def _full_hash(self, file_path: Path) -> Optional[str]:
        try:
            ext_path = ensure_max_path(file_path)
            stat = ext_path.stat()
            size = stat.st_size
            if size == 0 and self._treat_empty_as_unique:
                return hashlib.sha256(str(file_path).encode()).hexdigest()

            if self.use_gpu:
                gh = self._ensure_gpu_hasher()
                if gh and gh.is_gpu_available():
                    return gh.hash_file(file_path, self.hash_algo or 'sha256')

            hasher = self._hash_func()
            with open(ext_path, 'rb') as f:
                while True:
                    if self._cancelled:
                        return None
                    chunk = f.read(self._chunk_size)
                    if not chunk:
                        break
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            logger.error(f"Ошибка при хешировании {file_path}: {e}")
            return None

    def find_duplicates(
        self,
        files: List[Path],
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, List[Path]]:
        self._cancelled = False
        total_files = len(files)
        if progress_callback:
            progress_callback(0, total_files, "Быстрое сравнение файлов")

        # Шаг 1: сначала группируем по размеру — не открываем файлы с уникальным размером!
        size_groups: Dict[int, List[Path]] = {}
        for idx, path in enumerate(files, 1):
            if cancel_check and cancel_check():
                return {}
            try:
                sz = ensure_max_path(path).stat().st_size
                size_groups.setdefault(sz, []).append(path)
            except OSError:
                continue

        candidates: List[Path] = []
        for group in size_groups.values():
            if len(group) >= 2:
                candidates.extend(group)

        if not candidates:
            if progress_callback:
                progress_callback(total_files, total_files, "Быстрое сравнение файлов")
            return {}

        quick_groups: Dict[Tuple[int, bytes], List[Path]] = {}
        total_cand = len(candidates)
        for idx, path in enumerate(candidates, 1):
            if cancel_check and cancel_check():
                return {}
            key = self._quick_hash(path)
            if key is not None:
                quick_groups.setdefault(key, []).append(path)
            if progress_callback and (idx % 500 == 0 or idx == total_cand):
                progress_callback(idx, total_cand, "Быстрое сравнение файлов")

        files_to_hash: List[Path] = []
        for group in quick_groups.values():
            if len(group) >= 2:
                files_to_hash.extend(group)

        if not files_to_hash:
            return {}

        if progress_callback:
            progress_callback(0, len(files_to_hash), "Вычисление хешей файлов")

        full_groups: Dict[str, List[Path]] = {}
        if len(files_to_hash) < 8:
            for idx, path in enumerate(files_to_hash, 1):
                if cancel_check and cancel_check():
                    return {}
                h = self._full_hash(path)
                if h is not None:
                    full_groups.setdefault(h, []).append(path)
                if progress_callback and (idx % 100 == 0 or idx == len(files_to_hash)):
                    progress_callback(idx, len(files_to_hash), "Вычисление хешей файлов")
        else:
            num_workers = self._max_workers if not self.is_gpu_active() else 2
            processed = 0
            cancelled = False
            executor = ThreadPoolExecutor(max_workers=num_workers)
            try:
                future_to_path = {executor.submit(self._full_hash, p): p for p in files_to_hash}
                for future in as_completed(future_to_path):
                    if self._cancelled or (cancel_check and cancel_check()):
                        self._cancelled = True
                        cancelled = True
                        return {}
                    path = future_to_path[future]
                    try:
                        h = future.result()
                        if h is not None:
                            full_groups.setdefault(h, []).append(path)
                    except Exception as e:
                        logger.error(f"Ошибка при хешировании {path}: {e}")
                    processed += 1
                    if progress_callback and (processed % 100 == 0 or processed == len(files_to_hash)):
                        progress_callback(processed, len(files_to_hash), "Вычисление хешей файлов")
            finally:
                executor.shutdown(wait=not cancelled, cancel_futures=cancelled)

        return {h: paths for h, paths in full_groups.items() if len(paths) >= 2}

    def get_duplicate_groups_info(self, duplicate_groups: Dict[str, List[Path]]) -> List[DuplicateGroup]:
        groups_info: List[DuplicateGroup] = []
        for hash_val, paths in duplicate_groups.items():
            if len(paths) < 2:
                continue
            try:
                file_size = paths[0].stat().st_size
                groups_info.append(
                    DuplicateGroup(
                        hash_value=hash_val,
                        files=sorted(paths),
                        total_size=file_size * len(paths),
                        wasted_space=file_size * (len(paths) - 1),
                    )
                )
            except OSError as e:
                logger.warning(f"Не удалось получить информацию о группе {hash_val}: {e}")
        groups_info.sort(key=lambda g: g.wasted_space, reverse=True)
        return groups_info

    def remove_duplicates(
        self,
        duplicate_groups: Dict[str, List[Path]],
        keep_strategy: str = 'first',
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        simulate: bool = False,
    ) -> Tuple[int, int, int]:
        removed = 0
        freed_bytes = 0
        errors = 0
        total_groups = len(duplicate_groups)
        processed = 0
        deleted_log_entries: List[Dict[str, Any]] = []

        for h, paths in duplicate_groups.items():
            if cancel_check and cancel_check():
                logger.info("Операция удаления дубликатов отменена пользователем")
                break
            if len(paths) < 2:
                continue

            try:
                keep = self._select_keep_file(paths, keep_strategy)
            except OSError as e:
                logger.error(f"Не удалось выбрать исходный файл для группы {h}: {e}")
                errors += 1
                continue
            keep_resolved = keep.resolve(strict=False)
            seen_resolved = {keep_resolved}
            for path in paths:
                resolved = path.resolve(strict=False)
                if resolved in seen_resolved:
                    continue
                seen_resolved.add(resolved)
                try:
                    ext_path = ensure_max_path(path)
                    size = ext_path.stat().st_size
                    if not simulate:
                        if self._use_trash:
                            send2trash(str(path))
                        else:
                            ext_path.unlink()
                        deleted_log_entries.append({
                            "time": datetime.now().isoformat(),
                            "hash": h,
                            "path": str(path),
                            "size": size,
                            "kept": str(keep),
                        })
                    removed += 1
                    freed_bytes += size
                except Exception as e:
                    logger.error(f"Не удалось удалить {path}: {e}")
                    errors += 1
            processed += 1
            if progress_callback:
                progress_callback(processed, total_groups)

        if deleted_log_entries and not simulate:
            try:
                with self._stats_lock:
                    self._deleted_log_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(self._deleted_log_path, 'a', encoding='utf-8') as f:
                        for entry in deleted_log_entries:
                            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
            except Exception as e:
                logger.error(f"Не удалось записать лог удалённых дубликатов: {e}")

        return removed, freed_bytes, errors

    def _select_keep_file(self, paths: List[Path], strategy: str) -> Path:
        def safe_stat(p: Path) -> Tuple[float, int]:
            try:
                st = p.stat()
                return st.st_mtime, st.st_size
            except OSError:
                return 0.0, 0

        if strategy == 'newest':
            return max(paths, key=lambda p: safe_stat(p)[0])
        if strategy == 'oldest':
            return min(paths, key=lambda p: (safe_stat(p)[0], len(str(p))))
        if strategy == 'largest':
            return max(paths, key=lambda p: safe_stat(p)[1])
        if strategy == 'best_quality':
            return self._select_best_named_file(paths)
        return paths[0]

    def _select_best_named_file(self, paths: List[Path]) -> Path:
        best = paths[0]
        best_score = -10**9
        for path in paths:
            name = path.name.lower()
            score = 100
            if ' копия' in name or ' copy' in name:
                score -= 50
            if '(' in name and ')' in name:
                score -= 40
            if name.startswith('~') or name.startswith('.'):
                score -= 30
            if name.endswith('.tmp') or name.endswith('.temp'):
                score -= 30
            if 'img_' not in name and 'dsc' not in name:
                score += 10
            if score > best_score:
                best_score = score
                best = path
        return best

    def update_settings(self, new_settings: Dict[str, Any]) -> None:
        algo = new_settings.get("hash_algorithm", self.hash_algo)
        if algo:
            self.set_hash_algorithm(algo)
        self.use_gpu = new_settings.get("use_gpu", self.use_gpu)
        self._use_trash = new_settings.get("use_recycle_bin", self._use_trash) and SEND2TRASH_AVAILABLE
        if "max_workers" in new_settings:
            self._max_workers = max(1, int(new_settings["max_workers"] or 4))
        elif "thread_count" in new_settings and int(new_settings["thread_count"] or 0) > 0:
            self._max_workers = min(16, int(new_settings["thread_count"]))
        if "chunk_size" in new_settings:
            self._chunk_size = new_settings["chunk_size"]
        elif "io_buffer_size_kb" in new_settings:
            self._chunk_size = max(4, int(new_settings["io_buffer_size_kb"] or 64)) * 1024
        if "fast_compare_size" in new_settings:
            self._fast_compare_size = new_settings["fast_compare_size"]
        if not self.use_gpu and self._gpu_hasher is not None:
            self.cleanup()
        if self.use_gpu:
            self._gpu_init_attempted = False

    def cleanup(self) -> None:
        if self._gpu_hasher:
            self._gpu_hasher.cleanup()
            self._gpu_hasher = None

    def __del__(self):
        self.cleanup()


DuplicateRemover = DuplicateRemoverImpl
