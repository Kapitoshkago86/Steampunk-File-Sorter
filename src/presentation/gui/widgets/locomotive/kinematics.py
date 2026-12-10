# -*- coding: utf-8 -*-
"""
Кинематика, физика движения, тепловой режим котла, выхлоп и состояние паровоза.
Слой: presentation.gui.widgets.locomotive (зависит от config и particles).
"""
import math
import random
from dataclasses import dataclass, field
from typing import List

from src.presentation.gui.widgets.locomotive.config import (
    ANIMATION_CONFIG,
    EasingType,
    HeadlampConfig,
    LightIntensity,
    ProgressDirection,
    TrainGeometry,
    TrainState,
)
from src.presentation.gui.widgets.locomotive.particles import (
    DustParticle,
    ParticlePool,
    SmokeParticle,
    SparkParticle,
    SteamParticle,
)


def apply_easing(progress: float, easing: EasingType) -> float:
    """Применяет кривую сглаживания к нормализованному прогрессу [0..1]."""
    t = max(0.0, min(1.0, progress))
    if easing == EasingType.EASE_IN:
        return t * t
    if easing == EasingType.EASE_OUT:
        return 1.0 - (1.0 - t) * (1.0 - t)
    if easing == EasingType.EASE_IN_OUT:
        return 2.0 * t * t if t < 0.5 else 1.0 - pow(-2.0 * t + 2.0, 2) / 2.0
    return t


def advance_smooth_progress(
    dt: float,
    state: int,
    display_progress: float,
    target_progress: float,
    creep_progress: float,
    smooth_speed: float,
    time_since_update: float,
    creep_rate: float,
) -> tuple[float, float, float]:
    """
    Чистый шаг инерционной физики движения паровоза по полотну.
    Возвращает (new_display_progress, new_creep_progress, new_smooth_speed).
    """
    if state in (TrainState.PAUSED, TrainState.STOPPING):
        decel = ANIMATION_CONFIG.MAX_DECEL_PROGRESS * (1.25 if state == TrainState.STOPPING else 0.9)
        if abs(smooth_speed) <= decel * dt:
            smooth_speed = 0.0
        else:
            smooth_speed -= (1.0 if smooth_speed > 0 else -1.0) * decel * dt
        display_progress = max(0.0, min(1.0, display_progress + smooth_speed * dt))
        return display_progress, creep_progress, smooth_speed

    if time_since_update > 0.25 and state == TrainState.RUNNING and target_progress < 1.0:
        # Мягкое непрерывное продвижение между тиками прогресса, чтобы паровоз не замирал рывками
        soft_ceiling = min(0.99, target_progress + 0.012)
        if display_progress < soft_ceiling:
            creep_progress = min(max(creep_progress, display_progress) + creep_rate * dt, soft_ceiling)

    effective_target = min(1.0, max(target_progress, creep_progress))
    diff = effective_target - display_progress

    if abs(diff) < 0.0001 and abs(smooth_speed) < 0.001:
        return effective_target, creep_progress, 0.0

    abs_diff = abs(diff)
    direction = 1.0 if diff > 0 else -1.0
    # Мягкое пропорциональное скольжение + ограничение ускорения (никаких резких скачков)
    desired_speed = min(ANIMATION_CONFIG.MAX_SPEED_PROGRESS, abs_diff * 1.4) * direction
    delta_v = desired_speed - smooth_speed
    accel_limit = (
        ANIMATION_CONFIG.MAX_ACCEL_PROGRESS
        if (delta_v * direction > 0)
        else ANIMATION_CONFIG.MAX_DECEL_PROGRESS
    ) * dt
    if abs(delta_v) <= accel_limit:
        smooth_speed = desired_speed
    else:
        smooth_speed += (1.0 if delta_v > 0 else -1.0) * accel_limit

    display_progress += smooth_speed * dt
    if diff > 0 and display_progress > effective_target:
        display_progress, smooth_speed = effective_target, 0.0
    elif diff < 0 and display_progress < effective_target:
        display_progress, smooth_speed = effective_target, 0.0

    return max(0.0, min(1.0, display_progress)), creep_progress, smooth_speed


