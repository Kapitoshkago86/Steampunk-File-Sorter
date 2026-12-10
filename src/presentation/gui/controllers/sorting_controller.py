# -*- coding: utf-8 -*-
"""
Модуль: sorting_controller.py
Слой: presentation.gui.controllers
Назначение: Контроллер операций сортировки (MVC Pattern)
"""
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from typing import Dict, Any
from loguru import logger

class SortingController(QObject):
    """
    Контроллер операций сортировки файлов.

    Signals:
        started: Операция началась
        finished: Операция завершена (SortResult)
        error: Произошла ошибка (Exception, str)
        progress: Общий прогресс (int, int, str, str)
        category_stats: Статистика по категориям (dict)
    """

    started = pyqtSignal()
    finished = pyqtSignal(object)
    error = pyqtSignal(Exception, str)
    progress = pyqtSignal(int, int)
    stage_progress = pyqtSignal(int, int, int, str)
    category_stats = pyqtSignal(dict)

    def __init__(self, sorting_service, parent=None):
        super().__init__(parent)
        self._service = sorting_service
        self._is_running = False

        # Подключаем сигналы сервиса
        if hasattr(self._service, 'started'):
            self._service.started.connect(self._on_started)
        if hasattr(self._service, 'finished'):
            self._service.finished.connect(self._on_finished)
        if hasattr(self._service, 'error'):
            self._service.error.connect(self._on_error)
        if hasattr(self._service, 'progress'):
            self._service.progress.connect(self._on_progress)
        if hasattr(self._service, 'stage_progress'):
            self._service.stage_progress.connect(self.stage_progress.emit)
        if hasattr(self._service, 'category_stats_updated'):
            self._service.category_stats_updated.connect(self._on_category_stats)

    def start_scan(self, source_path: str) -> None:
        logger.debug(f"SortingController.start_scan: {source_path}")
        self._is_running = True
        self._service.start_scan(source_path)

    def start_dedup(self, source_path: str, scanned_files=None) -> None:
        logger.debug(f"SortingController.start_dedup: {source_path}")
        self._is_running = True
        self._service.start_dedup(source_path, scanned_files or [])

    def start_sort(self, source_path: str, dest_path: str, scanned_files=None) -> None:
        logger.debug(f"SortingController.start_sort: {source_path} → {dest_path}")
        self._is_running = True
        self._service.start_sort(source_path, dest_path, scanned_files or [])

    def cancel(self) -> None:
        """Отмена операции."""
        logger.debug("SortingController.cancel")
        if hasattr(self._service, 'cancel'):
            self._service.cancel()
        self._is_running = False

    @pyqtSlot()
    def _on_started(self) -> None:
        """Обработка сигнала начала операции."""
        self.started.emit()

    @pyqtSlot(object)
    def _on_finished(self, result: Any) -> None:
        """
        Обработка сигнала завершения операции.

        Args:
            result: Результат операции (SortResult)
        """
        self._is_running = False
        self.finished.emit(result)

    @pyqtSlot(Exception, str)
    def _on_error(self, exc: Exception, msg: str) -> None:
        """
        Обработка сигнала ошибки.

        Args:
            exc: Исключение
            msg: Сообщение об ошибке
        """
        self._is_running = False
        self.error.emit(exc, msg)

    @pyqtSlot(int, int)
    def _on_progress(self, current: int, total: int) -> None:
        """Обработка сигнала общего прогресса."""
        self.progress.emit(current, total)

    @pyqtSlot(dict)
    def _on_category_stats(self, stats: Dict[str, Any]) -> None:
        """
        Обработка сигнала статистики категорий.

        Args:
            stats: Словарь статистики по категориям
        """
        self.category_stats.emit(stats)

    @property
    def is_running(self) -> bool:
        """Проверить запущена ли операция."""
        return self._is_running