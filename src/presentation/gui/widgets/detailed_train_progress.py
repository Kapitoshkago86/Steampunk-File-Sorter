#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Масштабируемый стимпанк-паровоз для прогресс-бара.
Фасад обратной совместимости поверх модульного пакета locomotive/ (Clean Architecture):
  - locomotive/config.py     — перечисления, выверенная геометрия и палитра
  - locomotive/particles.py  — пул частиц, угольный дым, пар и пылинки в луче
  - locomotive/kinematics.py — кинематика кривошипа/поршня, 4-тактный выхлоп, состояние
  - locomotive/painters/     — чистые отрисовщики полотна, корпуса, механики и эффектов
  - locomotive/widget.py     — QWidget с кэшированием слоёв и полным API прогресс-бара
"""
from src.presentation.gui.widgets.locomotive import (
    ANIMATION_CONFIG,
    AnimationConfig,
    Colors,
    DetailedSteamLocomotive,
    DustParticle,
    EasingType,
    HeadlampConfig,
    LightIntensity,
    LocomotiveSimulation,
    LocomotiveState,
    ParticlePool,
    ProgressDirection,
    SmokeParticle,
    SparkParticle,
    SteamParticle,
    TrainGeometry,
    TrainState,
)

__all__ = [
    "DetailedSteamLocomotive",
    "TrainState",
    "ProgressDirection",
    "LightIntensity",
    "EasingType",
    "TrainGeometry",
    "AnimationConfig",
    "ANIMATION_CONFIG",
    "Colors",
    "HeadlampConfig",
    "ParticlePool",
    "SmokeParticle",
    "SparkParticle",
    "SteamParticle",
    "DustParticle",
    "LocomotiveState",
    "LocomotiveSimulation",
]


if __name__ == "__main__":
    import sys
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

    app = QApplication(sys.argv)
    window = QWidget()
    window.setWindowTitle("🚂 Steam Locomotive — Модульная версия")
    window.setGeometry(100, 100, 750, 220)

    layout = QVBoxLayout(window)

    train = DetailedSteamLocomotive()
    train.setRange(0, 100)
    train.setValue(0)
    train.setFormat("{value}%")
    layout.addWidget(train)

    info_label = QLabel("Прогресс: 0%")
    layout.addWidget(info_label)

    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(0)
    slider.valueChanged.connect(train.setValue)
    layout.addWidget(slider)

    btn_reset = QPushButton("Сбросить")
    btn_reset.clicked.connect(train.reset)
    layout.addWidget(btn_reset)

    train.valueChanged.connect(lambda v: info_label.setText(f"Прогресс: {v}%"))
    train.completed.connect(lambda: info_label.setText("🎉 ЗАВЕРШЕНО!"))

    window.show()
    sys.exit(app.exec())
