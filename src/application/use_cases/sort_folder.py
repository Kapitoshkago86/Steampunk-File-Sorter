"""
Модуль: sort_folder.py
Слой: application.use_cases
Назначение: Use case для сортировки файлов по категориям и датам. Перемещает файлы
           в целевые папки, поддерживает многопоточность, паузу, отмену, создание
           резервных копий и сохранение статистики.
           ТРАНЗАКЦИОННОСТЬ: При ошибке выполняется откат (файлы возвращаются обратно) ПОСЛЕ
           остановки всех рабочих потоков. Откат отключается настройкой rollback_on_error=False.
           Отмена пользователем НЕ считается ошибкой и откат не вызывает.
Зависимости: domain.entities, domain.interfaces.file_processors, domain.interfaces.file_operations,
           threading, concurrent.futures, logging, shutil, time
"""

import csv
import json
import logging
import os
import shutil
import threading
import time
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.domain.entities.file_item import FileItem
from src.domain.interfaces.disk_detector import DiskDetectorProtocol
from src.domain.interfaces.file_processors import GenericProcessor, MediaProcessor
from src.domain.interfaces.file_operations import FileOperations
from src.shared.constants.categories import MEDIA_CATEGORIES
from src.shared.utils.path_utils import (
    get_unique_destination,
    normalize_dest_key,
    shorten_path_if_needed,
)
from src.application.dtos.sort_result import SortResult

logger = logging.getLogger(__name__)

# Запись о перемещении: (источник, назначение, размер в байтах).
# Размер берётся из FileItem ДО перемещения — stat() источника после move невозможен.
MoveRecord = Tuple[Path, Path, int]


