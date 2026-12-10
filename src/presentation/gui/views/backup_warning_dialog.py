# -*- coding: utf-8 -*-
"""
Модуль: backup_warning_dialog.py
Слой: presentation.gui.views
Назначение: Диалог предупреждения о необходимости резервной копии.
Зависимости: PyQt6
"""

from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steam_button import SteamButton


class BackupWarningDialog(QDialog):
    """
    Диалог предупреждения о необходимости резервной копии.

    Показывается перед началом операций с файлами.
    """

    # Сигнал о подтверждении
    confirmed = pyqtSignal(bool)

    def __init__(self, parent=None, file_count: int = 0, total_size: int = 0):
        """
        Инициализация диалога.

        Args:
            parent: Родительский виджет
            file_count: Количество файлов для обработки
            total_size: Общий размер файлов в байтах
        """
        super().__init__(parent)
        self.file_count = file_count
        self.total_size = total_size
        self._dont_show_again = False

        self._setup_ui()
        self._apply_steampunk_style()

    def _setup_ui(self):
        """Настраивает UI диалога."""
        self.setWindowTitle("⚠️ Важное предупреждение")
        self.setMinimumWidth(500)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Заголовок с иконкой
        title_label = QLabel("⚠️ ВАЖНОЕ ПРЕДУПРЕЖДЕНИЕ")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title_label.setFont(title_font)
        layout.addWidget(title_label)

        # Разделитель
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Информация о файлах
        if self.file_count > 0:
            from src.shared.constants.categories import human_size
            size_str = human_size(self.total_size)
            info_label = QLabel(
                f"Вы собираетесь обработать:\n"
                f"• {self.file_count:,} файлов\n"
                f"• Общий размер: {size_str}"
            )
            info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            info_label.setStyleSheet(f"font-size: 12px; color: {C.TXT_DIM.name()};")
            layout.addWidget(info_label)

        # Текст предупреждения
        warning_text = QLabel(
            "<b>Перед продолжением убедитесь, что:</b><br><br>"
            "✓ Создана <b>резервная копия</b> важных файлов<br>"
            "✓ Закрыты программы, использующие эти файлы<br>"
            "✓ На диске достаточно свободного места<br><br>"
            f"<span style='color: {C.LED_HOT.name()};'>⚠️ Дубликаты будут удалены (в корзину или безвозвратно — по настройкам).</span><br>"
            f"<span style='color: {C.LED_AMBER.name()};'>⚠️ При сортировке файлы будут перемещены из исходной папки.</span>"
        )
        warning_text.setWordWrap(True)
        warning_text.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(warning_text)

        # Чекбокс "Не показывать снова"
        self.dont_show_checkbox = QCheckBox(
            "Больше не показывать это предупреждение\n"
            "(Я понимаю риски и создал резервную копию)"
        )
        self.dont_show_checkbox.setStyleSheet("margin-top: 10px;")
        layout.addWidget(self.dont_show_checkbox)

        # Кнопки
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        self.cancel_button = SteamButton("ОТМЕНА", SteamButton.DARK, "❌", 40)
        self.cancel_button.clicked.connect(self._on_cancel)
        button_layout.addWidget(self.cancel_button)

        self.confirm_button = SteamButton("ПРОДОЛЖИТЬ", SteamButton.GREEN, "✅", 40)
        self.confirm_button.clicked.connect(self._on_confirm)
        button_layout.addWidget(self.confirm_button)

        layout.addLayout(button_layout)

    def _apply_steampunk_style(self):
        """Применяет единую стимпанк-палитру из theme.py."""
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {C.BG_DARK.name()};
                color: {C.TXT_PARCH.name()};
                border: 2px solid {C.BR_DARK.name()};
            }}
            QLabel {{
                color: {C.TXT_PARCH.name()};
                font-family: Georgia;
                font-size: 11px;
            }}
            QCheckBox {{
                color: {C.TXT_PARCH.name()};
                font-family: Georgia;
                font-size: 11px;
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 1.5px solid {C.BR_DARK.name()};
                border-radius: 3px;
                background-color: {C.BG_DEEP.name()};
            }}
            QCheckBox::indicator:checked {{
                background-color: {C.BR_MID.name()};
                border-color: {C.BR_SHINE.name()};
            }}
            QFrame[frameShape="4"] {{
                background-color: {C.BR_DARK.name()};
                max-height: 1px;
            }}
        """)

    def _on_confirm(self):
        """Обработчик подтверждения."""
        self._dont_show_again = self.dont_show_checkbox.isChecked()
        self.confirmed.emit(True)
        self.accept()

    def _on_cancel(self):
        """Обработчик отмены."""
        self.confirmed.emit(False)
        self.reject()

    def get_dont_show_again(self) -> bool:
        """Возвращает состояние чекбокса 'Не показывать снова'."""
        return self._dont_show_again

    @staticmethod
    def show_warning(
        parent=None,
        file_count: int = 0,
        total_size: int = 0,
        settings: Optional[dict] = None
    ) -> bool:
        """
        Показывает диалог предупреждения.

        Args:
            parent: Родительский виджет
            file_count: Количество файлов
            total_size: Общий размер
            settings: Настройки (для проверки skip_backup_warning)

        Returns:
            True если пользователь подтвердил, False иначе
        """
        # Проверяем настройку "Не показывать снова"
        if settings and settings.get("skip_backup_warning", False):
            return True

        dialog = BackupWarningDialog(parent, file_count, total_size)
        result = dialog.exec()

        # Сохраняем настройку если нужно
        if result == QDialog.DialogCode.Accepted and dialog.get_dont_show_again():
            if settings is not None:
                settings["skip_backup_warning"] = True

        return result == QDialog.DialogCode.Accepted
