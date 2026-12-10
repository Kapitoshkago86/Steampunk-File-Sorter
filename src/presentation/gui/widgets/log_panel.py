# -*- coding: utf-8 -*-
"""
Модуль: log_panel.py
Слой: presentation.gui.widgets
Назначение: Панель журнала событий с цветовой дифференциацией по уровням,
фильтрацией по тексту и уровню, возможностью копирования и двойным кликом по ошибкам.
Добавлена пакетная вставка сообщений для оптимизации.
Отображает имена сканируемых файлов в реальном времени.
"""
import html
import time
import re
from collections import deque
from datetime import datetime
from PyQt6.QtCore import Qt, QEvent, pyqtSignal, QTimer
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTextEdit, QMenu, QApplication

# ──────────────────────────────────────────────────────────────
# Троттлинг обновления дисплея (не чаще 1 раза в 0.5 сек)
# ──────────────────────────────────────────────────────────────
DISPLAY_UPDATE_INTERVAL = 0.5

# ──────────────────────────────────────────────────────────────
# Максимум FILE-сообщений за один пакет (защита от flood)
# ──────────────────────────────────────────────────────────────
MAX_FILE_MESSAGES_PER_BATCH = 50

class LogEntry:
    def __init__(self, timestamp: float, level: str, text: str, html: str):
        self.timestamp = timestamp
        self.level = level
        self.text = text
        self.html = html
        self.visible = True

