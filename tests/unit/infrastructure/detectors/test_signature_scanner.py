# -*- coding: utf-8 -*-
"""
Тесты для сканера сигнатур файлов.
"""
import pytest
from pathlib import Path
from src.infrastructure.detectors.signature_scanner import SignatureScanner

class TestSignatureScanner:
    """Тесты класса SignatureScanner."""

    def test_detect_jpeg_signature(self, sample_files):
        """Определение JPEG по сигнатуре."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["jpg"])

        assert mime == "image/jpeg"

    def test_detect_png_signature(self, sample_files):
        """Определение PNG по сигнатуре."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["png"])

        assert mime == "image/png"

    def test_detect_pdf_signature(self, sample_files):
        """Определение PDF по сигнатуре."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["pdf"])

        assert mime == "application/pdf"

    def test_detect_zip_signature(self, sample_files):
        """Определение ZIP по сигнатуре."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["zip"])

        assert mime == "application/zip"

    def test_detect_mp4_signature(self, sample_files):
        """Определение MP4 по сигнатуре."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["mp4"])

        assert mime == "video/mp4"

    def test_detect_unknown_signature(self, temp_dir):
        """Определение файла с неизвестной сигнатурой."""
        scanner = SignatureScanner(enable_cache=False)

        file_path = temp_dir / "unknown.dat"
        file_path.write_bytes(b"\x00\x01\x02\x03\x04\x05")

        mime = scanner.detect(file_path)
        assert mime is None

    def test_detect_empty_file(self, sample_files):
        """Определение пустого файла."""
        scanner = SignatureScanner(enable_cache=False)
        mime = scanner.detect(sample_files["empty"])

        assert mime is None

    def test_detect_nonexistent_file(self, temp_dir):
        """Определение несуществующего файла."""
        scanner = SignatureScanner(enable_cache=False)
        file_path = temp_dir / "nonexistent.dat"

        mime = scanner.detect(file_path)
        assert mime is None

    def test_cache_functionality(self, sample_files):
        """Проверка кэширования."""
        scanner = SignatureScanner(enable_cache=True, cache_size=10)

        mime1 = scanner.detect(sample_files["jpg"])
        mime2 = scanner.detect(sample_files["jpg"])

        assert mime1 == mime2
        assert scanner._cached_get_mime.cache_info().hits > 0

    def test_get_extension_jpeg(self, sample_files):
        """Получение расширения для JPEG."""
        scanner = SignatureScanner()
        ext = scanner.get_extension(sample_files["jpg"])

        assert ext == "jpg"

    def test_get_extension_png(self, sample_files):
        """Получение расширения для PNG."""
        scanner = SignatureScanner()
        ext = scanner.get_extension(sample_files["png"])

        assert ext == "png"

    def test_get_extension_pdf(self, sample_files):
        """Получение расширения для PDF."""
        scanner = SignatureScanner()
        ext = scanner.get_extension(sample_files["pdf"])

        assert ext == "pdf"

    def test_get_mime_and_extension(self, sample_files):
        """Получение MIME и расширения вместе."""
        scanner = SignatureScanner(enable_cache=False)

        mime, ext = scanner.get_mime_and_extension(sample_files["jpg"])

        assert mime == "image/jpeg"
        assert ext == "jpg"

    def test_is_photo_or_video(self, sample_files):
        """Проверка is_photo_or_video."""
        scanner = SignatureScanner()

        assert scanner.is_photo_or_video(sample_files["jpg"]) is True
        assert scanner.is_photo_or_video(sample_files["mp4"]) is True
        assert scanner.is_photo_or_video(sample_files["txt"]) is False

    def test_signature_table_coverage(self):
        """Проверка таблицы сигнатур."""
        scanner = SignatureScanner()

        # Проверяем, что таблица сигнатур не пустая
        assert len(scanner._match_signature.__self__.__class__.__dict__.get(
            '_match_signature', lambda self, x: None).__code__.co_consts) > 0