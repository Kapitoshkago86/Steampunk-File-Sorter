# -*- coding: utf-8 -*-
"""Тесты для модульного стимпанк-паровоза (locomotive + фасад detailed_train_progress)."""
from PyQt6.QtCore import Qt

from src.presentation.gui.widgets.detailed_train_progress import (
    ANIMATION_CONFIG,
    DetailedSteamLocomotive,
    LightIntensity,
    ParticlePool,
    ProgressDirection,
    SmokeParticle,
    TrainGeometry,
    TrainState,
)
from src.presentation.gui.widgets.locomotive.kinematics import LocomotiveSimulation
from src.presentation.gui.widgets.locomotive.painters.gear_painter import _wheel_center_y


def test_particle_pool_reuse_does_not_lose_particles():
    pool = ParticlePool(SmokeParticle, max_size=5)
    first_batch = [pool.acquire(x=float(i), size=25.0) for i in range(5)]
    assert len(pool.get_active()) == 5

    for p in first_batch:
        pool.release(p)
    assert len(pool.get_active()) == 0

    # После возврата в пул повторно взятые частицы должны снова числиться активными
    # и иметь сброшенный размер к базовому значению
    reused = [pool.acquire(x=10.0) for _ in range(5)]
    assert len(pool.get_active()) == 5
    for p in reused:
        assert p.life == 1.0
        assert p.size == ANIMATION_CONFIG.SMOKE_MIN_SIZE


def test_wheel_rail_tangent_alignment():
    base_y = 100.0
    expected_touch = base_y + TrainGeometry.RAIL_TOUCH_Y_OFFSET
    for radius in TrainGeometry.WHEEL_RADII:
        cy = _wheel_center_y(base_y, radius)
        assert cy + radius == expected_touch


def test_kinematics_stationary_vs_moving():
    sim = LocomotiveSimulation()
    # При стоянке на месте (COLD, dx=0) колёса не пробуксовывают
    s1 = sim.step(
        dt=0.033,
        state=TrainState.COLD,
        prev_x=20.0,
        current_x=20.0,
        train_y=10.0,
        wheel_angle=45.0,
        pressure_ratio=0.0,
        intensity_level=LightIntensity.DIM,
        direction=ProgressDirection.LEFT_TO_RIGHT,
        is_moving_smooth=False,
    )
    assert s1.wheel_angle == 45.0
    assert s1.bounce_y == 0.0

    # При реальном движении вперёд колёса проворачиваются и появляется пар из цилиндра
    s2 = sim.step(
        dt=0.033,
        state=TrainState.RUNNING,
        prev_x=20.0,
        current_x=40.0,
        train_y=10.0,
        wheel_angle=0.0,
        pressure_ratio=0.5,
        intensity_level=LightIntensity.MEDIUM,
        direction=ProgressDirection.LEFT_TO_RIGHT,
        is_moving_smooth=True,
    )
    assert s2.wheel_angle > 0.0
    assert s2.crank_dx != 0.0 or s2.crank_dy != 0.0


def test_locomotive_widget_api_and_rendering(qtbot):
    train = DetailedSteamLocomotive()
    qtbot.addWidget(train)
    train.resize(700, 80)
    train.show()

    # Проверка диапазона и зажима значения
    train.setRange(0, 500)
    train.setValue(250)
    assert train.value() == 250
    assert train._normalized_progress() == 0.5
    assert train.get_state() == TrainState.RUNNING

    # Сужение диапазона должно ограничивать _value
    train.setRange(0, 100)
    assert train.value() == 100
    assert train.is_complete() is True

    # Пауза / возобновление / сброс
    train.pause()
    assert train.is_paused() is True
    train.resume()
    assert train.is_paused() is False

    train.reset()
    assert train.value() == 0
    assert train.get_state() == TrainState.COLD

    # Имитируем несколько шагов анимации и проверяем отрисовку в обоих направлениях
    train.set_allow_decrease(True)
    for val in (30, 75, 100):
        train.setValue(val)
        train._tick()
        train.repaint()

    pix_ltr = train.grab()
    assert not pix_ltr.isNull()
    assert train._track_cache is not None
    assert train._hull_cache is not None

    train.set_direction(ProgressDirection.RIGHT_TO_LEFT)
    train._tick()
    train.repaint()
    pix_rtl = train.grab()
    assert not pix_rtl.isNull()

    # Проверка indeterminate-режима и фокуса
    train.set_indeterminate(True)
    assert train.is_indeterminate() is True
    train._tick()
    train._has_focus = True
    train.repaint()


