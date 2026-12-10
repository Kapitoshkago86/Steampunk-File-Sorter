"""
Модуль: particle.py
Слой: presentation.gui.widgets
Назначение: Вспомогательный класс для системы частиц (используется в SmokeEmitter).
           Описывает одну частицу дыма с координатами, скоростью, временем жизни.
Зависимости: dataclasses, random
"""

from dataclasses import dataclass
import random

@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float = 1.0
    size: float = 8.0
    alpha: int = 80
    base_size: float = 0.0

    def __post_init__(self):
        if self.base_size <= 0.0:
            self.base_size = self.size

    def update(self, dt: float = 0.05):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vx += random.uniform(-0.2, 0.2)
        self.vy -= random.uniform(0.1, 0.3)
        self.life = max(0.0, self.life - dt * 0.6)
        self.size = self.base_size + (1.0 - self.life) * 16.0
        self.alpha = int(self.life * 80)