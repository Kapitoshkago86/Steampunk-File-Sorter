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

    def update(self, dt=0.016):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.vx += random.uniform(-0.2, 0.2)
        self.vy -= random.uniform(0.1, 0.3)
        self.life = max(0, self.life - dt * 0.6)
        self.size = 8 + (1 - self.life) * 18
        self.alpha = int(self.life * 80)