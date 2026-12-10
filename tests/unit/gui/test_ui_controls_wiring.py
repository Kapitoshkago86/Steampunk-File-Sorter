# -*- coding: utf-8 -*-
"""
Комплексная проверка всех кнопок, ламп Эдисона, шестерёнок, фильтров,
индикаторов и горячих клавиш в главном окне IntegratedSorterWindow.
"""
from unittest.mock import Mock, patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QMessageBox

from src.application.dtos.sort_result import SortResult
from src.bootstrap.container import DIContainer
from src.infrastructure.config.app_settings import app_settings
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.services.time_service import TimeService
from src.presentation.gui.integrated_window import IntegratedSorterWindow
from src.presentation.gui.widgets.edison_lamp import EdisonLamp


@pytest.fixture
def window(qtbot):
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
    yield win
    hw_service.cleanup()
    sorting_service.cleanup()


def test_left_panel_all_buttons_and_source_dest_flow(window, qtbot, tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    dest_dir = tmp_path / "dest"
    dest_dir.mkdir()

    lp = window.left_panel
    # Исходное состояние кнопок до выбора источника
    assert lp.btn_src.isEnabled()
    assert lp.btn_src_clear.isEnabled()
    assert lp.btn_dest.isEnabled()
    assert lp.btn_dest_clear.isEnabled()
    assert lp.btn_preview.isEnabled()
    assert lp.system_info_btn.isEnabled()
    assert lp.expert_mode_btn.isEnabled()
    assert lp.log_btn.isEnabled()
    assert lp.btn_scan.isEnabled() is False
    assert lp.btn_dedup.isEnabled() is False
    assert lp.btn_sort.isEnabled() is False
    assert lp.btn_pause.isEnabled() is False
    assert lp.btn_cancel.isEnabled() is False

    # Выбор источника через кнопку ОБЗОР + диалог
    with patch("src.presentation.gui.integrated_window.QFileDialog.getExistingDirectory", return_value=str(src_dir)):
        lp.btn_src.click()
    assert window._src_path == str(src_dir)
    assert lp.btn_scan.isEnabled() is True
    assert lp.btn_dedup.isEnabled() is False

    # Drag&Drop источника не должен открывать QFileDialog
    with patch("src.presentation.gui.integrated_window.QFileDialog.getExistingDirectory") as mock_dlg:
        lp.source_dropped.emit(str(src_dir))
        mock_dlg.assert_not_called()

    # Ручной ввод назначения синхронизирует LeftPanel._dest_path и валидацию
    lp.dest_edit.setText(str(dest_dir))
    assert lp.is_dest_path_valid() is True
    assert lp.get_dest_path() == str(dest_dir)
    assert window._dest_path == str(dest_dir)

    # Клик ОБЗОР у назначения
    with patch("src.presentation.gui.integrated_window.QFileDialog.getExistingDirectory", return_value=str(dest_dir)):
        lp.btn_dest.click()
    assert window._dest_path == str(dest_dir)

    # Кнопка очистки назначения
    lp.btn_dest_clear.click()
    assert window._dest_path == ""
    assert lp.dest_edit.text() == ""

    # Кнопка очистки источника сбрасывает лампы и кнопки
    lp.btn_src_clear.click()
    assert window._src_path == ""
    assert lp.btn_scan.isEnabled() is False
    assert lp.lamp_scan._state == EdisonLamp.OFF


def test_lamps_pause_cancel_and_progress_bar_completion(window, qtbot, tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    dest_dir = tmp_path / "dest"
    dest_dir.mkdir()

    window._set_source_path(str(src_dir))
    window.left_panel.dest_edit.setText(str(dest_dir))
    lp = window.left_panel

    # Запуск сканирования через кнопку СКАНИРОВАТЬ (мокаем start_scan, чтобы не запускать реальный поток)
    with patch.object(window.sorting_service, "start_scan") as mock_scan:
        lp.btn_scan.click()
        mock_scan.assert_called_once_with(str(src_dir))

    # Имитируем старт операции
    window._on_operation_started()
    assert lp.lamp_scan._state == EdisonLamp.ACTIVE
    assert lp.btn_pause.isEnabled() is True
    assert lp.btn_cancel.isEnabled() is True
    assert window.smoke_row.smoke_left._active is True

    # Проверка прогресса обновляет И паровоз, И нижний процент ВЫПОЛНЕНО
    window._update_overall_progress(5, 10)
    assert window.bottom_bar.progress.value() == 50
    assert window.bottom_bar.percent_display._value == 50

    # Проверка кнопки ПАУЗА: лампа становится IDLE, дым останавливается, ОСТАНОВИТЬ остаётся доступной!
    with patch.object(window.sorting_service, "pause") as mock_pause, \
         patch.object(window.sorting_service, "resume") as mock_resume:
        lp.btn_pause.click()
        mock_pause.assert_called_once()
        assert lp.lamp_scan._state == EdisonLamp.IDLE
        assert window.smoke_row.smoke_left._active is False
        assert lp.btn_cancel.isEnabled() is True
        assert "ВОЗОБНОВИТЬ" in lp.btn_pause.text()

        # Повторный клик (ВОЗОБНОВИТЬ)
        lp.btn_pause.click()
        mock_resume.assert_called_once()
        assert lp.lamp_scan._state == EdisonLamp.ACTIVE
        assert window.smoke_row.smoke_left._active is True
        assert "МАЛЫЙ ХОД" in lp.btn_pause.text()

    # Успешное завершение сканирования: лампа DONE, ВЫПОЛНЕНО остаётся 100%, кнопки ДЕДУП/СОРТ разблокированы
    fake_file = Mock(path=src_dir / "a.txt", size=1024)
    scan_res = SortResult(
        scanned_files=[fake_file],
        total_files=1,
        total_size_mb=0.001,
        category_stats={"Документы": (1, 1024)},
        duration_seconds=0.5,
    )
    with patch("src.presentation.gui.integrated_window.SteamMessageBox.show_message"):
        window._on_operation_finished(scan_res)

    assert lp.lamp_scan._state == EdisonLamp.DONE
    assert window.bottom_bar.progress.value() == 100
    assert window.bottom_bar.percent_display._value == 100
    assert lp.btn_dedup.isEnabled() is True
    assert lp.btn_sort.isEnabled() is True

    # При старте ДЕДУП лампа СКАН сохраняет DONE(3), а ДЕДУП становится ACTIVE(2)
    window._current_mode = "dedup"
    window._on_operation_started()
    assert lp.lamp_scan._state == EdisonLamp.DONE
    assert lp.lamp_dedup._state == EdisonLamp.ACTIVE

    # При отмене через кнопку ОСТАНОВИТЬ лампа НЕ становится зелёной DONE!
    with patch.object(window.sorting_service, "cancel") as mock_cancel:
        lp.btn_cancel.click()
        mock_cancel.assert_called_once()

    with patch("src.presentation.gui.integrated_window.SteamMessageBox.show_message") as mock_msg:
        window._on_operation_finished(SortResult(cancelled=True))
        mock_msg.assert_called_once()
        assert "остановлена" in mock_msg.call_args[0][1].lower()
    assert lp.lamp_dedup._state == EdisonLamp.IDLE
    assert window.bottom_bar.percent_display._value == 0


def test_header_gears_right_panel_center_filters_and_dialogs(window, qtbot, tmp_path):
    # 1. Кликабельные шестерёнки в шапке (индексы 0,5 -> эксперт; 1,4 -> лог)
    expert_hits = []
    log_hits = []
    window.header.expert_mode_requested.connect(lambda: expert_hits.append(1))
    window.header.log_requested.connect(lambda: log_hits.append(1))

    with patch("src.presentation.gui.integrated_window.ExpertModeDialog.exec", return_value=1) as mock_exp_exec, \
         patch("src.presentation.gui.integrated_window.EventLogDialog.exec", return_value=1) as mock_log_exec:
        window.header._gears[0].clicked.emit()
        window.header._gears[5].clicked.emit()
        window.header._gears[1].clicked.emit()
        window.header._gears[4].clicked.emit()
        assert mock_exp_exec.call_count == 2
        assert mock_log_exec.call_count == 2

    assert len(expert_hits) == 2
    assert len(log_hits) == 2

    # 2. Кнопки левой и правой панели для системных модулей и обновления
    with patch("src.presentation.gui.integrated_window.SystemSummaryDialog.exec", return_value=1) as mock_sum_exec, \
         patch.object(window.hardware_service, "refresh") as mock_hw_ref, \
         patch("src.presentation.gui.integrated_window.ExpertModeDialog.exec", return_value=1) as mock_exp_exec, \
         patch("src.presentation.gui.integrated_window.EventLogDialog.exec", return_value=1) as mock_log_exec:
        window.left_panel.system_info_btn.click()
        window.right_panel.summary_button.click()
        window.right_panel.refresh_button.click()
        window.left_panel.expert_mode_btn.click()
        window.left_panel.log_btn.click()

        assert mock_sum_exec.call_count == 2
        assert mock_hw_ref.call_count >= 1
        mock_exp_exec.assert_called_once()
        mock_log_exec.assert_called_once()

    # 3. Фильтры и поиск бортового журнала в CenterPanel
    cp = window.center_panel
    filters = []
    cp.filter_changed.connect(lambda *args: filters.append(args))
    cp.search_edit.setText("ошибка")
    cp.error_check.setChecked(True)
    cp.warn_check.setChecked(True)
    cp.info_check.setChecked(True)
    cp.done_check.setChecked(True)
    assert len(filters) == 5
    assert filters[-1] == ("ошибка", True, True, True, True)

    # 4. Проверка горячих клавиш HotkeyManager (F5, F1, Ctrl+O, Ctrl+S, Ctrl+Shift+C, Esc)
    seqs = [s.key().toString() for s in window.hotkey_mgr.shortcuts]
    for expected in ("Ctrl+O", "Ctrl+S", "Ctrl+Shift+C", "Esc", "F1", "F5"):
        assert expected in seqs
    assert "Ctrl+C" not in seqs

    # 5. Кнопка предпросмотра с существующим файлом открывает PreviewDialog
    sample_txt = tmp_path / "readme.txt"
    sample_txt.write_text("hello", encoding="utf-8")
    window._last_file_path = str(sample_txt)
    with patch("src.presentation.gui.integrated_window.PreviewDialog.exec", return_value=1) as mock_prev:
        window.left_panel.btn_preview.click()
        mock_prev.assert_called_once()

    # 6. F1 в ExpertModeDialog вызывает справку
    from src.presentation.gui.views.expert_mode_dialog import ExpertModeDialog
    exp_dlg = ExpertModeDialog(window, dict(window.settings))
    with patch("src.presentation.gui.views.expert_mode_dialog.QMessageBox.information") as mock_help:
        ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_F1, Qt.KeyboardModifier.NoModifier)
        exp_dlg.keyPressEvent(ev)
        mock_help.assert_called_once()


def test_visual_elements_reactivity_and_details(window, qtbot):
    # 1. Малые шестерни [2, 3] открывают "О программе", а состояние работы меняет их скорость и нагрев
    with patch("src.presentation.gui.integrated_window.SteamMessageBox.show_message") as mock_about:
        window.header._gears[2].clicked.emit()
        window.header._gears[3].clicked.emit()
        assert mock_about.call_count == 2

    window.header.set_operation_state(True, paused=False)
    assert window.header._activity_level == 0.85
    assert window.header._gear_big_l._rpm_multiplier == 2.2
    window.header.set_operation_state(True, paused=True)
    assert window.header._gear_big_l._paused is True
    window.header.set_operation_state(False)
    assert window.header._activity_level == 0.0
    assert window.header._gear_big_l._paused is False

    # 2. Шестерни правой панели действительно вращаются (не застыли на месте)
    rp_hdr = window.right_panel._header
    a0 = rp_hdr._g1._angle
    rp_hdr._tick()
    assert rp_hdr._g1._angle != a0

    # 3. TickerTape, SteampunkPercentWidget (1%), Nixie force=True, CenterPanel details
    window.center_panel.set_ticker_active(True)
    assert window.center_panel.ticker._active is True
    window._update_stage_progress(1, 5, 10, "scan")
    assert window.center_panel._details_labels["scan"][0].text() == "5 / 10"
    window.bottom_bar.percent_display.set_value(1)
    assert not window.bottom_bar.percent_display.grab().isNull()

    window.header.set_files(12, force=False)
    window.header.set_files(99, force=True)
    assert window.header.nixie_files._value == 99

    # 4. Клик по лампе СИСТ и по карточке диска открывает SystemSummaryDialog (именно вкладку Диски=4)
    from src.presentation.gui.widgets.disk_info_widget import DiskData
    window.right_panel.disk_info_widget.set_disks([
        DiskData(drive="C:", label="Системный том", type="NVMe", total_gb=500, used_gb=250, free_gb=250, used_percent=50, is_system=True)
    ])
    with patch("src.presentation.gui.integrated_window.SystemSummaryDialog.exec", return_value=1), \
         patch("src.presentation.gui.integrated_window.SystemSummaryDialog", wraps=__import__(
             "src.presentation.gui.views.system_summary_dialog", fromlist=["SystemSummaryDialog"]
         ).SystemSummaryDialog) as mock_cls:
        window.left_panel.lamp_sys.clicked.emit()
        assert mock_cls.call_args.kwargs.get("initial_tab") == 0
        card = window.right_panel.disk_info_widget.cards_layout.itemAt(0).widget()
        card.clicked.emit("C:")
        assert mock_cls.call_args.kwargs.get("initial_tab") == 4

    # 5. Клик по строке категории логирует её сводку
    first_cat = next(iter(window.right_panel.category_rows.values()))
    first_cat.update_data(3, 10, 2048)
    first_cat.clicked.emit(first_cat._name)
    assert first_cat._name in window.center_panel.log_panel._entries[-1].html

    # 6. Манометры, статусная табличка, клёпаный корпус и дымоходы рендерятся чисто
    window.center_panel.set_gauges(42, 73)
    assert window.center_panel.cpu_gauge._target_value == 42
    assert window.center_panel.pressure_gauge._target_value == 73
    window.center_panel.set_status("НА ПАУЗЕ")
    assert window.center_panel.status_lbl.text() == "НА ПАУЗЕ"
    window.show()
    qtbot.wait(20)
    assert not window.left_panel.grab().isNull()
    assert not window.center_panel.grab().isNull()
    assert not window.right_panel.grab().isNull()
    assert not window.smoke_row.grab().isNull()
    assert window.left_panel._bg_cache._pixmap is not None
    assert window.center_panel._bg_cache._pixmap is not None
    assert window.right_panel._bg_cache._pixmap is not None


def test_single_screen_layout_fits_without_scrollbars(qtbot):
    """На развёрнутом экране (и 1600x900) все 3 панели и 3 диска помещаются без скролла."""
    from PyQt6.QtWidgets import QScrollArea
    from src.presentation.gui.views.main_window import AnalyticalEngine
    from src.presentation.gui.widgets.category_row import CategoryRow
    from src.presentation.gui.widgets.disk_info_widget import DiskData

    assert CategoryRow.ROW_H <= 22

    win = AnalyticalEngine()
    qtbot.addWidget(win)
    win.right_panel.disk_info_widget.set_disks([
        DiskData("C:", "Sys", "SSD", 231, 162, 69, 70, True),
        DiskData("D:", "Data", "HDD", 3726, 3084, 641, 83, False),
        DiskData("E:", "Games", "NVMe", 931, 79, 852, 8, False),
    ])
    win.resize(1600, 900)
    win.show()
    qtbot.wait(120)

    rp_scroll = win.right_panel.findChild(QScrollArea)
    outer_scroll = next(sa for sa in win.findChildren(QScrollArea) if sa is not rp_scroll)

    assert win.left_panel.minimumSizeHint().height() <= 660
    assert win.right_panel._header.height() + rp_scroll.widget().minimumSizeHint().height() <= 610
    assert outer_scroll.verticalScrollBar().isVisible() is False
    assert rp_scroll.verticalScrollBar().isVisible() is False
    win.close()
