# -*- coding: utf-8 -*-
"""
Модуль: preview_dialog.py
Слой: presentation.gui.views
Назначение: Диалог предпросмотра файла. Поддерживает изображения, видео,
текстовые файлы и общую информацию. Использует PIL, pymediainfo.
Зависимости: PyQt6, pathlib, datetime, PIL (опционально), pymediainfo (опционально)
"""
import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from PyQt6.QtCore import Qt, QSize, QByteArray
from PyQt6.QtGui import QPixmap, QFont, QColor, QTextDocument, QSyntaxHighlighter, QTextCharFormat, QFontDatabase, QIcon
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QScrollArea, QFrame, QSizePolicy, QApplication, QWidget, QGridLayout
)
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.steam_button import SteamButton
from src.shared.utils.format_utils import format_size

try:
    from PIL import Image, ExifTags
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False

try:
    from pymediainfo import MediaInfo
    MEDIAINFO_AVAILABLE = True
except ImportError:
    MEDIAINFO_AVAILABLE = False

class PreviewDialog(QDialog):
    """Диалог предпросмотра файла в стиле стимпанк."""

    def __init__(self, parent=None, file_path: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle("👁 ПРЕДПРОСМОТР ФАЙЛА")
        self.setMinimumSize(800, 600)
        self.setStyleSheet(self._get_stylesheet())
        self.file_path = Path(file_path) if file_path else None
        self.pixmap: Optional[QPixmap] = None
        self._setup_ui()
        if self.file_path and self.file_path.exists():
            self._load_file()
        else:
            self._show_no_file()

    def _get_stylesheet(self) -> str:
        return f"""
        QDialog {{
            background-color: {C.BG_DEEP.name()};
            border: 2px solid {C.BR_DARK.name()};
        }}
        QLabel {{
            color: {C.TXT_PARCH.name()};
            font-family: Georgia;
            font-size: 11px;
        }}
        QTextEdit {{
            background-color: {C.BG_ABYSS.name()};
            color: {C.TXT_CREAM.name()};
            border: 1px solid {C.BR_MID.name()};
            font-family: 'Courier New';
            font-size: 10px;
        }}
        """

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Заголовок с путём к файлу
        self.title_label = QLabel()
        self.title_label.setStyleSheet("font-size:12px; font-weight:bold; color:#e8c848;")
        layout.addWidget(self.title_label)

        # Основная область (скролл)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameStyle(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("background:transparent;")
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_area.setWidget(self.content_widget)
        layout.addWidget(self.scroll_area, 1)

        # Кнопка закрытия
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.close_btn = SteamButton("ЗАКРЫТЬ", SteamButton.BRASS, "", 36)
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)
        layout.addLayout(btn_layout)

    def _show_no_file(self):
        self.title_label.setText("⚠ Файл не выбран или не существует")
        label = QLabel("Выберите файл для предпросмотра через кнопку на левой панели.")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-size:14px; color:#a08050;")
        self.content_layout.addWidget(label)

    def _load_file(self):
        """Загружает файл и отображает соответствующую информацию."""
        self.title_label.setText(f"📁 Файл: {self.file_path.name}")
        self.title_label.setToolTip(str(self.file_path))

        # Определяем тип файла по расширению
        ext = self.file_path.suffix.lower()

        if ext in ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.heic', '.avif'):
            self._show_image()
        elif ext in ('.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm'):
            self._show_video()
        elif ext in ('.txt', '.py', '.js', '.html', '.css', '.json', '.xml', '.md', '.ini', '.cfg', '.log'):
            self._show_text()
        else:
            self._show_generic()

    def _show_image(self):
        """Отображает изображение с метаданными."""
        if not PILLOW_AVAILABLE:
            self.content_layout.addWidget(QLabel("⚠ Pillow не установлен. Невозможно отобразить изображение."))
            self._show_generic()
            return

        try:
            # Загружаем изображение через PIL для получения метаданных
            img = Image.open(self.file_path)
            width, height = img.size
            mode = img.mode
            format_ = img.format

            # Получаем EXIF, если есть
            exif_data = {}
            if hasattr(img, '_getexif') and img._getexif():
                exif = img._getexif()
                for tag_id, value in exif.items():
                    tag = ExifTags.TAGS.get(tag_id, tag_id)
                    exif_data[tag] = value

            # Создаем QPixmap для отображения
            pixmap = QPixmap(str(self.file_path))
            if pixmap.isNull():
                raise Exception("Не удалось загрузить изображение")

            # Масштабируем для отображения
            max_size = 600
            if pixmap.width() > max_size or pixmap.height() > max_size:
                pixmap = pixmap.scaled(max_size, max_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

            # Виджет изображения
            img_label = QLabel()
            img_label.setPixmap(pixmap)
            img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_label.setStyleSheet("border:1px solid #5a3808; background:#0d0804;")
            self.content_layout.addWidget(img_label)

            # Информация в виде сетки
            info_widget = QWidget()
            info_layout = QGridLayout(info_widget)
            info_layout.setSpacing(8)
            info_layout.setContentsMargins(10, 10, 10, 10)

            info_data = [
                ("📐 Размер:", f"{width} x {height} пикс."),
                ("📄 Формат:", format_ or "—"),
                ("🎨 Цветовая модель:", mode or "—"),
                ("💾 Размер файла:", format_size(self.file_path.stat().st_size)),
                ("📅 Дата изменения:", datetime.fromtimestamp(self.file_path.stat().st_mtime).strftime('%d.%m.%Y %H:%M:%S')),
            ]

            for i, (key, val) in enumerate(info_data):
                kl = QLabel(key)
                kl.setStyleSheet("color:#a08050; font-weight:bold;")
                vl = QLabel(val)
                vl.setStyleSheet("color:#d8c060;")
                info_layout.addWidget(kl, i, 0)
                info_layout.addWidget(vl, i, 1)

            # EXIF данные
            if exif_data:
                exif_label = QLabel("<br><b>📷 EXIF-данные:</b>")
                exif_label.setStyleSheet("color:#e8c848; font-weight:bold; margin-top:10px;")
                info_layout.addWidget(exif_label, len(info_data), 0, 1, 2)

                for i, (k, v) in enumerate(list(exif_data.items())[:10]):
                    kl = QLabel(f"  • {k}:")
                    kl.setStyleSheet("color:#7a5828;")
                    vl = QLabel(str(v)[:50] + ("..." if len(str(v)) > 50 else ""))
                    vl.setStyleSheet("color:#b09050;")
                    info_layout.addWidget(kl, len(info_data) + 1 + i, 0)
                    info_layout.addWidget(vl, len(info_data) + 1 + i, 1)

            self.content_layout.addWidget(info_widget)

        except Exception as e:
            self.content_layout.addWidget(QLabel(f"⚠ Ошибка загрузки изображения: {e}"))
            self._show_generic()

    def _show_video(self):
        """Отображает информацию о видео."""
        if not MEDIAINFO_AVAILABLE:
            self.content_layout.addWidget(QLabel("⚠ pymediainfo не установлен. Доступна только базовая информация."))
            self._show_generic()
            return

        try:
            media_info = MediaInfo.parse(self.file_path)
            general_track = next((t for t in media_info.tracks if t.track_type == 'General'), None)
            video_track = next((t for t in media_info.tracks if t.track_type == 'Video'), None)
            audio_track = next((t for t in media_info.tracks if t.track_type == 'Audio'), None)

            # Иконка видео
            icon_label = QLabel("🎬")
            icon_label.setStyleSheet("font-size:64px;")
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.content_layout.addWidget(icon_label)

            # Информация в виде сетки
            info_widget = QWidget()
            info_layout = QGridLayout(info_widget)
            info_layout.setSpacing(8)
            info_layout.setContentsMargins(10, 10, 10, 10)

            info_data = []
            if general_track:
                duration = general_track.duration if general_track.duration else 0
                info_data.append(("⏱ Продолжительность:", f"{duration/1000:.1f} сек"))
                if hasattr(general_track, 'overall_bit_rate') and general_track.overall_bit_rate:
                    info_data.append(("📊 Битрейт:", f"{general_track.overall_bit_rate} бит/с"))

            if video_track:
                info_data.append(("🎥 Видео:", f"{video_track.format} {video_track.width}x{video_track.height}"))
                if hasattr(video_track, 'codec') and video_track.codec:
                    info_data.append(("🔧 Кодек:", video_track.codec))

            if audio_track:
                info_data.append(("🔊 Аудио:", f"{audio_track.format}, {audio_track.channel_s} каналов"))

            info_data.append(("💾 Размер файла:", format_size(self.file_path.stat().st_size)))
            info_data.append(("📅 Дата изменения:", datetime.fromtimestamp(self.file_path.stat().st_mtime).strftime('%d.%m.%Y %H:%M:%S')))

            for i, (key, val) in enumerate(info_data):
                kl = QLabel(key)
                kl.setStyleSheet("color:#a08050; font-weight:bold;")
                vl = QLabel(val)
                vl.setStyleSheet("color:#d8c060;")
                info_layout.addWidget(kl, i, 0)
                info_layout.addWidget(vl, i, 1)

            self.content_layout.addWidget(info_widget)

        except Exception as e:
            self.content_layout.addWidget(QLabel(f"⚠ Ошибка получения информации о видео: {e}"))
            self._show_generic()

    def _show_text(self):
        """Отображает текстовый файл с подсветкой."""
        try:
            with open(self.file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(10000)  # первые 10k символов

            text_edit = QTextEdit()
            text_edit.setPlainText(content)
            text_edit.setReadOnly(True)
            text_edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
            text_edit.setStyleSheet("""
                QTextEdit {
                    background: #0d0804;
                    color: #d8c060;
                    border: 1px solid #5a3808;
                    font-family: 'Courier New';
                    font-size: 10px;
                    padding: 8px;
                }
            """)
            self.content_layout.addWidget(text_edit)

            info = QLabel(f"<b>💾 Размер:</b> {format_size(self.file_path.stat().st_size)}<br>"
                         f"<b>📝 Символов показано:</b> {len(content)}")
            info.setTextFormat(Qt.TextFormat.RichText)
            info.setStyleSheet("color:#a08050; margin-top:5px;")
            self.content_layout.addWidget(info)

        except Exception as e:
            self.content_layout.addWidget(QLabel(f"⚠ Ошибка чтения текстового файла: {e}"))

    def _show_generic(self):
        """Отображает общую информацию о файле."""
        try:
            stat = self.file_path.stat()

            # Иконка по типу
            icon_map = {
                '.exe': '⚙', '.msi': '📦', '.pdf': '📄', '.zip': '📦', '.rar': '📦',
                '.mp3': '🎵', '.wav': '🎵', '.doc': '📄', '.docx': '📄', '.xls': '📊', '.xlsx': '📊',
            }
            icon_char = icon_map.get(self.file_path.suffix.lower(), '📁')
            icon_label = QLabel(icon_char)
            icon_label.setStyleSheet("font-size:64px;")
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.content_layout.addWidget(icon_label)

            # Информация в виде сетки
            info_widget = QWidget()
            info_layout = QGridLayout(info_widget)
            info_layout.setSpacing(8)
            info_layout.setContentsMargins(10, 10, 10, 10)

            info_data = [
                ("📁 Имя:", self.file_path.name),
                ("📄 Тип:", self.file_path.suffix.upper() or "Без расширения"),
                ("💾 Размер:", format_size(stat.st_size)),
                ("📅 Дата создания:", datetime.fromtimestamp(stat.st_ctime).strftime('%d.%m.%Y %H:%M:%S')),
                ("📅 Дата изменения:", datetime.fromtimestamp(stat.st_mtime).strftime('%d.%m.%Y %H:%M:%S')),
                ("📅 Дата доступа:", datetime.fromtimestamp(stat.st_atime).strftime('%d.%m.%Y %H:%M:%S')),
            ]

            for i, (key, val) in enumerate(info_data):
                kl = QLabel(key)
                kl.setStyleSheet("color:#a08050; font-weight:bold;")
                vl = QLabel(val)
                vl.setStyleSheet("color:#d8c060;")
                info_layout.addWidget(kl, i, 0)
                info_layout.addWidget(vl, i, 1)

            self.content_layout.addWidget(info_widget)

        except Exception as e:
            self.content_layout.addWidget(QLabel(f"⚠ Ошибка получения информации о файле: {e}"))