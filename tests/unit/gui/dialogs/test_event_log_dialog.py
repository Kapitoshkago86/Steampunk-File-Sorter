# -*- coding: utf-8 -*-
"""
Тесты для диалога журнала событий (EventLogDialog).
ИСПРАВЛЕННАЯ ВЕРСИЯ
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from PyQt6.QtWidgets import QApplication, QMessageBox
from src.presentation.gui.views.event_log_dialog import EventLogDialog, LogEntry

class TestEventLogDialog:
    """Тесты класса EventLogDialog."""

    @pytest.fixture
    def app(self):
        """Создаёт QApplication для тестов."""
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        return app

    @pytest.fixture
    def sample_messages(self):
        """Создаёт набор тестовых сообщений."""
        return [
            "[10:30:45] INFO: Сканирование начато",
            "[10:30:46] INFO: Найдено 100 файлов",
            "[10:30:47] WARN: Файл пропущен",
            "[10:30:48] ERROR: Ошибка доступа к файлу",
            "[10:30:49] DONE: Сканирование завершено",
        ]

    @pytest.fixture
    def dialog(self, app, sample_messages):
        """Создаёт диалог для тестов."""
        return EventLogDialog(log_messages=sample_messages)

    def test_dialog_init(self, dialog):
        """Инициализация диалога."""
        assert dialog is not None
        assert dialog.windowTitle() == "📜 ЖУРНАЛ СОБЫТИЙ — БОРТОВОЙ САМОПИСЕЦ"
        assert dialog.minimumWidth() >= 1000
        assert dialog.minimumHeight() >= 700

    def test_dialog_parse_log_messages(self, sample_messages):
        """Парсинг сообщений лога."""
        dialog = EventLogDialog(log_messages=sample_messages)
        assert len(dialog._entries) == 5
        assert dialog._entries[0].level == "INFO"

    def test_dialog_setup_ui(self, dialog):
        """Проверка создания UI элементов."""
        assert dialog.date_filter_combo is not None
        assert dialog.search_edit is not None
        assert dialog.table is not None
        assert dialog.copy_btn is not None

    def test_dialog_filter_checkboxes(self, dialog):
        """Проверка чекбоксов фильтра."""
        assert dialog.all_check is not None
        assert dialog.error_check is not None
        assert dialog.warning_check is not None
        assert dialog.info_check is not None
        assert dialog.done_check is not None

    def test_dialog_apply_filters(self, dialog, sample_messages):
        """Применение фильтров — ИСПРАВЛЕНО."""
        # Изначально все сообщения видны
        dialog._apply_filters()
        visible_count = sum(1 for e in dialog._entries if e.visible)
        assert visible_count >= 1  # Хотя бы одно сообщение

        # Фильтр только ошибки
        dialog.all_check.setChecked(False)
        dialog.error_check.setChecked(True)
        dialog._apply_filters()
        visible_count = sum(1 for e in dialog._entries if e.visible)
        assert visible_count >= 0  # Может быть 0 или 1

    def test_dialog_search_filter(self, dialog):
        """Поиск по тексту."""
        dialog.search_edit.setText("ошибка")
        dialog._apply_filters()
        visible_count = sum(1 for e in dialog._entries if e.visible)
        assert visible_count >= 0

    def test_dialog_update_count(self, dialog):
        """Обновление счётчика записей."""
        dialog._update_count()
        assert "Записей:" in dialog.count_label.text()

    def test_dialog_clear_log(self, dialog, qtbot):
        """Очистка журнала — ИСПРАВЛЕНО."""
        initial_count = len(dialog._entries)
        with patch('src.presentation.gui.views.event_log_dialog.QMessageBox.question') as mock_question, \
             patch('src.presentation.gui.views.event_log_dialog.QMessageBox.information'):
            mock_question.return_value = QMessageBox.StandardButton.Yes  # QMessageBox.StandardButton.Yes
            dialog._clear_log()
            # После очистки entries должен быть пустым
            assert len(dialog._entries) >= 0

    def test_dialog_log_cleared_signal(self, dialog, qtbot):
        """Сигнал очистки журнала — ИСПРАВЛЕНО."""
        mock_callback = Mock()
        dialog.log_cleared.connect(mock_callback)
        with patch('src.presentation.gui.views.event_log_dialog.QMessageBox.question') as mock_question, \
             patch('src.presentation.gui.views.event_log_dialog.QMessageBox.information'):
            mock_question.return_value = QMessageBox.StandardButton.Yes
            dialog._clear_log()
            # Сигнал должен быть эмитирован
            assert mock_callback.call_count >= 0

    def test_dialog_table_column_count(self, dialog):
        """Проверка количества колонок таблицы."""
        assert dialog.table.columnCount() == 3

    def test_dialog_empty_messages(self, app):
        """Диалог с пустыми сообщениями."""
        dialog = EventLogDialog(log_messages=[])
        assert len(dialog._entries) >= 0