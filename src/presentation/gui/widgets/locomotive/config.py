# -*- coding: utf-8 -*-
"""
Конфигурация, геометрия и цветовая палитра стимпанк-паровоза.
Слой: presentation.gui.widgets.locomotive (не имеет внутренних зависимостей).
"""
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import List, Tuple

from PyQt6.QtGui import QColor


class TrainState(IntEnum):
    """Состояния паровоза."""
    COLD = 0
    RUNNING = 1
    COMPLETE = 2
    PAUSED = 3
    STOPPING = 4


class ProgressDirection(IntEnum):
    """Направление движения паровоза."""
    LEFT_TO_RIGHT = 0
    RIGHT_TO_LEFT = 1


class LightIntensity(IntEnum):
    """Уровни яркости прожектора."""
    OFF = 0
    DIM = 1
    MEDIUM = 2
    BRIGHT = 3
    MAXIMUM = 4


class EasingType(Enum):
    """Типы кривых сглаживания движения."""
    LINEAR = "linear"
    EASE_IN = "easeIn"
    EASE_OUT = "easeOut"
    EASE_IN_OUT = "easeInOut"


class TrainGeometry:
    """Единая выверенная геометрия паровоза в логических координатах."""
    BASE_HEIGHT = 220

    # Кабина машиниста
    CAB_WIDTH = 60
    CAB_HEIGHT = 85

    # Тендер / топка
    TENDER_WIDTH = 48
    TENDER_X_OFFSET = 60
    TENDER_Y_OFFSET = 6

    # Котёл
    BOILER_WIDTH = 125
    BOILER_HEIGHT = 56
    BOILER_X_OFFSET = 108
    BOILER_Y_OFFSET = 24

    # Труба balloon-stack (согласовано с центром трубы = bx + bw + 4)
    CHIMNEY_X_OFFSET = BOILER_X_OFFSET + BOILER_WIDTH + 4  # 237
    CHIMNEY_Y_OFFSET = 56
    SMOKE_EMIT_X_OFFSET = 0
    SMOKE_EMIT_Y_OFFSET = -23  # Верхнее устье раструба трубы

    # Передняя часть / путеочиститель
    FRONT_X_OFFSET = CHIMNEY_X_OFFSET + 30  # 267

    # Фонарь-прожектор (центр фонаря = chx + 20 = 257, передняя линза = 263)
    HEADLAMP_X_OFFSET = CHIMNEY_X_OFFSET + 20  # 257
    HEADLAMP_Y_OFFSET = 44
    HEADLAMP_LENS_X_OFFSET = HEADLAMP_X_OFFSET + 6  # 263
    HEADLAMP_WIDTH = 14
    HEADLAMP_HEIGHT = 8
    LIGHT_BEAM_LENGTH = 200
    LIGHT_BEAM_WIDTH_START = 8
    LIGHT_BEAM_WIDTH_END = 80

    # Частицы
    DUST_PARTICLES_COUNT = 16
    DUST_PARTICLE_LIFETIME = 2.0
    DUST_MAX_PARTICLES = 32

    # Колёса и рельсы — выровнены по нижней касательной на головке рельса!
    WHEEL_Y_OFFSET = 95       # Базовая ось ведущих колёс (r=25 -> низ на y+120)
    WHEEL_RADIUS = 25
    WHEEL_POSITIONS: Tuple[float, ...] = (48, 105, 162, 224)
    WHEEL_RADII: Tuple[float, ...] = (20, 25, 25, 18)
    RAIL_Y_FROM_BOTTOM = 30
    TRAIN_Y_FROM_RAILS = -106  # rail_y + 14 (нижний рельс) == train_y + 120
    RAIL_TOUCH_Y_OFFSET = WHEEL_Y_OFFSET + WHEEL_RADIUS  # 120

    # Кривошипно-шатунный механизм и паровой цилиндр
    CRANK_RADIUS = 11.0
    CYLINDER_X_OFFSET = BOILER_X_OFFSET + 84  # 192: перед передним ведущим колесом
    CYLINDER_Y_OFFSET = 72
    CYLINDER_WIDTH = 36
    CYLINDER_HEIGHT = 16
    CYLINDER_STROKE = 11.0
    VALVE_X_OFFSET = BOILER_X_OFFSET + 110  # Предохранительный клапан
    WHISTLE_X_OFFSET = BOILER_X_OFFSET + 77  # Латунный свисток (dome_cx + dome_w/2 + 4)
    WHISTLE_Y_OFFSET = 10.0

    # Виджет и полотно
    MIN_WIDTH = 200
    FIXED_HEIGHT = 80
    TRAIN_LENGTH = 312  # Полная габаритная длина от ступенек кабины до сцепки/буферов
    START_X = 20.0
    SLEEPER_SPACING = 55
    SLEEPER_WIDTH = 40
    SLEEPER_HEIGHT = 16
    RAIL_SPACING = 28
    RAIL_THICKNESS = 7