def test_locomotive_engine_lifecycle_and_auto_sleep(qtbot):
    train = DetailedSteamLocomotive()
    qtbot.addWidget(train)
    train.resize(700, 80)
    train.show()

    # В холодном простое таймер не крутится впустую, топка и прожектор выключены
    assert train.get_state() == TrainState.COLD
    assert train._timer.isActive() is False
    assert train._render_state.boiler_heat == 0.0
    assert train._render_state.headlamp.intensity == 0.0

    # Включение двигателя (кнопка старта операции)
    train.start_engine()
    assert train.get_state() == TrainState.RUNNING
    assert train.is_engine_running() is True
    assert train._timer.isActive() is True

    # Прогреваем котёл и разгоняем паровоз к 60% — движение плавное (без мгновенного телепорта)
    train.setValue(60)
    prev_x = train._current_x
    for _ in range(15):
        train._last_tick_time -= 0.025
        train._tick()
    assert train._current_x > prev_x
    assert train._display_progress < 0.60  # Плавный разгон по инерции
    assert train._render_state.boiler_heat > 0.2
    assert train._render_state.headlamp.intensity > 0.0

    # Пауза двигателя: тормозит плавно, а не замораживает кадр, котёл на малом огне
    train.pause_engine()
    assert train.get_state() == TrainState.PAUSED
    assert train.is_engine_paused() is True
    assert train._timer.isActive() is True
    for _ in range(30):
        train._last_tick_time -= 0.03
        train._tick()
    assert abs(train._smooth_speed) < 0.005
    assert 0.35 <= train._render_state.boiler_heat <= 0.65

    # Возобновление и завершение
    train.resume_engine()
    assert train.get_state() == TrainState.RUNNING
    train.complete_engine()
    assert train.get_state() == TrainState.COMPLETE
    assert train.value() == 100

    # Остановка и остывание в COLD с авто-сном таймера
    train.stop_engine(return_home=True)
    assert train.get_state() == TrainState.STOPPING
    for _ in range(260):
        if train.get_state() == TrainState.COLD:
            break
        train._last_tick_time -= 0.04
        train._tick()
    assert train.get_state() == TrainState.COLD
    assert train._timer.isActive() is False
    assert train.value() == 0


def test_locomotive_button_wiring_in_main_window(qtbot):
    from src.bootstrap.container import DIContainer
    from src.infrastructure.config.app_settings import app_settings
    from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
    from src.infrastructure.services.file_sorting_service import FileSortingService
    from src.infrastructure.services.time_service import TimeService
    from src.presentation.gui.integrated_window import IntegratedSorterWindow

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

    try:
        # Старт операции включает двигатель паровоза
        win._current_mode = "scan"
        win._on_operation_started()
        assert win.bottom_bar.progress.get_state() == TrainState.RUNNING

        # Пауза переводит паровоз в PAUSED, повторное нажатие возвращает в RUNNING
        win._toggle_pause()
        assert win.bottom_bar.progress.get_state() == TrainState.PAUSED
        win._toggle_pause()
        assert win.bottom_bar.progress.get_state() == TrainState.RUNNING

        # Отмена переводит паровоз в STOPPING (плавное торможение)
        win._cancel_all()
        assert win.bottom_bar.progress.get_state() == TrainState.STOPPING
    finally:
        # Снимаем флаг активной операции, иначе closeEvent откроет модальный вопрос «Выйти?»
        win._operation_active = False
        win.close()
        hw_service.cleanup()
        sorting_service.cleanup()
