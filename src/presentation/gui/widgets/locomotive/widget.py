# -*- coding: utf-8 -*-
"""
Виджет масштабируемого стимпанк-паровоза для прогресс-бара.
Слой: presentation.gui.widgets.locomotive
"""
import logging
import time
from typing import Optional, Tuple

from PyQt6.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QCloseEvent,
    QFocusEvent,
    QHideEvent,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PyQt6.QtWidgets import QSizePolicy, QWidget

from src.presentation.gui.widgets.locomotive.config import (
    ANIMATION_CONFIG,
    LightIntensity,
    ProgressDirection,
    TrainGeometry,
    TrainState,
)
from src.presentation.gui.widgets.locomotive.kinematics import (
    LocomotiveSimulation,
    LocomotiveState,
    advance_smooth_progress,
    apply_easing,
)
from src.presentation.gui.widgets.locomotive.painters import (
    draw_dust_particles,
    draw_dynamic_body_details,
    draw_focus_indicator,
    draw_headlamp,
    draw_lens_flare,
    draw_light_beam,
    draw_motion_gear,
    draw_rails,
    draw_smoke,
    draw_sparks,
    draw_static_hull,
    draw_steam,
    draw_train_ground_effects,
    draw_wheel_assembly,
)

logger = logging.getLogger(__name__)

# Логические границы статического корпуса относительно (x, y)
_HULL_OFFSET_X = 12.0
_HULL_OFFSET_Y = 38.0
_HULL_LOGICAL_W = 330.0
_HULL_LOGICAL_H = 145.0