@dataclass
class LocomotiveState:
    """Полный снимок состояния паровоза для чистой отрисовки без мутации в paintEvent."""
    current_x: float = TrainGeometry.START_X
    train_y: float = 0.0
    bounce_y: float = 0.0
    wheel_angle: float = 0.0
    crank_dx: float = TrainGeometry.CRANK_RADIUS
    crank_dy: float = 0.0
    piston_offset: float = 0.0
    crosshead_x: float = 0.0
    valve_offset: float = 0.0
    bell_swing_deg: float = 0.0
    fire_intensity: float = 0.0
    boiler_heat: float = 0.0
    headlamp_power: float = 0.0
    braking: float = 0.0
    pressure_ratio: float = 0.0
    state: int = TrainState.COLD
    direction: ProgressDirection = ProgressDirection.LEFT_TO_RIGHT
    light_intensity_level: LightIntensity = LightIntensity.DIM
    elapsed_time: float = 0.0
    speed_px_per_sec: float = 0.0
    headlamp: HeadlampConfig = field(default_factory=HeadlampConfig)
    smoke_particles: List[SmokeParticle] = field(default_factory=list)
    steam_particles: List[SteamParticle] = field(default_factory=list)
    dust_particles: List[DustParticle] = field(default_factory=list)
    spark_particles: List[SparkParticle] = field(default_factory=list)