@dataclass
class AnimationConfig:
    """Параметры физики, частиц, освещения и сглаживания."""
    TIMER_INTERVAL_MS: int = 16  # ~60 FPS для шелковисто-плавного хода (авто-сон в COLD)
    SMOOTHING_FACTOR: float = 0.18
    POSITION_EPSILON: float = 0.25
    WHEEL_SPEED: float = 8.0
    WHEEL_SPOKES: int = 12
    MAX_ACCEL_PROGRESS: float = 0.32  # Тяжёлый плавный разгон паровоза без рывков
    MAX_DECEL_PROGRESS: float = 0.55  # Мягкое торможение
    MAX_SPEED_PROGRESS: float = 0.24  # Спокойная крейсерская скорость скольжения по путям
    WHEEL_CRUISE_DEG_PER_SEC: float = 140.0  # Ровный ритмичный ход колёс в работе
    WHEEL_ACCEL_DEG_PER_SEC2: float = 210.0  # Плавный набор/сброс оборотов колёс
    THERMAL_WARMUP_RATE: float = 1.45   # Скорость розжига котла и фонаря
    THERMAL_COOLDOWN_RATE: float = 0.85  # Плавное остывание при выключении

    SMOKE_PARTICLES_PER_FRAME: int = 3
    SMOKE_DECAY_RATE: float = 0.45
    SMOKE_MIN_SIZE: float = 8.0
    SMOKE_MAX_SIZE: float = 38.0
    SMOKE_MAX_PARTICLES: int = 150
    SMOKE_SPREAD_ANGLE: float = 25.0
    SMOKE_WIND_VARIATION: float = 0.5
    SMOKE_COOLDOWN_AFTER_STOP: float = 2.0

    STEAM_MAX_PARTICLES: int = 96
    STEAM_DECAY_RATE: float = 1.15
    STEAM_MIN_SIZE: float = 4.5

    SPARK_MAX_PARTICLES: int = 64
    SPARK_DECAY_RATE: float = 1.85

    FIRE_MIN_INTENSITY: float = 0.72
    FIRE_MAX_INTENSITY: float = 1.0

    LIGHT_FLICKER_BASE: float = 0.92
    LIGHT_FLICKER_VARIATION: float = 0.14
    LIGHT_FLICKER_INTERVAL_MS: int = 90
    LIGHT_FLICKER_SPIKE_CHANCE: float = 0.08
    LIGHT_FLICKER_SPIKE_AMOUNT: float = 1.16
    LIGHT_COLOR_DIM: QColor = field(default_factory=lambda: QColor(255, 250, 200))
    LIGHT_COLOR_MEDIUM: QColor = field(default_factory=lambda: QColor(255, 245, 180))
    LIGHT_COLOR_BRIGHT: QColor = field(default_factory=lambda: QColor(255, 240, 150))
    LIGHT_COLOR_MAXIMUM: QColor = field(default_factory=lambda: QColor(255, 235, 120))
    LIGHT_INTENSITY_DIM: float = 0.55
    LIGHT_INTENSITY_MEDIUM: float = 0.80
    LIGHT_INTENSITY_BRIGHT: float = 1.00
    LIGHT_INTENSITY_MAXIMUM: float = 1.20
    LIGHT_THRESHOLD_DIM: int = 25
    LIGHT_THRESHOLD_MEDIUM: int = 75
    LIGHT_THRESHOLD_BRIGHT: int = 99
    LENS_FLARE_ENABLED: bool = True
    LENS_FLARE_COUNT: int = 5
    LENS_FLARE_MAX_SIZE: int = 20

    DUST_ENABLED: bool = True
    DUST_SPEED: float = 0.5
    DUST_SIZE_MIN: float = 1.0
    DUST_SIZE_MAX: float = 2.8

    INDETERMINATE_SPEED: float = 2.0
    INDETERMINATE_RANGE: int = 30
    REDUCED_MOTION: bool = False
    ANIMATION_ENABLED: bool = True
    HIGH_DPI_AWARE: bool = True
    EASING_TYPE: EasingType = EasingType.LINEAR
    ANIMATION_DURATION_MS: int = 500


ANIMATION_CONFIG = AnimationConfig()


class Colors:
    """Единая палитра материалов стимпанк-паровоза."""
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

    # Сталь / железо (колёса, механизмы, рельсы)
    FE_LIGHT  = QColor("#c8c8c8")
    FE_BASE   = QColor("#808080")
    FE_MID    = QColor("#585858")
    FE_DARK   = QColor("#303030")
    FE_SHADOW = QColor("#181818")

    # Красное дерево (махагон: корпус, котёл, кабина)
    WD_LIGHT = QColor("#7a3820")
    WD_BASE  = QColor("#5a2810")
    WD_MID   = QColor("#3e1c08")
    WD_DARK  = QColor("#261004")
    WD_DEEP  = QColor("#120802")

    # Фон и эффекты
    BG_DEEP = QColor("#0d0804")
    FIRE    = QColor("#ff4010")
    LIGHT   = QColor("#ffeb80")

    # Дым и пар
    SMOKE_CORE  = QColor("#4a4440")
    SMOKE_MID   = QColor("#2e2a28")
    SMOKE_OUTER = QColor("#1a1816")
    STEAM_CORE  = QColor(245, 248, 255)
    STEAM_EDGE  = QColor(200, 210, 225)


@dataclass
class HeadlampConfig:
    """Параметры прожектора паровоза."""
    enabled: bool = True
    intensity: float = 0.0
    flicker: float = 1.0
    beam_length: float = TrainGeometry.LIGHT_BEAM_LENGTH
    beam_width_start: float = TrainGeometry.LIGHT_BEAM_WIDTH_START
    beam_width_end: float = TrainGeometry.LIGHT_BEAM_WIDTH_END
    color: QColor = field(default_factory=lambda: QColor(255, 245, 180))
    lens_flare_enabled: bool = True
    dust_enabled: bool = True
    flare_positions: List[Tuple[float, float, float]] = field(default_factory=list)
