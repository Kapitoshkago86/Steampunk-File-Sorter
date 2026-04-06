# -*- coding: utf-8 -*-
"""
Модуль: file_sorting_service.py
Слой: infrastructure.services
Назначение: Сервис сортировки файлов с сигналами.
ИСПРАВЛЕНО: Добавлен троттлинг обновлений категорий (не чаще 1 раза в секунду).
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
    ИСПРАВЛЕНО: Троттлинг обновлений категорий (не чаще 1 раза в секунду).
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
        self._last_category_update_time = 0
        self._category_update_interval = 1.0
        self._last_operation_msg_time = 0
        self._last_status_msg_time = 0
        self._source_path: str = ""
        self._dest_path: Optional[str] = None
        self._mode: str = "scan"
        self._scanned_files: Optional[List[FileItem]] = None

    def setup(self, source_path: str, dest_path: Optional[str] = None,
              mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        """Устанавливает параметры операции перед запуском."""
        self._source_path = source_path
        self._dest_path = dest_path
        self._mode = mode
        self._scanned_files = scanned_files

    @pyqtSlot()
    def do_work(self) -> None:
        """Слот, вызываемый из рабочего потока. Гарантирует выполнение в правильном потоке."""
        self.run(self._source_path, self._dest_path, self._mode, self._scanned_files)

    def run(self, source_path: str, dest_path: Optional[str] = None,
            mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        logger.debug(f"FileSortingWorker.run: mode={mode}, source={source_path}, thread={QThread.currentThread()}")
        try:
            self._cancelled = False
            self._last_category_update_time = 0

            def progress_callback(current: int, total: int, stage: str, filename: str = "") -> None:
                if self._cancelled:
                    return

                _now = time.time()
                self.overall_progress.emit(current, total)

                if _now - self._last_status_msg_time >= 0.5:
                    self.status_message.emit(stage)
                    self._last_status_msg_time = _now

                if filename and _now - self._last_operation_msg_time >= 0.2:
                    self.operation_message.emit(filename)
                    self._last_operation_msg_time = _now

                if stage == "Сканирование файлов":
                    current_time = time.time()
                    if (current_time - self._last_category_update_time >= self._category_update_interval):
                        stats = self.orchestrator.get_current_category_stats()
                        self.category_stats_updated.emit(stats)
                        self._last_category_update_time = current_time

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
            if mode == "scan":
                files = self.orchestrator.execute_scan(Path(source_path), progress_callback)
                result = SortResult(scanned_files=files, total_files=len(files))
                stats = self.orchestrator.get_current_category_stats()
                self.category_stats_updated.emit(stats)
                self.finished.emit(result)
            elif mode == "dedup":
                if scanned_files is None:
                    raise ValueError("No scanned files for dedup")
                found, removed, saved, errors = self.orchestrator.execute_dedup(
                    scanned_files, progress_callback
                )
                result = SortResult(
                    duplicates_found=found,
                    duplicates_removed=removed,
                    space_saved_mb=saved / (1024 * 1024),
                    errors_count=errors
                )
                self.finished.emit(result)
            elif mode == "sort":
                if scanned_files is None or dest_path is None:
                    raise ValueError("Missing scanned files or destination")
                result = self.orchestrator.execute_sort(
                    scanned_files, Path(dest_path), progress_callback
                )
                self.finished.emit(result)
        except Exception as e:
            logger.error(f"Worker error: {e}")
            if not self._cancelled:
                self.error.emit(e, str(e))

    def cancel(self) -> None:
        self._cancelled = True
        self.orchestrator.cancel()

class FileSortingService(QObject):
    """
    Сервис сортировки файлов. Управляет рабочим потоком и пробрасывает сигналы.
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
            logger.warning("Operation already active, ignoring start")
            return

        self._operation_active = True
        self._thread = QThread()
        self._worker = FileSortingWorker(self.orchestrator)
        self._worker.moveToThread(self._thread)

        # Подключаем сигналы воркера к своим
        self._worker.overall_progress.connect(self.progress)
        self._worker.stage_progress.connect(self.stage_progress)
        self._worker.status_message.connect(self.status_message)
        self._worker.operation_message.connect(self.operation_message)
        self._worker.category_stats_updated.connect(self.category_stats_updated)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)

        self._worker.setup(source_path, dest_path, mode, scanned_files)
        self._thread.started.connect(self._worker.do_work)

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
            # Безопасное завершение: сначала пробуем quit()
            self._thread.quit()
            # Ждём до 10 секунд (увеличено с 5 для безопасности)
            if not self._thread.wait(10000):
                logger.critical("Thread did not finish in 10 seconds, forcing termination...")
                # Только в крайнем случае используем terminate()
                self._thread.terminate()
                self._thread.wait(2000)

    def update_settings(self, settings: Dict[str, Any]) -> None:
        self.orchestrator.update_settings(settings)

    def _on_finished(self, result: SortResult) -> None:
        self.finished.emit(result)
        self._stop_thread()

    def _on_error(self, exception: Exception, message: str) -> None:
        self.error.emit(exception, message)
        self._stop_thread()

    def _stop_thread(self) -> None:
        if self._thread and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
            self._cleanup()

    def _cleanup(self) -> None:
        self._operation_active = False
        if self._thread:
            self._thread.deleteLater()
            self._thread = None
        if self._worker:
            self._worker.deleteLater()
            self._worker = None