class LocomotiveSimulation:
    """
    Чистая кинематическая, тепловая и партикл-симуляция паровоза (без QWidget-зависимости).
    """

    def __init__(self) -> None:
        self.smoke_pool = ParticlePool(SmokeParticle, ANIMATION_CONFIG.SMOKE_MAX_PARTICLES)
        self.steam_pool = ParticlePool(SteamParticle, ANIMATION_CONFIG.STEAM_MAX_PARTICLES)
        self.dust_pool = ParticlePool(DustParticle, TrainGeometry.DUST_MAX_PARTICLES)
        self.spark_pool = ParticlePool(SparkParticle, ANIMATION_CONFIG.SPARK_MAX_PARTICLES)
        self.headlamp = HeadlampConfig()
        self.headlamp.intensity = 0.0
        self.headlamp.flare_positions = [
            (0.15, 0.3, 0.4),
            (0.35, 0.5, 0.6),
            (0.55, 0.7, 0.8),
            (0.75, 0.9, 1.0),
            (0.90, 1.0, 0.5),
        ]
        self._flicker_timer_ms: float = 0.0
        self._last_chuff_quadrant: int = -1
        self._elapsed_time: float = 0.0
        self._smoke_cooldown: float = 0.0
        self._relief_steam_timer: float = 0.0
        self._whistle_steam_timer: float = 0.0
        self._brake_steam_timer: float = 0.0
        self._bell_chime_timer: float = 0.0
        self._boiler_heat: float = 0.0
        self._headlamp_power: float = 0.0
        self._braking: float = 0.0
        self._wheel_rpm_deg: float = 0.0
        self._smooth_fire_flicker: float = 0.9

    def reset(self) -> None:
        self.smoke_pool.release_all()
        self.steam_pool.release_all()
        self.dust_pool.release_all()
        self.spark_pool.release_all()
        self._flicker_timer_ms = 0.0
        self._last_chuff_quadrant = -1
        self._smoke_cooldown = 0.0
        self._relief_steam_timer = 0.0
        self._whistle_steam_timer = 0.0
        self._brake_steam_timer = 0.0
        self._bell_chime_timer = 0.0
        self._boiler_heat = 0.0
        self._headlamp_power = 0.0
        self._braking = 0.0
        self._wheel_rpm_deg = 0.0
        self.headlamp.intensity = 0.0

    def trigger_start(self) -> None:
        """Запуск двигателя: короткий гудок свистка, продувка цилиндров, звон колокола."""
        self._whistle_steam_timer = 0.75
        self._brake_steam_timer = 0.40
        self._bell_chime_timer = 1.25
        self._smoke_cooldown = 0.0

    def trigger_pause(self) -> None:
        """Плавное торможение на паузу с шипением тормозного пара."""
        self._brake_steam_timer = 0.55

    def trigger_resume(self) -> None:
        """Возобновление хода после паузы: продувка пара и сигнал колокола."""
        self._brake_steam_timer = 0.35
        self._bell_chime_timer = 0.75

    def trigger_stop(self) -> None:
        """Остановка/отмена: сброс пара из клапана, тормозной пар и остывание."""
        self._brake_steam_timer = 0.85
        self._relief_steam_timer = 1.10
        self._smoke_cooldown = 1.35

    def start_complete_cooldown(self) -> None:
        """Торжественное прибытие: свисток, сброс пара из клапана и звон колокола."""
        self._smoke_cooldown = ANIMATION_CONFIG.SMOKE_COOLDOWN_AFTER_STOP
        self._relief_steam_timer = 1.75
        self._whistle_steam_timer = 1.25
        self._bell_chime_timer = 1.90

    def has_active_celebration(self) -> bool:
        """Возвращает True, пока в состоянии COMPLETE ещё идут свисток, пар, колокол или частицы."""
        return (
            self._smoke_cooldown > 0.0
            or self._relief_steam_timer > 0.0
            or self._whistle_steam_timer > 0.0
            or self._brake_steam_timer > 0.0
            or self._bell_chime_timer > 0.0
            or bool(self.smoke_pool.get_active())
            or bool(self.steam_pool.get_active())
            or bool(self.spark_pool.get_active())
        )

    def has_active_effects(self) -> bool:
        """Возвращает True, пока идут визуальные эффекты (остывание, вращение колёс, частицы, свисток)."""
        return (
            self._boiler_heat > 0.015
            or self._headlamp_power > 0.015
            or self._braking > 0.02
            or self._wheel_rpm_deg > 0.5
            or self._smoke_cooldown > 0.0
            or self._relief_steam_timer > 0.0
            or self._whistle_steam_timer > 0.0
            or self._brake_steam_timer > 0.0
            or self._bell_chime_timer > 0.0
            or bool(self.smoke_pool.get_active())
            or bool(self.steam_pool.get_active())
            or bool(self.spark_pool.get_active())
            or bool(self.dust_pool.get_active())
        )

    def _update_thermal_state(self, dt: float, state: int, is_braking: bool) -> None:
        if state == TrainState.RUNNING:
            target_heat, target_lamp = 1.0, 1.0
        elif state == TrainState.COMPLETE:
            target_heat, target_lamp = 0.65, 1.0
        elif state == TrainState.PAUSED:
            target_heat, target_lamp = 0.45, 0.38
        else:  # COLD or STOPPING
            target_heat, target_lamp = 0.0, 0.0

        heat_rate = (
            ANIMATION_CONFIG.THERMAL_WARMUP_RATE
            if target_heat > self._boiler_heat
            else ANIMATION_CONFIG.THERMAL_COOLDOWN_RATE
        )
        lamp_rate = 2.2 if target_lamp > self._headlamp_power else 1.4

        self._boiler_heat += (target_heat - self._boiler_heat) * min(1.0, heat_rate * dt)
        self._headlamp_power += (target_lamp - self._headlamp_power) * min(1.0, lamp_rate * dt)
        if abs(self._boiler_heat - target_heat) < 0.008:
            self._boiler_heat = target_heat
        if abs(self._headlamp_power - target_lamp) < 0.008:
            self._headlamp_power = target_lamp

        target_brake = 1.0 if is_braking else 0.0
        self._braking += (target_brake - self._braking) * min(1.0, 8.0 * dt)
        if abs(self._braking - target_brake) < 0.01:
            self._braking = target_brake

    def update_headlamp(self, dt: float, intensity_level: LightIntensity) -> None:
        if not self.headlamp.enabled or self._headlamp_power <= 0.005:
            self.headlamp.intensity = 0.0
            self.headlamp.flicker = 1.0
            self.dust_pool.release_all()
            return

        colors = {
            LightIntensity.OFF: ANIMATION_CONFIG.LIGHT_COLOR_DIM,
            LightIntensity.DIM: ANIMATION_CONFIG.LIGHT_COLOR_DIM,
            LightIntensity.MEDIUM: ANIMATION_CONFIG.LIGHT_COLOR_MEDIUM,
            LightIntensity.BRIGHT: ANIMATION_CONFIG.LIGHT_COLOR_BRIGHT,
            LightIntensity.MAXIMUM: ANIMATION_CONFIG.LIGHT_COLOR_MAXIMUM,
        }
        intensities = {
            LightIntensity.OFF: 0.0,
            LightIntensity.DIM: ANIMATION_CONFIG.LIGHT_INTENSITY_DIM,
            LightIntensity.MEDIUM: ANIMATION_CONFIG.LIGHT_INTENSITY_MEDIUM,
            LightIntensity.BRIGHT: ANIMATION_CONFIG.LIGHT_INTENSITY_BRIGHT,
            LightIntensity.MAXIMUM: ANIMATION_CONFIG.LIGHT_INTENSITY_MAXIMUM,
        }
        base_intensity = intensities.get(intensity_level, ANIMATION_CONFIG.LIGHT_INTENSITY_DIM)
        self.headlamp.color = colors.get(intensity_level, ANIMATION_CONFIG.LIGHT_COLOR_DIM)

        if ANIMATION_CONFIG.REDUCED_MOTION:
            self.headlamp.flicker = 1.0
        else:
            self._flicker_timer_ms += dt * 1000.0
            if self._flicker_timer_ms >= ANIMATION_CONFIG.LIGHT_FLICKER_INTERVAL_MS:
                self._flicker_timer_ms = 0.0
                var = ANIMATION_CONFIG.LIGHT_FLICKER_VARIATION * 0.65
                flicker = random.uniform(
                    ANIMATION_CONFIG.LIGHT_FLICKER_BASE - var,
                    ANIMATION_CONFIG.LIGHT_FLICKER_BASE + var,
                )
                if random.random() < ANIMATION_CONFIG.LIGHT_FLICKER_SPIKE_CHANCE:
                    flicker *= ANIMATION_CONFIG.LIGHT_FLICKER_SPIKE_AMOUNT
                self.headlamp.flicker = flicker

        self.headlamp.intensity = base_intensity * self._headlamp_power * self.headlamp.flicker

        if (
            self.headlamp.dust_enabled
            and self.headlamp.intensity > 0.12
            and not ANIMATION_CONFIG.REDUCED_MOTION
        ):
            self._update_dust(dt)
        else:
            self.dust_pool.release_all()

    def _update_dust(self, dt: float) -> None:
        self.dust_pool.cleanup()
        active = self.dust_pool.get_active()
        if (
            len(active) < TrainGeometry.DUST_PARTICLES_COUNT
            and len(active) < TrainGeometry.DUST_MAX_PARTICLES
            and random.random() < 0.30
        ):
            self.dust_pool.acquire(
                beam_t=random.uniform(0.08, 0.92),
                lateral_ratio=random.uniform(-0.45, 0.45),
                size=random.uniform(ANIMATION_CONFIG.DUST_SIZE_MIN, ANIMATION_CONFIG.DUST_SIZE_MAX),
                v_t=random.uniform(-0.02, 0.03),
                v_lat=random.uniform(-0.04, 0.04),
            )
        for p in active:
            p.update(dt)

    def step(
        self,
        dt: float,
        state: int,
        prev_x: float,
        current_x: float,
        train_y: float,
        wheel_angle: float,
        pressure_ratio: float,
        intensity_level: LightIntensity,
        direction: ProgressDirection,
        is_moving_smooth: bool,
        is_braking: bool = False,
    ) -> LocomotiveState:
        self._elapsed_time += dt
        self._update_thermal_state(dt, state, is_braking)
        self.update_headlamp(dt, intensity_level)

        signed_dx = current_x - prev_x
        dx = abs(signed_dx)
        speed_px = dx / dt if dt > 1e-6 else 0.0

        # Ровный, плавный ритм вращения колёс: в RUNNING крутятся стабильно и плавно,
        # на паузе/остановке/финише мягко замедляются до полной остановки (без дёрганий!).
        if state == TrainState.RUNNING:
            speed_boost = min(85.0, speed_px * 0.45)
            target_rpm = ANIMATION_CONFIG.WHEEL_CRUISE_DEG_PER_SEC + speed_boost
        elif dx > 0.005:
            target_rpm = min(220.0, math.degrees(dx / TrainGeometry.WHEEL_RADIUS) / max(dt, 1e-3))
        else:
            target_rpm = 0.0

        rpm_step = ANIMATION_CONFIG.WHEEL_ACCEL_DEG_PER_SEC2 * dt
        if abs(target_rpm - self._wheel_rpm_deg) <= rpm_step:
            self._wheel_rpm_deg = target_rpm
        else:
            self._wheel_rpm_deg += (1.0 if target_rpm > self._wheel_rpm_deg else -1.0) * rpm_step

        is_moving = self._wheel_rpm_deg > 1.5 or dx > 0.005
        if is_moving and not ANIMATION_CONFIG.REDUCED_MOTION:
            step_deg = self._wheel_rpm_deg * dt
            if step_deg < 0.01 and dx > 0.001:
                step_deg = math.degrees(signed_dx / TrainGeometry.WHEEL_RADIUS)
            new_wheel_angle = (wheel_angle + step_deg) % 360.0
        else:
            new_wheel_angle = wheel_angle

        rad = math.radians(new_wheel_angle)
        crank_dx = math.cos(rad) * TrainGeometry.CRANK_RADIUS
        crank_dy = math.sin(rad) * TrainGeometry.CRANK_RADIUS
        piston_offset = math.cos(rad) * TrainGeometry.CYLINDER_STROKE
        valve_offset = math.sin(rad) * 3.5

        # Плавное подрессоренное покачивание и колокол в ритме хода колёс
        self._bell_chime_timer = max(0.0, self._bell_chime_timer - dt)
        if not ANIMATION_CONFIG.REDUCED_MOTION:
            rhythm_factor = min(1.0, self._wheel_rpm_deg / max(1.0, ANIMATION_CONFIG.WHEEL_CRUISE_DEG_PER_SEC))
            bounce_y = math.sin(rad * 2.0) * 0.65 * rhythm_factor if is_moving else 0.0
            if self._bell_chime_timer > 0.0:
                chime_env = min(1.0, self._bell_chime_timer / 0.6)
                bell_swing_deg = math.sin(self._elapsed_time * 9.5) * 14.0 * chime_env
            elif is_moving:
                bell_swing_deg = math.sin(self._elapsed_time * 7.2) * 7.5 * rhythm_factor
            elif state == TrainState.COMPLETE:
                bell_swing_deg = math.sin(self._elapsed_time * 1.8) * 1.5
            else:
                bell_swing_deg = 0.0
        else:
            bounce_y = 0.0
            bell_swing_deg = 0.0

        # Плавное живое мерцание пламени топки, масштабируемое на boiler_heat
        if ANIMATION_CONFIG.REDUCED_MOTION:
            fire_intensity = 0.88 * self._boiler_heat
        else:
            target_flicker = random.uniform(
                ANIMATION_CONFIG.FIRE_MIN_INTENSITY,
                ANIMATION_CONFIG.FIRE_MAX_INTENSITY,
            )
            self._smooth_fire_flicker += (target_flicker - self._smooth_fire_flicker) * min(1.0, dt * 14.0)
            fire_intensity = self._smooth_fire_flicker * self._boiler_heat

        # Выхлоп, свисток, тормозные искры и дым
        self._step_exhaust(
            dt=dt,
            state=state,
            current_x=current_x,
            train_y=train_y + bounce_y,
            wheel_angle=new_wheel_angle,
            is_moving=is_moving,
            speed_px=speed_px,
            is_braking=is_braking,
        )

        # Обновление активных частиц (в RTL весь painter уже зеркалит сцену, знак не инвертируем)
        train_vx = (current_x - prev_x) / (dt * 60.0) if dt > 1e-6 else 0.0
        for p in self.smoke_pool.get_active():
            p.update(dt, train_vx=train_vx)
        for sp in self.steam_pool.get_active():
            sp.update(dt)
        for sk in self.spark_pool.get_active():
            sk.update(dt, train_vx=train_vx)

        self.smoke_pool.cleanup()
        self.steam_pool.cleanup()
        self.spark_pool.cleanup()

        cyl_front_x = current_x + TrainGeometry.CYLINDER_X_OFFSET + TrainGeometry.CYLINDER_WIDTH
        crosshead_x = cyl_front_x + 12.0 + piston_offset

        return LocomotiveState(
            current_x=current_x,
            train_y=train_y,
            bounce_y=bounce_y,
            wheel_angle=new_wheel_angle,
            crank_dx=crank_dx,
            crank_dy=crank_dy,
            piston_offset=piston_offset,
            crosshead_x=crosshead_x,
            valve_offset=valve_offset,
            bell_swing_deg=bell_swing_deg,
            fire_intensity=fire_intensity,
            boiler_heat=self._boiler_heat,
            headlamp_power=self._headlamp_power,
            braking=self._braking,
            pressure_ratio=max(0.0, min(1.0, pressure_ratio)),
            state=state,
            direction=direction,
            light_intensity_level=intensity_level,
            elapsed_time=self._elapsed_time,
            speed_px_per_sec=speed_px,
            headlamp=self.headlamp,
            smoke_particles=self.smoke_pool.get_active(),
            steam_particles=self.steam_pool.get_active(),
            dust_particles=self.dust_pool.get_active(),
            spark_particles=self.spark_pool.get_active(),
        )

    def _step_exhaust(
        self,
        dt: float,
        state: int,
        current_x: float,
        train_y: float,
        wheel_angle: float,
        is_moving: bool,
        speed_px: float,
        is_braking: bool,
    ) -> None:
        if ANIMATION_CONFIG.REDUCED_MOTION:
            return

        chimney_x = current_x + TrainGeometry.CHIMNEY_X_OFFSET + TrainGeometry.SMOKE_EMIT_X_OFFSET
        chimney_y = train_y + TrainGeometry.SMOKE_EMIT_Y_OFFSET

        self._whistle_steam_timer = max(0.0, self._whistle_steam_timer - dt)
        self._brake_steam_timer = max(0.0, self._brake_steam_timer - dt)
        self._relief_steam_timer = max(0.0, self._relief_steam_timer - dt)

        # Струя пара из латунного свистка (при старте и завершении)
        if self._whistle_steam_timer > 0.0 and random.random() < 0.75:
            self._spawn_whistle_steam(current_x, train_y)

        # Предохранительный клапан (при завершении или экстренной остановке)
        if self._relief_steam_timer > 0.0 and random.random() < 0.65:
            self._spawn_relief_steam(current_x, train_y, count=1)

        # Продувка/шипение тормозного пара из цилиндров
        if self._brake_steam_timer > 0.0 and random.random() < 0.6:
            self._spawn_cylinder_steam(current_x, train_y, speed_px)

        # Тормозные искры из-под ведущих колёс при активном торможении
        if is_braking and speed_px > 10.0 and random.random() < 0.75:
            self._spawn_brake_sparks(current_x, train_y, speed_px)

        quadrant = int(wheel_angle // 90) % 4
        chuff_triggered = is_moving and (quadrant != self._last_chuff_quadrant)
        self._last_chuff_quadrant = quadrant

        if state == TrainState.COMPLETE:
            self._smoke_cooldown = max(0.0, self._smoke_cooldown - dt)
            if self._smoke_cooldown > 0.0 and random.random() < 0.30:
                self._spawn_smoke_burst(chimney_x, chimney_y, count=1, speed_scale=0.60, ember=0.05)
            return

        if state in (TrainState.COLD, TrainState.STOPPING):
            self._smoke_cooldown = max(0.0, self._smoke_cooldown - dt)
            if self._smoke_cooldown > 0.0 and random.random() < 0.22:
                self._spawn_smoke_burst(
                    chimney_x, chimney_y, count=1, speed_scale=0.45,
                    ember=0.0, decay_rate=0.75,
                )
            return

        if state == TrainState.PAUSED:
            # На паузе котёл на малом огне: редкие мягкие струйки дыма, паровоз «дышит»
            if random.random() < 0.14:
                self._spawn_smoke_burst(
                    chimney_x, chimney_y, count=1, speed_scale=0.50,
                    ember=0.12, decay_rate=0.65,
                )
            return

        # RUNNING: 4-тактный выхлоп, искры из трубы при разгоне и пар из цилиндров
        if chuff_triggered:
            self._spawn_smoke_burst(
                chimney_x, chimney_y,
                count=ANIMATION_CONFIG.SMOKE_PARTICLES_PER_FRAME,
                speed_scale=1.18,
                ember=0.75 * self._boiler_heat,
            )
            self._spawn_cylinder_steam(current_x, train_y, speed_px)
            if speed_px > 22.0 and random.random() < 0.65:
                self._spawn_chimney_sparks(chimney_x, chimney_y, count=2)
        elif is_moving:
            if random.random() < 0.55:
                self._spawn_smoke_burst(
                    chimney_x, chimney_y, count=1,
                    speed_scale=0.88,
                    ember=0.35 * self._boiler_heat,
                )
        elif random.random() < 0.35:
            # Стоим под парами (ожидание первого процента после нажатия кнопки старта)
            self._spawn_smoke_burst(
                chimney_x, chimney_y, count=1,
                speed_scale=0.62,
                ember=0.25 * self._boiler_heat,
            )

    def _spawn_smoke_burst(
        self,
        chimney_x: float,
        chimney_y: float,
        count: int,
        speed_scale: float = 1.0,
        ember: float = 0.3,
        decay_rate: float = ANIMATION_CONFIG.SMOKE_DECAY_RATE,
    ) -> None:
        active_count = len(self.smoke_pool.get_active())
        for _ in range(count):
            if active_count >= ANIMATION_CONFIG.SMOKE_MAX_PARTICLES:
                break
            angle = random.uniform(-ANIMATION_CONFIG.SMOKE_SPREAD_ANGLE, ANIMATION_CONFIG.SMOKE_SPREAD_ANGLE)
            speed = random.uniform(1.0, 2.2) * speed_scale
            self.smoke_pool.acquire(
                x=chimney_x + random.uniform(-4.0, 4.0),
                y=chimney_y + random.uniform(-2.0, 2.0),
                vx=math.sin(math.radians(angle)) * speed,
                vy=-abs(speed),
                ember_glow=ember,
                decay_rate=decay_rate,
            )
            active_count += 1

    def _spawn_chimney_sparks(self, chimney_x: float, chimney_y: float, count: int = 2) -> None:
        active_count = len(self.spark_pool.get_active())
        for _ in range(count):
            if active_count >= ANIMATION_CONFIG.SPARK_MAX_PARTICLES:
                break
            self.spark_pool.acquire(
                x=chimney_x + random.uniform(-3.0, 3.0),
                y=chimney_y,
                vx=random.uniform(-1.4, 0.8),
                vy=random.uniform(-3.6, -2.0),
                size=random.uniform(1.2, 2.1),
                gravity=5.2,
                decay_rate=random.uniform(1.4, 2.1),
            )
            active_count += 1

    def _spawn_brake_sparks(self, current_x: float, train_y: float, speed_px: float) -> None:
        active_count = len(self.spark_pool.get_active())
        rail_touch_y = train_y + TrainGeometry.RAIL_TOUCH_Y_OFFSET - 1.5
        for wheel_idx in (1, 2):
            if active_count >= ANIMATION_CONFIG.SPARK_MAX_PARTICLES:
                break
            wx = current_x + TrainGeometry.WHEEL_POSITIONS[wheel_idx]
            self.spark_pool.acquire(
                x=wx + random.uniform(-4.0, 4.0),
                y=rail_touch_y,
                vx=random.uniform(-2.8, -0.8) * min(1.5, max(0.5, speed_px / 60.0)),
                vy=random.uniform(-1.8, -0.3),
                size=random.uniform(1.2, 2.2),
                gravity=8.5,
                decay_rate=random.uniform(2.2, 3.2),
            )
            active_count += 1

    def _spawn_cylinder_steam(self, current_x: float, train_y: float, speed_px: float) -> None:
        active_count = len(self.steam_pool.get_active())
        if active_count >= ANIMATION_CONFIG.STEAM_MAX_PARTICLES:
            return
        emit_x = current_x + TrainGeometry.CYLINDER_X_OFFSET + 6.0
        emit_y = train_y + TrainGeometry.CYLINDER_Y_OFFSET + TrainGeometry.CYLINDER_HEIGHT
        burst = 3 if speed_px > 20.0 else 2
        for _ in range(burst):
            if active_count >= ANIMATION_CONFIG.STEAM_MAX_PARTICLES:
                break
            self.steam_pool.acquire(
                x=emit_x + random.uniform(-4.0, 4.0),
                y=emit_y + random.uniform(0.0, 3.0),
                vx=random.uniform(-1.6, -0.3),
                vy=random.uniform(0.25, 0.9),
                max_size=15.0,
                decay_rate=1.35,
            )
            active_count += 1

    def _spawn_relief_steam(self, current_x: float, train_y: float, count: int = 2) -> None:
        active_count = len(self.steam_pool.get_active())
        valve_x = current_x + TrainGeometry.VALVE_X_OFFSET
        valve_y = train_y + 10.0
        for _ in range(count):
            if active_count >= ANIMATION_CONFIG.STEAM_MAX_PARTICLES:
                break
            self.steam_pool.acquire(
                x=valve_x + random.uniform(-2.0, 2.0),
                y=valve_y,
                vx=random.uniform(-0.35, 0.35),
                vy=random.uniform(-2.6, -1.6),
                max_size=19.0,
                decay_rate=1.05,
            )
            active_count += 1

    def _spawn_whistle_steam(self, current_x: float, train_y: float) -> None:
        active_count = len(self.steam_pool.get_active())
        if active_count >= ANIMATION_CONFIG.STEAM_MAX_PARTICLES:
            return
        wx = current_x + TrainGeometry.WHISTLE_X_OFFSET
        wy = train_y + TrainGeometry.WHISTLE_Y_OFFSET
        self.steam_pool.acquire(
            x=wx + random.uniform(-1.5, 1.5),
            y=wy,
            vx=random.uniform(-0.55, 0.25),
            vy=random.uniform(-3.0, -2.0),
            max_size=17.0,
            decay_rate=1.25,
        )