class DetailedSteamLocomotive(QWidget):
    """
    Масштабируемый стимпанк-паровоз прогресса с реалистичной кинематикой,
    кэшированием статических слоёв и полной поддержкой QProgressBar-подобного API.
    """

    valueChanged = pyqtSignal(int)
    rangeChanged = pyqtSignal(int, int)
    completed = pyqtSignal()
    stateChanged = pyqtSignal(int)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self.setFixedHeight(TrainGeometry.FIXED_HEIGHT)
        self.setMinimumWidth(TrainGeometry.MIN_WIDTH)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        self.setSizePolicy(QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed))

        self._minimum: int = 0
        self._maximum: int = 100
        self._value: int = 0
        self._format: str = "{value}%"

        self._current_x: float = TrainGeometry.START_X
        self._target_x: float = TrainGeometry.START_X

        self._display_progress: float = 0.0
        self._target_progress: float = 0.0
        self._creep_progress: float = 0.0
        self._smooth_speed: float = 0.0
        self._last_target_update: float = time.time()
        self._creep_rate: float = 0.003

        self._state: int = TrainState.COLD
        self._engine_running: bool = False
        self._engine_paused: bool = False
        self._return_home_after_stop: bool = False
        self._is_paused: bool = False
        self._is_indeterminate: bool = False
        self._indeterminate_direction: int = 1
        self._has_focus: bool = False
        self._allow_decrease: bool = False
        self._direction: ProgressDirection = ProgressDirection.LEFT_TO_RIGHT
        self._light_intensity_level: LightIntensity = LightIntensity.OFF

        self._sim = LocomotiveSimulation()
        self._render_state = LocomotiveState()

        # Совместимость со старыми именами атрибутов
        self._headlamp = self._sim.headlamp
        self._smoke_pool = self._sim.smoke_pool
        self._dust_pool = self._sim.dust_pool
        self._spark_pool = self._sim.spark_pool

        # Кэши статических слоёв (перестраиваются только при изменении размера/DPR)
        self._track_cache: Optional[QPixmap] = None
        self._track_cache_key: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._hull_cache: Optional[QPixmap] = None
        self._hull_cache_dpr: float = 0.0

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._last_tick_time: float = time.time()

        self._update_tooltip()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Прогресс-бар паровоз")
        self.setAccessibleDescription("Анимированный прогресс-бар в виде паровоза")

    # -------------------------------------------------------------------------
    # QPROGRESSBAR API
    # -------------------------------------------------------------------------
    def setValue(self, value: int) -> None:
        self._set_value_internal(value)

    def value(self) -> int:
        return self._value

    def setMinimum(self, minimum: int) -> None:
        self.setRange(minimum, self._maximum)

    def minimum(self) -> int:
        return self._minimum

    def setMaximum(self, maximum: int) -> None:
        self.setRange(self._minimum, maximum)

    def maximum(self) -> int:
        return self._maximum

    def setRange(self, minimum: int, maximum: int) -> None:
        if minimum >= maximum:
            raise ValueError(f"min ({minimum}) должен быть < max ({maximum})")
        old_min, old_max = self._minimum, self._maximum
        old_value, old_state = self._value, self._state
        self._minimum = minimum
        self._maximum = maximum
        self._value = max(minimum, min(maximum, self._value))
        if old_min != minimum or old_max != maximum:
            self.rangeChanged.emit(minimum, maximum)
        self._sync_target_from_value()
        self._update_state()
        self._update_light_intensity_level()
        self._calculate_target_position()
        if old_value != self._value:
            self.valueChanged.emit(self._value)
        if old_state != self._state:
            self.stateChanged.emit(self._state)
        if self._state == TrainState.COMPLETE and old_state != TrainState.COMPLETE:
            self.completed.emit()
        self._update_tooltip()
        self.update()

    def reset(self) -> None:
        self._value = self._minimum
        self._current_x = TrainGeometry.START_X
        self._target_x = TrainGeometry.START_X
        self._display_progress = 0.0
        self._target_progress = 0.0
        self._creep_progress = 0.0
        self._smooth_speed = 0.0
        self._engine_running = False
        self._engine_paused = False
        self._return_home_after_stop = False
        self._indeterminate_direction = 1
        self._last_target_update = time.time()
        self._light_intensity_level = LightIntensity.OFF
        self._sim.reset()
        self._render_state = LocomotiveState(
            current_x=self._current_x,
            train_y=self._compute_rail_and_train_y()[1],
            headlamp=self._sim.headlamp,
        )
        old_state = self._state
        self._state = TrainState.COLD
        self._timer.stop()
        if old_state != self._state:
            self.stateChanged.emit(self._state)
        self._update_tooltip()
        self.update()

    def setFormat(self, format: str) -> None:
        self._format = format
        self._update_tooltip()

    def format(self) -> str:
        return self._format

    def text(self) -> str:
        try:
            percent = self._normalized_progress() * 100.0
            return self._format.format(
                value=self._value,
                min=self._minimum,
                max=self._maximum,
                percent=percent,
            )
        except (KeyError, ValueError, TypeError):
            return f"{self._value}/{self._maximum}"

    # ПУБЛИЧНЫЙ API
    def set_value(self, value: int) -> None: self._set_value_internal(value)
    def get_value(self) -> int: return self._value
    def get_range(self) -> Tuple[int, int]: return (self._minimum, self._maximum)
    def get_state(self) -> int: return self._state
    def increment(self, step: int = 1) -> None: self.setValue(self._value + step)
    def decrement(self, step: int = 1) -> None:
        if self._allow_decrease:
            self.setValue(self._value - step)
    def pause(self) -> None:
        self._is_paused = True
        self._timer.stop()
    def resume(self) -> None:
        self._is_paused = False
        if self.isVisible() and self._should_animate():
            self._ensure_timer_running()

    def _transition_state(self, new_state: int) -> None:
        old_state = self._state
        self._state = new_state
        if old_state != self._state:
            self.stateChanged.emit(self._state)

    def start_engine(self) -> None:
        """Включает паровоз: розжиг топки, прогрев прожектора, свисток и выход на пар."""
        self._engine_running, self._engine_paused, self._return_home_after_stop = True, False, False
        self._sim.trigger_start()
        self._transition_state(TrainState.RUNNING)
        self._update_light_intensity_level()
        self._ensure_timer_running()
        self.update()

    def pause_engine(self) -> None:
        """Переводит паровоз в плавную паузу: торможение, шипение пара, тлеющая топка."""
        if self._state in (TrainState.COLD, TrainState.STOPPING, TrainState.COMPLETE):
            return
        self._engine_paused = True
        self._sim.trigger_pause()
        self._transition_state(TrainState.PAUSED)
        self._ensure_timer_running()
        self.update()

    def resume_engine(self) -> None:
        """Возобновляет ход паровоза после паузы: раздувает топку и плавно разгоняет."""
        self._engine_running, self._engine_paused, self._return_home_after_stop = True, False, False
        self._sim.trigger_resume()
        self._transition_state(TrainState.RUNNING)
        self._update_light_intensity_level()
        self._ensure_timer_running()
        self.update()

    def stop_engine(self, return_home: bool = False) -> None:
        """Тормозит и плавно выключает паровоз (искры торможения, сброс пара, остывание в COLD)."""
        self._engine_running, self._engine_paused = False, False
        self._return_home_after_stop = bool(return_home)
        if self._is_paused or not ANIMATION_CONFIG.ANIMATION_ENABLED:
            if return_home:
                self.reset()
            else:
                self._light_intensity_level = LightIntensity.OFF
                self._smooth_speed = 0.0
                self._timer.stop()
                self._transition_state(TrainState.COLD)
                self.update()
            return
        if self._state == TrainState.COLD and not self._sim.has_active_effects():
            if return_home:
                self.reset()
            return
        self._sim.trigger_stop()
        self._transition_state(TrainState.STOPPING)
        self._ensure_timer_running()
        self.update()

    def complete_engine(self) -> None:
        """Торжественно завершает рейс: 100%, гудок свистка, сброс пара и звон колокола."""
        self._engine_running, self._engine_paused, self._return_home_after_stop = False, False, False
        self.setValue(self._maximum)
        self._ensure_timer_running()

    def set_engine_state(self, mode: str) -> None:
        """Удобный диспетчер состояния двигателя для кнопок GUI."""
        m = (mode or "").strip().lower()
        if m == "running":
            if self._state == TrainState.PAUSED:
                self.resume_engine()
            else:
                self.start_engine()
        elif m == "paused":
            self.pause_engine()
        elif m == "stopping":
            self.stop_engine(return_home=False)
        elif m == "completed":
            self.complete_engine()
        elif m in ("idle", "cold", "off"):
            self.stop_engine(return_home=True)

    def is_engine_running(self) -> bool:
        return self._state == TrainState.RUNNING

    def is_engine_paused(self) -> bool:
        return self._state == TrainState.PAUSED

    def _should_animate(self) -> bool:
        return (
            self._is_indeterminate
            or self._state in (TrainState.RUNNING, TrainState.PAUSED, TrainState.STOPPING, TrainState.COMPLETE)
            or abs(self._smooth_speed) > 1e-4
            or abs(self._display_progress - self._target_progress) > 1e-4
            or self._sim.has_active_effects()
        )

    def _ensure_timer_running(self) -> None:
        if self._is_paused or not ANIMATION_CONFIG.ANIMATION_ENABLED:
            return
        if not self._timer.isActive():
            self._last_tick_time = time.time()
            self._timer.start(ANIMATION_CONFIG.TIMER_INTERVAL_MS)

    def is_complete(self) -> bool:
        return self._state == TrainState.COMPLETE

    def is_paused(self) -> bool:
        return self._is_paused

    def set_headlamp_enabled(self, enabled: bool) -> None:
        self._sim.headlamp.enabled = enabled
        if not enabled:
            self._sim.dust_pool.release_all()
            self._sim.headlamp.intensity = 0.0
        self.update()

    def set_allow_decrease(self, allow: bool) -> None:
        self._allow_decrease = allow

    def set_direction(self, direction: ProgressDirection) -> None:
        self._direction = direction
        self._calculate_target_position()
        self.update()

    def direction(self) -> ProgressDirection:
        return self._direction

    def set_indeterminate(self, indeterminate: bool) -> None:
        self._is_indeterminate = bool(indeterminate)
        self._update_state()
        if self._is_indeterminate:
            self._ensure_timer_running()
        self.update()

    def is_indeterminate(self) -> bool:
        return self._is_indeterminate

    # -------------------------------------------------------------------------
    # ВНУТРЕННЯЯ ЛОГИКА
    # -------------------------------------------------------------------------
    def _normalized_progress(self) -> float:
        span = self._maximum - self._minimum
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (self._value - self._minimum) / span))

    def _compute_rail_and_train_y(self) -> Tuple[float, float]:
        if self.height() <= 0:
            return (0.0, 0.0)
        scale = self.height() / TrainGeometry.BASE_HEIGHT
        rail_y = (self.height() / scale) - TrainGeometry.RAIL_Y_FROM_BOTTOM
        train_y = rail_y + TrainGeometry.TRAIN_Y_FROM_RAILS
        return (rail_y, train_y)

    def _available_track_width(self) -> float:
        if self.height() <= 0:
            return 0.0
        scale = self.height() / TrainGeometry.BASE_HEIGHT
        logical_w = self.width() / scale
        return max(0.0, logical_w - TrainGeometry.TRAIN_LENGTH - TrainGeometry.START_X)

    def _sync_target_from_value(self) -> None:
        new_target = self._normalized_progress()
        if new_target > self._target_progress:
            self._target_progress = new_target
            self._last_target_update = time.time()
            self._creep_progress = min(self._creep_progress, self._target_progress)
        elif new_target < self._target_progress and self._allow_decrease:
            self._target_progress = new_target
            self._last_target_update = time.time()
            self._creep_progress = new_target

    def _set_value_internal(self, value: int) -> None:
        try:
            value = max(self._minimum, min(self._maximum, value))
            if not self._allow_decrease and value < self._value:
                return
            old_value = self._value
            self._value = value

            self._sync_target_from_value()
            self._calculate_target_position()
            if self._is_paused or not ANIMATION_CONFIG.ANIMATION_ENABLED:
                self._display_progress = self._target_progress
                self._creep_progress = self._target_progress
                self._smooth_speed = 0.0
                self._current_x = self._target_x
            old_state = self._state
            self._update_state()
            self._update_light_intensity_level()
            self._render_state.pressure_ratio = self._normalized_progress()

            if old_value != self._value:
                self.valueChanged.emit(self._value)
                self._update_tooltip()
            if old_state != self._state:
                self.stateChanged.emit(self._state)
            if self._state == TrainState.COMPLETE and old_state != TrainState.COMPLETE:
                self.completed.emit()
            if self._should_animate():
                self._ensure_timer_running()
            self.update()
        except Exception:
            logger.exception("Ошибка в _set_value_internal")

    def _calculate_target_position(self) -> None:
        if self._is_indeterminate or self.height() <= 0:
            return
        avail = self._available_track_width()
        progress = self._normalized_progress()
        self._target_x = TrainGeometry.START_X + progress * avail

    def _update_state(self) -> None:
        if self._is_indeterminate:
            new_state = TrainState.RUNNING
        elif self._engine_paused:
            new_state = TrainState.PAUSED
        elif self._value >= self._maximum:
            new_state = TrainState.COMPLETE
        elif self._engine_running or self._value > self._minimum:
            new_state = TrainState.RUNNING
        elif self._state == TrainState.STOPPING:
            new_state = TrainState.STOPPING
        else:
            new_state = TrainState.COLD
        if new_state != self._state:
            self._state = new_state
            if new_state == TrainState.COMPLETE:
                self._engine_running = False
                self._sim.start_complete_cooldown()

    def _update_light_intensity_level(self) -> None:
        if self._state in (TrainState.COLD, TrainState.STOPPING) and not self._engine_running:
            self._light_intensity_level = LightIntensity.OFF
            return
        pct = self._normalized_progress() * 100.0
        if pct <= ANIMATION_CONFIG.LIGHT_THRESHOLD_DIM:
            self._light_intensity_level = LightIntensity.DIM
        elif pct <= ANIMATION_CONFIG.LIGHT_THRESHOLD_MEDIUM:
            self._light_intensity_level = LightIntensity.MEDIUM
        elif pct <= ANIMATION_CONFIG.LIGHT_THRESHOLD_BRIGHT:
            self._light_intensity_level = LightIntensity.BRIGHT
        else:
            self._light_intensity_level = LightIntensity.MAXIMUM

    def _update_tooltip(self) -> None:
        try:
            self.setToolTip(f"Прогресс: {self.text()}")
        except Exception:
            self.setToolTip(f"Прогресс: {self._value}/{self._maximum}")

    def _tick(self) -> None:
        try:
            if not ANIMATION_CONFIG.ANIMATION_ENABLED:
                return

            now = time.time()
            dt = min(max(now - self._last_tick_time, 0.001), 0.05)
            self._last_tick_time = now

            _, train_y = self._compute_rail_and_train_y()
            prev_x = self._current_x

            if self._is_indeterminate:
                self._update_indeterminate(dt)
            else:
                self._update_smooth_progress(dt)

            is_braking = (
                self._state in (TrainState.PAUSED, TrainState.STOPPING)
                and abs(self._smooth_speed) > 0.004
            )

            self._render_state = self._sim.step(
                dt=dt,
                state=self._state,
                prev_x=prev_x,
                current_x=self._current_x,
                train_y=train_y,
                wheel_angle=self._render_state.wheel_angle,
                pressure_ratio=self._display_progress,
                intensity_level=self._light_intensity_level,
                direction=self._direction,
                is_moving_smooth=abs(self._smooth_speed) > 0.0005,
                is_braking=is_braking,
            )

            # Завершение плавной остановки -> переход в COLD и авто-сон таймера (0% CPU)
            if self._state == TrainState.STOPPING:
                if abs(self._smooth_speed) < 0.0005 and not self._sim.has_active_effects():
                    if self._return_home_after_stop:
                        self.reset()
                        return
                    self._state = TrainState.COLD
                    self._light_intensity_level = LightIntensity.OFF
                    self.stateChanged.emit(self._state)
                    self._timer.stop()
            elif self._state == TrainState.COMPLETE:
                if (
                    abs(self._smooth_speed) < 0.0005
                    and abs(self._display_progress - self._target_progress) < 0.0005
                    and not self._sim.has_active_celebration()
                ):
                    self._timer.stop()
            elif self._state == TrainState.COLD:
                if (
                    abs(self._smooth_speed) < 0.0005
                    and abs(self._display_progress - self._target_progress) < 0.0005
                    and not self._sim.has_active_effects()
                ):
                    self._timer.stop()

            self.update()
        except Exception:
            logger.exception("Ошибка в _tick паровоза")

    def _update_indeterminate(self, dt: float) -> None:
        avail = self._available_track_width()
        if avail <= 0.0:
            return
        move_amount = ANIMATION_CONFIG.INDETERMINATE_SPEED * dt * 60.0
        if self._indeterminate_direction == 1:
            self._current_x += move_amount
            if self._current_x >= TrainGeometry.START_X + avail:
                self._current_x = TrainGeometry.START_X + avail
                self._indeterminate_direction = -1
        else:
            self._current_x -= move_amount
            if self._current_x <= TrainGeometry.START_X:
                self._current_x = TrainGeometry.START_X
                self._indeterminate_direction = 1

    def _update_smooth_progress(self, dt: float) -> None:
        avail = self._available_track_width()
        if avail <= 0.0 or self.height() <= 0:
            return

        self._display_progress, self._creep_progress, self._smooth_speed = advance_smooth_progress(
            dt=dt,
            state=self._state,
            display_progress=self._display_progress,
            target_progress=self._target_progress,
            creep_progress=self._creep_progress,
            smooth_speed=self._smooth_speed,
            time_since_update=time.time() - self._last_target_update,
            creep_rate=self._creep_rate,
        )
        eased = apply_easing(self._display_progress, ANIMATION_CONFIG.EASING_TYPE)
        self._current_x = max(
            TrainGeometry.START_X,
            min(TrainGeometry.START_X + avail, TrainGeometry.START_X + eased * avail),
        )

    # -------------------------------------------------------------------------
    # КЭШИРОВАНИЕ СТАТИЧЕСКИХ СЛОЁВ И ОТРИСОВКА
    # -------------------------------------------------------------------------
    def _ensure_track_cache(self, logical_width: float, rail_y: float, scale: float) -> Optional[QPixmap]:
        dpr = max(1.0, self.devicePixelRatioF()) if ANIMATION_CONFIG.HIGH_DPI_AWARE else 1.0
        key = (round(logical_width, 1), round(rail_y, 1), round(scale * dpr, 2))
        if self._track_cache is not None and self._track_cache_key == key:
            return self._track_cache

        oversample = max(1.0, scale * dpr * 2.0)
        pix_w = max(1, int(round(logical_width * oversample)))
        pix_h = max(1, int(round(TrainGeometry.BASE_HEIGHT * oversample)))
        pix = QPixmap(pix_w, pix_h)
        pix.fill(Qt.GlobalColor.transparent)

        p = QPainter(pix)
        if p.isActive():
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(oversample, oversample)
            draw_rails(p, logical_width, rail_y)
            p.end()

        self._track_cache = pix
        self._track_cache_key = key
        return pix

    def _ensure_hull_cache(self, scale: float) -> Optional[QPixmap]:
        dpr = max(1.0, self.devicePixelRatioF()) if ANIMATION_CONFIG.HIGH_DPI_AWARE else 1.0
        key_scale = round(scale * dpr, 2)
        if self._hull_cache is not None and self._hull_cache_dpr == key_scale:
            return self._hull_cache

        oversample = max(1.5, scale * dpr * 2.5)
        pix = QPixmap(max(1, int(round(_HULL_LOGICAL_W * oversample))), max(1, int(round(_HULL_LOGICAL_H * oversample))))
        pix.fill(Qt.GlobalColor.transparent)

        p = QPainter(pix)
        if p.isActive():
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.scale(oversample, oversample)
            draw_static_hull(p, _HULL_OFFSET_X, _HULL_OFFSET_Y)
            p.end()

        self._hull_cache = pix
        self._hull_cache_dpr = key_scale
        return pix

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        try:
            if not painter.isActive() or self.height() <= 0:
                return

            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

            scale = self.height() / TrainGeometry.BASE_HEIGHT
            logical_width = self.width() / scale
            rail_y, train_y = self._compute_rail_and_train_y()

            # Синхронизируем координаты в снимке состояния для самого первого кадра
            state = self._render_state
            state.current_x = self._current_x
            state.train_y = train_y
            state.direction = self._direction
            state.pressure_ratio = self._display_progress

            painter.save()
            painter.scale(scale, scale)

            # 1. Кэшированные статичные рельсы и шпалы
            track_pix = self._ensure_track_cache(logical_width, rail_y, scale)
            if track_pix is not None:
                painter.drawPixmap(
                    QRectF(0.0, 0.0, logical_width, TrainGeometry.BASE_HEIGHT),
                    track_pix,
                    QRectF(track_pix.rect()),
                )

            # При движении справа налево зеркалим сцену поезда (паровоз едет носом вперёд!)
            if self._direction == ProgressDirection.RIGHT_TO_LEFT:
                painter.translate(logical_width, 0.0)
                painter.scale(-1.0, 1.0)

            body_x = state.current_x
            body_y = train_y + state.bounce_y

            # 2. Тень и тёплый отблеск топки на шпалах + конус света и пылинки
            draw_train_ground_effects(painter, state, rail_y)
            draw_light_beam(painter, state, logical_width, rail_y)
            draw_dust_particles(painter, state, logical_width)

            # 3. Корпус (кэшированный статический слой + живые детали поверх)
            hull_pix = self._ensure_hull_cache(scale)
            if hull_pix is not None:
                painter.drawPixmap(
                    QRectF(body_x - _HULL_OFFSET_X, body_y - _HULL_OFFSET_Y, _HULL_LOGICAL_W, _HULL_LOGICAL_H),
                    hull_pix,
                    QRectF(hull_pix.rect()),
                )
            else:
                draw_static_hull(painter, body_x, body_y)

            draw_dynamic_body_details(painter, state, body_x, body_y)
            draw_headlamp(painter, state, body_x, body_y)

            # 4. Ходовая часть и кривошипно-шатунный привод
            draw_wheel_assembly(painter, state, body_x, body_y)
            draw_motion_gear(painter, state, body_x, body_y)

            # 5. Пар, дым, искры и блики поверх поезда
            draw_steam(painter, state)
            draw_smoke(painter, state)
            draw_sparks(painter, state)
            draw_lens_flare(painter, state, logical_width)

            painter.restore()

            # 6. Рамка фокуса рисуется вне масштабирования — чётко по границе виджета
            if self._has_focus:
                draw_focus_indicator(painter, self.rect(), self.palette())
        except Exception:
            logger.exception("Ошибка в paintEvent паровоза")
        finally:
            if painter.isActive():
                painter.end()

    def set_animations_enabled(self, enabled: bool) -> None:
        """Включает или приостанавливает анимацию паровоза."""
        if enabled:
            self.resume()
        else:
            self.pause()

    # -------------------------------------------------------------------------
    # СОБЫТИЯ
    # -------------------------------------------------------------------------
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._track_cache = None
        self._calculate_target_position()
        avail = self._available_track_width()
        if not self._is_indeterminate:
            eased = apply_easing(self._display_progress, ANIMATION_CONFIG.EASING_TYPE)
            self._current_x = max(
                TrainGeometry.START_X,
                min(TrainGeometry.START_X + avail, TrainGeometry.START_X + eased * avail),
            )
        else:
            self._current_x = max(
                TrainGeometry.START_X,
                min(TrainGeometry.START_X + avail, self._current_x),
            )
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._last_tick_time = time.time()
        if not self._is_paused and self._should_animate():
            self._ensure_timer_running()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self._has_focus = True
        self.update()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._has_focus = False
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Up:
            self.increment(10)
        elif key == Qt.Key.Key_Down:
            self.decrement(10)
        elif key == Qt.Key.Key_Right:
            self.increment(5)
        elif key == Qt.Key.Key_Left:
            self.decrement(5)
        elif key == Qt.Key.Key_Home:
            self.reset()
        elif key == Qt.Key.Key_End:
            self.set_value(self._maximum)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        self._sim.reset()
        super().closeEvent(event)

    def minimumSizeHint(self) -> QSize:
        return QSize(TrainGeometry.MIN_WIDTH, TrainGeometry.FIXED_HEIGHT)

    def sizeHint(self) -> QSize:
        return QSize(400, TrainGeometry.FIXED_HEIGHT)
