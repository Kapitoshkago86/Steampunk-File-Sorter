# -*- coding: utf-8 -*-
"""Тесты для умного гномика-машиниста, его базы знаний, тура и подсветки кнопок."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QPushButton, QWidget

from src.bootstrap.container import DIContainer
from src.infrastructure.config.app_settings import app_settings
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.services.time_service import TimeService
from src.presentation.gui.integrated_window import IntegratedSorterWindow
from src.presentation.gui.widgets.gnome_assistant import GnomeAssistantWidget, _resolve_gnome_asset
from src.presentation.gui.widgets.gnome_guide import (
    TOUR_STEPS,
    GnomeMood,
    answer_question,
    compute_contextual_advice,
    compute_contextual_tip,
)
from src.presentation.gui.widgets.gnome_spotlight import SpotlightHighlightOverlay


def test_contextual_advice_and_targets_cover_all_states():
    # 1. Нет источника -> GUIDE + подсветка ОБЗОР и ДИСК
    adv = compute_contextual_advice(
        src_path="", dest_path="", has_scan=False, scan_count=0,
        operation_active=False, paused=False, current_mode=None, completed_stages=set(),
    )
    assert adv.mood == GnomeMood.GUIDE
    assert adv.targets == ("btn_src", "btn_src_drive")

    # 2. Источник выбран, сканирования не было -> GUIDE + СКАНИРОВАТЬ
    adv = compute_contextual_advice(
        src_path="D:\\Photos", dest_path="", has_scan=False, scan_count=0,
        operation_active=False, paused=False, current_mode=None, completed_stages=set(),
    )
    assert adv.mood == GnomeMood.GUIDE and adv.targets == ("btn_scan",)

    # Обратная совместимость compute_contextual_tip
    m, _, msg = compute_contextual_tip(
        src_path="D:\\Photos", dest_path="", has_scan=False, scan_count=0,
        operation_active=False, paused=False, current_mode=None, completed_stages=set(),
    )
    assert m == GnomeMood.GUIDE and "СНЯТЬ ОПИСЬ" in msg

    # 3. Активные операции (scan / dedup / sort) -> WORKING + Пауза/Стоп
    for mode in ("scan", "dedup", "sort"):
        adv = compute_contextual_advice(
            src_path="D:\\", dest_path="D:\\Sorted", has_scan=True, scan_count=10,
            operation_active=True, paused=False, current_mode=mode, completed_stages=set(),
        )
        assert adv.mood == GnomeMood.WORKING and adv.targets == ("btn_pause", "btn_cancel")

    # 4. Пауза -> PAUSED + btn_pause
    adv = compute_contextual_advice(
        src_path="D:\\", dest_path="", has_scan=False, scan_count=0,
        operation_active=True, paused=True, current_mode="scan", completed_stages=set(),
    )
    assert adv.mood == GnomeMood.PAUSED and adv.targets == ("btn_pause",)

    # 5. Скан готов, назначения нет -> GUIDE + dedup/dest
    adv = compute_contextual_advice(
        src_path="D:\\", dest_path="", has_scan=True, scan_count=42,
        operation_active=False, paused=False, current_mode=None, completed_stages={"scan"},
    )
    assert adv.mood == GnomeMood.GUIDE and "42" in adv.title and "btn_dest" in adv.targets

    # 6. Готов к сортировке -> GUIDE + btn_sort
    adv = compute_contextual_advice(
        src_path="D:\\", dest_path="D:\\Sorted", has_scan=True, scan_count=42,
        operation_active=False, paused=False, current_mode=None, completed_stages={"scan"},
    )
    assert adv.mood == GnomeMood.GUIDE and adv.targets == ("btn_sort",)

    # 7. Сортировка завершена -> SUCCESS + открыть/откат
    adv = compute_contextual_advice(
        src_path="D:\\", dest_path="D:\\Sorted", has_scan=True, scan_count=42,
        operation_active=False, paused=False, current_mode=None, completed_stages={"sort"},
    )
    assert adv.mood == GnomeMood.SUCCESS and adv.targets == ("btn_dest_open", "btn_undo")

    # 8. Ошибка -> ERROR + журнал
    adv = compute_contextual_advice(
        src_path="D:\\", dest_path="", has_scan=False, scan_count=0,
        operation_active=False, paused=False, current_mode=None, completed_stages=set(),
        last_error="Диск переполнен",
    )
    assert adv.mood == GnomeMood.ERROR and "Диск переполнен" in adv.text and "log_btn" in adv.targets


def test_answer_question_knowledge_base_and_live_diagnostics():
    # Вопрос про диск / том
    a_disk = answer_question("как выбрать целый диск для разбора?")
    assert "btn_src_drive" in a_disk.targets and "ТОМ" in a_disk.text

    # Вопрос про откат
    a_undo = answer_question("как откатить сортировку обратно?")
    assert a_undo.targets == ("btn_undo",) and "журнал" in a_undo.text.lower()

    # Вопрос про дубликаты
    a_dedup = answer_question("что такое дедупликация и GPU?")
    assert "btn_dedup" in a_dedup.targets

    # Вопрос про горячие клавиши
    a_hk = answer_question("какие есть горячие клавиши?")
    assert "Ctrl+Z" in a_hk.text and "btn_sort" in a_hk.targets

    # Живая диагностика: почему кнопка неактивна (нет скана -> указывает btn_scan)
    diag = answer_question(
        "почему кнопка сортировки неактивна?",
        src_path="D:\\Photos", dest_path="D:\\Out", has_scan=False,
    )
    assert diag.targets == ("btn_scan",)

    # Живая диагностика: нет источника
    diag2 = answer_question("почему не работает?", src_path="")
    assert diag2.targets == ("btn_src", "btn_src_drive")

    # Неизвестный запрос — вежливый fallback без сбоя
    unk = answer_question("абракадабра xyz 123")
    assert unk.mood == GnomeMood.IDLE and len(unk.text) > 10


def test_spotlight_overlay_click_through_and_rendering(qtbot):
    host = QWidget()
    host.resize(400, 300)
    btn = QPushButton("Тест", host)
    btn.setGeometry(20, 40, 140, 36)
    qtbot.addWidget(host)

    overlay = SpotlightHighlightOverlay(host)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) is True

    host.show()
    overlay.set_targets([btn])
    assert overlay.isVisible() is True
    assert overlay._timer.isActive() is True

    pix = overlay.grab()
    assert not pix.isNull()

    # Отключение анимаций останавливает таймер, сохраняя рамку
    overlay.set_animations_enabled(False)
    assert overlay._timer.isActive() is False
    assert overlay.isVisible() is True

    # Очистка скрывает оверлей и останавливает таймер
    overlay.clear()
    assert overlay.isVisible() is False
    assert overlay._timer.isActive() is False


def test_gnome_widget_asset_rendering_and_modes(qtbot):
    asset_path = _resolve_gnome_asset()
    assert asset_path.exists()

    host = QWidget()
    host.resize(800, 600)
    qtbot.addWidget(host)
    gnome = GnomeAssistantWidget(host)
    host.show()

    assert not gnome._pixmap.isNull()
    assert gnome.is_minimized() is False
    assert gnome._timer.isActive() is True

    gnome.show_tip("Тест", "Проверка облачка", GnomeMood.SUCCESS)
    assert gnome.speech_bubble().isVisible() is True
    assert not gnome.grab().isNull()
    assert not gnome.speech_bubble().grab().isNull()

    gnome.set_minimized(True)
    assert gnome.is_minimized() is True
    assert gnome.speech_bubble().isVisible() is False
    assert not gnome.grab().isNull()

    gnome.set_minimized(False)
    gnome.set_animations_enabled(False)
    assert gnome._timer.isActive() is False

    gnome.hide_bubble()
    assert gnome.speech_bubble().isVisible() is False


def test_smart_gnome_tour_qa_and_spotlight_integration(qtbot):
    container = DIContainer()
    hw_service = HardwareInfoService(update_interval_ms=60000)
    hw_service._timer.stop()
    time_service = TimeService()
    time_service._timer.stop()
    sorting_service = FileSortingService(container.sorting_orchestrator)

    win = IntegratedSorterWindow(
        sorting_service=sorting_service,
        hardware_service=hw_service,
        time_service=time_service,
        settings=app_settings.get_all(),
    )
    qtbot.addWidget(win)
    win.show()

    try:
        ctrl = win._gnome
        assert ctrl.widget()._mood == GnomeMood.GUIDE
        # На старте подсвечиваются кнопки выбора источника
        assert win.left_panel.btn_src in ctrl.spotlight()._targets

        # Интерактивный 24-шаговый тур подсвечивает каждый активный элемент и кнопку
        assert len(TOUR_STEPS) == 24
        covered_targets = {t for step in TOUR_STEPS for t in step.targets}
        expected_active = {
            "btn_src", "btn_src_drive", "src_edit", "btn_src_clear",
            "btn_dest", "dest_edit", "btn_dest_open", "btn_dest_clear",
            "lamp_scan", "lamp_dedup", "lamp_sort", "lamp_sys",
            "system_info_btn", "expert_mode_btn", "log_btn",
            "btn_scan", "btn_dedup", "btn_sort", "btn_pause", "btn_cancel",
            "btn_undo", "btn_preview", "ticker", "status_lbl",
            "bar_scan", "bar_dedup", "bar_sort", "cpu_gauge", "pressure_gauge",
            "search_edit", "error_check", "warn_check", "info_check", "done_check", "log_panel",
            "categories_box", "disk_info_widget", "optimizer_tips", "refresh_button", "summary_button",
            "gear_big_l", "gear_mid_l", "gear_small_l",
            "nixie_files", "nixie_size", "nixie_dupes", "nixie_speed",
            "gear_small_r", "gear_mid_r", "gear_big_r",
            "locomotive", "percent_display", "eta_display", "datetime_display",
        }
        assert expected_active <= covered_targets

        ctrl.start_tour()
        assert ctrl._tour_index == 0
        assert win.left_panel.btn_src in ctrl.spotlight()._targets
        for idx, step in enumerate(TOUR_STEPS):
            assert ctrl._tour_index == idx
            resolved = ctrl._resolve_targets(step.targets)
            assert resolved and all(t in ctrl.spotlight()._targets for t in resolved)
            ctrl.next_tour_step()
        assert ctrl._tour_index == -1

        ctrl.start_tour()
        ctrl.next_tour_step()
        assert ctrl._tour_index == 1
        ctrl.prev_tour_step()
        assert ctrl._tour_index == 0
        ctrl.stop_tour()
        assert ctrl._tour_index == -1

        # Вопрос гномику отвечает и подсвечивает нужные кнопки
        ans = ctrl.ask("как откатить сортировку?")
        assert ans.targets == ("btn_undo",)
        assert win.left_panel.btn_undo in ctrl.spotlight()._targets

        # Старт/пауза/возобновление синхронизируют гнома и подсветку
        win._current_mode = "scan"
        win._on_operation_started()
        assert ctrl.widget()._mood == GnomeMood.WORKING
        assert win.left_panel.btn_pause in ctrl.spotlight()._targets

        win._toggle_pause()
        assert ctrl.widget()._mood == GnomeMood.PAUSED

        win._toggle_pause()
        assert ctrl.widget()._mood == GnomeMood.WORKING

        # Сворачивание в медальон убирает подсветку
        ctrl.widget().set_minimized(True)
        assert ctrl.spotlight()._targets == []

        win.resize(1360, 860)
        assert ctrl.widget().x() > 0
        assert ctrl.widget().y() > 0
    finally:
        win._operation_active = False
        win.close()
        hw_service.cleanup()
        sorting_service.cleanup()


def test_gnome_visible_when_window_already_maximized_before_attach(qtbot):
    """Регрессия: если restore_window_state() вызвал showMaximized() до attach_gnome_assistant(),
    виджет гномика всё равно должен быть показан поверх окна."""
    from PyQt6.QtWidgets import QMainWindow
    from src.presentation.gui.widgets.gnome_assistant import attach_gnome_assistant

    win = QMainWindow()
    win.resize(1280, 800)
    qtbot.addWidget(win)
    win.showMaximized()
    ctrl = attach_gnome_assistant(win)

    assert win.isVisible() is True
    assert ctrl.widget().isHidden() is False
    assert ctrl.widget().isVisible() is True
    assert ctrl.widget().speech_bubble().isVisible() is True
    win.close()
