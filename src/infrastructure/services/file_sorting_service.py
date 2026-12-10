# -*- coding: utf-8 -*-
"""
Модуль: file_sorting_service.py
Слой: infrastructure.services
Назначение: Потокобезопасный сервис сортировки с сигналами и безопасной отменой.
"""
import time
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QThread
from pathlib import Path
from typing import Optional, List, Dict, Any
from loguru import logger
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.application.dtos.sort_result import SortResult
from src.domain.entities.file_item import FileItem


class FileSortingWorker(QObject):
    """
    Рабочий поток для выполнения операций сортировки.
    Улучшена обработка ошибок – при возникновении исключения поток корректно завершается.
    """
    overall_progress = pyqtSignal(int, int)
    stage_progress = pyqtSignal(int, int, int, str)
    status_message = pyqtSignal(str)
    operation_message = pyqtSignal(str)
    category_stats_updated = pyqtSignal(dict)
    finished = pyqtSignal(object)
    error = pyqtSignal(Exception, str)

    def __init__(self, orchestrator: SortingOrchestrator):
        super().__init__()
        self.orchestrator = orchestrator
        self._cancelled = False
        self._last_category_update_time = 0.0
        self._category_update_interval = 1.0
        self._last_operation_msg_time = 0.0
        self._last_status_msg_time = 0.0
        self._source_path: str = ""
        self._dest_path: Optional[str] = None
        self._mode: str = "scan"
        self._scanned_files: Optional[List[FileItem]] = None

    def setup(self, source_path: str, dest_path: Optional[str] = None,
              mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        self._cancelled = False
        self._source_path = source_path
        self._dest_path = dest_path
        self._mode = mode
        self._scanned_files = scanned_files

    @pyqtSlot()
    def do_work(self) -> None:
        self.run(self._source_path, self._dest_path, self._mode, self._scanned_files)

    def run(self, source_path: str, dest_path: Optional[str] = None,
            mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        logger.debug(f"Worker.run: mode={mode}, source={source_path}, thread={QThread.currentThread()}")
        try:
            self._last_category_update_time = 0.0

            def progress_callback(current: int, total: int, stage: str, filename: str = "") -> None:
                if self._cancelled:
                    return
                now = time.time()
                self.overall_progress.emit(current, total)

                if now - self._last_status_msg_time >= 0.8:   # уменьшена частота обновлений статуса
                    self.status_message.emit(stage)
                    self._last_status_msg_time = now

                if filename and now - self._last_operation_msg_time >= 0.3:
                    self.operation_message.emit(filename)
                    self._last_operation_msg_time = now

                if stage == "Сканирование файлов":
                    if now - self._last_category_update_time >= self._category_update_interval:
                        stats = self.orchestrator.get_current_category_stats()
                        self.category_stats_updated.emit(stats)
                        self._last_category_update_time = now

                stage_map = {
                    "Сканирование файлов": 1,
                    "Поиск дубликатов": 2,
                    "Удаление дубликатов": 2,
                    "Сортировка файлов": 3,
                }
                stage_num = stage_map.get(stage, 0)
                if stage_num:
                    self.stage_progress.emit(stage_num, current, total, f"{stage}: {current}/{total}")

            result: Optional[SortResult] = None
            t_start = time.monotonic()
            if mode == "scan":
                files = self.orchestrator.execute_scan(Path(source_path), progress_callback)
                stats = self.orchestrator.get_current_category_stats()
                total_size_mb = sum(f.size for f in files) / (1024 * 1024)
                result = SortResult(
                    scanned_files=files,
                    total_files=len(files),
                    total_size_mb=total_size_mb,
                    category_stats=stats,
                    duration_seconds=time.monotonic() - t_start,
                    cancelled=self._cancelled,
                )
                self.category_stats_updated.emit(stats)
                self.finished.emit(result)
            elif mode == "dedup":
                if scanned_files is None:
                    raise ValueError("No scanned files for dedup")
                found, removed, saved, errors = self.orchestrator.execute_dedup(
                    scanned_files, progress_callback
                )
                result = SortResult(
                    total_files=len(scanned_files),
                    duplicates_found=found,
                    duplicates_removed=removed,
                    space_saved_mb=saved / (1024 * 1024),
                    errors_count=errors,
                    duration_seconds=time.monotonic() - t_start,
                    cancelled=self._cancelled,
                )
                self.finished.emit(result)
            elif mode == "sort":
                if scanned_files is None or dest_path is None:
                    raise ValueError("Missing scanned files or destination")
                result = self.orchestrator.execute_sort(
                    scanned_files, Path(dest_path), progress_callback
                )
                if result is not None and self._cancelled:
                    result.cancelled = True
                self.finished.emit(result)
            else:
                raise ValueError(f"Unknown mode: {mode}")
        except Exception as e:
            logger.error(f"Worker error: {e}")
            self._cancelled = True   # гарантируем, что поток не останется в подвисшем состоянии
            self.error.emit(e, str(e))

    def cancel(self) -> None:
        self._cancelled = True
        self.orchestrator.cancel()


class FileSortingService(QObject):
    """
    Сервис сортировки файлов. Управляет рабочим потоком и пробрасывает сигналы.
    Теперь предотвращает повторный запуск активной операции с уведомлением,
    а также корректно очищает ресурсы при отмене и завершении.
    """
    started = pyqtSignal()
    finished = pyqtSignal(object)
    error = pyqtSignal(Exception, str)
    progress = pyqtSignal(int, int)
    stage_progress = pyqtSignal(int, int, int, str)
    operation_message = pyqtSignal(str)
    category_stats_updated = pyqtSignal(dict)
    status_message = pyqtSignal(str)

    def __init__(self, orchestrator: SortingOrchestrator, parent=None):
        super().__init__(parent)
        self.orchestrator = orchestrator
        self._thread: Optional[QThread] = None
        self._worker: Optional[FileSortingWorker] = None
        self._operation_active = False
        self._current_mode: Optional[str] = None
        self._cleaned_up = True   # флаг для предотвращения двойной очистки

    @property
    def is_running(self) -> bool:
        """Выполняется ли сейчас фоновая операция."""
        return self._operation_active

    @property
    def current_mode(self) -> Optional[str]:
        """Текущий режим выполняемой операции (scan/dedup/sort) или None."""
        return self._current_mode

    def start_scan(self, source_path: str) -> None:
        self._start_operation(source_path=source_path, mode="scan")

    def start_dedup(self, source_path: str, scanned_files: List[FileItem]) -> None:
        self._start_operation(source_path=source_path, mode="dedup", scanned_files=scanned_files)

    def start_sort(self, source_path: str, dest_path: str, scanned_files: List[FileItem]) -> None:
        self._start_operation(source_path=source_path, dest_path=dest_path,
                             mode="sort", scanned_files=scanned_files)

    def _start_operation(self, source_path: str, dest_path: Optional[str] = None,
                        mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        if self._operation_active:
            logger.warning("Operation already active")
            self.error.emit(RuntimeError("Already in operation"), "Уже выполняется операция")
            return

        self._operation_active = True
        self._current_mode = mode
        self._cleaned_up = False
        self._thread = QThread()
        self._worker = FileSortingWorker(self.orchestrator)
        self._worker.moveToThread(self._thread)

        # Подключаем сигналы
        self._worker.overall_progress.connect(self.progress)
        self._worker.stage_progress.connect(self.stage_progress)
        self._worker.status_message.connect(self.status_message)
        self._worker.operation_message.connect(self.operation_message)
        self._worker.category_stats_updated.connect(self.category_stats_updated)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)

        self._worker.setup(source_path, dest_path, mode, scanned_files)
        self._thread.started.connect(self._worker.do_work)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._cleanup)
        self._thread.start()
        self.started.emit()
        logger.debug(f"Operation started: mode={mode}")

    def pause(self) -> None:
        self.orchestrator.pause()

    def resume(self) -> None:
        self.orchestrator.resume()

    def cancel(self) -> None:
        logger.debug("FileSortingService.cancel called")
        self.orchestrator.cancel()
        if self._worker:
            self._worker.cancel()
        if self._thread and self._thread.isRunning():
            self._thread.quit()

    def update_settings(self, settings: Dict[str, Any]) -> None:
        self.orchestrator.update_settings(settings)

    def _on_finished(self, result: SortResult) -> None:
        self._stop_thread()
        self.finished.emit(result)

    def _on_error(self, exception: Exception, message: str) -> None:
        self._stop_thread()
        self.error.emit(exception, message)

    def _stop_thread(self) -> None:
        if self._thread and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
        self._cleanup()

    def cleanup(self) -> None:
        """Корректно отменяет активную операцию и освобождает поток."""
        self.cancel()
        self._stop_thread()

    def _cleanup(self) -> None:
        """Единоразовая очистка ресурсов потока (никогда не удаляет работающий QThread)."""
        if self._cleaned_up:
            return
        self._cleaned_up = True
        self._operation_active = False
        self._current_mode = None
        if self._thread:
            if not self._thread.isRunning():
                self._thread.deleteLater()
            self._thread = None
        if self._worker:
            self._worker = None
