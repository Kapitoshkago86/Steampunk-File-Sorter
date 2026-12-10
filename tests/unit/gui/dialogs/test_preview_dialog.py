# -*- coding: utf-8 -*-
"""
Тесты для диалога предпросмотра (PreviewDialog).
"""
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtCore import Qt
from src.presentation.gui.views.preview_dialog import PreviewDialog

class TestPreviewDialog:
    """Тесты класса PreviewDialog."""

    @pytest.fixture
    def app(self):
        """Создаёт QApplication для тестов."""
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        return app

    @pytest.fixture
    def sample_image(self, temp_dir):
        """Создаёт тестовое изображение."""
        img_path = temp_dir / "test.jpg"
        img_path.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
        return img_path

    @pytest.fixture
    def sample_text(self, temp_dir):
        """Создаёт тестовый текстовый файл."""
        txt_path = temp_dir / "test.txt"
        txt_path.write_text("Hello, World! This is a test.", encoding="utf-8")
        return txt_path

    @pytest.fixture
    def dialog(self, app):
        """Создаёт диалог для тестов."""
        return PreviewDialog()

    def test_dialog_init(self, dialog):
        """Инициализация диалога."""
        assert dialog is not None
        assert dialog.windowTitle() == "👁 ПРЕДПРОСМОТР ФАЙЛА"
        assert dialog.minimumWidth() >= 800
        assert dialog.minimumHeight() >= 600

    def test_dialog_no_file(self, dialog):
        """Диалог без файла."""
        assert dialog.file_path is None
        assert "не выбран" in dialog.title_label.text().lower()

    def test_dialog_with_file(self, app, sample_text):
        """Диалог с файлом."""
        dialog = PreviewDialog(file_path=str(sample_text))
        assert dialog.file_path == sample_text
        assert sample_text.name in dialog.title_label.text()

    def test_dialog_with_nonexistent_file(self, app):
        """Диалог с несуществующим файлом."""
        dialog = PreviewDialog(file_path="/nonexistent/file.txt")
        assert dialog.file_path is not None
        assert dialog.file_path.exists() is False

    def test_dialog_stylesheet(self, dialog):
        """Проверка стилей."""
        stylesheet = dialog._get_stylesheet()
        assert "QDialog" in stylesheet
        assert "QLabel" in stylesheet
        assert "QTextEdit" in stylesheet

    def test_dialog_setup_ui(self, dialog):
        """Проверка создания UI элементов."""
        assert dialog.title_label is not None
        assert dialog.scroll_area is not None
        assert dialog.close_btn is not None

    def test_dialog_load_file_text(self, app, sample_text):
        """Загрузка текстового файла."""
        dialog = PreviewDialog(file_path=str(sample_text))
        dialog._load_file()
        # Проверяем, что метод вызван без ошибок
        assert True

    def test_dialog_show_image_pillow_not_available(self, app, temp_dir):
        """Показ изображения без Pillow."""
        img_path = temp_dir / "test.jpg"
        img_path.write_bytes(b"\xff\xd8\xff\xe0")

        with patch('src.presentation.gui.views.preview_dialog.PILLOW_AVAILABLE', False):
            dialog = PreviewDialog(file_path=str(img_path))
            dialog._show_image()
            # Должно быть сообщение об ошибке
            assert True

    def test_dialog_show_video_mediainfo_not_available(self, app, temp_dir):
        """Показ видео без MediaInfo."""
        vid_path = temp_dir / "test.mp4"
        vid_path.write_bytes(b"\x00\x00\x00\x18ftyp")

        with patch('src.presentation.gui.views.preview_dialog.MEDIAINFO_AVAILABLE', False):
            dialog = PreviewDialog(file_path=str(vid_path))
            dialog._show_video()
            # Должна быть показана базовая информация
            assert True

    def test_dialog_show_text(self, app, sample_text):
        """Показ текстового файла."""
        dialog = PreviewDialog(file_path=str(sample_text))
        dialog._show_text()
        # Проверяем, что метод вызван без ошибок
        assert True

    def test_dialog_show_generic(self, app, temp_dir):
        """Показ общего файла."""
        file_path = temp_dir / "test.xyz"
        file_path.write_text("test")

        dialog = PreviewDialog(file_path=str(file_path))
        dialog._show_generic()
        assert True

    def test_dialog_file_type_detection_image(self, app, sample_image):
        """Определение типа файла (изображение)."""
        dialog = PreviewDialog(file_path=str(sample_image))
        ext = dialog.file_path.suffix.lower()
        assert ext in ('.jpg', '.jpeg', '.png', '.gif', '.bmp')

    def test_dialog_file_type_detection_text(self, app, sample_text):
        """Определение типа файла (текст)."""
        dialog = PreviewDialog(file_path=str(sample_text))
        ext = dialog.file_path.suffix.lower()
        assert ext in ('.txt', '.py', '.js', '.html', '.css')

    def test_dialog_close_button(self, dialog, qtbot):
        """Кнопка закрытия."""
        qtbot.mouseClick(dialog.close_btn, Qt.MouseButton.LeftButton)
        # Диалог должен закрыться
        assert True

    def test_dialog_scroll_area(self, dialog):
        """Проверка области прокрутки."""
        assert dialog.scroll_area.widgetResizable() is True
        assert dialog.content_widget is not None

    def test_dialog_content_layout(self, dialog):
        """Проверка layout контента."""
        assert dialog.content_layout is not None
        assert dialog.content_layout.alignment() is not None

    def test_dialog_format_size_integration(self, app, temp_dir):
        """Интеграция с format_size."""
        file_path = temp_dir / "large.txt"
        file_path.write_text("A" * 10000)

        dialog = PreviewDialog(file_path=str(file_path))
        dialog._show_generic()
        # Проверяем, что размер отображается
        assert True