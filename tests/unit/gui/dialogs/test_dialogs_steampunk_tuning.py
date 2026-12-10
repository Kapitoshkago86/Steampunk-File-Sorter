# -*- coding: utf-8 -*-
"""Тесты для стимпанк-диалогов, иконок кнопок и аппаратной автонастройки под ПК."""
from types import SimpleNamespace
from unittest.mock import Mock

from src.domain.interfaces.hardware_info import DiskDetails, GPUInfo, HardwareInfo
from src.infrastructure.hardware.hardware_provider import (
    build_recommended_expert_settings, recommend_settings,
)
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.presentation.gui.views.system_summary_dialog import SystemSummaryDialog
from src.presentation.gui.views.window_actions import apply_startup_auto_tuning
from src.presentation.gui.widgets.steam_button import SteamButton


def _make_powerful_hw() -> HardwareInfo:
    hw = HardwareInfo()
    hw.cpu_model = "AMD Ryzen 9 7950X"
    hw.cpu_physical_cores = 16
    hw.cpu_logical_cores = 32
    hw.cpu_recommended_threads = 16
    hw.ram_total_gb = 32.0
    hw.ram_available_gb = 22.0
    hw.gpu = GPUInfo(
        model="NVIDIA GeForce RTX 4080",
        memory_gb=16.0,
        cuda_version="12.4",
        is_nvidia=True,
        recommended_for_hashing=True,
    )
    hw.disks = [
        DiskDetails(drive="C:", type="NVMe", total_gb=1000, free_gb=500, used_percent=50.0, is_system=True, is_ssd=True)
    ]
    return hw


def _make_low_end_hw() -> HardwareInfo:
    hw = HardwareInfo()
    hw.cpu_model = "Intel Celeron"
    hw.cpu_physical_cores = 2
    hw.cpu_logical_cores = 2
    hw.cpu_recommended_threads = 2
    hw.ram_total_gb = 4.0
    hw.ram_available_gb = 1.5
    hw.gpu = GPUInfo(model="Не обнаружена", recommended_for_hashing=False)
    hw.disks = [
        DiskDetails(drive="C:", type="HDD", total_gb=500, free_gb=120, used_percent=76.0, is_system=True, is_ssd=False)
    ]
    return hw


def test_steam_button_size_hint_fits_icon_and_text(qtbot):
    btn_refresh = SteamButton("ОБНОВИТЬ ДАННЫЕ", SteamButton.ORANGE, "refresh", 36)
    btn_reset = SteamButton("Сбросить к заводским", SteamButton.ORANGE, "reset", 36)
    qtbot.addWidget(btn_refresh)
    qtbot.addWidget(btn_reset)

    assert btn_refresh.sizeHint().width() >= 180
    assert btn_reset.sizeHint().width() >= 180
    btn_refresh.show()
    btn_reset.show()
    btn_refresh.repaint()
    btn_reset.repaint()


def test_recommend_settings_high_end_and_low_end_pc():
    turbo = recommend_settings(_make_powerful_hw())
    assert turbo["performance_tier"] == "turbo"
    assert turbo["power_score"] >= 75
    assert turbo["use_gpu"] is True
    assert turbo["hash_algorithm"] == "xxhash"
    assert turbo["buffer_size_kb"] == 256
    assert turbo["enable_cache"] is True
    assert turbo["threads"] == 16

    eco = recommend_settings(_make_low_end_hw())
    assert eco["performance_tier"] == "economy"
    assert eco["use_gpu"] is False
    assert eco["hash_algorithm"] == "sha256"
    assert eco["buffer_size_kb"] == 64
    assert eco["enable_cache"] is False
    assert eco["threads"] == 2


def test_expert_mode_dialog_auto_tune_and_highlights(qtbot):
    hw = _make_powerful_hw()
    suboptimal = ExpertModeDialog._default_settings()
    suboptimal["use_gpu"] = False
    suboptimal["hash_algorithm"] = "sha256"
    suboptimal["io_buffer_size_kb"] = 64
    suboptimal["thread_count"] = 2

    dlg = ExpertModeDialog(None, current_settings=suboptimal, hw_info=hw)
    qtbot.addWidget(dlg)

    assert "Рек:" in dlg.gpu_rec_badge.text()
    assert "Рек:" in dlg.hash_rec_badge.text()

    applied = dlg.apply_recommended_settings()
    assert dlg.gpu_check.isChecked() is True
    assert dlg.hash_combo.currentData() == "xxhash"
    assert dlg.thread_spin.value() == 16
    assert dlg.buffer_spin.value() == 256
    assert dlg.auto_tune_check.isChecked() is True
    assert applied["use_gpu"] is True
    assert "Оптимум" in dlg.gpu_rec_badge.text()
    assert "Оптимизировано" in dlg.header_tier_badge.text()


def test_system_summary_dialog_recommendations_apply_signal(qtbot):
    hw = _make_powerful_hw()
    dlg = SystemSummaryDialog(None, hw_info=hw, initial_tab=8, current_settings={"use_gpu": False, "thread_count": 2})
    qtbot.addWidget(dlg)

    emitted = []
    dlg.recommendations_applied.connect(emitted.append)
    dlg.rec_widget.apply_rec_button.click()

    assert len(emitted) == 1
    assert emitted[0]["use_gpu"] is True
    assert emitted[0]["hash_algorithm"] == "xxhash"
    assert emitted[0]["io_buffer_size_kb"] == 256
    assert emitted[0]["thread_count"] == 16
    assert "ПРИМЕНЕНО" in dlg.rec_widget.card_gpu.badge_label.text()


def test_startup_auto_tuning_respects_flag(monkeypatch):
    hw = _make_powerful_hw()
    rec = recommend_settings(hw)
    expected = build_recommended_expert_settings(hw, rec)

    monkeypatch.setattr("src.presentation.gui.views.window_actions.app_settings.save", lambda: True)

    win_enabled = SimpleNamespace(
        settings={"auto_hardware_tuning": True, "use_gpu": False, "thread_count": 0, "io_buffer_size_kb": 64},
        sorting_service=Mock(),
        center_panel=Mock(),
        _apply_animation_settings=Mock(),
    )
    assert apply_startup_auto_tuning(win_enabled, hw, rec) is True
    assert win_enabled.settings["use_gpu"] == expected["use_gpu"]
    assert win_enabled.settings["io_buffer_size_kb"] == expected["io_buffer_size_kb"]
    assert win_enabled.sorting_service.update_settings.called
    # Повторный вызов не срабатывает дважды
    assert apply_startup_auto_tuning(win_enabled, hw, rec) is False

    win_disabled = SimpleNamespace(
        settings={"auto_hardware_tuning": False, "use_gpu": False},
        sorting_service=Mock(),
        center_panel=Mock(),
    )
    assert apply_startup_auto_tuning(win_disabled, hw, rec) is False
    assert win_disabled.settings["use_gpu"] is False