class LogPanel(QWidget):
    """Панель журнала событий с цветовой дифференциацией и возможностью копирования."""
    error_double_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        hdr = QLabel("  ◈  БОРТОВОЙ ЖУРНАЛ МАШИНЫ")
        hdr.setFixedHeight(26)
        hdr.setStyleSheet("font-family:Georgia; font-size:12px; font-weight:bold; "
                         "color:#f0d470; letter-spacing:2px; background:#1f1105; "
                         "border-bottom:1px solid #5c3a10;")
        lo.addWidget(hdr)
        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.setStyleSheet("""
QTextEdit {
    background: #120a05;
    color: #d8c890;
    font-family: 'Courier New';
    font-size: 11px;
    border: none;
    padding: 4px;
    selection-background-color: #5a3810;
    selection-color: #fff2b0;
}
QScrollBar:vertical { background:#120a05; width:10px; border:none; }
QScrollBar::handle:vertical { background:#5c3a10; border-radius:3px; min-height:25px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
""")
        self._text.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._text.customContextMenuRequested.connect(self._show_context_menu)
        self._text.viewport().installEventFilter(self)
        lo.addWidget(self._text, 1)
        self._entries: deque[LogEntry] = deque(maxlen=1000)
        self._filter_text = ""
        self._show_error = True
        self._show_warn = True
        self._show_info = True
        self._show_done = True
        self._show_scan = True
        self._file_message_count = 0  # Счётчик FILE-сообщений за пакет

        # Троттлинг обновления дисплея только при перестройке фильтров/переполнении
        self._needs_rebuild = False
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.timeout.connect(self._update_display)

    def clear(self) -> None:
        """Безопасно очищает журнал и сбрасывает отложенную перестройку."""
        if self._update_timer.isActive():
            self._update_timer.stop()
        self._needs_rebuild = False
        self._entries.clear()
        self._text.clear()

    def log(self, text: str, level="INFO"):
        """Добавляет одно сообщение в журнал (для совместимости)."""
        self.append_messages([(level, text)])

    def append_messages(self, messages: list):
        """Добавляет пакет сообщений в журнал с троттлингом и защитой от flood."""
        colors = {
            "INFO": "#40e820",
            "WARN": "#e8a020",
            "ERROR": "#e83010",
            "DONE": "#20d0a0",
            "SCAN": "#60a0e0",
            "DUP": "#a060e0",
            "FILE": "#909090"
        }
        ts = time.time()
        timestamp = time.strftime("%H:%M:%S")

        # Защита от flood FILE-сообщений
        file_count = sum(1 for level, _ in messages if level == "FILE")
        if file_count > MAX_FILE_MESSAGES_PER_BATCH:
            # Пропускаем первые N и добавляем сводку
            added = 0
            for level, text in messages:
                if level == "FILE":
                    if added < MAX_FILE_MESSAGES_PER_BATCH:
                        self._append_single(ts, timestamp, level, text, colors)
                        added += 1
                else:
                    self._append_single(ts, timestamp, level, text, colors)
            skipped = file_count - MAX_FILE_MESSAGES_PER_BATCH
            summary_text = f"... ещё {skipped} файлов (ограничение журнала)"
            entry = LogEntry(
                ts, "SCAN", summary_text,
                f'<span style="color:#6a5030;">[{timestamp}] {html.escape(summary_text)}</span>',
            )
            self._entries.append(entry)
            self._needs_rebuild = True
        else:
            for level, text in messages:
                self._append_single(ts, timestamp, level, text, colors)

        if self._needs_rebuild and not self._update_timer.isActive():
            self._update_timer.start(int(DISPLAY_UPDATE_INTERVAL * 1000))

    def _append_single(self, ts: float, timestamp: str, level: str, text: str, colors: dict):
        """Добавляет одно сообщение в deque и (если нужно) в отображение."""
        col = colors.get(level, "#40e820")
        safe_text = html.escape(str(text))
        line_html = f'<span style="color:{col};">[{timestamp}] {safe_text}</span>'
        if self._entries.maxlen and len(self._entries) >= self._entries.maxlen:
            self._needs_rebuild = True
        entry = LogEntry(ts, level, str(text), line_html)
        self._entries.append(entry)

        if not self._filter_text and self._is_level_visible(level):
            self._text.append(line_html)
            self._text.verticalScrollBar().setValue(self._text.verticalScrollBar().maximum())
        else:
            self._needs_rebuild = True

    def get_structured_entries(self) -> list:
        """Возвращает список кортежей (datetime, level, text) для EventLogDialog."""
        return [(datetime.fromtimestamp(e.timestamp), e.level, e.text) for e in self._entries]

    def _is_level_visible(self, level: str) -> bool:
        has_level_filter = any([self._show_error, self._show_warn, self._show_info, self._show_done])
        if not has_level_filter:
            return True if level != "FILE" else self._show_scan
        if level == "ERROR":
            return self._show_error
        if level in ("WARN", "WARNING"):
            return self._show_warn
        if level == "INFO":
            return self._show_info
        if level in ("DONE", "SCAN", "DUP"):
            return self._show_done
        if level == "FILE":
            return self._show_scan
        return True

    def log_file_scanned(self, filename: str):
        """
        Добавляет имя сканируемого файла в журнал.
        Вызывается для каждого файла при сканировании.
        """
        self.append_messages([("FILE", filename)])

    def set_filter(self, search_text: str, show_error: bool, show_warn: bool, show_info: bool, show_done: bool):
        self._filter_text = search_text.lower()
        self._show_error = show_error
        self._show_warn = show_warn
        self._show_info = show_info
        self._show_done = show_done
        # Немедленное обновление при смене фильтра (отменяем старый таймер)
        self._update_timer.stop()
        self._update_display()

    def set_show_scan_files(self, show: bool):
        """Включает/отключает отображение имён сканируемых файлов."""
        self._show_scan = show
        self._update_display()

    def _update_display(self):
        """Обновляет отображение с учётом фильтров."""
        self._needs_rebuild = False
        self._text.clear()
        visible_html = []
        for entry in self._entries:
            if not self._is_level_visible(entry.level):
                continue

            text_ok = True
            if self._filter_text:
                text_ok = self._filter_text in entry.text.lower()

            if text_ok:
                visible_html.append(entry.html)

        if visible_html:
            self._text.setHtml("<br>".join(visible_html))
        else:
            self._text.setHtml('<span style="color:#6a5030;">[Нет сообщений, соответствующих фильтру]</span>')
        self._text.verticalScrollBar().setValue(self._text.verticalScrollBar().maximum())

    def eventFilter(self, obj, event):
        if obj is self._text.viewport() and event.type() == QEvent.Type.MouseButtonDblClick:
            self._emit_error_under_cursor(event.pos())
        return super().eventFilter(obj, event)

    def _emit_error_under_cursor(self, pos):
        cursor = self._text.cursorForPosition(pos)
        cursor.select(cursor.SelectionType.LineUnderCursor)
        selected_text = cursor.selectedText().strip()
        if selected_text and ("ERROR" in selected_text or "ОШИБКА" in selected_text):
            plain = re.sub(r'<[^>]+>', '', selected_text)
            self.error_double_clicked.emit(plain)

    def mouseDoubleClickEvent(self, event):
        pos_in_text = self._text.viewport().mapFrom(self, event.pos())
        if self._text.viewport().rect().contains(pos_in_text):
            self._emit_error_under_cursor(pos_in_text)
        super().mouseDoubleClickEvent(event)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        copy_action = QAction("Копировать", self)
        copy_action.triggered.connect(self._copy_selected)
        menu.addAction(copy_action)
        menu.exec(self._text.mapToGlobal(pos))

    def _copy_selected(self):
        cursor = self._text.textCursor()
        if cursor.hasSelection():
            selected = cursor.selectedText()
            QApplication.clipboard().setText(selected)
        else:
            QApplication.clipboard().setText(self._text.toPlainText())
