# -*- coding: utf-8 -*-
"""
Модуль: event_log_dialog.py
Слой: presentation.gui.views
Назначение: Диалог журнала событий с фильтрацией по дате, экспортом в CSV/HTML,
копированием выделенных строк и очисткой журнала.
Зависимости: PyQt6, datetime, csv, typing
"""
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QColor, QBrush, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QApplication, QFileDialog, QMessageBox,
    QComboBox, QDateEdit, QGroupBox
)
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.steampunk_chrome import LedFilterCheckBox
from datetime import datetime, timedelta
import html
from typing import List, Optional, Sequence, Tuple, Union
import csv

class LogEntry:
    def __init__(self, timestamp: datetime, level: str, message: str):
        self.timestamp = timestamp
        self.level = level
        self.message = message
        self.visible = True

class EventLogDialog(QDialog):
    """Диалог отображения журнала событий с фильтрацией и экспортом."""
    log_cleared = pyqtSignal()  # сигнал для синхронизации с основным логом

    def __init__(self, parent=None, log_messages: Optional[Sequence[Union[str, Tuple[datetime, str, str]]]] = None):
        super().__init__(parent)
        self.setWindowTitle("📜 ЖУРНАЛ СОБЫТИЙ — БОРТОВОЙ САМОПИСЕЦ")
        self.setMinimumSize(1000, 700)
        self._entries: List[LogEntry] = []
        if log_messages:
            self._parse_log_messages(log_messages)
        self._setup_ui()
        self._apply_filters()

    def _parse_log_messages(self, messages: Sequence[Union[str, Tuple[datetime, str, str]]]):
        """Принимает структурированные кортежи (timestamp, level, text) либо строки лога."""
        import re
        log_patterns = [
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})[.|]?\s*\|?\s*(INFO|ERROR|WARNING|WARN|DEBUG|DONE|SCAN|DUP|SUCCESS|CRITICAL)\s*\|?\s*(.+)',
            r'\[(\d{2}:\d{2}:\d{2})\]\s*(INFO|ERROR|WARNING|WARN|DEBUG|DONE|SCAN|DUP|SUCCESS|CRITICAL)\s*:?\s*(.+)',
            r'(\d{2}:\d{2}:\d{2})\s*[-–—]\s*(.+)',
        ]

        for msg in messages:
            if isinstance(msg, (tuple, list)) and len(msg) >= 3:
                ts_val, lvl_val, txt_val = msg[0], str(msg[1]).upper(), str(msg[2]).strip()
                ts = ts_val if isinstance(ts_val, datetime) else datetime.now()
                self._entries.append(LogEntry(ts, lvl_val, txt_val))
                continue

            msg_str = str(msg).strip()
            timestamp = datetime.now()
            level = "INFO"
            text = msg_str

            for pattern in log_patterns:
                match = re.match(pattern, msg_str, re.IGNORECASE)
                if match:
                    groups = match.groups()
                    if len(groups) == 3:
                        try:
                            if '-' in groups[0]:
                                timestamp = datetime.strptime(groups[0], '%Y-%m-%d %H:%M:%S')
                            else:
                                timestamp = datetime.now().replace(
                                    hour=int(groups[0][0:2]),
                                    minute=int(groups[0][3:5]),
                                    second=int(groups[0][6:8])
                                )
                        except Exception:
                            pass
                        level = groups[1].upper()
                        text = groups[2].strip()
                    elif len(groups) == 2:
                        try:
                            timestamp = datetime.now().replace(
                                hour=int(groups[0][0:2]),
                                minute=int(groups[0][3:5]),
                                second=int(groups[0][6:8])
                            )
                        except Exception:
                            pass
                        text = groups[1].strip()
                    break

            self._entries.append(LogEntry(timestamp, level, text))

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)

        # ---- Фильтры по дате ----
        date_group = QGroupBox("📅 Фильтр по дате")
        date_layout = QHBoxLayout(date_group)

        self.date_filter_combo = QComboBox()
        self.date_filter_combo.addItems([
            "Все записи",
            "Сегодня",
            "Вчера",
            "Последние 7 дней",
            "Последние 30 дней",
            "Произвольный период"
        ])
        self.date_filter_combo.currentIndexChanged.connect(self._on_date_filter_changed)

        date_layout.addWidget(QLabel("Период:"))
        date_layout.addWidget(self.date_filter_combo)

        self.start_date_edit = QDateEdit()
        self.start_date_edit.setDate(QDate.currentDate().addDays(-7))
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setEnabled(False)
        self.start_date_edit.setDisplayFormat("dd.MM.yyyy")

        self.end_date_edit = QDateEdit()
        self.end_date_edit.setDate(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setEnabled(False)
        self.end_date_edit.setDisplayFormat("dd.MM.yyyy")

        date_layout.addWidget(QLabel("с"))
        date_layout.addWidget(self.start_date_edit)
        date_layout.addWidget(QLabel("по"))
        date_layout.addWidget(self.end_date_edit)

        self.apply_date_btn = SteamButton("Применить", SteamButton.BRASS, "", 28)
        self.apply_date_btn.setEnabled(False)
        self.apply_date_btn.clicked.connect(self._apply_filters)
        date_layout.addWidget(self.apply_date_btn)

        layout.addWidget(date_group)

        # ---- Поиск по тексту ----
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("🔍 Поиск:"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Введите текст для поиска в журнале...")
        self.search_edit.textChanged.connect(self._apply_filters)
        search_layout.addWidget(self.search_edit, 1)
        layout.addLayout(search_layout)

        # ---- Фильтры по уровню ----
        filter_layout = QHBoxLayout()

        self.all_check = LedFilterCheckBox("Все", C.BR_LIGHT)
        self.all_check.setChecked(True)
        self.all_check.toggled.connect(self._on_all_toggled)
        filter_layout.addWidget(self.all_check)

        self.error_check = LedFilterCheckBox("Ошибки", C.LED_HOT)
        self.error_check.toggled.connect(self._on_level_toggled)
        filter_layout.addWidget(self.error_check)

        self.warning_check = LedFilterCheckBox("Предупреждения", C.LED_AMBER)
        self.warning_check.toggled.connect(self._on_level_toggled)
        filter_layout.addWidget(self.warning_check)

        self.info_check = LedFilterCheckBox("Инфо", C.LED_GREEN)
        self.info_check.toggled.connect(self._on_level_toggled)
        filter_layout.addWidget(self.info_check)

        self.done_check = LedFilterCheckBox("Завершено", C.LED_TEAL)
        self.done_check.toggled.connect(self._on_level_toggled)
        filter_layout.addWidget(self.done_check)

        filter_layout.addStretch()

        # Счётчик записей
        self.count_label = QLabel("Записей: 0")
        self.count_label.setStyleSheet("color:#a08050; font-weight:bold;")
        filter_layout.addWidget(self.count_label)

        layout.addLayout(filter_layout)

        # ---- Таблица журнала ----
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["⏰ Время", "📊 Уровень", "📝 Сообщение"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSortingEnabled(True)
        layout.addWidget(self.table, 1)

        # ---- Кнопки действий ----
        btn_layout = QHBoxLayout()

        self.copy_btn = SteamButton("Копировать выделенное", SteamButton.DARK, "📋", 34)
        self.copy_btn.clicked.connect(self._copy_selected)
        btn_layout.addWidget(self.copy_btn)

        self.export_csv_btn = SteamButton("Экспорт в CSV", SteamButton.TEAL, "📄", 34)
        self.export_csv_btn.clicked.connect(self._export_csv)
        btn_layout.addWidget(self.export_csv_btn)

        self.export_html_btn = SteamButton("Экспорт в HTML", SteamButton.TEAL, "🌐", 34)
        self.export_html_btn.clicked.connect(self._export_html)
        btn_layout.addWidget(self.export_html_btn)

        self.clear_btn = SteamButton("Очистить журнал", SteamButton.RED, "🧹", 34)
        self.clear_btn.clicked.connect(self._clear_log)
        btn_layout.addWidget(self.clear_btn)

        btn_layout.addStretch()

        self.close_btn = SteamButton("Закрыть", SteamButton.BRASS, "", 34)
        self.close_btn.setMinimumWidth(110)
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)

        layout.addLayout(btn_layout)

        # Обновить счётчик
        self._update_count()

    def _on_date_filter_changed(self, index):
        """Обрабатывает изменение выбора периода."""
        if index == 5:  # Произвольный период
            self.start_date_edit.setEnabled(True)
            self.end_date_edit.setEnabled(True)
            self.apply_date_btn.setEnabled(True)
        else:
            self.start_date_edit.setEnabled(False)
            self.end_date_edit.setEnabled(False)
            self.apply_date_btn.setEnabled(False)
            self._apply_filters()

    def _on_all_toggled(self, checked):
        if checked:
            for cb in (self.error_check, self.warning_check, self.info_check, self.done_check):
                cb.blockSignals(True)
                cb.setChecked(False)
                cb.blockSignals(False)
        self._apply_filters()

    def _on_level_toggled(self, checked):
        if checked and self.all_check.isChecked():
            self.all_check.blockSignals(True)
            self.all_check.setChecked(False)
            self.all_check.blockSignals(False)
        self._apply_filters()

    def _apply_filters(self):
        """Применяет все фильтры к записям и обновляет таблицу."""
        show_all = self.all_check.isChecked()
        show_error = show_all or self.error_check.isChecked()
        show_warning = show_all or self.warning_check.isChecked()
        show_info = show_all or self.info_check.isChecked()
        show_done = show_all or self.done_check.isChecked()

        search_text = self.search_edit.text().lower()

        # Фильтр по дате
        date_filter = self.date_filter_combo.currentIndex()
        today = datetime.now().date()
        start_date = None
        end_date = None

        if date_filter == 1:  # Сегодня
            start_date = today
            end_date = today
        elif date_filter == 2:  # Вчера
            start_date = today - timedelta(days=1)
            end_date = start_date
        elif date_filter == 3:  # Последние 7 дней
            start_date = today - timedelta(days=6)
            end_date = today
        elif date_filter == 4:  # Последние 30 дней
            start_date = today - timedelta(days=29)
            end_date = today
        elif date_filter == 5:  # Произвольный
            start_date = self.start_date_edit.date().toPyDate()
            end_date = self.end_date_edit.date().toPyDate()

        visible = []
        for e in self._entries:
            # Фильтр по уровню
            level_visible = False
            level_upper = e.level.upper()

            if show_all:
                level_visible = True
            elif level_upper in ("ERROR", "CRITICAL") and show_error:
                level_visible = True
            elif level_upper in ("WARN", "WARNING") and show_warning:
                level_visible = True
            elif level_upper in ("INFO", "DEBUG") and show_info:
                level_visible = True
            elif level_upper in ("DONE", "SCAN", "DUP", "SUCCESS") and show_done:
                level_visible = True
            elif not any([show_error, show_warning, show_info, show_done]):
                level_visible = True

            # Фильтр по дате
            date_ok = True
            if start_date and end_date:
                entry_date = e.timestamp.date()
                date_ok = start_date <= entry_date <= end_date

            # Поиск по тексту
            search_ok = True
            if search_text:
                search_ok = (search_text in e.message.lower() or
                           search_text in e.level.lower())

            e.visible = level_visible and date_ok and search_ok
            if e.visible:
                visible.append(e)

        self._populate_table(visible)
        self._update_count()

    def _populate_table(self, entries):
        """Заполняет таблицу переданными записями."""
        was_sorting = self.table.isSortingEnabled()
        self.table.setSortingEnabled(False)
        try:
            self.table.setRowCount(len(entries))

            class _TimestampItem(QTableWidgetItem):
                def __lt__(self, other: QTableWidgetItem) -> bool:
                    a = self.data(Qt.ItemDataRole.UserRole)
                    b = other.data(Qt.ItemDataRole.UserRole) if other else None
                    if a is not None and b is not None:
                        return a < b
                    return super().__lt__(other)

            for row, e in enumerate(entries):
                time_item = _TimestampItem(e.timestamp.strftime("%H:%M:%S"))
                time_item.setData(Qt.ItemDataRole.UserRole, e.timestamp)
                time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, 0, time_item)

                level_item = QTableWidgetItem(e.level)
                level_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                # Цветовая дифференциация в тёмной стимпанк-палитре
                lvl = e.level.upper()
                if lvl in ("ERROR", "CRITICAL"):
                    level_item.setBackground(QBrush(QColor("#3a0e08")))
                    level_item.setForeground(QBrush(QColor("#ff7058")))
                    level_item.setFont(QFont("Georgia", 10, QFont.Weight.Bold))
                elif lvl in ("WARN", "WARNING"):
                    level_item.setBackground(QBrush(QColor("#382606")))
                    level_item.setForeground(QBrush(QColor("#f0b840")))
                elif lvl in ("INFO", "DEBUG"):
                    level_item.setBackground(QBrush(QColor("#142818")))
                    level_item.setForeground(QBrush(QColor("#78d890")))
                elif lvl in ("DONE", "SCAN", "DUP", "SUCCESS"):
                    level_item.setBackground(QBrush(QColor("#102634")))
                    level_item.setForeground(QBrush(QColor("#68c8e8")))

                self.table.setItem(row, 1, level_item)

                msg_item = QTableWidgetItem(e.message)
                self.table.setItem(row, 2, msg_item)
        finally:
            self.table.setSortingEnabled(was_sorting)

    def _update_count(self):
        """Обновляет счётчик видимых записей."""
        visible_count = sum(1 for e in self._entries if e.visible)
        total_count = len(self._entries)
        self.count_label.setText(f"Записей: {visible_count} / {total_count}")

    def _copy_selected(self):
        """Копирует выделенные строки в буфер обмена."""
        rows = set()
        for item in self.table.selectedItems():
            rows.add(item.row())

        if not rows:
            QMessageBox.information(self, "Информация", "Выделите строки для копирования")
            return

        lines = []
        for row in sorted(rows):
            t_it, l_it, m_it = self.table.item(row, 0), self.table.item(row, 1), self.table.item(row, 2)
            time_str = t_it.text() if t_it else ""
            level_str = l_it.text() if l_it else ""
            msg_str = m_it.text() if m_it else ""
            lines.append(f"[{time_str}] {level_str}: {msg_str}")

        if lines:
            QApplication.clipboard().setText("\n".join(lines))
            QMessageBox.information(self, "Успех", f"Скопировано {len(lines)} записей")

    def _export_csv(self):
        """Экспортирует видимые записи в CSV."""
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить журнал как CSV",
            f"journal_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            "CSV файлы (*.csv)"
        )

        if not path:
            return

        try:
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["Время", "Уровень", "Сообщение"])

                for row in range(self.table.rowCount()):
                    t_it, l_it, m_it = self.table.item(row, 0), self.table.item(row, 1), self.table.item(row, 2)
                    writer.writerow([
                        t_it.text() if t_it else "",
                        l_it.text() if l_it else "",
                        m_it.text() if m_it else "",
                    ])

            QMessageBox.information(self, "✅ Успех", f"Журнал экспортирован в:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "❌ Ошибка", f"Не удалось экспортировать:\n{e}")

    def _export_html(self):
        """Экспортирует видимые записи в HTML."""
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить журнал как HTML",
            f"journal_{datetime.now().strftime('%Y%m%d_%H%M')}.html",
            "HTML файлы (*.html)"
        )

        if not path:
            return

        try:
            html_lines = [
                "<!DOCTYPE html>",
                "<html><head>",
                "<meta charset='utf-8'>",
                "<title>Бортовой самописец — Механический Сортировщик Файлов</title>",
                "<style>",
                "body{background:#1a0c04;color:#d8c090;font-family:Georgia;margin:20px;}",
                "h1{color:#e8c848;border-bottom:2px solid #6a4010;padding-bottom:10px;}",
                "table{border-collapse:collapse;width:100%;margin-top:20px;}",
                "th{background:#3a2808;color:#e8c848;padding:10px;text-align:left;}",
                "td{border:1px solid #5a3808;padding:8px;}",
                "tr:nth-child(even){background:#2a1808;}",
                "tr:hover{background:#4a3010;}",
                ".error{background:#3a0e08;color:#ff7058;font-weight:bold;}",
                ".warning{background:#382606;color:#f0b840;}",
                ".info{background:#142818;color:#78d890;}",
                ".done{background:#102634;color:#68c8e8;}",
                "</style></head><body>",
                "<h1>📜 Журнал событий</h1>",
                f"<p>Создан: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</p>",
                f"<p>Всего записей: {self.table.rowCount()}</p>",
                "<table>",
                "<tr><th>⏰ Время</th><th>📊 Уровень</th><th>📝 Сообщение</th></tr>"
            ]

            for row in range(self.table.rowCount()):
                t_it, l_it, m_it = self.table.item(row, 0), self.table.item(row, 1), self.table.item(row, 2)
                time_str = t_it.text() if t_it else ""
                level = l_it.text() if l_it else ""
                msg = m_it.text() if m_it else ""

                css_class = ""
                lvl_u = level.upper()
                if lvl_u in ("ERROR", "CRITICAL"):
                    css_class = "error"
                elif lvl_u in ("WARN", "WARNING"):
                    css_class = "warning"
                elif lvl_u in ("INFO", "DEBUG"):
                    css_class = "info"
                elif lvl_u in ("DONE", "SCAN", "DUP", "SUCCESS"):
                    css_class = "done"

                html_lines.append(f"<tr class='{css_class}'>")
                html_lines.append(f"<td>{html.escape(time_str)}</td>")
                html_lines.append(f"<td>{html.escape(level)}</td>")
                html_lines.append(f"<td>{html.escape(msg)}</td>")
                html_lines.append("</tr>")

            html_lines.append("</table></body></html>")

            with open(path, 'w', encoding='utf-8') as f:
                f.write("\n".join(html_lines))

            QMessageBox.information(self, "✅ Успех", f"Журнал экспортирован в:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "❌ Ошибка", f"Не удалось экспортировать:\n{e}")

    def _clear_log(self):
        """Очищает журнал (удаляет все записи)."""
        reply = QMessageBox.question(
            self,
            "⚠️ Подтверждение",
            "Вы уверены, что хотите очистить журнал?\n\nЭто действие необратимо!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._entries.clear()
            self._apply_filters()
            self.log_cleared.emit()
            QMessageBox.information(self, "✅ Успех", "Журнал очищен")
