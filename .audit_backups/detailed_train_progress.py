#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Масштабируемый стимпанк-паровоз для прогресс-бара.
Версия: 12.2 — РАВНОМЕРНОЕ ДВИЖЕНИЕ (без сглаживания, 60 FPS)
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
# 📐 ГЕОМЕТРИЯ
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
# ⚙️ КОНФИГУРАЦИЯ
# =============================================================================
@dataclass
class AnimationConfig:
    TIMER_INTERVAL_MS: int = 33               # 30 FPS
    SMOOTHING_FACTOR: float = 0.15             # больше не используется
    POSITION_EPSILON: float = 0.5               # точность позиционирования
    WHEEL_SPEED: float = 8.0
    WHEEL_SPOKES: int = 12
    
    SMOKE_PARTICLES_PER_FRAME: int = 3
    SMOKE_DECAY_RATE: float = 0.45
    SMOKE_MIN_SIZE: float = 8.0
    SMOKE_MAX_PARTICLES: int = 150
    SMOKE_SPREAD_ANGLE: float = 25.0
    SMOKE_WIND_VARIATION: float = 0.5
    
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
# 🎨 ЦВЕТА
# =============================================================================
class Colors:
    BR_GLOW = QColor("#ffe878")
    BR_SHINE = QColor("#f8e040")
    BR_LIGHT = QColor("#e8c030")
    BR_BASE = QColor("#c89020")
    BR_MID = QColor("#8a6010")
    BR_DARK = QColor("#4a3008")
    BR_SHADOW = QColor("#2a1c06")
    
    CU_LIGHT = QColor("#f0a050")
    CU_BASE = QColor("#d07830")
    CU_MID = QColor("#b05820")
    CU_DARK = QColor("#803810")
    
    FE_LIGHT = QColor("#b0b0b0")
    FE_BASE = QColor("#707070")
    FE_MID = QColor("#505050")
    FE_DARK = QColor("#303030")
    FE_SHADOW = QColor("#1a1a1a")
    
    BG_DEEP = QColor("#0d0804")
    
    FIRE = QColor("#ff4010")
    LIGHT = QColor("#ffeb80")


