# -*- coding: utf-8 -*-
"""
Модуль: window_actions.py
Слой: presentation.gui.views
Назначение: Вспомогательные действия и координатор диалогов главного окна
           (открытие папки назначения, откат последней сортировки, диалоги).
"""
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from src.infrastructure.config.app_settings import app_settings
from src.infrastructure.hardware.hardware_provider import build_recommended_expert_settings
from src.presentation.gui.views.event_log_dialog import EventLogDialog
from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
from src.presentation.gui.views.preview_dialog import PreviewDialog
from src.presentation.gui.views.system_summary_dialog import SystemSummaryDialog
from src.presentation.gui.widgets.steam_message_box import SteamMessageBox
from src.version import __author__, __release_date__, __version__


def open_preview_dialog(window) -> None:
    if window._last_file_path and Path(window._last_file_path).exists():
        file_path = window._last_file_path
    else:
        file_path, _ = QFileDialog.getOpenFileName(window, "Выберите файл для предпросмотра")
        if not file_path:
            return
    PreviewDialog(window, file_path).exec()


def open_expert_mode_dialog(window) -> None:
    hw_info = window.hardware_service.last_hardware_info
    dlg = ExpertModeDialog(window, window.settings, hw_info=hw_info)
    dlg.settings_applied.connect(window._on_expert_settings_applied)
    dlg.exec()


def open_event_log_dialog(window) -> None:
    lp = getattr(window.center_panel, "log_panel", None)
    messages = lp.get_structured_entries() if lp and hasattr(lp, "get_structured_entries") else []
    if not messages:
        messages = ["Журнал пока пуст"]
    dlg = EventLogDialog(window, messages)
    dlg.log_cleared.connect(window._clear_log_panel)
    dlg.exec()


def open_system_summary_dialog(window, initial_tab: int = 0, dialog_cls=None) -> None:
    if window.hardware_service.last_hardware_info is None:
        window.hardware_service.refresh()
    cls = dialog_cls or SystemSummaryDialog
    dlg = cls(
        window,
        hw_info=window.hardware_service.last_hardware_info,
        initial_tab=initial_tab,
        current_settings=window.settings,
    )
    if hasattr(dlg, "recommendations_applied"):
        dlg.recommendations_applied.connect(window._on_expert_settings_applied)
    dlg.exec()


def apply_startup_auto_tuning(window, hw_info, rec) -> bool:
    """Автоматически подстраивает производительность при старте под реальное железо ПК."""
    if getattr(window, "_auto_tuning_applied", False):
        return False
    if not bool(window.settings.get("auto_hardware_tuning", True)):
        return False
    if hw_info is None or (getattr(hw_info, "cpu_logical_cores", 0) == 0 and getattr(hw_info, "ram_total_gb", 0) == 0):
        return False

    window._auto_tuning_applied = True
    rec_settings = build_recommended_expert_settings(hw_info, rec)
    changed = any(window.settings.get(k) != v for k, v in rec_settings.items())
    if changed:
        window.settings.update(rec_settings)
        app_settings.set_many(rec_settings)
        app_settings.save()
        if hasattr(window, "sorting_service") and hasattr(window.sorting_service, "update_settings"):
            window.sorting_service.update_settings(rec_settings)
        if hasattr(window, "_apply_animation_settings"):
            window._apply_animation_settings(bool(rec_settings["enable_animations"]))

    tier = (rec or {}).get("tier_title", (rec or {}).get("recommended_mode", "Оптимум"))
    gpu_str = "ВКЛ" if rec_settings["use_gpu"] else "ВЫКЛ"
    cache_str = "ВКЛ" if rec_settings["enable_cache"] else "ВЫКЛ"
    if hasattr(window, "center_panel") and hasattr(window.center_panel, "log"):
        window.center_panel.log(
            f"⚡ Автонастройка под ПК ({tier}): потоков {rec_settings['thread_count']} · "
            f"{rec_settings['hash_algorithm'].upper()} · GPU {gpu_str} · "
            f"буфер {rec_settings['io_buffer_size_kb']} КБ · кэш {cache_str}",
            "INFO",
        )
    return True


def show_about_dialog(window) -> None:
    SteamMessageBox.show_message(
        window,
        "О программе",
        "Механический Сортировщик Файлов\n"
        f"Версия {__version__} (стимпанк-издание)\n"
        f"Автор: {__author__} · {__release_date__}\n\n"
        "Горячие клавиши:\n"
        "• Ctrl+O — выбрать источник · Ctrl+S — сортировка\n"
        "• Ctrl+E — экспертный режим · Ctrl+L — самописец\n"
        "• Ctrl+Z — откат сортировки · F5 — телеметрия\n"
        "• Escape / Ctrl+Shift+C — остановить операцию",
        QMessageBox.Icon.Information,
    )


def open_dest_in_explorer(window) -> None:
    dest = window._dest_path or window.left_panel.dest_edit.text().strip()
    if not dest or not Path(dest).exists():
        SteamMessageBox.show_message(
            window,
            "Папка не найдена",
            "Укажите существующую папку назначения для открытия в проводнике.",
            QMessageBox.Icon.Information,
        )
        return
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(dest).resolve())))


def undo_last_sort_action(window) -> None:
    if window._operation_active:
        SteamMessageBox.show_message(
            window,
            "Операция выполняется",
            "Дождитесь завершения текущей операции перед откатом.",
            QMessageBox.Icon.Warning,
        )
        return
    orch = getattr(window.sorting_service, "orchestrator", None)
    if orch is None or not hasattr(orch, "has_undo_history") or not orch.has_undo_history():
        SteamMessageBox.show_message(
            window,
            "Нет истории для отката",
            "Журнал перемещений пуст — нет последней сессии сортировки для отката.",
            QMessageBox.Icon.Information,
        )
        return
    reply = SteamMessageBox.show_message(
        window,
        "Откат последней сортировки",
        "Вернуть файлы из последней сессии сортировки на их исходные места?",
        QMessageBox.Icon.Question,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
    )
    if reply != QMessageBox.StandardButton.Yes:
        return
    restored, skipped, errors = orch.undo_last_sort()
    window.center_panel.log(
        f"Откат сортировки: восстановлено {restored}, пропущено {skipped}, ошибок {errors}",
        "DONE" if errors == 0 else "WARN",
    )
    SteamMessageBox.show_message(
        window,
        "Откат завершён",
        f"Восстановлено файлов: {restored}\nПропущено: {skipped}\nОшибок: {errors}",
        QMessageBox.Icon.Information if errors == 0 else QMessageBox.Icon.Warning,
    )
