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
    QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QApplication, QFileDialog, QMessageBox,
    QComboBox, QDateEdit, QGroupBox, QSplitter
)
from datetime import datetime, timedelta
from typing import List, Optional
import csv
import os

class LogEntry:
    def __init__(self, timestamp: datetime, level: str, message: str):
        self.timestamp = timestamp
        self.level = level
        self.message = message
        self.visible = True

class EventLogDialog(QDialog):
    """Диалог отображения журнала событий с фильтрацией и экспортом."""
    log_cleared = pyqtSignal()  # сигнал для синхронизации с основным логом

    def __init__(self, parent=None, log_messages: Optional[List[str]] = None):
        super().__init__(parent)
        self.setWindowTitle("📜 ЖУРНАЛ СОБЫТИЙ — БОРТОВОЙ САМОПИСЕЦ")
        self.setMinimumSize(1000, 700)
        self._entries: List[LogEntry] = []
        if log_messages:
            self._parse_log_messages(log_messages)
        self._setup_ui()
        self._apply_filters()

    def _parse_log_messages(self, messages: List[str]):
        """Парсит строки лога, извлекая время и уровень через регулярные выражения."""
        import re
        # Поддержка нескольких форматов
        log_patterns = [
            # Формат loguru: 2024-01-15 14:30:45.123 | INFO     | module:function:42 - Сообщение
            r'(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})[.|]?\s*\|?\s*(INFO|ERROR|WARNING|DEBUG|SUCCESS|CRITICAL)\s*\|?\s*(.+)',
            # Формат [HH:MM:SS] LEVEL: Сообщение
            r'\[(\d{2}:\d{2}:\d{2})\]\s*(INFO|ERROR|WARNING|DEBUG|SUCCESS|CRITICAL)\s*:?\s*(.+)',
            # Формат HH:MM:SS - Сообщение (без уровня)
            r'(\d{2}:\d{2}:\d{2})\s*[-–—]\s*(.+)',
        ]

        for msg in messages:
            timestamp = datetime.now()
            level = "INFO"
            text = msg.strip()

            parsed = False
            for pattern in log_patterns:
                match = re.match(pattern, msg.strip(), re.IGNORECASE)
                if match:
                    groups = match.groups()
                    if len(groups) == 3:
                        # Есть время, уровень и текст
                        try:
                            if '-' in groups[0]:  # Полный формат даты
                                timestamp = datetime.strptime(groups[0], '%Y-%m-%d %H:%M:%S')
                            else:  # Только время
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
                        # Только время и текст
                        try:
                            timestamp = datetime.now().replace(
                                hour=int(groups[0][0:2]),
                                minute=int(groups[0][3:5]),
                                second=int(groups[0][6:8])
                            )
                        except Exception:
                            pass
                        text = groups[1].strip()
                    parsed = True
                    break

            if not parsed:
                # Если не удалось распознать, используем сообщение как есть
                text = msg.strip()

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

        self.apply_date_btn = QPushButton("Применить")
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

        self.all_check = QCheckBox("Все")
        self.all_check.setChecked(True)
        self.all_check.toggled.connect(self._on_all_toggled)
        filter_layout.addWidget(self.all_check)

        self.error_check = QCheckBox("❌ Ошибки")
        self.error_check.setStyleSheet("color:#e83010;")
        self.error_check.toggled.connect(self._apply_filters)
        filter_layout.addWidget(self.error_check)

        self.warning_check = QCheckBox("⚠ Предупреждения")
        self.warning_check.setStyleSheet("color:#e8a020;")
        self.warning_check.toggled.connect(self._apply_filters)
        filter_layout.addWidget(self.warning_check)

        self.info_check = QCheckBox("ℹ Инфо")
        self.info_check.setStyleSheet("color:#40e820;")
        self.info_check.toggled.connect(self._apply_filters)
        filter_layout.addWidget(self.info_check)

        self.done_check = QCheckBox("✅ Завершено")
        self.done_check.setStyleSheet("color:#20d0a0;")
        self.done_check.toggled.connect(self._apply_filters)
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

        self.copy_btn = QPushButton("📋 Копировать выделенное")
        self.copy_btn.clicked.connect(self._copy_selected)
        btn_layout.addWidget(self.copy_btn)

        self.export_csv_btn = QPushButton("📄 Экспорт в CSV")
        self.export_csv_btn.clicked.connect(self._export_csv)
        btn_layout.addWidget(self.export_csv_btn)

        self.export_html_btn = QPushButton("🌐 Экспорт в HTML")
        self.export_html_btn.clicked.connect(self._export_html)
        btn_layout.addWidget(self.export_html_btn)

        self.clear_btn = QPushButton("🧹 Очистить журнал")
        self.clear_btn.setStyleSheet("color:#e83010; font-weight:bold;")
        self.clear_btn.clicked.connect(self._clear_log)
        btn_layout.addWidget(self.clear_btn)

        btn_layout.addStretch()

        self.close_btn = QPushButton("Закрыть")
        self.close_btn.setMinimumWidth(100)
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
            self.error_check.setChecked(False)
            self.warning_check.setChecked(False)
            self.info_check.setChecked(False)
            self.done_check.setChecked(False)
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

            if level_upper == "ERROR" and show_error:
                level_visible = True
            elif level_upper in ("WARN", "WARNING") and show_warning:
                level_visible = True
            elif level_upper == "INFO" and show_info:
                level_visible = True
            elif level_upper in ("DONE", "SCAN", "DUP", "SUCCESS") and show_done:
                level_visible = True
            elif not show_all and not any([show_error, show_warning, show_info, show_done]):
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
        self.table.setRowCount(len(entries))

        for row, e in enumerate(entries):
            time_item = QTableWidgetItem(e.timestamp.strftime("%H:%M:%S"))
            time_item.setData(Qt.ItemDataRole.UserRole, e.timestamp)
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, time_item)

            level_item = QTableWidgetItem(e.level)
            level_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # Цветовая дифференциация
            if e.level.upper() == "ERROR":
                level_item.setBackground(QBrush(QColor(255, 200, 200)))
                level_item.setForeground(QBrush(QColor(100, 0, 0)))
                level_item.setFont(QFont("Georgia", 10, QFont.Weight.Bold))
            elif e.level.upper() in ("WARN", "WARNING"):
                level_item.setBackground(QBrush(QColor(255, 255, 200)))
                level_item.setForeground(QBrush(QColor(100, 80, 0)))
            elif e.level.upper() == "INFO":
                level_item.setBackground(QBrush(QColor(200, 255, 200)))
                level_item.setForeground(QBrush(QColor(0, 80, 0)))
            elif e.level.upper() in ("DONE", "SCAN", "DUP", "SUCCESS"):
                level_item.setBackground(QBrush(QColor(200, 220, 255)))
                level_item.setForeground(QBrush(QColor(0, 0, 100)))

            self.table.setItem(row, 1, level_item)

            msg_item = QTableWidgetItem(e.message)
            self.table.setItem(row, 2, msg_item)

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
            time = self.table.item(row, 0).text()
            level = self.table.item(row, 1).text()
            msg = self.table.item(row, 2).text()
            lines.append(f"[{time}] {level}: {msg}")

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
                    time = self.table.item(row, 0).text()
                    level = self.table.item(row, 1).text()
                    msg = self.table.item(row, 2).text()
                    writer.writerow([time, level, msg])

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
            html = [
                "<!DOCTYPE html>",
                "<html><head>",
                "<meta charset='utf-8'>",
                "<title>Журнал событий — File Sorter Pro</title>",
                "<style>",
                "body{background:#1a0c04;color:#d8c090;font-family:Georgia;margin:20px;}",
                "h1{color:#e8c848;border-bottom:2px solid #6a4010;padding-bottom:10px;}",
                "table{border-collapse:collapse;width:100%;margin-top:20px;}",
                "th{background:#3a2808;color:#e8c848;padding:10px;text-align:left;}",
                "td{border:1px solid #5a3808;padding:8px;}",
                "tr:nth-child(even){background:#2a1808;}",
                "tr:hover{background:#4a3010;}",
                ".error{background:#ffc8c8;color:#800000;}",
                ".warning{background:#ffffc8;color:#806000;}",
                ".info{background:#c8ffc8;color:#006000;}",
                ".done{background:#c8c8ff;color:#000080;}",
                "</style></head><body>",
                f"<h1>📜 Журнал событий</h1>",
                f"<p>Создан: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</p>",
                f"<p>Всего записей: {self.table.rowCount()}</p>",
                "<table>",
                "<tr><th>⏰ Время</th><th>📊 Уровень</th><th>📝 Сообщение</th></tr>"
            ]

            for row in range(self.table.rowCount()):
                time = self.table.item(row, 0).text()
                level_item = self.table.item(row, 1)
                level = level_item.text()
                msg = self.table.item(row, 2).text()

                css_class = ""
                if level.upper() == "ERROR":
                    css_class = "error"
                elif level.upper() in ("WARN", "WARNING"):
                    css_class = "warning"
                elif level.upper() == "INFO":
                    css_class = "info"
                elif level.upper() in ("DONE", "SCAN", "DUP", "SUCCESS"):
                    css_class = "done"

                html.append(f"<tr class='{css_class}'>")
                html.append(f"<td>{time}</td>")
                html.append(f"<td>{level}</td>")
                html.append(f"<td>{msg}</td>")
                html.append("</tr>")

            html.append("</table></body></html>")

            with open(path, 'w', encoding='utf-8') as f:
                f.write("\n".join(html))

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
