# -*- coding: utf-8 -*-
"""
Модуль: file_sorting_service.py
Слой: infrastructure.services
Назначение: Сервис сортировки файлов с прямыми сигналами (без буферизации).
           Простая и надёжная версия, которая не должна вызывать зависаний.
"""

import time
from PyQt6.QtCore import QObject, pyqtSignal, QThread
from pathlib import Path
from typing import Optional, List, Dict, Any
from loguru import logger

from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator
from src.application.dtos.sort_result import SortResult
from src.domain.entities.file_item import FileItem


class FileSortingWorker(QObject):
    """
    Рабочий поток для выполнения операций сортировки.
    Испускает сигналы напрямую (без очередей).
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

    def run(self, source_path: str, dest_path: Optional[str] = None,
            mode: str = "scan", scanned_files: Optional[List[FileItem]] = None) -> None:
        logger.debug(f"FileSortingWorker.run: mode={mode}, source={source_path}")
        try:
            self._cancelled = False

            def progress_callback(current: int, total: int, stage: str, filename: str = "") -> None:
                if self._cancelled:
                    return
                # Прямые сигналы – будут доставлены в главный поток
                self.overall_progress.emit(current, total)
                self.status_message.emit(stage)

                stage_map = {
                    "Сканирование файлов": 1,
                    "Поиск дубликатов": 2,
                    "Удаление дубликатов": 2,
                    "Сортировка файлов": 3,
                }
                stage_num = stage_map.get(stage, 0)
                if stage_num:
                    self.stage_progress.emit(stage_num, current, total, f"{stage}: {current}/{total}")

                if filename:
                    self.operation_message.emit(filename)

                # Статистика категорий каждые 10 файлов
                if stage == "Сканирование файлов" and current % 10 == 0:
                    stats = self.orchestrator.get_current_category_stats()
                    self.category_stats_updated.emit(stats)

            result: Optional[SortResult] = None

            if mode == "scan":
                files = self.orchestrator.execute_scan(Path(source_path), progress_callback)
                result = SortResult(scanned_files=files, total_files=len(files))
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

        self._thread.started.connect(
            lambda: self._worker.run(
                source_path=source_path,
                dest_path=dest_path,
                mode=mode,
                scanned_files=scanned_files
            )
        )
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
            if not self._thread.wait(5000):
                logger.warning("Thread did not finish in time, terminating...")
                self._thread.terminate()
                self._thread.wait()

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