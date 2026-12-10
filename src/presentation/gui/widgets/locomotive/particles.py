# -*- coding: utf-8 -*-
"""
Пул частиц и модели дыма, пара и пыли в луче прожектора.
Слой: presentation.gui.widgets.locomotive (зависит только от config).
"""
import logging
import random
from collections import deque
from dataclasses import dataclass, fields
from typing import Any, Dict, List

from src.presentation.gui.widgets.locomotive.config import ANIMATION_CONFIG, TrainGeometry

logger = logging.getLogger(__name__)


class ParticlePool:
    """
    Потокобезопасный (в рамках GUI-потока) пул переиспользуемых частиц.

    Исправляет потерю переиспользованных объектов: при acquire() из _available
    частица полностью сбрасывается к значениям по умолчанию и возвращается в _in_use.
    """

    def __init__(self, particle_class, max_size: int = 200):
        self._particle_class = particle_class
        self._max_size = max_size
        self._available: deque = deque()
        self._in_use: List[Any] = []
        self._defaults: Dict[str, Any] = {
            f.name: f.default
            for f in fields(particle_class)
        }

    def acquire(self, **kwargs) -> Any:
        if self._available:
            particle = self._available.popleft()
            for field_name, default_val in self._defaults.items():
                setattr(particle, field_name, kwargs.get(field_name, default_val))
            particle.life = kwargs.get("life", 1.0)
        else:
            particle = self._particle_class(**kwargs)
        self._in_use.append(particle)
        return particle

    def release(self, particle: Any) -> None:
        if particle in self._in_use:
            self._in_use.remove(particle)
        particle.life = 0.0
        if len(self._available) < self._max_size:
            self._available.append(particle)

    def release_all(self) -> None:
        for particle in self._in_use:
            particle.life = 0.0
            if len(self._available) < self._max_size:
                self._available.append(particle)
        self._in_use.clear()

    def get_active(self) -> List[Any]:
        return [p for p in self._in_use if p.life > 0.0]

    def cleanup(self) -> None:
        """Возвращает отработавшие частицы в пул за один проход."""
        if not self._in_use:
            return
        alive: List[Any] = []
        for particle in self._in_use:
            if particle.life > 0.0:
                alive.append(particle)
            else:
                particle.life = 0.0
                if len(self._available) < self._max_size:
                    self._available.append(particle)
        self._in_use = alive


@dataclass
class SmokeParticle:
    """Клуб угольного дыма из дымовой трубы."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 1.0
    size: float = ANIMATION_CONFIG.SMOKE_MIN_SIZE
    ember_glow: float = 0.0
    decay_rate: float = ANIMATION_CONFIG.SMOKE_DECAY_RATE

    def update(self, dt: float = 0.016, train_vx: float = 0.0) -> bool:
        try:
            self.x += (self.vx - train_vx * 0.25) * dt * 60.0
            self.y += self.vy * dt * 60.0
            self.vx += random.uniform(-0.4, 0.4) * dt * 10.0
            self.vy -= random.uniform(0.25, 0.45) * dt * 10.0
            self.life = max(0.0, self.life - dt * self.decay_rate)
            self.ember_glow = max(0.0, self.ember_glow - dt * 1.8)
            age = 1.0 - self.life
            self.size = ANIMATION_CONFIG.SMOKE_MIN_SIZE + age * (ANIMATION_CONFIG.SMOKE_MAX_SIZE - ANIMATION_CONFIG.SMOKE_MIN_SIZE)
            return self.life > 0.0
        except Exception:
            logger.debug("SmokeParticle update error", exc_info=True)
            return False

    def is_alive(self) -> bool:
        return self.life > 0.0


@dataclass
class SteamParticle:
    """Струя белого пара из цилиндров или предохранительного клапана."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 1.0
    size: float = ANIMATION_CONFIG.STEAM_MIN_SIZE
    max_size: float = 18.0
    decay_rate: float = ANIMATION_CONFIG.STEAM_DECAY_RATE

    def update(self, dt: float = 0.016) -> bool:
        try:
            self.x += self.vx * dt * 60.0
            self.y += self.vy * dt * 60.0
            self.vx *= max(0.0, 1.0 - dt * 2.5)
            self.vy -= dt * 3.0  # Пар стремится вверх по мере остывания
            self.life = max(0.0, self.life - dt * self.decay_rate)
            age = 1.0 - self.life
            self.size = ANIMATION_CONFIG.STEAM_MIN_SIZE + age * (self.max_size - ANIMATION_CONFIG.STEAM_MIN_SIZE)
            return self.life > 0.0
        except Exception:
            logger.debug("SteamParticle update error", exc_info=True)
            return False

    def is_alive(self) -> bool:
        return self.life > 0.0


@dataclass
class DustParticle:
    """Пылинка внутри светового конуса фонаря (в локальных координатах луча)."""
    beam_t: float = 0.5         # Позиция вдоль луча [0.05..0.95]
    lateral_ratio: float = 0.0  # Смещение поперёк ширины луча [-0.46..0.46]
    size: float = 2.0
    life: float = 1.0
    v_t: float = 0.0
    v_lat: float = 0.0

    def update(self, dt: float = 0.016) -> bool:
        try:
            self.beam_t += (self.v_t + random.uniform(-0.04, 0.04)) * dt
            self.lateral_ratio += (self.v_lat + random.uniform(-0.15, 0.15)) * dt
            self.beam_t = max(0.04, min(0.96, self.beam_t))
            self.lateral_ratio = max(-0.48, min(0.48, self.lateral_ratio))
            self.life = max(0.0, self.life - dt / TrainGeometry.DUST_PARTICLE_LIFETIME)
            return self.life > 0.0
        except Exception:
            logger.debug("DustParticle update error", exc_info=True)
            return False

    def is_alive(self) -> bool:
        return self.life > 0.0


@dataclass
class SparkParticle:
    """Раскалённая искра из трубы (при разгоне) или из-под колёс (при торможении)."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 1.0
    size: float = 1.8
    gravity: float = 6.5
    decay_rate: float = ANIMATION_CONFIG.SPARK_DECAY_RATE

    def update(self, dt: float = 0.016, train_vx: float = 0.0) -> bool:
        try:
            self.x += (self.vx - train_vx * 0.15) * dt * 60.0
            self.y += self.vy * dt * 60.0
            self.vy += self.gravity * dt
            self.vx *= max(0.0, 1.0 - dt * 1.4)
            self.life = max(0.0, self.life - dt * self.decay_rate)
            return self.life > 0.0
        except Exception:
            logger.debug("SparkParticle update error", exc_info=True)
            return False

    def is_alive(self) -> bool:
        return self.life > 0.0
