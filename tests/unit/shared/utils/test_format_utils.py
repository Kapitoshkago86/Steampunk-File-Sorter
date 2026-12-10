# -*- coding: utf-8 -*-
"""
Тесты для утилит форматирования.
"""
import pytest
from src.shared.utils.format_utils import (
    format_eta,
    format_size,
    format_speed,
)

class TestFormatUtils:
    """Тесты утилит format_utils."""

    def test_format_eta_zero(self):
        """Форматирование ETA (0 секунд)."""
        assert format_eta(0) == "<1с"

    def test_format_eta_less_than_one(self):
        """Форматирование ETA (<1 секунды)."""
        assert format_eta(0.5) == "<1с"

    def test_format_eta_seconds(self):
        """Форматирование ETA (секунды)."""
        assert format_eta(5) == "5с"
        assert format_eta(59) == "59с"

    def test_format_eta_minutes(self):
        """Форматирование ETA (минуты)."""
        assert format_eta(60) == "1м"
        assert format_eta(90) == "1м 30с"
        assert format_eta(120) == "2м"

    def test_format_eta_hours(self):
        """Форматирование ETA (часы)."""
        assert format_eta(3600) == "1ч"
        assert format_eta(3660) == "1ч 1м"
        assert format_eta(7200) == "2ч"

    def test_format_eta_negative(self):
        """Форматирование ETA (отрицательное)."""
        assert format_eta(-1) == "—"
        assert format_eta(-100) == "—"

    def test_format_size_bytes(self):
        """Форматирование размера (байты)."""
        assert format_size(0) == "0 Б"
        assert format_size(500) == "500 Б"
        assert format_size(1023) == "1023 Б"

    def test_format_size_kilobytes(self):
        """Форматирование размера (килобайты)."""
        assert format_size(1024) == "1.0 КБ"
        assert format_size(1536) == "1.5 КБ"
        assert format_size(10240) == "10.0 КБ"

    def test_format_size_megabytes(self):
        """Форматирование размера (мегабайты)."""
        assert format_size(1024 * 1024) == "1.0 МБ"
        assert format_size(1536 * 1024) == "1.5 МБ"
        assert format_size(100 * 1024 * 1024) == "100.0 МБ"

    def test_format_size_gigabytes(self):
        """Форматирование размера (гигабайты)."""
        assert format_size(1024 * 1024 * 1024) == "1.00 ГБ"
        assert format_size(1536 * 1024 * 1024) == "1.50 ГБ"
        assert format_size(100 * 1024 * 1024 * 1024) == "100.00 ГБ"

    def test_format_size_negative(self):
        """Форматирование размера (отрицательный)."""
        assert format_size(-1) == "0 Б"
        assert format_size(-1000) == "0 Б"

    def test_format_speed_bytes(self):
        """Форматирование скорости (байты/с)."""
        assert format_speed(0) == "0 Б/с"
        assert format_speed(500) == "500 Б/с"
        assert format_speed(1023) == "1023 Б/с"

    def test_format_speed_kilobytes(self):
        """Форматирование скорости (КБ/с)."""
        assert format_speed(1024) == "1.0 КБ/с"
        assert format_speed(1536) == "1.5 КБ/с"

    def test_format_speed_megabytes(self):
        """Форматирование скорости (МБ/с)."""
        assert format_speed(1024 * 1024) == "1.0 МБ/с"
        assert format_speed(1536 * 1024) == "1.5 МБ/с"

    def test_format_speed_negative(self):
        """Форматирование скорости (отрицательная)."""
        assert format_speed(-1) == "0 Б/с"
        assert format_speed(-1000) == "0 Б/с"