#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Масштабируемый стимпанк-паровоз для прогресс-бара.
Версия: 13.0 — ПЕРЕРАБОТАННЫЙ ДИЗАЙН (по образцу эталонных изображений)
- Красное дерево (махагон) + медь/латунь вместо меди+железа
- Balloon-stack дымовая труба (классический американский стиль)
- Орнаментальная кабина с розетками и карнизом
- Золотые спицы колёс
- Правильный путеочиститель (cowcatcher)
- Фонарь-прожектор в стиле эпохи
"""

import math
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Dict, Any
from enum import IntEnum, Enum

from PyQt6.QtCore import (
    Qt, QTimer, QRectF, QPointF, pyqtSignal, QSize
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush,
    QLinearGradient, QRadialGradient,
    QPainterPath, QFont,
    QPaintEvent, QResizeEvent, QShowEvent, QHideEvent,
    QEnterEvent, QKeyEvent, QCloseEvent, QFocusEvent,
    QPalette
)
from PyQt6.QtWidgets import (
    QWidget, QSizePolicy, QApplication
)


# =============================================================================
# 📊 ПЕРЕЧИСЛЕНИЯ
# =============================================================================
class TrainState(IntEnum):
    COLD = 0
    RUNNING = 1
    COMPLETE = 2


class ProgressDirection(IntEnum):
    LEFT_TO_RIGHT = 0
    RIGHT_TO_LEFT = 1


class LightIntensity(IntEnum):
    OFF = 0
    DIM = 1
    MEDIUM = 2
    BRIGHT = 3
    MAXIMUM = 4


class EasingType(Enum):
    LINEAR = "linear"
    EASE_IN = "easeIn"
    EASE_OUT = "easeOut"
    EASE_IN_OUT = "easeInOut"


# =============================================================================
# 📐 ГЕОМЕТРИЯ  (не изменять)
# =============================================================================
class TrainGeometry:
    BASE_HEIGHT = 220
    CAB_WIDTH = 60
    CAB_HEIGHT = 85
    TENDER_WIDTH = 48
    TENDER_X_OFFSET = 60
    TENDER_Y_OFFSET = 6
    BOILER_WIDTH = 125
    BOILER_HEIGHT = 56
    BOILER_X_OFFSET = 108
    BOILER_Y_OFFSET = 24
    CHIMNEY_X_OFFSET = 230
    CHIMNEY_Y_OFFSET = 56

    SMOKE_EMIT_X_OFFSET = -5
    SMOKE_EMIT_Y_OFFSET = -34

    HEADLAMP_X_OFFSET = 252
    HEADLAMP_Y_OFFSET = 44
    HEADLAMP_WIDTH = 14
    HEADLAMP_HEIGHT = 8
    LIGHT_BEAM_LENGTH = 200
    LIGHT_BEAM_WIDTH_START = 8
    LIGHT_BEAM_WIDTH_END = 80
    DUST_PARTICLES_COUNT = 15
    DUST_PARTICLE_LIFETIME = 2.0
    DUST_MAX_PARTICLES = 30
    WHEEL_Y_OFFSET = 95
    WHEEL_RADIUS = 25
    WHEEL_POSITIONS: Tuple[float, ...] = (48, 105, 162, 219)
    TRAIN_Y_FROM_RAILS = -106
    RAIL_Y_FROM_BOTTOM = 30
    MIN_WIDTH = 200
    FIXED_HEIGHT = 80
    TRAIN_LENGTH = 280
    START_X = 20.0
    SLEEPER_SPACING = 55
    SLEEPER_WIDTH = 40
    SLEEPER_HEIGHT = 16
    RAIL_SPACING = 28
    RAIL_THICKNESS = 7


# =============================================================================
# ⚙️ КОНФИГУРАЦИЯ (не изменять)
# =============================================================================
@dataclass
class AnimationConfig:
    TIMER_INTERVAL_MS: int = 33
    SMOOTHING_FACTOR: float = 0.15
    POSITION_EPSILON: float = 0.5
    WHEEL_SPEED: float = 8.0
    WHEEL_SPOKES: int = 12

    SMOKE_PARTICLES_PER_FRAME: int = 3
    SMOKE_DECAY_RATE: float = 0.45
    SMOKE_MIN_SIZE: float = 8.0
    SMOKE_MAX_PARTICLES: int = 150
    SMOKE_SPREAD_ANGLE: float = 25.0
    SMOKE_WIND_VARIATION: float = 0.5
    SMOKE_COOLDOWN_AFTER_STOP: float = 2.0

    FIRE_MIN_INTENSITY: float = 0.7
    FIRE_MAX_INTENSITY: float = 1.0

    LIGHT_FLICKER_BASE: float = 0.92
    LIGHT_FLICKER_VARIATION: float = 0.15
    LIGHT_FLICKER_INTERVAL_MS: int = 90
    LIGHT_FLICKER_SPIKE_CHANCE: float = 0.08
    LIGHT_FLICKER_SPIKE_AMOUNT: float = 1.18
    LIGHT_COLOR_DIM: QColor = field(default_factory=lambda: QColor(255, 250, 200))
    LIGHT_COLOR_MEDIUM: QColor = field(default_factory=lambda: QColor(255, 245, 180))
    LIGHT_COLOR_BRIGHT: QColor = field(default_factory=lambda: QColor(255, 240, 150))
    LIGHT_COLOR_MAXIMUM: QColor = field(default_factory=lambda: QColor(255, 235, 120))
    LIGHT_INTENSITY_DIM: float = 0.6
    LIGHT_INTENSITY_MEDIUM: float = 0.8
    LIGHT_INTENSITY_BRIGHT: float = 1.0
    LIGHT_INTENSITY_MAXIMUM: float = 1.2
    LIGHT_THRESHOLD_DIM: int = 25
    LIGHT_THRESHOLD_MEDIUM: int = 75
    LIGHT_THRESHOLD_BRIGHT: int = 99
    LENS_FLARE_ENABLED: bool = True
    LENS_FLARE_COUNT: int = 5
    LENS_FLARE_MAX_SIZE: int = 20

    DUST_ENABLED: bool = True
    DUST_SPEED: float = 0.5
    DUST_SIZE_MIN: float = 1.0
    DUST_SIZE_MAX: float = 3.0

    INDETERMINATE_SPEED: float = 2.0
    INDETERMINATE_RANGE: int = 30
    REDUCED_MOTION: bool = False
    ANIMATION_ENABLED: bool = True
    HIGH_DPI_AWARE: bool = True
    EASING_TYPE: EasingType = EasingType.EASE_OUT
    ANIMATION_DURATION_MS: int = 500


ANIMATION_CONFIG = AnimationConfig()


# =============================================================================
# 🎨 ЦВЕТА — обновлённая палитра: махагон + латунь/золото + медь
# =============================================================================
class Colors:
    # Латунь / Золото (основной акцент)
    BR_GLOW   = QColor("#ffe878")
    BR_SHINE  = QColor("#f8e040")
    BR_LIGHT  = QColor("#e8c030")
    BR_BASE   = QColor("#c89020")
    BR_MID    = QColor("#8a6010")
    BR_DARK   = QColor("#4a3008")
    BR_SHADOW = QColor("#2a1c06")

    # Медь (трубопроводы, детали)
    CU_LIGHT = QColor("#f0a050")
    CU_BASE  = QColor("#d07830")
    CU_MID   = QColor("#b05820")
    CU_DARK  = QColor("#803810")

    # Сталь / железо (колёса, механизмы)
    FE_LIGHT  = QColor("#c8c8c8")
    FE_BASE   = QColor("#808080")
    FE_MID    = QColor("#585858")
    FE_DARK   = QColor("#303030")
    FE_SHADOW = QColor("#181818")

    # Красное дерево (корпус, котёл, кабина)
    WD_LIGHT = QColor("#7a3820")   # светлый блик
    WD_BASE  = QColor("#5a2810")   # основной
    WD_MID   = QColor("#3e1c08")   # тёмный
    WD_DARK  = QColor("#261004")   # очень тёмный
    WD_DEEP  = QColor("#120802")   # самый тёмный

    # Фон
    BG_DEEP = QColor("#0d0804")
    FIRE    = QColor("#ff4010")
    LIGHT   = QColor("#ffeb80")

    # Тёмный дым
    SMOKE_CORE  = QColor("#4a4440")
    SMOKE_MID   = QColor("#2e2a28")
    SMOKE_OUTER = QColor("#1a1816")


# =============================================================================
# 🔄 ПУЛ ОБЪЕКТОВ (без изменений)
# =============================================================================
class ParticlePool:
    def __init__(self, particle_class, max_size: int = 200):
        self._particle_class = particle_class
        self._max_size = max_size
        self._available: deque = deque()
        self._in_use: List = []

    def acquire(self, **kwargs) -> Any:
        if self._available:
            particle = self._available.popleft()
            for key, value in kwargs.items():
                setattr(particle, key, value)
            particle.life = 1.0
        else:
            particle = self._particle_class(**kwargs)
            self._in_use.append(particle)
        return particle

    def release(self, particle: Any) -> None:
        if particle in self._in_use:
            self._in_use.remove(particle)
            if len(self._available) < self._max_size:
                particle.life = 0.0
                self._available.append(particle)

    def release_all(self) -> None:
        for particle in self._in_use:
            particle.life = 0.0
            if len(self._available) < self._max_size:
                self._available.append(particle)
        self._in_use.clear()

    def get_active(self) -> List:
        return [p for p in self._in_use if p.life > 0]

    def cleanup(self) -> None:
        dead = [p for p in self._in_use if p.life <= 0]
        for particle in dead:
            self.release(particle)


# =============================================================================
# 💨 ЧАСТИЦА ДЫМА (без изменений)
# =============================================================================
@dataclass
class SmokeParticle:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 1.0
    size: float = 8.0

    def update(self, dt: float = 0.016) -> bool:
        try:
            self.x += self.vx * dt * 60
            self.y += self.vy * dt * 60
            self.vx += random.uniform(-0.4, 0.4) * dt * 10
            self.vy -= random.uniform(0.3, 0.5) * dt * 10
            self.life = max(0.0, self.life - dt * ANIMATION_CONFIG.SMOKE_DECAY_RATE)
            age = 1.0 - self.life
            self.size = ANIMATION_CONFIG.SMOKE_MIN_SIZE + age * 32
            return self.life > 0
        except Exception:
            return False

    def is_alive(self) -> bool:
        return self.life > 0


@dataclass
class DustParticle:
    x: float = 0.0
    y: float = 0.0
    size: float = 2.0
    life: float = 1.0
    vx: float = 0.0
    vy: float = 0.0

    def update(self, dt: float = 0.016) -> bool:
        try:
            self.x += self.vx * dt * 60
            self.y += self.vy * dt * 60
            self.life = max(0.0, self.life - dt / TrainGeometry.DUST_PARTICLE_LIFETIME)
            self.x += random.uniform(-0.2, 0.2)
            self.y += random.uniform(-0.2, 0.2)
            return self.life > 0
        except Exception:
            return False

    def is_alive(self) -> bool:
        return self.life > 0


# =============================================================================
# 💡 ФОНАРЬ (без изменений)
# =============================================================================
@dataclass
class HeadlampConfig:
    enabled: bool = True
    intensity: float = 0.0
    flicker: float = 1.0
    beam_length: float = TrainGeometry.LIGHT_BEAM_LENGTH
    beam_width_start: float = TrainGeometry.LIGHT_BEAM_WIDTH_START
    beam_width_end: float = TrainGeometry.LIGHT_BEAM_WIDTH_END
    color: QColor = field(default_factory=lambda: ANIMATION_CONFIG.LIGHT_COLOR_MEDIUM)
    lens_flare_enabled: bool = True
    dust_enabled: bool = True
    flare_positions: List[Tuple[float, float, float]] = field(default_factory=list)


# =============================================================================
# 🚂 ОСНОВНОЙ ВИДЖЕТ
# =============================================================================
class DetailedSteamLocomotive(QWidget):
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
        self._velocity_x: float = 0.0

        self._display_progress: float = 0.0
        self._target_progress: float = 0.0
        self._creep_progress: float = 0.0
        self._progress_velocity: float = 0.0
        self._last_target_update: float = time.time()
        self._creep_rate: float = 0.003
        self._smooth_speed: float = 0.0
        self._train_y: float = 0.0

        self._wheel_angle: float = 0.0
        self._piston: float = 0.0
        self._valve: float = 0.0
        self._fire: float = 1.0
        self._smoke_cooldown: float = 0.0

        self._headlamp = HeadlampConfig()
        self._headlamp.enabled = True
        self._headlamp_flicker_timer: float = 0.0
        self._light_intensity_level: LightIntensity = LightIntensity.DIM

        self._smoke_pool = ParticlePool(SmokeParticle, ANIMATION_CONFIG.SMOKE_MAX_PARTICLES)
        self._dust_pool = ParticlePool(DustParticle, TrainGeometry.DUST_MAX_PARTICLES)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self._last_tick_time: float = time.time()

        self._state: int = TrainState.COLD
        self._is_paused: bool = False
        self._is_indeterminate: bool = False
        self._indeterminate_direction: int = 1
        self._has_focus: bool = False

        self._allow_decrease: bool = False
        self._direction: ProgressDirection = ProgressDirection.LEFT_TO_RIGHT

        self._update_tooltip()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Прогресс-бар паровоз")
        self.setAccessibleDescription("Анимированный прогресс-бар")

        self._init_lens_flare_positions()

    def _init_lens_flare_positions(self) -> None:
        self._headlamp.flare_positions = [
            (0.15, 0.3, 0.4),
            (0.35, 0.5, 0.6),
            (0.55, 0.7, 0.8),
            (0.75, 0.9, 1.0),
            (0.90, 1.0, 0.5),
        ]

    # -------------------------------------------------------------------------
    # QPROGRESSBAR API (без изменений)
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
        self._minimum = minimum
        self._maximum = maximum
        if old_min != minimum or old_max != maximum:
            self.rangeChanged.emit(minimum, maximum)
        self._update_state()
        self._update_light_intensity_level()
        self._calculate_target_position()
        self.update()

    def reset(self) -> None:
        self._value = self._minimum
        self._current_x = TrainGeometry.START_X
        self._target_x = TrainGeometry.START_X
        self._smoke_pool.release_all()
        self._dust_pool.release_all()
        self._smoke_cooldown = 0.0
        self._wheel_angle = 0.0
        self._indeterminate_direction = 1
        self._headlamp.intensity = ANIMATION_CONFIG.LIGHT_INTENSITY_DIM
        self._light_intensity_level = LightIntensity.DIM
        self._display_progress = 0.0
        self._target_progress = 0.0
        self._creep_progress = 0.0
        self._progress_velocity = 0.0
        self._smooth_speed = 0.0
        self._last_target_update = time.time()
        self._update_state()
        self._update_tooltip()
        self.update()

    def setFormat(self, format: str) -> None:
        self._format = format
        self._update_tooltip()

    def format(self) -> str:
        return self._format

    def text(self) -> str:
        try:
            if self._maximum != self._minimum:
                percent = ((self._value - self._minimum) / (self._maximum - self._minimum) * 100)
            else:
                percent = 0
            return self._format.format(
                value=self._value,
                min=self._minimum,
                max=self._maximum,
                percent=percent
            )
        except (KeyError, ValueError, TypeError):
            return f"{self._value}/{self._maximum}"

    # -------------------------------------------------------------------------
    # ПУБЛИЧНЫЙ API (без изменений)
    # -------------------------------------------------------------------------
    def set_value(self, value: int) -> None:
        self._set_value_internal(value)

    def get_value(self) -> int:
        return self._value

    def get_range(self) -> Tuple[int, int]:
        return (self._minimum, self._maximum)

    def get_state(self) -> int:
        return self._state

    def increment(self, step: int = 1) -> None:
        self.setValue(self._value + step)

    def decrement(self, step: int = 1) -> None:
        if self._allow_decrease:
            self.setValue(self._value - step)

    def pause(self) -> None:
        self._is_paused = True
        self._timer.stop()

    def resume(self) -> None:
        self._is_paused = False
        self._timer.start(ANIMATION_CONFIG.TIMER_INTERVAL_MS)
        self._last_tick_time = time.time()

    def is_complete(self) -> bool:
        return self._state == TrainState.COMPLETE

    def is_paused(self) -> bool:
        return self._is_paused

    def set_headlamp_enabled(self, enabled: bool) -> None:
        self._headlamp.enabled = enabled
        if not enabled:
            self._dust_pool.release_all()
            self._headlamp.intensity = 0.0
        self.update()

    def set_allow_decrease(self, allow: bool) -> None:
        self._allow_decrease = allow

    # -------------------------------------------------------------------------
    # ВНУТРЕННЯЯ ЛОГИКА (без изменений)
    # -------------------------------------------------------------------------
    def _set_value_internal(self, value: int) -> None:
        try:
            value = max(self._minimum, min(self._maximum, value))
            if not self._allow_decrease and value < self._value:
                return
            old_value = self._value
            self._value = value

            if self._maximum != self._minimum:
                new_target = (self._value - self._minimum) / (self._maximum - self._minimum)
            else:
                new_target = 0.0
            new_target = max(0.0, min(1.0, new_target))

            if new_target > self._target_progress:
                self._target_progress = new_target
                self._last_target_update = time.time()
                self._creep_progress = min(self._creep_progress, self._target_progress)
            elif new_target < self._target_progress and self._allow_decrease:
                self._target_progress = new_target
                self._last_target_update = time.time()
                self._creep_progress = new_target

            self._calculate_target_position()
            old_state = self._state
            self._update_state()
            self._update_light_intensity_level()
            if old_value != self._value:
                self.valueChanged.emit(self._value)
                self._update_tooltip()
            if old_state != self._state:
                self.stateChanged.emit(self._state)
            if self._state == TrainState.COMPLETE and old_state != TrainState.COMPLETE:
                self.completed.emit()
            self.update()
        except Exception:
            pass

    def _calculate_target_position(self) -> None:
        if self._is_indeterminate:
            return
        if self.height() == 0:
            return
        scale = self.height() / TrainGeometry.BASE_HEIGHT
        available_width = (self.width() / scale) - TrainGeometry.TRAIN_LENGTH
        if self._maximum != self._minimum:
            progress = (self._value - self._minimum) / (self._maximum - self._minimum)
        else:
            progress = 0
        progress = max(0.0, min(1.0, progress))
        if self._direction == ProgressDirection.LEFT_TO_RIGHT:
            self._target_x = TrainGeometry.START_X + progress * max(0, available_width)
        else:
            self._target_x = TrainGeometry.START_X + (1 - progress) * max(0, available_width)
        max_x = TrainGeometry.START_X + max(0, available_width)
        self._target_x = max(TrainGeometry.START_X, min(max_x, self._target_x))

    def _update_state(self) -> None:
        if self._is_indeterminate:
            new_state = TrainState.RUNNING
        elif self._value >= self._maximum:
            new_state = TrainState.COMPLETE
        elif self._value > self._minimum:
            new_state = TrainState.RUNNING
        else:
            new_state = TrainState.COLD
        if new_state != self._state:
            self._state = new_state
            if new_state == TrainState.COMPLETE:
                self._smoke_cooldown = ANIMATION_CONFIG.SMOKE_COOLDOWN_AFTER_STOP

    def _update_light_intensity_level(self) -> None:
        if self._maximum != self._minimum:
            progress_percent = ((self._value - self._minimum) / (self._maximum - self._minimum) * 100)
        else:
            progress_percent = 0
        if progress_percent <= ANIMATION_CONFIG.LIGHT_THRESHOLD_DIM:
            self._light_intensity_level = LightIntensity.DIM
        elif progress_percent <= ANIMATION_CONFIG.LIGHT_THRESHOLD_MEDIUM:
            self._light_intensity_level = LightIntensity.MEDIUM
        elif progress_percent <= ANIMATION_CONFIG.LIGHT_THRESHOLD_BRIGHT:
            self._light_intensity_level = LightIntensity.BRIGHT
        else:
            self._light_intensity_level = LightIntensity.MAXIMUM

    def _get_light_color_for_intensity(self) -> QColor:
        colors = {
            LightIntensity.OFF: ANIMATION_CONFIG.LIGHT_COLOR_DIM,
            LightIntensity.DIM: ANIMATION_CONFIG.LIGHT_COLOR_DIM,
            LightIntensity.MEDIUM: ANIMATION_CONFIG.LIGHT_COLOR_MEDIUM,
            LightIntensity.BRIGHT: ANIMATION_CONFIG.LIGHT_COLOR_BRIGHT,
            LightIntensity.MAXIMUM: ANIMATION_CONFIG.LIGHT_COLOR_MAXIMUM,
        }
        return colors.get(self._light_intensity_level, ANIMATION_CONFIG.LIGHT_COLOR_DIM)

    def _get_base_intensity_for_level(self) -> float:
        intensities = {
            LightIntensity.OFF: ANIMATION_CONFIG.LIGHT_INTENSITY_DIM,
            LightIntensity.DIM: ANIMATION_CONFIG.LIGHT_INTENSITY_DIM,
            LightIntensity.MEDIUM: ANIMATION_CONFIG.LIGHT_INTENSITY_MEDIUM,
            LightIntensity.BRIGHT: ANIMATION_CONFIG.LIGHT_INTENSITY_BRIGHT,
            LightIntensity.MAXIMUM: ANIMATION_CONFIG.LIGHT_INTENSITY_MAXIMUM,
        }
        return intensities.get(self._light_intensity_level, ANIMATION_CONFIG.LIGHT_INTENSITY_DIM)

    def _update_tooltip(self) -> None:
        try:
            self.setToolTip(f"Прогресс: {self.text()}")
        except Exception:
            self.setToolTip(f"Прогресс: {self._value}/{self._maximum}")

    def _update_headlamp(self, dt: float) -> None:
        if not self._headlamp.enabled:
            self._headlamp.intensity = 0.0
            return
        base_intensity = self._get_base_intensity_for_level()
        self._headlamp.color = self._get_light_color_for_intensity()
        self._headlamp_flicker_timer += dt * 1000
        if self._headlamp_flicker_timer >= ANIMATION_CONFIG.LIGHT_FLICKER_INTERVAL_MS:
            self._headlamp_flicker_timer = 0.0
            flicker_value = random.uniform(
                ANIMATION_CONFIG.LIGHT_FLICKER_BASE - ANIMATION_CONFIG.LIGHT_FLICKER_VARIATION,
                ANIMATION_CONFIG.LIGHT_FLICKER_BASE + ANIMATION_CONFIG.LIGHT_FLICKER_VARIATION
            )
            if random.random() < ANIMATION_CONFIG.LIGHT_FLICKER_SPIKE_CHANCE:
                flicker_value *= ANIMATION_CONFIG.LIGHT_FLICKER_SPIKE_AMOUNT
            self._headlamp.flicker = flicker_value
        self._headlamp.intensity = base_intensity * self._headlamp.flicker
        if (self._headlamp.dust_enabled and
                self._headlamp.intensity > 0.1 and
                not ANIMATION_CONFIG.REDUCED_MOTION):
            self._update_dust_particles(dt)

    def _update_dust_particles(self, dt: float) -> None:
        self._dust_pool.cleanup()
        active = self._dust_pool.get_active()
        if len(active) >= TrainGeometry.DUST_MAX_PARTICLES:
            return
        if len(active) < TrainGeometry.DUST_PARTICLES_COUNT:
            if random.random() < 0.3:
                lamp_x = self._current_x + TrainGeometry.HEADLAMP_X_OFFSET
                lamp_y = self._train_y + TrainGeometry.HEADLAMP_Y_OFFSET
                beam_progress = random.uniform(0.1, 0.9)
                particle_x = lamp_x + (self._headlamp.beam_length * beam_progress)
                beam_width = (self._headlamp.beam_width_start +
                            (self._headlamp.beam_width_end - self._headlamp.beam_width_start) * beam_progress)
                particle_y = lamp_y + random.uniform(-beam_width / 2, beam_width / 2)
                self._dust_pool.acquire(
                    x=particle_x,
                    y=particle_y,
                    size=random.uniform(ANIMATION_CONFIG.DUST_SIZE_MIN, ANIMATION_CONFIG.DUST_SIZE_MAX)
                )
        for particle in active:
            particle.update(dt)

    def _tick(self) -> None:
        try:
            if not self.isVisible() or not ANIMATION_CONFIG.ANIMATION_ENABLED:
                return
            current_time = time.time()
            dt = min(current_time - self._last_tick_time, 0.1)
            self._last_tick_time = current_time

            if self.height() > 0:
                scale = self.height() / TrainGeometry.BASE_HEIGHT
                rail_y = self.height() / scale - TrainGeometry.RAIL_Y_FROM_BOTTOM
                self._train_y = rail_y + TrainGeometry.TRAIN_Y_FROM_RAILS
            else:
                self._train_y = 0.0

            self._update_headlamp(dt)

            if self._is_indeterminate:
                self._update_indeterminate(dt)
            else:
                self._update_smooth_progress(dt)

            self._fire = random.uniform(
                ANIMATION_CONFIG.FIRE_MIN_INTENSITY,
                ANIMATION_CONFIG.FIRE_MAX_INTENSITY
            )

            self._emit_smoke()

            for particle in self._smoke_pool.get_active():
                particle.update(dt)

            self._wheel_angle = (self._wheel_angle + ANIMATION_CONFIG.WHEEL_SPEED) % 360
            self._piston = math.sin(math.radians(self._wheel_angle)) * 14
            self._valve = math.sin(math.radians(self._wheel_angle * 2)) * 4

            self._smoke_pool.cleanup()
            self.update()
        except Exception:
            pass

    def _update_indeterminate(self, dt: float) -> None:
        if self.height() == 0:
            return
        scale = self.height() / TrainGeometry.BASE_HEIGHT
        available_width = (self.width() / scale) - TrainGeometry.TRAIN_LENGTH
        move_amount = ANIMATION_CONFIG.INDETERMINATE_SPEED * dt * 60
        if self._indeterminate_direction == 1:
            self._current_x += move_amount
            if self._current_x >= TrainGeometry.START_X + available_width:
                self._indeterminate_direction = -1
        else:
            self._current_x -= move_amount
            if self._current_x <= TrainGeometry.START_X:
                self._indeterminate_direction = 1

    def _update_smooth_progress(self, dt: float) -> None:
        if self.height() == 0:
            return
        scale = self.height() / TrainGeometry.BASE_HEIGHT
        available_width = (self.width() / scale) - TrainGeometry.TRAIN_LENGTH
        if available_width <= 0:
            return

        target = self._target_progress
        current = self._display_progress
        time_since_update = time.time() - self._last_target_update
        creep_limit = target

        if time_since_update > 0.5 and current < creep_limit:
            creep_amount = self._creep_rate * dt
            self._creep_progress = min(self._creep_progress + creep_amount, creep_limit)

        effective_target = max(target, self._creep_progress)
        effective_target = min(1.0, effective_target)
        diff = effective_target - current

        if abs(diff) < 0.0001:
            self._display_progress = effective_target
            self._smooth_speed = 0.0
        else:
            abs_diff = abs(diff)
            direction = 1.0 if diff > 0 else -1.0
            max_speed = min(abs_diff * 3.0, 0.5)
            min_speed = 0.002
            target_speed = max(min_speed, max_speed) * direction
            accel_factor = 4.0 if abs_diff > 0.02 else 2.0
            speed_diff = target_speed - self._smooth_speed
            self._smooth_speed += speed_diff * min(1.0, accel_factor * dt)
            self._display_progress += self._smooth_speed * dt
            if diff > 0:
                self._display_progress = min(self._display_progress, effective_target)
            else:
                self._display_progress = max(self._display_progress, effective_target)

        self._display_progress = max(0.0, min(1.0, self._display_progress))

        if self._direction == ProgressDirection.LEFT_TO_RIGHT:
            target_x = TrainGeometry.START_X + self._display_progress * max(0, available_width)
        else:
            target_x = TrainGeometry.START_X + (1.0 - self._display_progress) * max(0, available_width)

        max_x = TrainGeometry.START_X + max(0, available_width)
        self._current_x = max(TrainGeometry.START_X, min(max_x, target_x))

    def _emit_smoke(self) -> None:
        active = self._smoke_pool.get_active()
        if len(active) >= ANIMATION_CONFIG.SMOKE_MAX_PARTICLES:
            return
        pulse = math.sin(math.radians(self._wheel_angle * 2)) * 0.5 + 0.5
        particles_count = int(ANIMATION_CONFIG.SMOKE_PARTICLES_PER_FRAME * (0.5 + pulse))
        for _ in range(particles_count):
            chimney_x = self._current_x + TrainGeometry.CHIMNEY_X_OFFSET + TrainGeometry.SMOKE_EMIT_X_OFFSET
            chimney_y = self._train_y + TrainGeometry.SMOKE_EMIT_Y_OFFSET
            angle = random.uniform(-25, 25)
            speed = random.uniform(1.0, 2.5)
            x = chimney_x + random.uniform(-4, 4)
            y = chimney_y + random.uniform(-2, 2)
            vx = math.sin(math.radians(angle)) * speed
            vy = -abs(speed)
            self._smoke_pool.acquire(x=x, y=y, vx=vx, vy=vy)

    # =========================================================================
    # 🎨 ОТРИСОВКА
    # =========================================================================
    def paintEvent(self, event: QPaintEvent) -> None:
        try:
            painter = QPainter(self)
            if not painter.isActive():
                return
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.height() == 0:
                return
            scale = self.height() / TrainGeometry.BASE_HEIGHT
            painter.scale(scale, scale)
            logical_width = self.width() / scale
            rail_y = self.height() / scale - TrainGeometry.RAIL_Y_FROM_BOTTOM
            self._train_y = rail_y + TrainGeometry.TRAIN_Y_FROM_RAILS

            self._draw_rails(painter, logical_width, rail_y)
            self._draw_light_beam(painter, logical_width)
            self._draw_dust_particles(painter)
            self._draw_locomotive(painter, self._current_x, self._train_y)
            self._draw_smoke(painter)
            self._draw_lens_flare(painter)

            if self._has_focus:
                self._draw_focus_indicator(painter)
        except Exception:
            pass

    def _draw_focus_indicator(self, painter: QPainter) -> None:
        painter.save()
        painter.setPen(QPen(self.palette().color(QPalette.ColorRole.Highlight), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.rect().adjusted(2, 2, -2, -2))
        painter.restore()

    # -------------------------------------------------------------------------
    # 💡 ЛУЧ ФОНАРЯ
    # -------------------------------------------------------------------------
    def _draw_light_beam(self, painter: QPainter, logical_width: float) -> None:
        if not self._headlamp.enabled or self._headlamp.intensity <= 0.01:
            return
        lamp_x = self._current_x + TrainGeometry.HEADLAMP_X_OFFSET
        lamp_y = self._train_y + TrainGeometry.HEADLAMP_Y_OFFSET
        beam_length = min(self._headlamp.beam_length, logical_width - lamp_x - 10)
        if beam_length <= 0:
            return
        intensity = self._headlamp.intensity
        lc = self._headlamp.color

        light_path = QPainterPath()
        light_path.moveTo(lamp_x, lamp_y)
        light_path.lineTo(lamp_x + beam_length, lamp_y - self._headlamp.beam_width_end / 2)
        light_path.lineTo(lamp_x + beam_length, lamp_y + self._headlamp.beam_width_end / 2)
        light_path.closeSubpath()

        lg = QLinearGradient(lamp_x, lamp_y, lamp_x + beam_length, lamp_y)
        lg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), int(200 * intensity)))
        lg.setColorAt(0.2, QColor(lc.red(), lc.green(), lc.blue(), int(100 * intensity)))
        lg.setColorAt(0.5, QColor(lc.red(), lc.green(), lc.blue(), int(40 * intensity)))
        lg.setColorAt(0.8, QColor(lc.red(), lc.green(), lc.blue(), int(10 * intensity)))
        lg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        painter.setBrush(QBrush(lg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(light_path)

        glow_r = 30 * intensity
        gg = QRadialGradient(QPointF(lamp_x, lamp_y), glow_r)
        gg.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), int(120 * intensity)))
        gg.setColorAt(0.4, QColor(lc.red(), lc.green(), lc.blue(), int(60 * intensity)))
        gg.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        painter.setBrush(QBrush(gg))
        painter.drawEllipse(QPointF(lamp_x, lamp_y), glow_r, glow_r)

        if self._light_intensity_level == LightIntensity.MAXIMUM:
            self._draw_celebration_glow(painter, lamp_x, lamp_y, intensity)

    def _draw_celebration_glow(self, painter, lamp_x, lamp_y, intensity):
        pulse = (math.sin(time.time() * 5) + 1) / 2
        pulse_radius = 40 + pulse * 20
        pulse_alpha = int(50 * intensity * (1 - pulse * 0.5))
        cg = QRadialGradient(QPointF(lamp_x, lamp_y), pulse_radius)
        cg.setColorAt(0.0, QColor(255, 255, 200, 0))
        cg.setColorAt(0.5, QColor(255, 255, 180, pulse_alpha))
        cg.setColorAt(1.0, QColor(255, 255, 150, 0))
        painter.setBrush(QBrush(cg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(lamp_x, lamp_y), pulse_radius, pulse_radius)

    def _draw_dust_particles(self, painter: QPainter) -> None:
        if not self._headlamp.dust_enabled or self._headlamp.intensity <= 0.1:
            return
        intensity = self._headlamp.intensity
        lc = self._headlamp.color
        painter.setPen(Qt.PenStyle.NoPen)
        for p in self._dust_pool.get_active():
            alpha = int(120 * intensity * p.life)
            painter.setBrush(QColor(lc.red(), lc.green(), lc.blue(), alpha))
            painter.drawEllipse(QPointF(p.x, p.y), p.size, p.size)

    def _draw_lens_flare(self, painter: QPainter) -> None:
        if not self._headlamp.lens_flare_enabled or self._headlamp.intensity <= 0.3:
            return
        lamp_x = self._current_x + TrainGeometry.HEADLAMP_X_OFFSET
        lamp_y = self._train_y + TrainGeometry.HEADLAMP_Y_OFFSET
        intensity = self._headlamp.intensity
        lc = self._headlamp.color
        painter.setPen(Qt.PenStyle.NoPen)
        for position, size_mult, alpha_mult in self._headlamp.flare_positions:
            fx = lamp_x + self._headlamp.beam_length * position
            fy = lamp_y
            fs = TrainGeometry.LIGHT_BEAM_WIDTH_END * size_mult * 0.3
            fa = int(80 * intensity * alpha_mult)
            fg = QRadialGradient(QPointF(fx, fy), fs)
            fg.setColorAt(0, QColor(lc.red(), lc.green(), lc.blue(), fa))
            fg.setColorAt(0.5, QColor(lc.red(), lc.green(), lc.blue(), fa // 2))
            fg.setColorAt(1, QColor(lc.red(), lc.green(), lc.blue(), 0))
            painter.setBrush(QBrush(fg))
            painter.drawEllipse(QPointF(fx, fy), fs, fs)

    # -------------------------------------------------------------------------
    # 💨 ДЫМ — тёмный, густой, как на эталонных изображениях
    # -------------------------------------------------------------------------
    def _draw_smoke(self, painter: QPainter) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        particles = sorted(self._smoke_pool.get_active(), key=lambda p: p.y, reverse=True)
        for p in particles:
            age = 1.0 - p.life
            # Молодые частицы — тёмные, старые — светлее и прозрачнее
            r = int(60 + age * 120)
            g = int(55 + age * 110)
            b = int(50 + age * 105)
            alpha = int(p.life * 180)
            sg = QRadialGradient(QPointF(p.x, p.y), p.size)
            sg.setColorAt(0.0, QColor(r, g, b, alpha))
            sg.setColorAt(0.45, QColor(r-10, g-10, b-10, int(alpha * 0.6)))
            sg.setColorAt(1.0, QColor(r-20, g-20, b-20, 0))
            painter.setBrush(QBrush(sg))
            painter.drawEllipse(QPointF(p.x, p.y), p.size, p.size)

    # -------------------------------------------------------------------------
    # 🚂 ГЛАВНАЯ ДИСПЕТЧЕРСКАЯ ФУНКЦИЯ
    # -------------------------------------------------------------------------
    def _draw_locomotive(self, painter: QPainter, x: float, y: float) -> None:
        # Сначала задний план: тендер, кузов; потом детали поверх
        self._draw_running_board(painter, x, y)       # нижняя рама
        self._draw_cab(painter, x, y)                 # кабина машиниста
        self._draw_tender_section(painter, x, y)      # тендерный бак (уголь/вода)
        self._draw_boiler(painter, x, y)              # котёл
        self._draw_top_fittings(painter, x, y)        # купола, колокол, свисток
        self._draw_chimney(painter, x, y)             # дымовая труба (balloon stack)
        self._draw_headlamp(painter, x, y)            # фонарь
        self._draw_wheel_assembly(painter, x, y)      # колёса
        self._draw_motion_gear(painter, x, y)         # поршень, шток, ведущий шатун
        self._draw_cowcatcher(painter, x, y)          # путеочиститель

    # =========================================================================
    # 🛤️ РЕЛЬСЫ И ШПАЛЫ
    # =========================================================================
    def _draw_rails(self, painter: QPainter, width: float, y: float) -> None:
        # Шпалы
        for sx in range(25, int(width), TrainGeometry.SLEEPER_SPACING):
            self._draw_sleeper(painter, sx, y)

        # Два рельса
        for offset in (-14, 14):
            ry = y + offset
            rg = QLinearGradient(0, ry - 3.5, 0, ry + 3.5)
            rg.setColorAt(0, Colors.FE_DARK)
            rg.setColorAt(0.15, Colors.FE_MID)
            rg.setColorAt(0.85, Colors.FE_MID)
            rg.setColorAt(1, Colors.FE_DARK)
            painter.setPen(QPen(QBrush(rg), TrainGeometry.RAIL_THICKNESS))
            painter.drawLine(QPointF(10, ry), QPointF(width - 10, ry))
            # Блик на головке рельса
            painter.setPen(QPen(Colors.FE_LIGHT, 1.8))
            painter.drawLine(QPointF(10, ry - 3), QPointF(width - 10, ry - 3))

    def _draw_sleeper(self, painter: QPainter, x: float, y: float) -> None:
        sg = QLinearGradient(x - 20, y - 8, x + 20, y + 8)
        sg.setColorAt(0, QColor("#3a1808"))
        sg.setColorAt(0.3, QColor("#5a3418"))
        sg.setColorAt(0.7, QColor("#4a2810"))
        sg.setColorAt(1, QColor("#2a1008"))
        painter.setBrush(QBrush(sg))
        painter.setPen(QPen(QColor("#1a0808"), 1))
        painter.drawRoundedRect(QRectF(x - 20, y - 8, TrainGeometry.SLEEPER_WIDTH, TrainGeometry.SLEEPER_HEIGHT), 3, 3)
        # Болты крепления
        for bx_off in (-12, 12):
            bg = QRadialGradient(QPointF(x + bx_off, y), 2.8)
            bg.setColorAt(0, Colors.BR_LIGHT)
            bg.setColorAt(0.7, Colors.BR_BASE)
            bg.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(bg))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x + bx_off, y), 2.6, 2.6)
            painter.setPen(QPen(Colors.BR_DARK, 1.2))
            painter.drawLine(QPointF(x + bx_off - 2, y), QPointF(x + bx_off + 2, y))

    # =========================================================================
    # 🏠 НИЖНЯЯ РАМА / ПОДНОЖКА
    # =========================================================================
    def _draw_running_board(self, painter: QPainter, x: float, y: float) -> None:
        """Горизонтальная рама под котлом и кабиной."""
        bx = x + TrainGeometry.BOILER_X_OFFSET
        frame_y = y + 88
        frame_w = TrainGeometry.BOILER_WIDTH + 30

        fg = QLinearGradient(bx, frame_y, bx, frame_y + 8)
        fg.setColorAt(0, Colors.WD_BASE)
        fg.setColorAt(0.5, Colors.WD_MID)
        fg.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(fg))
        painter.setPen(QPen(Colors.WD_DARK, 2))
        painter.drawRect(QRectF(bx - 10, frame_y, frame_w, 8))

        # Золотой кант рамы
        painter.setPen(QPen(Colors.BR_BASE, 1.5))
        painter.drawLine(QPointF(bx - 10, frame_y), QPointF(bx - 10 + frame_w, frame_y))
        painter.drawLine(QPointF(bx - 10, frame_y + 8), QPointF(bx - 10 + frame_w, frame_y + 8))

    # =========================================================================
    # 🏠 КАБИНА МАШИНИСТА
    # =========================================================================
    def _draw_cab(self, painter: QPainter, x: float, y: float) -> None:
        cx, cw, ch = x, TrainGeometry.CAB_WIDTH, TrainGeometry.CAB_HEIGHT

        # --- Основная стена кабины (красное дерево) ---
        body_g = QLinearGradient(cx, y, cx + cw, y)
        body_g.setColorAt(0.00, Colors.WD_DARK)
        body_g.setColorAt(0.12, Colors.WD_MID)
        body_g.setColorAt(0.50, Colors.WD_BASE)
        body_g.setColorAt(0.88, Colors.WD_MID)
        body_g.setColorAt(1.00, Colors.WD_DARK)
        painter.setBrush(QBrush(body_g))
        painter.setPen(QPen(Colors.WD_DEEP, 2.5))
        painter.drawRect(QRectF(cx, y, cw, ch))

        # Горизонтальные линии зёрен дерева
        painter.setPen(QPen(QColor(30, 12, 4, 25), 0.7))
        for gy in range(int(y) + 3, int(y + ch), 5):
            painter.drawLine(QPointF(cx + 1, gy), QPointF(cx + cw - 1, gy))

        # --- Кровля с широким карнизом ---
        ovh = 6  # вынос карниза
        roof_h = 11
        roof_g = QLinearGradient(cx - ovh, y - roof_h, cx - ovh, y)
        roof_g.setColorAt(0.0, Colors.BR_BASE)
        roof_g.setColorAt(0.5, Colors.BR_MID)
        roof_g.setColorAt(1.0, Colors.BR_DARK)
        painter.setBrush(QBrush(roof_g))
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawRect(QRectF(cx - ovh, y - roof_h, cw + ovh * 2, roof_h))

        # Золотая полоса по краю кровли
        painter.setPen(QPen(Colors.BR_SHINE, 2.5))
        painter.drawLine(QPointF(cx - ovh, y - roof_h), QPointF(cx + cw + ovh, y - roof_h))
        painter.setPen(QPen(Colors.BR_LIGHT, 1.2))
        painter.drawLine(QPointF(cx - ovh, y - roof_h + 1), QPointF(cx + cw + ovh, y - roof_h + 1))
        # Нижний кант кровли
        painter.setPen(QPen(Colors.BR_BASE, 2))
        painter.drawLine(QPointF(cx - ovh, y), QPointF(cx + cw + ovh, y))

        # --- Золотой кант бортов кабины ---
        painter.setPen(QPen(Colors.BR_BASE, 2.2))
        painter.drawRect(QRectF(cx + 1, y + 1, cw - 2, ch - 2))

        # Вертикальный золотой делитель по центру
        painter.setPen(QPen(Colors.BR_MID, 2))
        painter.drawLine(QPointF(cx + cw / 2, y + 2), QPointF(cx + cw / 2, y + ch - 2))

        # Горизонтальные золотые пояса
        for band_off in [8, 36, 63]:
            painter.setPen(QPen(Colors.BR_BASE, 1.8))
            painter.drawLine(QPointF(cx + 2, y + band_off), QPointF(cx + cw - 2, y + band_off))

        # --- Окна (2 шт., с отражением) ---
        ww, wh = 22, 24
        for wx in [cx + 4, cx + 33]:
            wy = y + 10
            # Стекло
            win_g = QLinearGradient(wx, wy, wx, wy + wh)
            win_g.setColorAt(0.0, QColor(155, 200, 240, 165))
            win_g.setColorAt(0.5, QColor(110, 155, 205, 175))
            win_g.setColorAt(1.0, QColor(80, 125, 180, 185))
            painter.setBrush(QBrush(win_g))
            painter.setPen(QPen(Colors.BR_BASE, 2.5))
            painter.drawRect(QRectF(wx, wy, ww, wh))

            # Блик-отражение
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 35)))
            painter.drawRect(QRectF(wx + 2, wy + 2, ww // 2 - 2, 5))

            # Переплёт рамы
            painter.setPen(QPen(Colors.BR_MID, 1.5))
            painter.drawLine(QPointF(wx + ww / 2, wy + 2), QPointF(wx + ww / 2, wy + wh - 2))
            painter.drawLine(QPointF(wx + 2, wy + wh / 2), QPointF(wx + ww - 2, wy + wh / 2))

        # --- Декоративные панели с розеттами (под окнами) ---
        for px in [cx + 4, cx + 33]:
            pr = QRectF(px, y + 38, 22, 22)
            pg = QLinearGradient(px, y + 38, px, y + 60)
            pg.setColorAt(0, QColor("#3a1a08"))
            pg.setColorAt(1, QColor("#210f04"))
            painter.setBrush(QBrush(pg))
            painter.setPen(QPen(Colors.BR_BASE, 1.5))
            painter.drawRect(pr)

            # Розетта (медальон)
            rc = QPointF(px + 11, y + 49)
            # Внешнее кольцо
            painter.setPen(QPen(Colors.BR_BASE, 0.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rc, 9, 9)
            # Золотой медальон
            mg = QRadialGradient(rc - QPointF(2, 2), 7)
            mg.setColorAt(0, Colors.BR_SHINE)
            mg.setColorAt(0.5, Colors.BR_BASE)
            mg.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(mg))
            painter.setPen(QPen(Colors.BR_SHADOW, 1))
            painter.drawEllipse(rc, 7, 7)
            # Лепестки розетты
            painter.setPen(QPen(Colors.BR_MID, 0.8))
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                x1 = rc.x() + 2.5 * math.cos(rad)
                y1 = rc.y() + 2.5 * math.sin(rad)
                x2 = rc.x() + 6.0 * math.cos(rad)
                y2 = rc.y() + 6.0 * math.sin(rad)
                painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            # Центр розетты
            painter.setBrush(QBrush(Colors.BR_LIGHT))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(rc, 2, 2)

        # --- Дверь (нижняя часть кабины) ---
        dr = QRectF(cx + 2, y + 63, cw - 4, ch - 63)
        dg = QLinearGradient(cx + 2, y + 63, cx + 2, y + ch)
        dg.setColorAt(0, QColor("#3a1a08"))
        dg.setColorAt(0.5, QColor("#261008"))
        dg.setColorAt(1, QColor("#180a04"))
        painter.setBrush(QBrush(dg))
        painter.setPen(QPen(Colors.WD_DEEP, 2))
        painter.drawRect(dr)
        # Кант двери
        painter.setPen(QPen(Colors.BR_BASE, 1.5))
        painter.drawRect(QRectF(cx + 4, y + 65, cw - 8, ch - 68))

        # Ручка двери
        hg = QRadialGradient(QPointF(cx + cw - 10, y + 74), 4)
        hg.setColorAt(0, Colors.BR_SHINE)
        hg.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(hg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx + cw - 10, y + 74), 3.5, 3.5)

        # --- Ступеньки ---
        for i, sy in enumerate([y + ch - 8, y + ch - 18, y + ch - 28]):
            sw = 14 - i * 2
            step_g = QLinearGradient(cx - 3, sy - 1.5, cx - 3, sy + 1.5)
            step_g.setColorAt(0, Colors.FE_MID)
            step_g.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(step_g))
            painter.setPen(QPen(Colors.FE_DARK, 2.5))
            painter.drawRoundedRect(QRectF(cx - 3, sy - 1.5, sw, 3), 1, 1)

        # --- Номер паровоза ---
        num_r = QRectF(cx + 8, y + ch - 14, 44, 12)
        ng = QLinearGradient(cx + 8, y + ch - 14, cx + 8, y + ch - 2)
        ng.setColorAt(0, Colors.BR_MID)
        ng.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(ng))
        painter.setPen(QPen(Colors.BR_BASE, 1.5))
        painter.drawRect(num_r)
        painter.setPen(QPen(Colors.BR_SHINE, 1))
        painter.setFont(QFont("Georgia", 7, QFont.Weight.Bold))
        painter.drawText(num_r, Qt.AlignmentFlag.AlignCenter, "427")

    # =========================================================================
    # 🛢️ ТЕНДЕР / УГОЛЬНЫЙ БАК
    # =========================================================================
    def _draw_tender_section(self, painter: QPainter, x: float, y: float) -> None:
        cx = x + TrainGeometry.CAB_WIDTH
        tw, th = TrainGeometry.TENDER_WIDTH, TrainGeometry.CAB_HEIGHT

        # Корпус тендера
        tg = QLinearGradient(cx, y + 6, cx + tw, y + 6)
        tg.setColorAt(0, Colors.WD_DARK)
        tg.setColorAt(0.2, Colors.WD_MID)
        tg.setColorAt(0.8, Colors.WD_MID)
        tg.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(tg))
        painter.setPen(QPen(Colors.WD_DEEP, 2.8))
        painter.drawRoundedRect(QRectF(cx, y + 6, tw, th - 6), 8, 8)

        # Золотые горизонтальные пояса тендера
        for band_y_off in [6, 30, 58, 78]:
            painter.setPen(QPen(Colors.BR_BASE, 2.5))
            painter.drawLine(QPointF(cx + 3, y + band_y_off), QPointF(cx + tw - 3, y + band_y_off))

        # Золотой кант
        painter.setPen(QPen(Colors.BR_MID, 1.8))
        painter.drawRoundedRect(QRectF(cx + 2, y + 7, tw - 4, th - 9), 6, 6)

        # Заклёпки — аккуратные, по 4 вертикальных ряда
        painter.setPen(Qt.PenStyle.NoPen)
        for ri in range(3):
            for rj in range(6):
                rvx = cx + 9 + ri * 14
                rvy = y + 14 + rj * 11
                rvg = QRadialGradient(QPointF(rvx, rvy), 2.5)
                rvg.setColorAt(0, Colors.BR_SHINE)
                rvg.setColorAt(0.6, Colors.BR_BASE)
                rvg.setColorAt(1, Colors.BR_DARK)
                painter.setBrush(QBrush(rvg))
                painter.drawEllipse(QPointF(rvx, rvy), 2, 2)

        # Топка (видимое пламя в топочном окне)
        fire_rect = QRectF(cx + 10, y + 34, 28, 26)
        r_col = 255
        g_col = int(240 * self._fire)
        fire_g = QRadialGradient(fire_rect.center(), 18)
        fire_g.setColorAt(0.0, QColor(r_col, min(g_col, 255), 120, 230))
        fire_g.setColorAt(0.4, QColor(255, int(180 * self._fire), 60, 210))
        fire_g.setColorAt(1.0, QColor(220, 80, 30, 180))
        painter.setBrush(QBrush(fire_g))
        painter.setPen(QPen(Colors.WD_DEEP, 2))
        painter.drawRoundedRect(fire_rect, 6, 6)

        # Решётка топки
        painter.setPen(QPen(QColor(100, 50, 0, 160), 1.5))
        for gi in range(5):
            gx_line = fire_rect.left() + 5 + gi * 5
            painter.drawLine(QPointF(gx_line, fire_rect.top() + 3),
                             QPointF(gx_line, fire_rect.bottom() - 3))

        # Ручка топочной дверцы
        hbg = QRadialGradient(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3.5)
        hbg.setColorAt(0, Colors.BR_SHINE)
        hbg.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(hbg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3, 3)

    # =========================================================================
    # 🫙 КОТЁЛ — тёмное красное дерево + золотые кольца
    # =========================================================================
    def _draw_boiler(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        bw, bh = TrainGeometry.BOILER_WIDTH, TrainGeometry.BOILER_HEIGHT

        boiler_rect = QRectF(bx, y + 24, bw, bh)

        # Основной корпус котла (тёмно-коричневый)
        bg = QLinearGradient(bx, y + 24, bx, y + 24 + bh)
        bg.setColorAt(0.00, Colors.WD_BASE)   # верхний блик
        bg.setColorAt(0.12, Colors.WD_MID)
        bg.setColorAt(0.50, Colors.WD_DARK)
        bg.setColorAt(0.88, Colors.WD_MID)
        bg.setColorAt(1.00, Colors.WD_DARK)
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(Colors.WD_DEEP, 3.5))
        painter.drawRoundedRect(boiler_rect, 26, 26)

        # Тонкие продольные блики (цилиндрическая форма)
        painter.setPen(QPen(QColor(120, 60, 20, 40), 0.8))
        for lx in range(int(bx + 10), int(bx + bw - 10), 8):
            painter.drawLine(QPointF(lx, y + 26), QPointF(lx, y + 22 + bh))

        # === Золотые обручи котла ===
        band_ratios = [0.06, 0.20, 0.38, 0.58, 0.76, 0.92]
        for ratio in band_ratios:
            band_x = bx + bw * ratio
            # Основная золотая полоса
            painter.setPen(QPen(Colors.BR_BASE, 5))
            painter.drawLine(QPointF(band_x, y + 27), QPointF(band_x, y + 22 + bh))
            # Блик на обруче
            painter.setPen(QPen(Colors.BR_SHINE, 1.5))
            painter.drawLine(QPointF(band_x - 1, y + 27), QPointF(band_x - 1, y + 22 + bh))
            # Тень обруча
            painter.setPen(QPen(Colors.BR_DARK, 1))
            painter.drawLine(QPointF(band_x + 2.5, y + 27), QPointF(band_x + 2.5, y + 22 + bh))

        # === Заклёпки между обручами ===
        painter.setPen(Qt.PenStyle.NoPen)
        for row in range(3):
            rvy = y + 32 + row * 14
            for col in range(int(bw / 9)):
                rvx = bx + 9 + col * 9
                # Пропускаем позиции над обручами
                skip = False
                for ratio in band_ratios:
                    if abs(rvx - (bx + bw * ratio)) < 7:
                        skip = True
                        break
                if skip:
                    continue
                rvg = QRadialGradient(QPointF(rvx, rvy), 2.8)
                rvg.setColorAt(0, Colors.BR_LIGHT)
                rvg.setColorAt(0.5, Colors.BR_BASE)
                rvg.setColorAt(1, Colors.BR_DARK)
                painter.setBrush(QBrush(rvg))
                painter.drawEllipse(QPointF(rvx, rvy), 2.2, 2.2)

        # === Задняя крышка котла (соединение с тендером) ===
        back_rect = QRectF(bx - 6, y + 26, 8, bh - 2)
        bcg = QRadialGradient(back_rect.center(), bh / 2)
        bcg.setColorAt(0, Colors.WD_BASE)
        bcg.setColorAt(0.7, Colors.WD_MID)
        bcg.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(bcg))
        painter.setPen(QPen(Colors.BR_BASE, 2.5))
        painter.drawRoundedRect(back_rect, 3, 14)

        # === Передняя дымовая камера (smokebox) — более тёмная ===
        smoke_box_w = 18
        sbr = QRectF(bx + bw - smoke_box_w, y + 25, smoke_box_w + 4, bh - 2)
        sbg = QLinearGradient(sbr.left(), sbr.top(), sbr.right(), sbr.top())
        sbg.setColorAt(0, Colors.WD_DARK)
        sbg.setColorAt(0.5, Colors.WD_DEEP)
        sbg.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(sbg))
        painter.setPen(QPen(Colors.BR_BASE, 3))
        painter.drawRoundedRect(sbr, 12, 26)

        # Передний торец котла / конус
        front_path = QPainterPath()
        front_path.moveTo(bx + bw, y + 28)
        front_path.lineTo(bx + bw + 12, y + 36)
        front_path.lineTo(bx + bw + 12, y + 71)
        front_path.lineTo(bx + bw, y + 77)
        front_path.closeSubpath()
        fcg = QLinearGradient(bx + bw, y + 36, bx + bw + 12, y + 60)
        fcg.setColorAt(0, Colors.WD_BASE)
        fcg.setColorAt(0.5, Colors.WD_MID)
        fcg.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(fcg))
        painter.setPen(QPen(Colors.BR_BASE, 2.5))
        painter.drawPath(front_path)

    # =========================================================================
    # 🔔 КУПОЛА, КОЛОКОЛ, СВИСТОК
    # =========================================================================
    def _draw_top_fittings(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET

        # === Паровой купол (steam dome) — центральный, самый крупный ===
        dome_cx = bx + 55
        dome_cy = y + 22
        dome_w, dome_h = 36, 30

        dm_path = QPainterPath()
        dm_path.moveTo(dome_cx - dome_w / 2, y + 24)
        dm_path.quadTo(dome_cx - dome_w / 2 - 4, dome_cy - dome_h / 2,
                       dome_cx, dome_cy - dome_h / 2)
        dm_path.quadTo(dome_cx + dome_w / 2 + 4, dome_cy - dome_h / 2,
                       dome_cx + dome_w / 2, y + 24)
        dm_path.closeSubpath()

        dmg = QRadialGradient(QPointF(dome_cx - 8, dome_cy - 8), dome_h)
        dmg.setColorAt(0, Colors.BR_SHINE)
        dmg.setColorAt(0.35, Colors.BR_BASE)
        dmg.setColorAt(0.75, Colors.BR_MID)
        dmg.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(dmg))
        painter.setPen(QPen(Colors.BR_DARK, 2.5))
        painter.drawPath(dm_path)

        # Кольца купола
        painter.setPen(QPen(Colors.BR_MID, 2))
        for ry_off in [4, 10, 16]:
            painter.drawArc(QRectF(dome_cx - dome_w / 2 + 2, dome_cy - dome_h / 2 + ry_off,
                                   dome_w - 4, dome_h // 2), 0, 180 * 16)

        # Колпачок купола
        cap_g = QRadialGradient(QPointF(dome_cx, dome_cy - dome_h / 2 - 3), 5)
        cap_g.setColorAt(0, Colors.BR_SHINE)
        cap_g.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(cap_g))
        painter.setPen(QPen(Colors.BR_DARK, 1.5))
        painter.drawEllipse(QPointF(dome_cx, dome_cy - dome_h / 2 - 1), 5, 5)
        # Пин сверху
        painter.setPen(QPen(Colors.BR_BASE, 2))
        painter.drawLine(QPointF(dome_cx, dome_cy - dome_h / 2 - 6),
                         QPointF(dome_cx, dome_cy - dome_h / 2 - 2))

        # === Песочница (sandbox dome) — за паровым куполом ===
        sb_cx = bx + 90
        sb_cy = y + 20
        sb_w, sb_h = 26, 22

        sb_path = QPainterPath()
        sb_path.moveTo(sb_cx - sb_w / 2, y + 24)
        sb_path.quadTo(sb_cx - sb_w / 2 - 3, sb_cy - sb_h / 2,
                       sb_cx, sb_cy - sb_h / 2)
        sb_path.quadTo(sb_cx + sb_w / 2 + 3, sb_cy - sb_h / 2,
                       sb_cx + sb_w / 2, y + 24)
        sb_path.closeSubpath()

        sbg = QRadialGradient(QPointF(sb_cx - 5, sb_cy - 5), sb_h)
        sbg.setColorAt(0, Colors.BR_LIGHT)
        sbg.setColorAt(0.5, Colors.BR_BASE)
        sbg.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(sbg))
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawPath(sb_path)

        # Кольца песочницы
        painter.setPen(QPen(Colors.BR_MID, 1.8))
        for ry_off in [4, 10]:
            painter.drawArc(QRectF(sb_cx - sb_w / 2 + 2, sb_cy - sb_h / 2 + ry_off,
                                   sb_w - 4, sb_h // 2), 0, 180 * 16)

        # === Колокол — на изогнутой стойке ===
        bell_base_x = bx + 30
        bell_base_y = y + 22
        bell_r = 9

        # Стойка колокола (изогнутая дуга)
        yoke_path = QPainterPath()
        yoke_path.moveTo(bell_base_x - 6, y + 22)
        yoke_path.quadTo(bell_base_x - 10, bell_base_y - 16,
                         bell_base_x, bell_base_y - 18)
        yoke_path.quadTo(bell_base_x + 10, bell_base_y - 16,
                         bell_base_x + 6, y + 22)
        painter.setPen(QPen(Colors.BR_BASE, 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(yoke_path)

        # Сам колокол
        bell_path = QPainterPath()
        bc = QPointF(bell_base_x, bell_base_y - 10)
        bell_path.moveTo(bc.x() - bell_r, bc.y() + bell_r)
        bell_path.quadTo(bc.x() - bell_r - 3, bc.y(),
                         bc.x(), bc.y() - bell_r)
        bell_path.quadTo(bc.x() + bell_r + 3, bc.y(),
                         bc.x() + bell_r, bc.y() + bell_r)
        bell_path.closeSubpath()

        bell_g = QLinearGradient(bc.x() - bell_r, bc.y() - bell_r,
                                  bc.x() + bell_r, bc.y() + bell_r)
        bell_g.setColorAt(0, Colors.BR_SHINE)
        bell_g.setColorAt(0.4, Colors.BR_LIGHT)
        bell_g.setColorAt(0.8, Colors.BR_BASE)
        bell_g.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(bell_g))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawPath(bell_path)

        # Язык колокола
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawLine(QPointF(bc.x(), bc.y()), QPointF(bc.x(), bc.y() + bell_r - 2))
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(bc.x(), bc.y() + bell_r - 2), 2, 2)

        # === Свисток ===
        wh_x = dome_cx + dome_w / 2 + 4
        wh_y = y + 12
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawRect(QRectF(wh_x - 3, wh_y, 6, 14))
        wg = QRadialGradient(QPointF(wh_x, wh_y), 5)
        wg.setColorAt(0, Colors.BR_SHINE)
        wg.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(wg))
        painter.drawEllipse(QPointF(wh_x, wh_y), 4, 4)

        # === Предохранительный клапан давления ===
        prv_x, prv_y = bx + 110, y + 14
        painter.setPen(QPen(Colors.BR_BASE, 2))
        painter.drawLine(QPointF(prv_x, y + 24), QPointF(prv_x, prv_y + 8))
        prg = QRadialGradient(QPointF(prv_x, prv_y + 4), 5)
        prg.setColorAt(0, Colors.BR_SHINE)
        prg.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(prg))
        painter.setPen(QPen(Colors.BR_DARK, 1.5))
        painter.drawEllipse(QPointF(prv_x, prv_y + 4), 5, 5)
        painter.setBrush(QBrush(Colors.BR_BASE))
        painter.drawEllipse(QPointF(prv_x, prv_y - 1), 3, 3)

        # === Паровые трубки на котле ===
        painter.setPen(QPen(Colors.CU_BASE, 3.5))
        for pipe_x in [bx + 20, bx + 75]:
            painter.drawLine(QPointF(pipe_x, y + 78), QPointF(pipe_x, y + 90))
            drip_g = QRadialGradient(QPointF(pipe_x, y + 90), 3.5)
            drip_g.setColorAt(0, Colors.CU_LIGHT)
            drip_g.setColorAt(1, Colors.CU_DARK)
            painter.setBrush(QBrush(drip_g))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(pipe_x, y + 90), 3, 3)

        # === Манометры на котле ===
        for gauge_x in [bx + 43, bx + 97]:
            go = QRadialGradient(QPointF(gauge_x, y + 38), 10)
            go.setColorAt(0, Colors.BR_SHINE)
            go.setColorAt(0.5, Colors.BR_BASE)
            go.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(go))
            painter.setPen(QPen(Colors.BR_DARK, 1.8))
            painter.drawEllipse(QPointF(gauge_x, y + 38), 9, 9)
            # Циферблат
            painter.setBrush(QBrush(QColor("#f5eedd")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(gauge_x, y + 38), 7, 7)
            # Стрелка манометра (угол зависит от давления/прогресса)
            needle_angle = math.radians(-45 + self._value * 2.7)
            painter.setPen(QPen(QColor("#c02010"), 1.5))
            painter.drawLine(
                QPointF(gauge_x, y + 38),
                QPointF(gauge_x + 5.5 * math.cos(needle_angle),
                        y + 38 + 5.5 * math.sin(needle_angle))
            )
            # Центральный болт манометра
            painter.setBrush(QBrush(Colors.BR_BASE))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(gauge_x, y + 38), 1.5, 1.5)

    # =========================================================================
    # 🏭 ДЫМОВАЯ ТРУБА — balloon stack (классическая американская)
    # =========================================================================
    def _draw_chimney(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        chx = bx + TrainGeometry.BOILER_WIDTH + 4   # центр трубы

        # Размеры balloon stack
        base_w = 14     # ширина у основания (где труба входит в котёл)
        neck_w = 10     # самая узкая часть (горлышко)
        top_w = 28      # широкий раструб наверху
        base_y = y + 24
        neck_y = y + 4
        top_y  = y - 20

        # --- Основной контур трубы ---
        pipe_path = QPainterPath()
        # Левая сторона: основание → горлышко → раструб
        pipe_path.moveTo(chx - base_w / 2, base_y)
        pipe_path.lineTo(chx - neck_w / 2, neck_y)
        pipe_path.quadTo(chx - neck_w / 2 - 4, top_y + 8,
                         chx - top_w / 2, top_y + 2)
        pipe_path.lineTo(chx - top_w / 2, top_y)
        # Правая сторона: раструб → горлышко → основание
        pipe_path.lineTo(chx + top_w / 2, top_y)
        pipe_path.lineTo(chx + top_w / 2, top_y + 2)
        pipe_path.quadTo(chx + neck_w / 2 + 4, top_y + 8,
                         chx + neck_w / 2, neck_y)
        pipe_path.lineTo(chx + base_w / 2, base_y)
        pipe_path.closeSubpath()

        ch_g = QLinearGradient(chx - top_w / 2, y, chx + top_w / 2, y)
        ch_g.setColorAt(0, Colors.WD_DARK)
        ch_g.setColorAt(0.18, Colors.BR_BASE)
        ch_g.setColorAt(0.50, Colors.WD_MID)
        ch_g.setColorAt(0.82, Colors.BR_BASE)
        ch_g.setColorAt(1, Colors.WD_DARK)
        painter.setBrush(QBrush(ch_g))
        painter.setPen(QPen(Colors.WD_DEEP, 2.5))
        painter.drawPath(pipe_path)

        # Золотые кольца трубы
        for ring_y, ring_lw, ring_rw in [(neck_y + 2, neck_w / 2 + 1, neck_w / 2 + 1),
                                          (top_y + 6, top_w / 2 - 2, top_w / 2 - 2)]:
            painter.setPen(QPen(Colors.BR_BASE, 3))
            painter.drawLine(QPointF(chx - ring_lw, ring_y), QPointF(chx + ring_rw, ring_y))
            painter.setPen(QPen(Colors.BR_SHINE, 1))
            painter.drawLine(QPointF(chx - ring_lw, ring_y - 1), QPointF(chx + ring_rw, ring_y - 1))

        # --- Искрогаситель (spark arrester) — шляпа сверху ---
        cap_rect = QRectF(chx - top_w / 2 - 3, top_y - 6, top_w + 6, 8)
        cap_g = QLinearGradient(cap_rect.left(), cap_rect.top(), cap_rect.right(), cap_rect.top())
        cap_g.setColorAt(0, Colors.BR_DARK)
        cap_g.setColorAt(0.5, Colors.BR_BASE)
        cap_g.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(cap_g))
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawRoundedRect(cap_rect, 3, 3)

        # Золотой кант шляпы
        painter.setPen(QPen(Colors.BR_LIGHT, 2))
        painter.drawLine(QPointF(cap_rect.left(), cap_rect.top()),
                         QPointF(cap_rect.right(), cap_rect.top()))
        painter.drawLine(QPointF(cap_rect.left(), cap_rect.bottom()),
                         QPointF(cap_rect.right(), cap_rect.bottom()))

        # Решётка искрогасителя
        painter.setPen(QPen(Colors.WD_DEEP, 0.8))
        for gi in range(7):
            gx = chx - top_w / 2 + 2 + gi * 4
            painter.drawLine(QPointF(gx, top_y - 5), QPointF(gx, top_y + 1))
        for gy_line in [top_y - 4, top_y - 2]:
            painter.drawLine(QPointF(chx - top_w / 2 + 2, gy_line),
                             QPointF(chx + top_w / 2 - 2, gy_line))

        # Иголка/штырь сверху
        painter.setPen(QPen(Colors.BR_BASE, 1.5))
        painter.drawLine(QPointF(chx, top_y - 6), QPointF(chx, top_y - 14))
        painter.setBrush(QBrush(Colors.BR_LIGHT))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(chx, top_y - 14), 2, 2)

    # =========================================================================
    # 🔦 ФОНАРЬ (headlamp) — классический фонарь в стиле эпохи
    # =========================================================================
    def _draw_headlamp(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        chx = bx + TrainGeometry.BOILER_WIDTH + 4
        lx = chx + 20  # чуть правее трубы
        ly = y + 44

        # Кронштейн крепления фонаря
        painter.setPen(QPen(Colors.BR_MID, 2.5))
        painter.drawLine(QPointF(chx + 10, ly - 4), QPointF(lx - 8, ly - 2))

        # Корпус фонаря (трапеция)
        lamp_path = QPainterPath()
        lamp_path.moveTo(lx - 9, ly + 8)
        lamp_path.lineTo(lx - 6, ly - 8)
        lamp_path.lineTo(lx + 6, ly - 8)
        lamp_path.lineTo(lx + 9, ly + 8)
        lamp_path.closeSubpath()

        lamp_g = QRadialGradient(QPointF(lx - 3, ly - 3), 14)
        lamp_g.setColorAt(0, Colors.BR_SHINE)
        lamp_g.setColorAt(0.5, Colors.BR_BASE)
        lamp_g.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(lamp_g))
        painter.setPen(QPen(Colors.WD_DEEP, 2.5))
        painter.drawPath(lamp_path)

        # Крышка фонаря
        painter.setPen(QPen(Colors.BR_BASE, 2))
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.drawRect(QRectF(lx - 8, ly - 11, 16, 4))

        # Стекло / линза фонаря
        lens_rect = QRectF(lx - 6, ly - 7, 12, 14)
        if self._headlamp.intensity > 0.01:
            intensity = self._headlamp.intensity
            lc = self._headlamp.color
            # Свечение внутри линзы
            ig = QRadialGradient(lens_rect.center(), 8)
            ig.setColorAt(0, QColor(255, 255, 255, int(255 * intensity)))
            ig.setColorAt(0.4, QColor(lc.red(), lc.green(), lc.blue(), int(210 * intensity)))
            ig.setColorAt(1, QColor(lc.red(), lc.green(), lc.blue(), int(100 * intensity)))
            painter.setBrush(QBrush(ig))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(lens_rect.center(), 7, 7)

            # Внешнее свечение
            og = QRadialGradient(lens_rect.center(), 14)
            og.setColorAt(0, QColor(lc.red(), lc.green(), lc.blue(), int(100 * intensity)))
            og.setColorAt(1, QColor(lc.red(), lc.green(), lc.blue(), 0))
            painter.setBrush(QBrush(og))
            painter.drawEllipse(lens_rect.center(), 14, 14)

            # Стекло (с отражением)
            painter.setBrush(QBrush(QColor(200, 220, 255, 110)))
            painter.setPen(QPen(Colors.BR_MID, 1.8))
            painter.drawEllipse(lens_rect)

            # Блик на стекле
            if intensity > 0.3:
                painter.setPen(Qt.PenStyle.NoPen)
                glare_g = QRadialGradient(QPointF(lx - 2, ly - 3), 3)
                glare_g.setColorAt(0, QColor(255, 255, 255, int(200 * intensity)))
                glare_g.setColorAt(1, QColor(255, 255, 255, 0))
                painter.setBrush(QBrush(glare_g))
                painter.drawEllipse(QPointF(lx - 2, ly - 3), 3, 3)
        else:
            # Тёмное стекло
            painter.setBrush(QBrush(QColor(60, 50, 40, 200)))
            painter.setPen(QPen(Colors.BR_MID, 1.8))
            painter.drawEllipse(lens_rect)

        # Декоративная звезда на стекле (крест-накрест) как в эталоне
        painter.setPen(QPen(QColor(180, 160, 120, 100), 1))
        painter.drawLine(QPointF(lx - 5, ly), QPointF(lx + 5, ly))
        painter.drawLine(QPointF(lx, ly - 6), QPointF(lx, ly + 6))

        # Подвес фонаря снизу
        painter.setPen(QPen(Colors.BR_MID, 2))
        painter.drawLine(QPointF(lx, ly + 8), QPointF(lx, ly + 14))
        painter.setBrush(QBrush(Colors.BR_BASE))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(lx, ly + 14), 2, 2)

    # =========================================================================
    # ⚙️ КОЛЁСА — золотые спицы, как у эталона
    # =========================================================================
    def _draw_wheel_assembly(self, painter: QPainter, x: float, y: float) -> None:
        wy = y + TrainGeometry.WHEEL_Y_OFFSET
        wr = TrainGeometry.WHEEL_RADIUS

        # Размеры: 2 ведущих колеса больше, 2 крайних чуть меньше
        radii = {0: 20, 1: wr, 2: wr, 3: 18}

        for idx, wx_off in enumerate(TrainGeometry.WHEEL_POSITIONS):
            r = radii[idx]
            self._draw_wheel(painter, x + wx_off, wy, r, idx)

        self._draw_coupling_rods(painter, x, wy)

    def _draw_wheel(self, painter: QPainter, x: float, y: float, radius: float, index: int) -> None:
        center = QPointF(x, y)
        n_spokes = ANIMATION_CONFIG.WHEEL_SPOKES

        # === Внешний обод (тёмное железо) ===
        rim_g = QRadialGradient(center - QPointF(radius * 0.3, radius * 0.3), radius * 1.4)
        rim_g.setColorAt(0, Colors.FE_MID)
        rim_g.setColorAt(0.65, Colors.FE_DARK)
        rim_g.setColorAt(0.85, Colors.FE_MID)
        rim_g.setColorAt(1, Colors.FE_SHADOW)
        painter.setBrush(QBrush(rim_g))
        painter.setPen(QPen(Colors.FE_SHADOW, 4))
        painter.drawEllipse(center, radius, radius)

        # Блик обода
        painter.setPen(QPen(Colors.FE_LIGHT, 1.5))
        angle_start = int(225 * 16)
        angle_span  = int(90 * 16)
        painter.drawArc(QRectF(x - radius, y - radius, radius * 2, radius * 2),
                        angle_start, angle_span)

        # === Внутренний диск (чуть меньше) ===
        inner_r = radius * 0.88
        inner_g = QRadialGradient(center, inner_r)
        inner_g.setColorAt(0, Colors.FE_MID)
        inner_g.setColorAt(0.7, Colors.FE_DARK)
        inner_g.setColorAt(1, Colors.FE_SHADOW)
        painter.setBrush(QBrush(inner_g))
        painter.setPen(QPen(Colors.FE_DARK, 2))
        painter.drawEllipse(center, inner_r, inner_r)

        # === Спицы — тонкие, золотые ===
        spoke_pen = QPen(Colors.BR_BASE, 3.5)
        spoke_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(spoke_pen)
        for sp in range(n_spokes):
            angle = math.radians(self._wheel_angle + sp * (360 / n_spokes))
            r_in  = 9.0
            r_out = inner_r - 4
            x1 = x + r_in * math.cos(angle)
            y1 = y + r_in * math.sin(angle)
            x2 = x + r_out * math.cos(angle)
            y2 = y + r_out * math.sin(angle)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

            # Блик на конце спицы (контакт с ободом)
            painter.setPen(Qt.PenStyle.NoPen)
            tip_g = QRadialGradient(QPointF(x2, y2), 2.5)
            tip_g.setColorAt(0, Colors.BR_SHINE)
            tip_g.setColorAt(1, Colors.BR_MID)
            painter.setBrush(QBrush(tip_g))
            painter.drawEllipse(QPointF(x2, y2), 2, 2)
            painter.setPen(spoke_pen)

        # === Противовес (только для ведущих колёс 1 и 2) ===
        if index in [1, 2]:
            cw_angle = math.radians(self._wheel_angle + 180)
            cw_dist  = inner_r * 0.68
            cwx = x + cw_dist * math.cos(cw_angle)
            cwy = y + cw_dist * math.sin(cw_angle)
            cw_g = QRadialGradient(QPointF(cwx, cwy), 8)
            cw_g.setColorAt(0, Colors.FE_MID)
            cw_g.setColorAt(0.5, Colors.FE_DARK)
            cw_g.setColorAt(1, Colors.FE_SHADOW)
            painter.setBrush(QBrush(cw_g))
            painter.setPen(QPen(Colors.FE_DARK, 1.8))
            painter.drawEllipse(QPointF(cwx, cwy), 8, 8)

        # === Центральная ступица (золотая) ===
        hub_g = QRadialGradient(center - QPointF(3, 3), 10)
        hub_g.setColorAt(0, Colors.BR_GLOW)
        hub_g.setColorAt(0.35, Colors.BR_SHINE)
        hub_g.setColorAt(0.7, Colors.BR_BASE)
        hub_g.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(hub_g))
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawEllipse(center, 9.5, 9.5)

        # Внешнее кольцо ступицы
        painter.setPen(QPen(Colors.BR_LIGHT, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, 9.5, 9.5)

        # Центральный болт
        bolt_g = QRadialGradient(center, 5)
        bolt_g.setColorAt(0, Colors.BR_SHINE)
        bolt_g.setColorAt(0.5, Colors.BR_LIGHT)
        bolt_g.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(bolt_g))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, 4.5, 4.5)

        # Гайка (крестообразная насечка)
        painter.setPen(QPen(Colors.BR_DARK, 1.2))
        for ang in [0, 90]:
            rad = math.radians(ang)
            painter.drawLine(
                QPointF(x + 2.5 * math.cos(rad), y + 2.5 * math.sin(rad)),
                QPointF(x - 2.5 * math.cos(rad), y - 2.5 * math.sin(rad))
            )

    def _draw_coupling_rods(self, painter: QPainter, x: float, y: float) -> None:
        """Ведущие/сцепные шатуны между ведущими колёсами."""
        positions = TrainGeometry.WHEEL_POSITIONS
        # Основной шатун — соединяет ведущие колёса
        rod_y_off = 6
        painter.setPen(QPen(Colors.FE_BASE, 7))
        for i in range(1, 3):
            x1 = x + positions[i - 1]
            x2 = x + positions[i]
            painter.drawLine(QPointF(x1, y + rod_y_off), QPointF(x2, y + rod_y_off))

        # Шатунные шарниры
        for i in range(3):
            jx = x + positions[i]
            jg = QRadialGradient(QPointF(jx, y + rod_y_off), 6)
            jg.setColorAt(0, Colors.FE_LIGHT)
            jg.setColorAt(0.5, Colors.FE_BASE)
            jg.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(jg))
            painter.setPen(QPen(Colors.FE_DARK, 2))
            painter.drawEllipse(QPointF(jx, y + rod_y_off), 5.5, 5.5)

    # =========================================================================
    # 🔧 ПАРОВОЙ ЦИЛИНДР И ШТОК ПОРШНЯ
    # =========================================================================
    def _draw_motion_gear(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET

        # --- Паровой цилиндр ---
        cyl_x = bx + 55
        cyl_y = y + 70
        cyl_w = 52
        cyl_h = 16

        cyl_g = QLinearGradient(cyl_x, cyl_y, cyl_x, cyl_y + cyl_h)
        cyl_g.setColorAt(0, Colors.FE_LIGHT)
        cyl_g.setColorAt(0.35, Colors.FE_BASE)
        cyl_g.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(cyl_g))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawRoundedRect(QRectF(cyl_x, cyl_y, cyl_w, cyl_h), 8, 8)

        # Болты цилиндра
        painter.setPen(Qt.PenStyle.NoPen)
        for bx_cyl, by_cyl in [(cyl_x + 10, cyl_y + 4), (cyl_x + 10, cyl_y + 12),
                                (cyl_x + 40, cyl_y + 4), (cyl_x + 40, cyl_y + 12)]:
            bolt_g = QRadialGradient(QPointF(bx_cyl, by_cyl), 2.5)
            bolt_g.setColorAt(0, Colors.FE_LIGHT)
            bolt_g.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(bolt_g))
            painter.drawEllipse(QPointF(bx_cyl, by_cyl), 2.2, 2.2)

        # --- Шток поршня (золотистый, анимированный) ---
        piston_x = cyl_x + cyl_w + self._piston
        rod_g = QLinearGradient(cyl_x + cyl_w, cyl_y + 8, piston_x + 22, cyl_y + 8)
        rod_g.setColorAt(0, Colors.BR_SHINE)
        rod_g.setColorAt(0.5, Colors.BR_BASE)
        rod_g.setColorAt(1, Colors.BR_MID)
        painter.setBrush(QBrush(rod_g))
        painter.setPen(QPen(Colors.BR_DARK, 4))
        painter.drawLine(QPointF(cyl_x + cyl_w - 2, cyl_y + 8), QPointF(piston_x + 20, cyl_y + 8))

        # Голова поршня
        ph_g = QRadialGradient(QPointF(piston_x + 20, cyl_y + 8), 7)
        ph_g.setColorAt(0, Colors.FE_LIGHT)
        ph_g.setColorAt(0.5, Colors.FE_BASE)
        ph_g.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(ph_g))
        painter.setPen(QPen(Colors.FE_DARK, 2))
        painter.drawEllipse(QPointF(piston_x + 20, cyl_y + 8), 6, 6)

        # --- Золотниковая коробка ---
        vb_rect = QRectF(cyl_x + 20, cyl_y - 14, 20, 14)
        vb_g = QLinearGradient(vb_rect.topLeft(), vb_rect.bottomLeft())
        vb_g.setColorAt(0, Colors.BR_BASE)
        vb_g.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(vb_g))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawRoundedRect(vb_rect, 3, 3)

        # Золотник (анимированный)
        valve_x = vb_rect.center().x() + self._valve
        painter.setPen(QPen(Colors.BR_LIGHT, 2.5))
        painter.drawLine(QPointF(valve_x, vb_rect.top() + 1),
                         QPointF(valve_x, vb_rect.top() - 8))

        # Паровые трубки к цилиндру (медные)
        painter.setPen(QPen(Colors.CU_BASE, 3.5))
        painter.drawLine(QPointF(bx + 70, y + 76), QPointF(cyl_x + 26, cyl_y))
        painter.drawLine(QPointF(bx + 85, y + 76), QPointF(cyl_x + 34, cyl_y))

    # =========================================================================
    # 🔧 ПУТЕОЧИСТИТЕЛЬ (cowcatcher) — V-образный, как в эталоне
    # =========================================================================
    def _draw_cowcatcher(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        chx = bx + TrainGeometry.BOILER_WIDTH + 4
        front_x = chx + 30  # передняя точка паровоза

        # Основание путеочистителя
        base_y = y + 86
        tip_y  = y + 95

        # Левая наклонная часть
        cc_path = QPainterPath()
        cc_path.moveTo(front_x - 6, base_y)
        cc_path.lineTo(front_x + 26, tip_y)
        cc_path.lineTo(front_x + 26, tip_y - 3)
        cc_path.lineTo(front_x - 4, base_y - 6)
        cc_path.closeSubpath()

        cc_g = QLinearGradient(front_x - 6, base_y, front_x + 26, tip_y)
        cc_g.setColorAt(0, Colors.FE_LIGHT)
        cc_g.setColorAt(0.4, Colors.FE_BASE)
        cc_g.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(cc_g))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawPath(cc_path)

        # Поперечные планки путеочистителя
        n_bars = 6
        for i in range(n_bars):
            t = (i + 1) / (n_bars + 1)
            bar_x1 = front_x - 4 + t * (26 - (-4))
            bar_y1 = base_y - 6 + t * (tip_y - 3 - base_y + 6)
            bar_x2 = front_x - 6 + t * (26 - (-6))
            bar_y2 = base_y + t * (tip_y - base_y)
            painter.setPen(QPen(Colors.FE_MID, 1.8))
            painter.drawLine(QPointF(bar_x1, bar_y1), QPointF(bar_x2, bar_y2))

        # Буфера (2 штуки)
        buff_y = y + 54
        for offset in [0, 18]:
            bp = QPointF(front_x + 34, buff_y + offset)
            buff_g = QRadialGradient(bp - QPointF(3, 3), 11)
            buff_g.setColorAt(0, Colors.FE_LIGHT)
            buff_g.setColorAt(0.5, Colors.FE_BASE)
            buff_g.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(buff_g))
            painter.setPen(QPen(Colors.FE_DARK, 2.5))
            painter.drawEllipse(bp, 9, 9)

            # Шток буфера
            painter.setPen(QPen(Colors.FE_MID, 4))
            painter.drawLine(QPointF(front_x + 24, bp.y()), QPointF(bp.x() - 2, bp.y()))

        # Сцепка
        coup_x = front_x + 32
        coup_y = y + 76
        coup_path = QPainterPath()
        coup_path.moveTo(coup_x, coup_y - 4)
        coup_path.lineTo(coup_x + 8, coup_y - 4)
        coup_path.lineTo(coup_x + 12, coup_y)
        coup_path.lineTo(coup_x + 8, coup_y + 4)
        coup_path.lineTo(coup_x, coup_y + 4)
        coup_path.closeSubpath()
        painter.setBrush(QBrush(Colors.FE_DARK))
        painter.setPen(QPen(Colors.FE_SHADOW, 2.5))
        painter.drawPath(coup_path)
        painter.setBrush(QBrush(Colors.WD_DEEP))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(coup_x + 7, coup_y), 2.5, 2.5)

    # =========================================================================
    # СОБЫТИЯ (без изменений)
    # =========================================================================
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._calculate_target_position()
        self._current_x = self._target_x
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._last_tick_time = time.time()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        if not self._is_paused and self.isVisible():
            self._timer.start(ANIMATION_CONFIG.TIMER_INTERVAL_MS)
            self._last_tick_time = time.time()

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        self._has_focus = True
        self.update()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._has_focus = False
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Up:
            self.increment(10)
        elif event.key() == Qt.Key.Key_Down:
            self.decrement(10)
        elif event.key() == Qt.Key.Key_Right:
            self.increment(5)
        elif event.key() == Qt.Key.Key_Left:
            self.decrement(5)
        elif event.key() == Qt.Key.Key_Home:
            self.reset()
        elif event.key() == Qt.Key.Key_End:
            self.set_value(self._maximum)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        self._smoke_pool.release_all()
        self._dust_pool.release_all()
        super().closeEvent(event)

    def minimumSizeHint(self) -> QSize:
        return QSize(TrainGeometry.MIN_WIDTH, TrainGeometry.FIXED_HEIGHT)

    def sizeHint(self) -> QSize:
        return QSize(400, TrainGeometry.FIXED_HEIGHT)


# =============================================================================
# ЗАПУСК
# =============================================================================
if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QVBoxLayout, QPushButton, QLabel, QSlider

    app = QApplication(sys.argv)
    window = QWidget()
    window.setWindowTitle("🚂 Steam Locomotive v13.0 — Mahogany & Gold")
    window.setGeometry(100, 100, 750, 400)

    layout = QVBoxLayout(window)

    train = DetailedSteamLocomotive()
    train.setMaximum(100)
    train.setValue(0)
    train.setFormat("{value}%")
    layout.addWidget(train)

    info_label = QLabel("Прогресс: 0%")
    layout.addWidget(info_label)

    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(0)
    slider.valueChanged.connect(lambda v: train.setValue(v))
    layout.addWidget(slider)

    btn_reset = QPushButton("Сбросить")
    btn_reset.clicked.connect(lambda: train.reset())
    layout.addWidget(btn_reset)

    train.valueChanged.connect(lambda v: info_label.setText(f"Прогресс: {v}%"))
    train.completed.connect(lambda: info_label.setText("🎉 ЗАВЕРШЕНО!"))

    window.show()
    sys.exit(app.exec())