# Журнал отката, блокировки и счётчики операции требуют больше 7 атрибутов —
# это осознанное состояние use case, а не признак перегруженного класса.
class SortFolderUseCase:  # pylint: disable=too-many-instance-attributes
    """Сортировка файлов по категориям с транзакционным откатом при ошибке."""

    def __init__(self, media_processor: MediaProcessor, generic_processor: GenericProcessor,
                 file_ops: FileOperations, settings: Dict[str, Any],
                 disk_detector: Optional[DiskDetectorProtocol] = None):
        self.media_processor = media_processor
        self.generic_processor = generic_processor
        self.file_ops = file_ops
        self.settings = settings
        self._disk_detector = disk_detector
        self._cancelled = False
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stats_lock = threading.Lock()
        self._stats = {'files_moved': 0, 'files_skipped': 0, 'files_overwritten': 0, 'errors': 0}
        self._executor_lock = threading.Lock()
        self._executor: Optional[ThreadPoolExecutor] = None

        # Для транзакционности: храним тройки (source, dest, size) для отката.
        # Thread-safe доступ через отдельный lock.
        self._moved_files_lock = threading.Lock()
        self._moved_files: List[MoveRecord] = []
        self._dest_lock = threading.Lock()
        self._reserved_dests: set[str] = set()
        self._claimed_dests: set[str] = set()
        self._backup_lock = threading.Lock()
        self._backup_dir: Optional[Path] = None
        self._abort_on_error = False

        # Аккумулятор общего размера (замена O(N²) sum()) и список файлов с ошибками.
        # Обновляются только из потока, выполняющего execute().
        self._total_size_accumulator: int = 0
        self._error_files: List[str] = []

    # ------------------------------------------------------------------
    #  Публичный API
    # ------------------------------------------------------------------
    def execute(
        self, files: List[FileItem], dest_root: Path,
        progress_callback: Optional[Callable[[int, int, str, str], None]] = None
    ) -> SortResult:
        """
        Выполняет сортировку файлов в dest_root.

        Args:
            files: Список FileItem (категории уже проставлены сканером)
            dest_root: Корневая папка назначения (может не существовать)
            progress_callback: Callback(processed, total, stage, filename)

        Returns:
            SortResult со статистикой, размером, длительностью и числом откатов.
        """
        self._cancelled = False
        self._abort_on_error = False
        self._pause_event.set()
        with self._stats_lock:
            self._stats = {'files_moved': 0, 'files_skipped': 0, 'files_overwritten': 0, 'errors': 0}
        with self._moved_files_lock:
            self._moved_files.clear()
        with self._dest_lock:
            self._reserved_dests.clear()
            self._claimed_dests.clear()
        self._total_size_accumulator = 0
        self._error_files = []

        # Бэкап-директория сбрасывается на КАЖДЫЙ запуск (не создаётся в dry-run/read-only или при пустом списке)
        self._backup_dir = None
        is_dry_run = bool(
            self.settings.get("preview_mode", False)
            or self.settings.get("read_only_mode", False)
        )
        if not is_dry_run and files and self.settings.get("backup_before_processing", False):
            self._backup_dir = self._create_backup_dir(dest_root)

        start_time = time.monotonic()
        total = len(files)
        workers = self._resolve_worker_count(dest_root)
        use_threads = workers > 1 and total > 100

        if not is_dry_run and hasattr(self.file_ops, "begin_session"):
            self.file_ops.begin_session()
        try:
            if use_threads:
                self._run_threaded(files, dest_root, total, progress_callback, workers)
            else:
                self._run_single(files, dest_root, total, progress_callback)
        finally:
            if not is_dry_run and hasattr(self.file_ops, "end_session"):
                self.file_ops.end_session()

        # Откат — только после полной остановки рабочих потоков (и никогда в dry-run!)
        rollback_info = self._maybe_rollback(is_dry_run=is_dry_run)
        if (
            not is_dry_run
            and rollback_info[0] == 0
            and self.settings.get("save_original_locations", False)
            and self._moved_files
        ):
            self._save_original_locations(dest_root)
        return self._build_result(dest_root, total, rollback_info,
                                  time.monotonic() - start_time)

    def _save_original_locations(self, dest_root: Path) -> None:
        """Сохраняет карту исходных путей перемещённых файлов (JSON или CSV)."""
        fmt = str(self.settings.get("original_location_format", "JSON") or "JSON").upper()
        with self._moved_files_lock:
            records = list(self._moved_files)
        if not records:
            return
        try:
            dest_root.mkdir(parents=True, exist_ok=True)
            if fmt == "CSV":
                out_path = dest_root / "_original_locations.csv"
                with open(out_path, "w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["source", "destination", "size_bytes"])
                    for src, dst, size in records:
                        writer.writerow([str(src), str(dst), size])
            else:
                out_path = dest_root / "_original_locations.json"
                payload = [
                    {"source": str(src), "destination": str(dst), "size_bytes": size}
                    for src, dst, size in records
                ]
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False, indent=2)
            logger.info("Карта исходных путей сохранена: %s (%d записей)", out_path, len(records))
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.warning("Не удалось сохранить карту исходных путей: %s", exc)

    def pause(self) -> None:
        """Приостанавливает сортировку (действует и на рабочие потоки)."""
        self._pause_event.clear()

    def resume(self) -> None:
        """Возобновляет сортировку."""
        self._pause_event.set()

    def cancel(self) -> None:
        """Отменяет сортировку: новые задачи не ставятся, очередные отменяются."""
        logger.debug("SortFolderUseCase.cancel вызван")
        self._cancelled = True
        self._pause_event.set()
        with self._executor_lock:
            executor = self._executor
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
            logger.debug("Executor shutdown вызван")

    def update_settings(self, new_settings: Dict[str, Any]) -> None:
        """Обновляет настройки use case и процессоров."""
        self.settings.update(new_settings)
        if hasattr(self.media_processor, 'update_settings'):
            self.media_processor.update_settings(new_settings)
        if hasattr(self.generic_processor, 'update_settings'):
            self.generic_processor.update_settings(new_settings)

    # ------------------------------------------------------------------
    #  Режимы выполнения
    # ------------------------------------------------------------------
    def _run_single(self, files: List[FileItem], dest_root: Path, total: int,
                    progress_callback: Optional[Callable[[int, int, str, str], None]]) -> None:
        """Однопоточная обработка. При ошибке и включённом откате — остановка цикла."""
        processed = 0
        rollback_enabled = self.settings.get("rollback_on_error", True)
        last_emit = 0.0
        emit_interval = 0.1
        for file_item in files:
            if self._cancelled:
                logger.debug("Сортировка отменена, прекращаем обработку")
                break
            self._wait_if_paused()
            if self._cancelled:
                break
            processed += 1
            stop = False
            if not file_item.path.exists():
                logger.debug("Файл %s не существует, пропускаем", file_item.path)
                self._safe_stats_update('files_skipped')
            else:
                try:
                    if self._backup_dir:
                        if self._backup_file(file_item.path) is None:
                            raise RuntimeError(f"Не удалось создать резервную копию: {file_item.path}")
                    move_result = self._move_file(file_item, dest_root)
                    if move_result is None:
                        self._safe_stats_update('files_skipped')
                    else:
                        self._register_move(move_result)
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    self._handle_move_error(file_item, exc)
                    stop = rollback_enabled
            now = time.monotonic()
            if progress_callback and total > 0 and (
                processed == 1 or processed == total or stop or now - last_emit >= emit_interval
            ):
                last_emit = now
                progress_callback(processed, total, "Сортировка файлов", str(file_item.path))
            if stop:
                logger.warning("Ошибка при сортировке, останавливаем обработку для отката")
                break

    def _resolve_worker_count(self, dest_root: Path) -> int:
        configured = int(self.settings.get("thread_count", 0) or 0)
        if configured > 0:
            return min(configured, 16)
        if self._disk_detector is not None:
            try:
                profile = self._disk_detector.get_performance_profile(dest_root)
                return max(1, min(int(profile.move_threads), 8))
            except Exception:
                pass
        return max(2, min((os.cpu_count() or 4) // 2, 8))

    def _run_threaded(self, files: List[FileItem], dest_root: Path, total: int, progress_callback: Optional[Callable[[int, int, str, str], None]] = None, workers: Optional[int] = None) -> None:
        """
        Многопоточная обработка: постановка задач + сбор результатов.
        Прогресс считается по ЗАВЕРШЁННЫМ задачам (в порядке постановки).
        Возврат происходит только после остановки всех потоков (wait=True).
        """
        resolved_workers = max(2, workers if workers is not None else int(self.settings.get("thread_count", 2)))
        rollback_enabled = self.settings.get("rollback_on_error", True)
        batch_size = max(resolved_workers * 4, 32)
        executor = ThreadPoolExecutor(max_workers=resolved_workers)
        with self._executor_lock:
            self._executor = executor
        processed = 0
        last_emit = 0.0
        emit_interval = 0.1
        try:
            for offset in range(0, len(files), batch_size):
                if self._cancelled or self._abort_on_error:
                    break
                future_to_item: Dict[Future, FileItem] = {}
                for file_item in files[offset:offset + batch_size]:
                    if self._cancelled or self._abort_on_error:
                        break
                    self._wait_if_paused()
                    if self._cancelled or self._abort_on_error:
                        break
                    if not file_item.path.exists():
                        logger.debug("Файл %s не существует, пропускаем", file_item.path)
                        self._safe_stats_update('files_skipped')
                        processed += 1
                        now = time.monotonic()
                        if progress_callback and total > 0 and (
                            processed == 1 or processed == total or now - last_emit >= emit_interval
                        ):
                            last_emit = now
                            progress_callback(processed, total, "Сортировка файлов", str(file_item.path))
                        continue
                    try:
                        future = executor.submit(self._process_one_threaded, file_item, dest_root)
                        future_to_item[future] = file_item
                    except RuntimeError:
                        logger.debug("Executor остановлен, прекращаем постановку задач")
                        break

                for future, file_item in future_to_item.items():
                    processed += 1
                    had_error = self._collect_move_result(future, file_item)
                    now = time.monotonic()
                    if progress_callback and total > 0 and (
                        processed == 1 or processed == total or now - last_emit >= emit_interval
                    ):
                        last_emit = now
                        progress_callback(processed, total, "Сортировка файлов", str(file_item.path))
                    if had_error and rollback_enabled:
                        self._abort_on_error = True
                        for pending in future_to_item:
                            if pending is not future and not pending.done():
                                pending.cancel()
        finally:
            # Гарантированно дожидаемся рабочих потоков перед возможным откатом
            executor.shutdown(wait=True)
            with self._executor_lock:
                self._executor = None

    def _process_one_threaded(self, file_item: FileItem, dest_root: Path) -> Optional[MoveRecord]:
        """Создаёт резервную копию (если включена) и перемещает файл в рабочем потоке."""
        if self._backup_dir:
            if self._backup_file(file_item.path) is None:
                raise RuntimeError(f"Не удалось создать резервную копию: {file_item.path}")
        return self._move_file(file_item, dest_root)

    def _collect_move_result(self, future: Future, file_item: FileItem) -> bool:
        """Учитывает результат одной задачи перемещения. Возвращает True при ошибке."""
        try:
            move_result = future.result()
            if move_result is None:
                self._safe_stats_update('files_skipped')
            else:
                self._register_move(move_result)
            return False
        except CancelledError:
            if not self._cancelled:
                self._safe_stats_update('files_skipped')
            return False
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._handle_move_error(file_item, exc)
            return True

    # ------------------------------------------------------------------
    #  Перемещение
    # ------------------------------------------------------------------
    def _move_file(self, file_item: FileItem, dest_root: Path) -> Optional[MoveRecord]:
        """Выбирает процессор по категории и перемещает файл (пропускает уже находящиеся внутри dest_root)."""
        try:
            if file_item.path.resolve(strict=False).is_relative_to(dest_root.resolve(strict=False)):
                return None
        except Exception:
            pass
        if file_item.category in MEDIA_CATEGORIES:
            return self._move_media_file(file_item, dest_root)
        return self._move_generic_file(file_item, dest_root,
                                       file_item.category, file_item.subcategory)

    def _move_media_file(self, file_item: FileItem, dest_root: Path) -> Optional[MoveRecord]:
        """Перемещает медиа-файл, возвращает (source, dest, size) для отката."""
        dest_path = self.media_processor.get_target_path(file_item, dest_root)
        if dest_path is None:
            return None
        return self._perform_move(file_item, dest_path, dest_root)

    def _move_generic_file(self, file_item: FileItem, dest_root: Path,
                           category: str, subcategory: str) -> Optional[MoveRecord]:
        """Перемещает обычный файл, возвращает (source, dest, size) для отката или None при пропуске."""
        dest_path = self.generic_processor.get_target_path(
            file_item, dest_root, category, subcategory)
        if dest_path is None:
            return None
        return self._perform_move(file_item, dest_path, dest_root)

    def _perform_move(self, file_item: FileItem, dest_path: Path,
                      dest_root: Path) -> Optional[MoveRecord]:
        """
        Атомарное перемещение с проверкой результата.

        base_dir больше НЕ передаётся: старая проверка base_dir=dest_root.parent
        блокировала сортировку на другой диск и во вложенную папку назначения.
        Вместо неё точная защита: назначение строго внутри dest_root.

        Raises:
            RuntimeError: назначение вне dest_root или atomic_move вернул None.
        """
        self._wait_if_paused()
        if self._cancelled or self._abort_on_error:
            return None

        is_dry_run = bool(
            self.settings.get("preview_mode", False)
            or self.settings.get("read_only_mode", False)
        )
        if self.settings.get("auto_shorten_long_paths", True):
            max_len = int(self.settings.get("max_path_length", 260) or 260)
            dest_path = shorten_path_if_needed(dest_path, max_length=max_len)

        if not is_dry_run and self.settings.get("skip_locked_files", False):
            if self._is_file_locked(file_item.path):
                logger.info("Файл заблокирован, пропускаем: %s", file_item.path)
                return None

        conflict_strategy = self.settings.get("conflict_strategy", "suffix")
        reserved_key = None
        overwriting = False
        with self._dest_lock:
            candidate = dest_path
            candidate_key = normalize_dest_key(candidate)
            exists_on_disk = candidate.exists()
            in_session = candidate_key in self._reserved_dests or candidate_key in self._claimed_dests
            already_taken = in_session or (conflict_strategy != "overwrite" and exists_on_disk)
            if already_taken:
                if conflict_strategy == "skip":
                    return None
                occupied = self._reserved_dests | self._claimed_dests
                candidate = get_unique_destination(
                    candidate.parent, candidate.name, reserved=occupied
                )
                candidate_key = normalize_dest_key(candidate)
            elif conflict_strategy == "overwrite" and exists_on_disk:
                overwriting = True
            dest_path = candidate
            self._reserved_dests.add(candidate_key)
            self._claimed_dests.add(candidate_key)
            reserved_key = candidate_key

        try:
            try:
                dest_path.resolve(strict=False).relative_to(dest_root.resolve(strict=False))
            except ValueError as exc:
                raise RuntimeError(
                    f"Путь назначения вне целевой папки: {dest_path}") from exc
            if is_dry_run:
                logger.debug("[DRY-RUN] %s -> %s", file_item.path, dest_path)
                if overwriting:
                    self._safe_stats_update('files_overwritten')
                return (file_item.path, dest_path, file_item.size)
            moved = self.file_ops.atomic_move(
                file_item.path, dest_path,
                min_free_space_mb=self.settings.get("min_free_space_mb", 100),
            )
            if moved is None:
                if self.settings.get("skip_locked_files", False) and self._is_file_locked(file_item.path):
                    logger.info("Файл заблокирован при перемещении, пропускаем: %s", file_item.path)
                    return None
                # Неудача перемещения — ошибка, а не "пропуск": запускает откат
                raise RuntimeError(
                    f"Не удалось переместить файл (atomic_move вернул None): {file_item.path}")
            if overwriting:
                self._safe_stats_update('files_overwritten')
            return (file_item.path, moved, file_item.size)
        finally:
            if reserved_key is not None:
                with self._dest_lock:
                    self._reserved_dests.discard(reserved_key)

    @staticmethod
    def _is_file_locked(path: Path) -> bool:
        """Проверяет, занят ли файл другим процессом (best-effort)."""
        try:
            with open(path, "r+b"):
                return False
        except PermissionError:
            return True
        except OSError:
            return False

    def _register_move(self, move_result: MoveRecord) -> None:
        """Регистрирует успешное перемещение для отката и статистики."""
        source_path, dest_path, size = move_result
        with self._moved_files_lock:
            self._moved_files.append((source_path, dest_path, size))
        self._total_size_accumulator += size
        self._safe_stats_update('files_moved')

    # ------------------------------------------------------------------
    #  Откат и результат
    # ------------------------------------------------------------------
    def _maybe_rollback(self, is_dry_run: bool = False) -> Tuple[int, int]:
        """Откат при ошибках (если включён и не dry-run). Возвращает (число файлов, байты)."""
        if is_dry_run:
            return 0, 0
        with self._stats_lock:
            errors = self._stats['errors']
        if errors == 0 or self._cancelled:
            return 0, 0
        if not self.settings.get("rollback_on_error", True):
            return 0, 0
        logger.warning("Ошибка при сортировке, выполняется откат...")
        return self._rollback_moved_files()

    def _rollback_moved_files(self) -> Tuple[int, int]:
        """
        Возвращает перемещённые файлы обратно. Thread-safe.
        Вызывать ТОЛЬКО после остановки всех рабочих потоков.
        Returns:
            (rolled_back_count, rolled_back_bytes)
        """
        with self._moved_files_lock:
            files_to_rollback = list(self._moved_files)
            self._moved_files.clear()
        rolled_back = 0
        rolled_back_bytes = 0
        logger.warning("Откат %d перемещённых файлов...", len(files_to_rollback))
        # Список хранит (source, dest, size) — порядок распаковки строго тот же
        for source_path, dest_path, size in reversed(files_to_rollback):
            try:
                if not dest_path.exists():
                    logger.error("Откат невозможен, файл не найден: %s", dest_path)
                    continue
                source_path.parent.mkdir(parents=True, exist_ok=True)
                restored = self.file_ops.atomic_move(
                    dest_path, source_path, min_free_space_mb=0, record_journal=False)
                if restored is not None:
                    rolled_back += 1
                    rolled_back_bytes += size
                    logger.debug("Откат: %s -> %s", dest_path, source_path)
                else:
                    logger.error("Не удалось вернуть файл: %s -> %s", dest_path, source_path)
            except Exception as exc:  # pylint: disable=broad-exception-caught
                logger.error("Ошибка отката %s -> %s: %s", dest_path, source_path, exc)
        return rolled_back, rolled_back_bytes

    def _build_result(self, dest_root: Path, total: int,
                      rollback_info: Tuple[int, int], duration: float) -> SortResult:
        """Собирает итоговый SortResult (единая точка для обоих режимов)."""
        rolled_back, rolled_back_bytes = rollback_info
        result = SortResult()
        with self._stats_lock:
            result.files_moved = max(0, self._stats['files_moved'] - rolled_back)
            result.files_skipped = self._stats['files_skipped']
            result.files_overwritten = self._stats.get('files_overwritten', 0)
            result.errors_count = self._stats['errors']
        result.total_files = total
        result.rolled_back = rolled_back
        result.cancelled = self._cancelled
        result.total_size_mb = max(
            0, self._total_size_accumulator - rolled_back_bytes) / (1024 * 1024)
        result.duration_seconds = duration
        result.average_speed_mb_per_sec = (
            result.total_size_mb / duration if duration > 0 else 0.0
        )
        result.destination_path = str(dest_root)
        result.error_files = list(self._error_files)
        return result

    # ------------------------------------------------------------------
    #  Резервные копии
    # ------------------------------------------------------------------
    def _create_backup_dir(self, dest_root: Path) -> Path:
        """Создаёт директорию для резервных копий."""
        custom_backup = str(self.settings.get("backup_folder", "") or "").strip()
        backup_dir = Path(custom_backup) if custom_backup else (dest_root / "_BACKUP")
        backup_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Директория резервных копий создана: %s", backup_dir)
        return backup_dir

    def _backup_file(self, source: Path) -> Optional[Path]:
        """Создаёт резервную копию файла перед перемещением без перезаписи коллизий."""
        if not self._backup_dir:
            return None
        backup_path: Optional[Path] = None
        try:
            name = f"{source.stem}_{source.stat().st_mtime_ns}{source.suffix}"
            with self._backup_lock:
                backup_path = get_unique_destination(self._backup_dir, name)
                backup_path.touch()
            shutil.copy2(source, backup_path)
            logger.debug("Резервная копия создана: %s -> %s", source, backup_path)
            return backup_path
        except Exception as exc:  # pylint: disable=broad-exception-caught
            if backup_path is not None:
                try:
                    backup_path.unlink(missing_ok=True)
                except OSError:
                    pass
            logger.error("Ошибка создания резервной копии %s: %s", source, exc)
            return None

    # ------------------------------------------------------------------
    #  Служебные
    # ------------------------------------------------------------------
    def _safe_stats_update(self, key: str, value: int = 1) -> None:
        """Thread-safe обновление счётчиков статистики."""
        with self._stats_lock:
            self._stats[key] += value

    def _handle_move_error(self, file_item: FileItem, error: Exception) -> None:
        """Единый учёт ошибки перемещения: лог, счётчик, список файлов."""
        logger.error("Ошибка перемещения %s: %s", file_item.path, error)
        self._safe_stats_update('errors')
        self._error_files.append(str(file_item.path))

    def _wait_if_paused(self) -> None:
        """Ожидание, пока операция на паузе (с выходом при отмене)."""
        while not self._pause_event.is_set() and not self._cancelled:
            self._pause_event.wait(0.1)