# =============================================================================
# 🔄 ПУЛ ОБЪЕКТОВ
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
# 💨 ЧАСТИЦА ДЫМА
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
# 💡 ФОНАРЬ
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
        
        # --- Плавная интерполяция прогресса ---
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
        self._minimum = minimum
        self._maximum = maximum
        if old_min != minimum or old_max != maximum:
            self.rangeChanged.emit(minimum, maximum)
        self._update_state()
        self._update_light_intensity_level()
        self._calculate_target_position()
        # Не трогаем _current_x – пусть двигается плавно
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
        # Сброс плавной интерполяции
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
    # ПУБЛИЧНЫЙ API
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
    # ВНУТРЕННЯЯ ЛОГИКА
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
            
            self._calculate_target_position()          # обновляем целевую позицию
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
            
            # Огонь всегда мерцает
            self._fire = random.uniform(
                ANIMATION_CONFIG.FIRE_MIN_INTENSITY,
                ANIMATION_CONFIG.FIRE_MAX_INTENSITY
            )
            
            # Дым всегда создаётся
            self._emit_smoke()
            
            # Обновление частиц дыма
            for particle in self._smoke_pool.get_active():
                particle.update(dt)
            
            # Колёса всегда крутятся
            self._wheel_angle = (self._wheel_angle + ANIMATION_CONFIG.WHEEL_SPEED) % 360
            self._piston = math.sin(math.radians(self._wheel_angle)) * 14
            self._valve = math.sin(math.radians(self._wheel_angle * 2)) * 4
            
            self._smoke_pool.cleanup()
            self.update()
        except Exception as e:
            # Тихо логируем ошибку, не засоряем консоль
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
        """Плавная интерполяция прогресса с ползучим движением."""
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
            self._creep_progress = min(
                self._creep_progress + creep_amount,
                creep_limit
            )
        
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
            
            if abs_diff > 0.02:
                accel_factor = 4.0
            else:
                accel_factor = 2.0
            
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
            
            self._smoke_pool.acquire(
                x=x,
                y=y,
                vx=vx,
                vy=vy
            )
    
    # -------------------------------------------------------------------------
    # ОТРИСОВКА
    # -------------------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        try:
            painter = QPainter(self)
            if not painter.isActive():
                return
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if ANIMATION_CONFIG.HIGH_DPI_AWARE:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            if self.height() == 0:
                return
            scale = self.height() / TrainGeometry.BASE_HEIGHT
            painter.scale(scale, scale)
            logical_width = self.width() / scale
            rail_y = self.height() / scale - TrainGeometry.RAIL_Y_FROM_BOTTOM
            self._train_y = rail_y + TrainGeometry.TRAIN_Y_FROM_RAILS
            
            # Порядок отрисовки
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
    
    def _draw_light_beam(self, painter: QPainter, logical_width: float) -> None:
        if not self._headlamp.enabled or self._headlamp.intensity <= 0.01:
            return
        lamp_x = self._current_x + TrainGeometry.HEADLAMP_X_OFFSET
        lamp_y = self._train_y + TrainGeometry.HEADLAMP_Y_OFFSET
        beam_length = min(self._headlamp.beam_length, logical_width - lamp_x - 10)
        if beam_length <= 0:
            return
        intensity = self._headlamp.intensity
        light_color = self._headlamp.color
        light_path = QPainterPath()
        light_path.moveTo(lamp_x, lamp_y)
        light_path.lineTo(lamp_x + beam_length, lamp_y - self._headlamp.beam_width_end / 2)
        light_path.lineTo(lamp_x + beam_length, lamp_y + self._headlamp.beam_width_end / 2)
        light_path.closeSubpath()
        light_gradient = QLinearGradient(lamp_x, lamp_y, lamp_x + beam_length, lamp_y)
        inner_alpha = int(200 * intensity)
        mid_alpha = int(100 * intensity)
        outer_alpha = int(40 * intensity)
        edge_alpha = int(10 * intensity)
        light_gradient.setColorAt(0.0, QColor(light_color.red(), light_color.green(), light_color.blue(), inner_alpha))
        light_gradient.setColorAt(0.2, QColor(light_color.red(), light_color.green(), light_color.blue(), mid_alpha))
        light_gradient.setColorAt(0.5, QColor(light_color.red(), light_color.green(), light_color.blue(), outer_alpha))
        light_gradient.setColorAt(0.8, QColor(light_color.red(), light_color.green(), light_color.blue(), edge_alpha))
        light_gradient.setColorAt(1.0, QColor(light_color.red(), light_color.green(), light_color.blue(), 0))
        painter.setBrush(QBrush(light_gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(light_path)
        glow_radius = 30 * intensity
        glow_gradient = QRadialGradient(QPointF(lamp_x, lamp_y), glow_radius)
        glow_gradient.setColorAt(0.0, QColor(light_color.red(), light_color.green(), light_color.blue(), int(120 * intensity)))
        glow_gradient.setColorAt(0.4, QColor(light_color.red(), light_color.green(), light_color.blue(), int(60 * intensity)))
        glow_gradient.setColorAt(0.7, QColor(light_color.red(), light_color.green(), light_color.blue(), int(30 * intensity)))
        glow_gradient.setColorAt(1.0, QColor(light_color.red(), light_color.green(), light_color.blue(), 0))
        painter.setBrush(QBrush(glow_gradient))
        painter.drawEllipse(QPointF(lamp_x, lamp_y), glow_radius, glow_radius)
        if self._light_intensity_level == LightIntensity.MAXIMUM:
            self._draw_celebration_glow(painter, lamp_x, lamp_y, intensity)
    
    def _draw_celebration_glow(self, painter: QPainter, lamp_x: float, lamp_y: float, intensity: float) -> None:
        pulse = (math.sin(time.time() * 5) + 1) / 2
        pulse_radius = 40 + pulse * 20
        pulse_alpha = int(50 * intensity * (1 - pulse * 0.5))
        celebration_gradient = QRadialGradient(QPointF(lamp_x, lamp_y), pulse_radius)
        celebration_gradient.setColorAt(0.0, QColor(255, 255, 200, 0))
        celebration_gradient.setColorAt(0.5, QColor(255, 255, 180, pulse_alpha))
        celebration_gradient.setColorAt(1.0, QColor(255, 255, 150, 0))
        painter.setBrush(QBrush(celebration_gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(lamp_x, lamp_y), pulse_radius, pulse_radius)
    
    def _draw_dust_particles(self, painter: QPainter) -> None:
        if not self._headlamp.dust_enabled or self._headlamp.intensity <= 0.1:
            return
        intensity = self._headlamp.intensity
        light_color = self._headlamp.color
        painter.setPen(Qt.PenStyle.NoPen)
        for particle in self._dust_pool.get_active():
            alpha = int(120 * intensity * particle.life)
            painter.setBrush(QColor(light_color.red(), light_color.green(), light_color.blue(), alpha))
            painter.drawEllipse(QPointF(particle.x, particle.y), particle.size, particle.size)
    
    def _draw_lens_flare(self, painter: QPainter) -> None:
        if not self._headlamp.lens_flare_enabled or self._headlamp.intensity <= 0.3:
            return
        lamp_x = self._current_x + TrainGeometry.HEADLAMP_X_OFFSET
        lamp_y = self._train_y + TrainGeometry.HEADLAMP_Y_OFFSET
        intensity = self._headlamp.intensity
        light_color = self._headlamp.color
        painter.setPen(Qt.PenStyle.NoPen)
        for position, size_mult, alpha_mult in self._headlamp.flare_positions:
            flare_x = lamp_x + (self._headlamp.beam_length * position)
            flare_y = lamp_y
            flare_size = TrainGeometry.LIGHT_BEAM_WIDTH_END * size_mult * 0.3
            flare_alpha = int(80 * intensity * alpha_mult)
            flare_gradient = QRadialGradient(QPointF(flare_x, flare_y), flare_size)
            flare_gradient.setColorAt(0, QColor(light_color.red(), light_color.green(), light_color.blue(), flare_alpha))
            flare_gradient.setColorAt(0.5, QColor(light_color.red(), light_color.green(), light_color.blue(), flare_alpha // 2))
            flare_gradient.setColorAt(1, QColor(light_color.red(), light_color.green(), light_color.blue(), 0))
            painter.setBrush(QBrush(flare_gradient))
            painter.drawEllipse(QPointF(flare_x, flare_y), flare_size, flare_size)
    
    def _draw_smoke(self, painter: QPainter) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        
        particles = sorted(
            self._smoke_pool.get_active(),
            key=lambda p: p.y,
            reverse=True
        )
        
        for particle in particles:
            alpha = int(particle.life * 130)
            
            smoke_gradient = QRadialGradient(
                QPointF(particle.x, particle.y),
                particle.size
            )
            smoke_gradient.setColorAt(0.0, QColor(245, 235, 225, alpha))
            smoke_gradient.setColorAt(0.5, QColor(220, 210, 200, alpha // 2))
            smoke_gradient.setColorAt(1.0, QColor(190, 180, 170, 0))
            
            painter.setBrush(QBrush(smoke_gradient))
            painter.drawEllipse(QPointF(particle.x, particle.y), particle.size, particle.size)
    
    def _draw_locomotive(self, painter: QPainter, x: float, y: float) -> None:
        self._draw_cab(painter, x, y)
        self._draw_tender(painter, x, y)
        self._draw_boiler(painter, x, y)
        self._draw_chimney_and_top(painter, x, y)
        self._draw_wheel_assembly(painter, x, y)
        self._draw_mechanisms(painter, x, y)
        self._draw_details(painter, x, y)
    
    def _draw_rails(self, painter: QPainter, width: float, y: float) -> None:
        for x in range(25, int(width), TrainGeometry.SLEEPER_SPACING):
            self._draw_sleeper(painter, x, y)
        for offset in (-14, 14):
            rail_y = y + offset
            gradient = QLinearGradient(0, rail_y - 3.5, 0, rail_y + 3.5)
            gradient.setColorAt(0, Colors.FE_DARK)
            gradient.setColorAt(0.15, Colors.FE_MID)
            gradient.setColorAt(0.85, Colors.FE_MID)
            gradient.setColorAt(1, Colors.FE_DARK)
            painter.setPen(QPen(QBrush(gradient), TrainGeometry.RAIL_THICKNESS))
            painter.drawLine(QPointF(10, rail_y), QPointF(width - 10, rail_y))
            painter.setPen(QPen(Colors.FE_LIGHT, 1.8))
            painter.drawLine(QPointF(10, rail_y - 3), QPointF(width - 10, rail_y - 3))
            painter.setPen(QPen(Colors.FE_BASE, 1.4))
            for side_y in (rail_y - 2.5, rail_y + 2.5):
                painter.drawLine(QPointF(10, side_y), QPointF(width - 10, side_y))
    
    def _draw_sleeper(self, painter: QPainter, x: float, y: float) -> None:
        gradient = QLinearGradient(x - 20, y - 8, x + 20, y + 8)
        gradient.setColorAt(0, QColor("#3a1808"))
        gradient.setColorAt(0.3, QColor("#5a3418"))
        gradient.setColorAt(0.7, QColor("#4a2810"))
        gradient.setColorAt(1, QColor("#2a1008"))
        painter.setBrush(QBrush(gradient))
        painter.setPen(QPen(QColor("#1a0808"), 1))
        painter.drawRoundedRect(QRectF(x - 20, y - 8, TrainGeometry.SLEEPER_WIDTH, TrainGeometry.SLEEPER_HEIGHT), 3, 3)
        painter.setPen(QPen(QColor("#2a1408"), 0.7))
        for i in range(4):
            nail_x = x - 16 + i * 11
            painter.drawLine(QPointF(nail_x, y - 6), QPointF(nail_x, y + 6))
        for offset in (-12, 12):
            self._draw_rail_bolt(painter, x + offset, y)
    
    def _draw_rail_bolt(self, painter: QPainter, x: float, y: float) -> None:
        gradient = QRadialGradient(QPointF(x, y), 2.8)
        gradient.setColorAt(0, Colors.BR_LIGHT)
        gradient.setColorAt(0.7, Colors.BR_BASE)
        gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(x, y), 2.6, 2.6)
        painter.setPen(QPen(Colors.BR_DARK, 1.2))
        painter.drawLine(QPointF(x - 2, y), QPointF(x + 2, y))
    
    def _draw_cab(self, painter: QPainter, x: float, y: float) -> None:
        cx, cw, ch = x, TrainGeometry.CAB_WIDTH, TrainGeometry.CAB_HEIGHT
        cab_rect = QRectF(cx, y, cw, ch)
        cab_gradient = QLinearGradient(cab_rect.topLeft(), cab_rect.topRight())
        cab_gradient.setColorAt(0, Colors.BR_DARK)
        cab_gradient.setColorAt(0.25, Colors.BR_MID)
        cab_gradient.setColorAt(0.75, Colors.BR_MID)
        cab_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(cab_gradient))
        painter.setPen(QPen(Colors.BR_SHADOW, 3))
        painter.drawRect(cab_rect)
        painter.setPen(QPen(Colors.BR_BASE, 2.2))
        for vx in [cx + 15, cx + 30, cx + 45]:
            painter.drawLine(QPointF(vx, y + 6), QPointF(vx, y + ch - 6))
        roof_path = QPainterPath()
        roof_path.moveTo(cx - 4, y)
        roof_path.lineTo(cx, y - 8)
        roof_path.lineTo(cx + cw, y - 8)
        roof_path.lineTo(cx + cw + 4, y)
        roof_path.closeSubpath()
        roof_gradient = QLinearGradient(cx, y - 8, cx + cw, y - 8)
        roof_gradient.setColorAt(0, Colors.BR_DARK)
        roof_gradient.setColorAt(0.5, Colors.BR_BASE)
        roof_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(roof_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.2))
        painter.drawPath(roof_path)
        painter.setPen(Qt.PenStyle.NoPen)
        for rx in range(int(cx + 10), int(cx + cw - 10), 9):
            riv_gradient = QRadialGradient(QPointF(rx, y - 4), 2.2)
            riv_gradient.setColorAt(0, Colors.BR_SHINE)
            riv_gradient.setColorAt(0.6, Colors.BR_BASE)
            riv_gradient.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(riv_gradient))
            painter.drawEllipse(QPointF(rx, y - 4), 2, 2)
        window_gradient = QLinearGradient(0, y + 12, 0, y + 40)
        window_gradient.setColorAt(0, QColor(150, 190, 230, 140))
        window_gradient.setColorAt(0.5, QColor(110, 150, 190, 160))
        window_gradient.setColorAt(1, QColor(90, 130, 170, 180))
        painter.setBrush(QBrush(window_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        for wx in [cx + 8, cx + 32]:
            for wy in [y + 12, y + 42]:
                painter.drawRect(QRectF(wx, wy, 20, 25))
        painter.setPen(QPen(Colors.BR_MID, 1.4))
        for wx in [cx + 18, cx + 42]:
            for wy in [y + 24, y + 54]:
                painter.drawLine(QPointF(wx, wy - 12), QPointF(wx, wy + 13))
                painter.drawLine(QPointF(wx - 10, wy), QPointF(wx + 10, wy))
        door_rect = QRectF(cx + 10, y + 70, 18, ch - 70)
        door_gradient = QLinearGradient(door_rect.topLeft(), door_rect.bottomLeft())
        door_gradient.setColorAt(0, Colors.BR_MID)
        door_gradient.setColorAt(0.5, Colors.BR_DARK)
        door_gradient.setColorAt(1, Colors.BR_SHADOW)
        painter.setBrush(QBrush(door_gradient))
        painter.setPen(QPen(Colors.BR_SHADOW, 2))
        painter.drawRect(door_rect)
        handle_gradient = QRadialGradient(QPointF(cx + 26, y + 80), 3)
        handle_gradient.setColorAt(0, Colors.BR_SHINE)
        handle_gradient.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(handle_gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx + 26, y + 80), 2.6, 2.6)
        painter.setPen(QPen(Colors.FE_BASE, 3.5))
        for sy in [y + ch - 10, y + ch - 20, y + ch - 30]:
            painter.drawLine(QPointF(cx, sy), QPointF(cx + 12, sy))
            h_gradient = QRadialGradient(QPointF(cx + 6, sy), 1.8)
            h_gradient.setColorAt(0, Colors.FE_LIGHT)
            h_gradient.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(h_gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(cx + 6, sy), 1.6, 1.6)
        painter.setPen(QPen(Colors.FE_BASE, 3.5))
        painter.setPen(QPen(Colors.BR_BASE, 2.8))
        painter.drawLine(QPointF(cx + cw, y + 40), QPointF(cx + cw, y + 70))
        painter.setFont(QFont("Georgia", 12, QFont.Weight.Bold))
        painter.setPen(QPen(Colors.BR_LIGHT))
        painter.drawText(QRectF(cx + 34, y + 70, 24, 16), Qt.AlignmentFlag.AlignCenter, "427")
    
    def _draw_tender(self, painter: QPainter, x: float, y: float) -> None:
        cx = x + TrainGeometry.CAB_WIDTH
        tw, th = TrainGeometry.TENDER_WIDTH, TrainGeometry.CAB_HEIGHT
        tender_rect = QRectF(cx, y + 6, tw, th - 6)
        tender_gradient = QLinearGradient(tender_rect.topLeft(), tender_rect.bottomLeft())
        tender_gradient.setColorAt(0, Colors.BR_BASE)
        tender_gradient.setColorAt(0.35, Colors.BR_MID)
        tender_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(tender_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.8))
        painter.drawRoundedRect(tender_rect, 11, 11)
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(7):
            for j in range(12):
                rivx = cx + 8 + j * 4
                rivy = y + 14 + i * 11
                riv_gradient = QRadialGradient(QPointF(rivx, rivy), 2.2)
                riv_gradient.setColorAt(0, Colors.BR_SHINE)
                riv_gradient.setColorAt(0.6, Colors.BR_BASE)
                riv_gradient.setColorAt(1, Colors.BR_DARK)
                painter.setBrush(QBrush(riv_gradient))
                painter.drawEllipse(QPointF(rivx, rivy), 1.8, 1.8)
        
        fire_rect = QRectF(cx + 12, y + 38, 30, 26)
        r = 255
        g = int(260 * self._fire)
        b = 150
        fire_gradient = QRadialGradient(fire_rect.center(), 20)
        fire_gradient.setColorAt(0, QColor(r, min(g, 255), b, 220))
        fire_gradient.setColorAt(0.5, QColor(255, int(190 * self._fire), 80, 200))
        fire_gradient.setColorAt(1, QColor(240, 90, 50, 180))
        painter.setBrush(QBrush(fire_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.2))
        painter.drawRoundedRect(fire_rect, 8, 8)
        
        painter.setPen(QPen(QColor(255, 100, 0, 150), 1.5))
        for i in range(4):
            gx = fire_rect.left() + 6 + i * 6
            painter.drawLine(QPointF(gx, fire_rect.top() + 4), QPointF(gx, fire_rect.bottom() - 4))
            gy = fire_rect.top() + 8 + i * 6
            painter.drawLine(QPointF(fire_rect.left() + 4, gy), QPointF(fire_rect.right() - 4, gy))
        
        handle_gradient = QRadialGradient(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3.5)
        handle_gradient.setColorAt(0, Colors.BR_SHINE)
        handle_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(handle_gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(fire_rect.right() - 6, fire_rect.center().y()), 3, 3)
        
        ash_rect = QRectF(cx + 10, y + th - 18, 28, 12)
        ash_gradient = QLinearGradient(ash_rect.topLeft(), ash_rect.bottomLeft())
        ash_gradient.setColorAt(0, Colors.FE_MID)
        ash_gradient.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(ash_gradient))
        painter.setPen(QPen(Colors.FE_DARK, 1.8))
        painter.drawRect(ash_rect)
    
    def _draw_boiler(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        bw, bh = TrainGeometry.BOILER_WIDTH, TrainGeometry.BOILER_HEIGHT
        boiler_rect = QRectF(bx, y + 24, bw, bh)
        boiler_gradient = QLinearGradient(boiler_rect.topLeft(), boiler_rect.bottomLeft())
        boiler_gradient.setColorAt(0, Colors.CU_LIGHT)
        boiler_gradient.setColorAt(0.12, Colors.CU_BASE)
        boiler_gradient.setColorAt(0.88, Colors.CU_MID)
        boiler_gradient.setColorAt(1, Colors.CU_DARK)
        painter.setBrush(QBrush(boiler_gradient))
        painter.setPen(QPen(Colors.CU_DARK, 3.5))
        painter.drawRoundedRect(boiler_rect, 28, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        for row in range(5):
            row_y = y + 30 + row * 11
            for col in range(14):
                rivx = bx + 9 + col * 9
                riv_gradient = QRadialGradient(QPointF(rivx, row_y), 3)
                riv_gradient.setColorAt(0, Colors.BR_SHINE)
                riv_gradient.setColorAt(0.5, Colors.BR_BASE)
                riv_gradient.setColorAt(1, Colors.BR_DARK)
                painter.setBrush(QBrush(riv_gradient))
                painter.drawEllipse(QPointF(rivx, row_y), 2.8, 2.8)
        painter.setPen(QPen(Colors.BR_MID, 4.5))
        for ratio in [0.08, 0.25, 0.5, 0.75, 0.92]:
            band_x = bx + bw * ratio
            painter.drawLine(QPointF(band_x, y + 26), QPointF(band_x, y + 78))
        back_cap_rect = QRectF(bx - 4, y + 26, 7, bh - 2)
        back_cap_gradient = QRadialGradient(back_cap_rect.center(), bh / 2)
        back_cap_gradient.setColorAt(0, Colors.CU_BASE)
        back_cap_gradient.setColorAt(0.7, Colors.CU_MID)
        back_cap_gradient.setColorAt(1, Colors.CU_DARK)
        painter.setBrush(QBrush(back_cap_gradient))
        painter.setPen(QPen(Colors.CU_DARK, 2.2))
        painter.drawRoundedRect(back_cap_rect, 3.5, 14)
        front_cap_path = QPainterPath()
        front_cap_path.moveTo(bx + bw, y + 28)
        front_cap_path.lineTo(bx + bw + 10, y + 35)
        front_cap_path.lineTo(bx + bw + 10, y + 70)
        front_cap_path.lineTo(bx + bw, y + 77)
        front_cap_path.closeSubpath()
        front_cap_gradient = QLinearGradient(bx + bw, y + 35, bx + bw + 10, y + 70)
        front_cap_gradient.setColorAt(0, Colors.CU_LIGHT)
        front_cap_gradient.setColorAt(0.5, Colors.CU_BASE)
        front_cap_gradient.setColorAt(1, Colors.CU_DARK)
        painter.setBrush(QBrush(front_cap_gradient))
        painter.setPen(QPen(Colors.CU_DARK, 2.5))
        painter.drawPath(front_cap_path)
    
    def _draw_chimney_and_top(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        dm_rect = QRectF(bx + 40, y + 2, 38, 26)
        dm_gradient = QRadialGradient(dm_rect.center() - QPointF(8, 8), 24)
        dm_gradient.setColorAt(0, Colors.BR_SHINE)
        dm_gradient.setColorAt(0.35, Colors.BR_BASE)
        dm_gradient.setColorAt(0.8, Colors.BR_MID)
        dm_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(dm_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.5))
        painter.drawEllipse(dm_rect)
        painter.setPen(QPen(Colors.BR_MID, 2.5))
        for ring_y in [y + 9, y + 18]:
            painter.drawEllipse(QRectF(dm_rect.left() + 4, ring_y, dm_rect.width() - 8, 9))
        vr_rect = QRectF(dm_rect.center().x() - 6, y - 3, 12, 7)
        vr_gradient = QLinearGradient(vr_rect.topLeft(), vr_rect.bottomLeft())
        vr_gradient.setColorAt(0, Colors.BR_BASE)
        vr_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(vr_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawRect(vr_rect)
        painter.drawRect(QRectF(vr_rect.center().x() - 1.5, y - 8, 3, 7))
        sb_rect = QRectF(bx + 88, y + 6, 26, 21)
        sb_gradient = QRadialGradient(sb_rect.center() - QPointF(6, 6), 16)
        sb_gradient.setColorAt(0, Colors.BR_LIGHT)
        sb_gradient.setColorAt(0.5, Colors.BR_BASE)
        sb_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(sb_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2))
        painter.drawEllipse(sb_rect)
        cap_rect = QRectF(sb_rect.center().x() - 7, y + 4, 14, 5)
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.drawRect(cap_rect)
        chx = bx + TrainGeometry.BOILER_WIDTH
        chimney_path = QPainterPath()
        chimney_path.moveTo(chx, y + 24)
        chimney_path.lineTo(chx - 10, y - 18)
        chimney_path.lineTo(chx + 2, y - 18)
        chimney_path.lineTo(chx + 14, y + 24)
        chimney_path.closeSubpath()
        chimney_gradient = QLinearGradient(chx - 10, y, chx + 14, y)
        chimney_gradient.setColorAt(0, Colors.BR_DARK)
        chimney_gradient.setColorAt(0.18, Colors.BR_BASE)
        chimney_gradient.setColorAt(0.82, Colors.BR_BASE)
        chimney_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(chimney_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.8))
        painter.drawPath(chimney_path)
        painter.setPen(QPen(Colors.BR_MID, 2.8))
        for ring_y in [y + 6, y - 6]:
            painter.drawLine(QPointF(chx - 8, ring_y), QPointF(chx + 12, ring_y))
        spark_rect = QRectF(chx - 15, y - 28, 20, 16)
        spark_gradient = QRadialGradient(spark_rect.center(), 14)
        spark_gradient.setColorAt(0, Colors.BR_LIGHT)
        spark_gradient.setColorAt(0.5, Colors.BR_BASE)
        spark_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(spark_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.5))
        painter.drawEllipse(spark_rect)
        painter.setPen(QPen(Colors.BR_DARK, 1.2))
        for i in range(6):
            sx = spark_rect.left() + 3 + i * 3
            painter.drawLine(QPointF(sx, spark_rect.top() + 3), QPointF(sx, spark_rect.bottom() - 3))
        for i in range(5):
            sy = spark_rect.top() + 4 + i * 3
            painter.drawLine(QPointF(spark_rect.left() + 3, sy), QPointF(spark_rect.right() - 3, sy))
        top_path = QPainterPath()
        top_path.moveTo(spark_rect.left() + 2, spark_rect.top())
        top_path.lineTo(spark_rect.center().x(), spark_rect.top() - 6)
        top_path.lineTo(spark_rect.right() - 2, spark_rect.top())
        top_path.closeSubpath()
        painter.setBrush(QBrush(Colors.BR_BASE))
        painter.drawPath(top_path)
        bell_x, bell_y = bx + 30, y + 12
        bell_path = QPainterPath()
        bell_path.moveTo(bell_x - 6, bell_y + 8)
        bell_path.quadTo(bell_x - 8, bell_y + 3, bell_x, bell_y - 6)
        bell_path.quadTo(bell_x + 8, bell_y + 3, bell_x + 6, bell_y + 8)
        bell_path.closeSubpath()
        bell_gradient = QLinearGradient(bell_x - 6, bell_y - 6, bell_x + 6, bell_y + 8)
        bell_gradient.setColorAt(0, Colors.BR_SHINE)
        bell_gradient.setColorAt(0.5, Colors.BR_BASE)
        bell_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(bell_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawPath(bell_path)
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.drawEllipse(QPointF(bell_x, bell_y + 6), 2.5, 2.5)
        wx = dm_rect.right() - 10
        painter.setBrush(QBrush(Colors.BR_BASE))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawRect(QRectF(wx, y - 12, 6, 14))
        whistle_gradient = QRadialGradient(QPointF(wx + 3, y - 12), 4)
        whistle_gradient.setColorAt(0, Colors.BR_SHINE)
        whistle_gradient.setColorAt(1, Colors.BR_BASE)
        painter.setBrush(QBrush(whistle_gradient))
        painter.drawEllipse(QPointF(wx + 3, y - 12), 3.5, 3.5)
        self._draw_headlamp(painter, chx, y)
    
    def _draw_headlamp(self, painter: QPainter, chx: float, y: float) -> None:
        lx, ly = chx + 22, y + 44
        lamp_path = QPainterPath()
        lamp_path.moveTo(lx - 10, ly)
        lamp_path.lineTo(lx - 6, ly - 10)
        lamp_path.lineTo(lx + 6, ly - 10)
        lamp_path.lineTo(lx + 10, ly)
        lamp_path.closeSubpath()
        lamp_gradient = QRadialGradient(QPointF(lx, ly - 5), 12)
        lamp_gradient.setColorAt(0, Colors.BR_SHINE)
        lamp_gradient.setColorAt(0.6, Colors.BR_BASE)
        lamp_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(lamp_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 2.5))
        painter.drawPath(lamp_path)
        lamp_glass = QRectF(lx - 7, ly - 9, 14, 8)
        if self._headlamp.intensity > 0.01:
            intensity = self._headlamp.intensity
            light_color = self._headlamp.color
            inner_gradient = QRadialGradient(lamp_glass.center(), 5)
            inner_gradient.setColorAt(0, QColor(255, 255, 255, int(255 * intensity)))
            inner_gradient.setColorAt(1, QColor(light_color.red(), light_color.green(), light_color.blue(), int(200 * intensity)))
            painter.setBrush(QBrush(inner_gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(lamp_glass.center(), 5, 5)
            mid_gradient = QRadialGradient(lamp_glass.center(), 8)
            mid_gradient.setColorAt(0, QColor(light_color.red(), light_color.green(), light_color.blue(), 0))
            mid_gradient.setColorAt(0.5, QColor(light_color.red(), light_color.green(), light_color.blue(), int(150 * intensity)))
            mid_gradient.setColorAt(1, QColor(light_color.red(), light_color.green(), light_color.blue(), int(80 * intensity)))
            painter.setBrush(QBrush(mid_gradient))
            painter.drawEllipse(lamp_glass.center(), 8, 8)
            painter.setBrush(QBrush(QColor(210, 230, 250, 110)))
            painter.setPen(QPen(Colors.BR_MID, 1.8))
            painter.drawEllipse(lamp_glass)
            if self._headlamp.intensity > 0.3:
                glare_x = lx - 3
                glare_y = ly - 6
                glare_gradient = QRadialGradient(QPointF(glare_x, glare_y), 3)
                glare_gradient.setColorAt(0, QColor(255, 255, 255, int(180 * self._headlamp.intensity)))
                glare_gradient.setColorAt(1, QColor(255, 255, 255, 0))
                painter.setBrush(QBrush(glare_gradient))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(glare_x, glare_y), 3, 3)
        painter.setBrush(QBrush(Colors.BR_MID))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(QRectF(lx - 2.5, ly, 5, 10))
    
    def _draw_wheel_assembly(self, painter: QPainter, x: float, y: float) -> None:
        wheel_y = y + TrainGeometry.WHEEL_Y_OFFSET
        wheel_radius = TrainGeometry.WHEEL_RADIUS
        for idx, wheel_offset in enumerate(TrainGeometry.WHEEL_POSITIONS):
            self._draw_wheel(painter, x + wheel_offset, wheel_y, wheel_radius, idx)
        self._draw_wheel_rods(painter, x, wheel_y)
    
    def _draw_wheel(self, painter: QPainter, x: float, y: float, radius: float, index: int) -> None:
        center = QPointF(x, y)
        outer_gradient = QRadialGradient(center - QPointF(6, 6), radius * 1.5)
        outer_gradient.setColorAt(0, Colors.FE_BASE)
        outer_gradient.setColorAt(0.55, Colors.FE_DARK)
        outer_gradient.setColorAt(0.78, Colors.FE_BASE)
        outer_gradient.setColorAt(1, Colors.FE_SHADOW)
        painter.setBrush(QBrush(outer_gradient))
        painter.setPen(QPen(Colors.FE_SHADOW, 3.5))
        painter.drawEllipse(center, radius, radius)
        mid_gradient = QRadialGradient(center, radius * 0.88)
        mid_gradient.setColorAt(0, Colors.FE_MID)
        mid_gradient.setColorAt(0.68, Colors.FE_DARK)
        mid_gradient.setColorAt(1, Colors.FE_SHADOW)
        painter.setBrush(QBrush(mid_gradient))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawEllipse(center, radius * 0.88, radius * 0.88)
        painter.setPen(QPen(Colors.BR_BASE, 4))
        for spoke in range(ANIMATION_CONFIG.WHEEL_SPOKES):
            angle = math.radians(self._wheel_angle + spoke * 30)
            r_in, r_out = 9, radius - 6
            x1 = x + r_in * math.cos(angle)
            y1 = y + r_in * math.sin(angle)
            x2 = x + r_out * math.cos(angle)
            y2 = y + r_out * math.sin(angle)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            spoke_gradient = QRadialGradient(QPointF(x2, y2), 2.8)
            spoke_gradient.setColorAt(0, Colors.BR_LIGHT)
            spoke_gradient.setColorAt(1, Colors.BR_MID)
            painter.setBrush(QBrush(spoke_gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(x2, y2), 2.5, 2.5)
        painter.setPen(QPen(Colors.BR_BASE, 4))
        if index in [1, 2]:
            w_ang = math.radians(self._wheel_angle + 180)
            w_dist = radius * 0.7
            cwx = x + w_dist * math.cos(w_ang)
            cwy = y + w_dist * math.sin(w_ang)
            counter_gradient = QRadialGradient(QPointF(cwx, cwy), 7.5)
            counter_gradient.setColorAt(0, Colors.FE_LIGHT)
            counter_gradient.setColorAt(0.5, Colors.FE_BASE)
            counter_gradient.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(counter_gradient))
            painter.setPen(QPen(Colors.FE_DARK, 1.8))
            painter.drawEllipse(QPointF(cwx, cwy), 7.5, 7.5)
        hub_gradient = QRadialGradient(center, 9)
        hub_gradient.setColorAt(0, Colors.BR_SHINE)
        hub_gradient.setColorAt(0.4, Colors.BR_BASE)
        hub_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(hub_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawEllipse(center, 8.5, 8.5)
        hub_inner = QRadialGradient(center, 4.5)
        hub_inner.setColorAt(0, Colors.BR_SHINE)
        hub_inner.setColorAt(1, Colors.BR_MID)
        painter.setBrush(QBrush(hub_inner))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(center, 4.5, 4.5)
        painter.drawEllipse(center, 2.2, 2.2)
    
    def _draw_wheel_rods(self, painter: QPainter, x: float, y: float) -> None:
        painter.setPen(QPen(Colors.FE_BASE, 6))
        for i in [1, 2, 3]:
            x1 = x + TrainGeometry.WHEEL_POSITIONS[i - 1]
            x2 = x + TrainGeometry.WHEEL_POSITIONS[i]
            painter.drawLine(QPointF(x1, y), QPointF(x2, y))
            joint_gradient = QRadialGradient(QPointF(x1, y), 5.5)
            joint_gradient.setColorAt(0, Colors.FE_LIGHT)
            joint_gradient.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(joint_gradient))
            painter.setPen(QPen(Colors.FE_DARK, 1.8))
            painter.drawEllipse(QPointF(x1, y), 5, 5)
    
    def _draw_mechanisms(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        cyl_x, cyl_y = bx + 58, y + 68
        cyl_rect = QRectF(cyl_x, cyl_y, 45, 16)
        cyl_gradient = QLinearGradient(cyl_rect.topLeft(), cyl_rect.bottomLeft())
        cyl_gradient.setColorAt(0, Colors.FE_LIGHT)
        cyl_gradient.setColorAt(0.38, Colors.FE_BASE)
        cyl_gradient.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(cyl_gradient))
        painter.setPen(QPen(Colors.FE_DARK, 2.5))
        painter.drawRoundedRect(cyl_rect, 8, 8)
        painter.setPen(Qt.PenStyle.NoPen)
        for bolt_x in [cyl_x + 12, cyl_x + 33]:
            for bolt_y in [cyl_y + 4, cyl_y + 12]:
                bolt_gradient = QRadialGradient(QPointF(bolt_x, bolt_y), 2.5)
                bolt_gradient.setColorAt(0, Colors.FE_LIGHT)
                bolt_gradient.setColorAt(1, Colors.FE_DARK)
                painter.setBrush(QBrush(bolt_gradient))
                painter.drawEllipse(QPointF(bolt_x, bolt_y), 2.2, 2.2)
        piston_x = cyl_x + 45 + self._piston
        painter.setPen(QPen(Colors.FE_BASE, 4))
        painter.drawLine(QPointF(piston_x, cyl_y + 8), QPointF(piston_x + 18, cyl_y + 8))
        piston_head_gradient = QRadialGradient(QPointF(piston_x + 18, cyl_y + 8), 6)
        piston_head_gradient.setColorAt(0, Colors.FE_LIGHT)
        piston_head_gradient.setColorAt(0.6, Colors.FE_BASE)
        piston_head_gradient.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(piston_head_gradient))
        painter.setPen(QPen(Colors.FE_DARK, 1.8))
        painter.drawEllipse(QPointF(piston_x + 18, cyl_y + 8), 5.5, 5.5)
        valve_box_rect = QRectF(cyl_x + 18, cyl_y - 12, 18, 12)
        valve_box_gradient = QLinearGradient(valve_box_rect.topLeft(), valve_box_rect.bottomLeft())
        valve_box_gradient.setColorAt(0, Colors.BR_BASE)
        valve_box_gradient.setColorAt(1, Colors.BR_DARK)
        painter.setBrush(QBrush(valve_box_gradient))
        painter.setPen(QPen(Colors.BR_DARK, 1.8))
        painter.drawRect(valve_box_rect)
        valve_x = valve_box_rect.center().x() + self._valve
        painter.setPen(QPen(Colors.BR_MID, 2.5))
        painter.drawLine(QPointF(valve_x, valve_box_rect.top()),
                        QPointF(valve_x, valve_box_rect.top() - 8))
    
    def _draw_details(self, painter: QPainter, x: float, y: float) -> None:
        bx = x + TrainGeometry.BOILER_X_OFFSET
        chx = bx + TrainGeometry.BOILER_WIDTH
        catch_x = chx + 30
        catch_path = QPainterPath()
        catch_path.moveTo(catch_x, y + 88)
        catch_path.lineTo(catch_x + 22, y + 65)
        catch_path.lineTo(catch_x + 26, y + 65)
        catch_path.lineTo(catch_x + 34, y + 88)
        catch_path.closeSubpath()
        catch_gradient = QLinearGradient(catch_x, y + 65, catch_x + 34, y + 88)
        catch_gradient.setColorAt(0, Colors.FE_LIGHT)
        catch_gradient.setColorAt(0.5, Colors.FE_BASE)
        catch_gradient.setColorAt(1, Colors.FE_DARK)
        painter.setBrush(QBrush(catch_gradient))
        painter.setPen(QPen(Colors.FE_DARK, 3))
        painter.drawPath(catch_path)
        painter.setPen(QPen(Colors.FE_DARK, 2))
        for i in range(6):
            bar_x = catch_x + 8 + i * 5
            painter.drawLine(QPointF(bar_x, y + 70), QPointF(bar_x + 3.5, y + 86))
        painter.setPen(QPen(Colors.FE_BASE, 3.5))
        painter.drawLine(QPointF(catch_x + 3, y + 86), QPointF(catch_x + 31, y + 86))
        buff_y = y + 54
        for offset in [0, 21]:
            buff_pt = QPointF(catch_x + 34, buff_y + offset)
            buffer_gradient = QRadialGradient(buff_pt - QPointF(4, 4), 11)
            buffer_gradient.setColorAt(0, Colors.FE_LIGHT)
            buffer_gradient.setColorAt(0.5, Colors.FE_BASE)
            buffer_gradient.setColorAt(1, Colors.FE_DARK)
            painter.setBrush(QBrush(buffer_gradient))
            painter.setPen(QPen(Colors.FE_DARK, 2.5))
            painter.drawEllipse(buff_pt, 9.5, 9.5)
            painter.setPen(QPen(Colors.FE_BASE, 4))
            painter.drawLine(QPointF(catch_x + 25, buff_pt.y()),
                            QPointF(catch_x + 25, buff_pt.y()))
        coup_x, coup_y = catch_x + 31, y + 78
        coup_path = QPainterPath()
        coup_path.moveTo(coup_x, coup_y - 4)
        coup_path.lineTo(coup_x + 7, coup_y - 4)
        coup_path.lineTo(coup_x + 11, coup_y)
        coup_path.lineTo(coup_x + 7, coup_y + 4)
        coup_path.lineTo(coup_x, coup_y + 4)
        coup_path.closeSubpath()
        painter.setBrush(QBrush(Colors.FE_DARK))
        painter.setPen(QPen(Colors.FE_SHADOW, 2.5))
        painter.drawPath(coup_path)
        painter.setBrush(QBrush(Colors.BG_DEEP))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(coup_x + 6, coup_y), 2.5, 2.5)
        painter.setPen(QPen(Colors.CU_BASE, 3.5))
        for pipe_x in [bx + 35, bx + 95]:
            painter.drawLine(QPointF(pipe_x, y + 80), QPointF(pipe_x, y + 92))
            drip_gradient = QRadialGradient(QPointF(pipe_x, y + 92), 3.5)
            drip_gradient.setColorAt(0, Colors.CU_LIGHT)
            drip_gradient.setColorAt(1, Colors.CU_DARK)
            painter.setBrush(QBrush(drip_gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(pipe_x, y + 92), 3, 3)
        painter.setPen(QPen(Colors.CU_BASE, 3.5))
        for valve_x in [bx + 24, bx + 48, bx + 72, bx + 96, bx + 115]:
            valve_gradient = QRadialGradient(QPointF(valve_x, y + 52), 4.5)
            valve_gradient.setColorAt(0, Colors.BR_LIGHT)
            valve_gradient.setColorAt(0.6, Colors.BR_BASE)
            valve_gradient.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(valve_gradient))
            painter.setPen(QPen(Colors.BR_DARK, 1.5))
            painter.drawEllipse(QPointF(valve_x, y + 52), 4.2, 4.2)
            painter.setPen(QPen(Colors.BR_MID, 2.5))
            painter.drawLine(QPointF(valve_x, y + 52), QPointF(valve_x, y + 45))
            painter.setBrush(QBrush(Colors.BR_BASE))
            painter.drawEllipse(QPointF(valve_x, y + 45), 3, 3)
        for gauge_x in [bx + 60, bx + 105]:
            gauge_outer = QRadialGradient(QPointF(gauge_x, y + 38), 9)
            gauge_outer.setColorAt(0, Colors.BR_SHINE)
            gauge_outer.setColorAt(0.5, Colors.BR_BASE)
            gauge_outer.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(gauge_outer))
            painter.setPen(QPen(Colors.BR_DARK, 1.8))
            painter.drawEllipse(QPointF(gauge_x, y + 38), 8, 8)
            painter.setBrush(QBrush(QColor("#f0e8d0")))
            painter.drawEllipse(QPointF(gauge_x, y + 38), 6.5, 6.5)
            needle_angle = math.radians(self._value * 2 + 180)
            needle_len = 5
            painter.setPen(QPen(QColor("#e03020"), 1.5))
            painter.drawLine(
                QPointF(gauge_x, y + 38),
                QPointF(gauge_x + needle_len * math.cos(needle_angle),
                       y + 38 + needle_len * math.sin(needle_angle))
            )
        for inj_x in [bx + 42, bx + 82]:
            inj_rect = QRectF(inj_x, y + 58, 10, 14)
            inj_gradient = QLinearGradient(inj_rect.topLeft(), inj_rect.bottomLeft())
            inj_gradient.setColorAt(0, Colors.BR_BASE)
            inj_gradient.setColorAt(1, Colors.BR_DARK)
            painter.setBrush(QBrush(inj_gradient))
            painter.setPen(QPen(Colors.BR_DARK, 1.5))
            painter.drawRect(inj_rect)
            painter.setPen(QPen(Colors.CU_BASE, 2.5))
            painter.drawLine(QPointF(inj_x + 5, y + 72), QPointF(inj_x + 5, y + 82))
        painter.setPen(QPen(Colors.BR_BASE, 3))
        for hand_x in [bx + 18, bx + 65, bx + 110]:
            painter.drawLine(QPointF(hand_x, y + 38), QPointF(hand_x, y + 66))
        painter.setPen(QPen(Colors.FE_BASE, 2.5))
        for brack_x in [bx + 12, bx + 60, bx + 105]:
            bracket_path = QPainterPath()
            bracket_path.moveTo(brack_x, y + 80)
            bracket_path.lineTo(brack_x, y + 72)
            bracket_path.lineTo(brack_x + 8, y + 80)
            bracket_path.closeSubpath()
            painter.fillPath(bracket_path, QBrush(Colors.FE_MID))
            painter.drawPath(bracket_path)
    
    # -------------------------------------------------------------------------
    # СОБЫТИЯ
    # -------------------------------------------------------------------------
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._calculate_target_position()
        # При изменении размера сразу устанавливаем позицию, чтобы избежать рывка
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
    window.setWindowTitle("🚂 Steam Locomotive v12.2 — равномерное движение, 60 FPS")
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
