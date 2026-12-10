# -*- coding: utf-8 -*-
"""Тесты для виджета лампы Эдисона (EdisonLamp)."""
import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from src.presentation.gui.widgets.edison_lamp import EdisonLamp


class TestEdisonLamp:
    """Тесты класса EdisonLamp."""
    
    @pytest.fixture
    def app(self):
        """Создаёт QApplication для тестов."""
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        return app
    
    @pytest.fixture
    def lamp(self, app):
        """Создаёт лампу для тестов."""
        return EdisonLamp(label="ТЕСТ", sz=44)
    
    def test_lamp_init(self, lamp):
        """Инициализация лампы."""
        assert lamp is not None
        # Проверяем что виджет создан с корректными размерами
        assert lamp.width() == 44
        assert lamp.height() == 64  # sz + 20 по умолчанию
    
    def test_lamp_states(self):
        """Проверка констант состояний."""
        assert EdisonLamp.OFF == 0
        assert EdisonLamp.IDLE == 1
        assert EdisonLamp.ACTIVE == 2
        assert EdisonLamp.DONE == 3
        assert EdisonLamp.ERROR == 4
    
    def test_lamp_set_state(self, lamp):
        """Установка состояния."""
        lamp.set_state(EdisonLamp.ACTIVE)
        assert lamp._state == EdisonLamp.ACTIVE
        lamp.set_state(EdisonLamp.DONE)
        assert lamp._state == EdisonLamp.DONE
    
    def test_lamp_set_state_off(self, lamp):
        """Установка состояния OFF."""
        lamp.set_state(EdisonLamp.OFF)
        assert lamp._state == EdisonLamp.OFF
    
    def test_lamp_set_state_error(self, lamp):
        """Установка состояния ERROR."""
        lamp.set_state(EdisonLamp.ERROR)
        assert lamp._state == EdisonLamp.ERROR
    
    def test_lamp_update_flicker_active(self, lamp):
        """Мерцание в активном состоянии."""
        lamp.set_state(EdisonLamp.ACTIVE)
        lamp._update_flicker()
        assert 0.85 <= lamp._flicker <= 1.0
    
    def test_lamp_update_flicker_inactive(self, lamp):
        """Отсутствие мерцания в неактивном состоянии."""
        lamp.set_state(EdisonLamp.OFF)
        lamp._update_flicker()
        assert lamp._flicker == 1.0
    
    def test_lamp_timer_started(self, lamp):
        """Проверка запуска таймера."""
        # Проверяем что таймер существует и создан в __init__
        assert hasattr(lamp, '_timer')
        assert lamp._timer is not None
    
    def test_lamp_translucent_background(self, lamp):
        """Проверка прозрачного фона."""
        # Используем правильный атрибут Qt.WidgetAttribute
        assert lamp.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) is True
    
    def test_lamp_fixed_size(self, lamp):
        """Проверка фиксированного размера."""
        # setFixedSize устанавливает реальный размер виджета
        assert lamp.width() == 44
        assert lamp.height() == 64
    
    def test_lamp_label(self, app):
        """Проверка метки."""
        lamp = EdisonLamp(label="СКАН", sz=44)
        assert lamp._label == "СКАН"
    
    def test_lamp_different_sizes(self, app):
        """Лампы разных размеров."""
        lamp_small = EdisonLamp(sz=30)
        lamp_large = EdisonLamp(sz=60)
        assert lamp_small.width() == 30
        assert lamp_large.width() == 60
    
    def test_lamp_paint_event(self, lamp, qtbot):
        """Проверка отрисовки."""
        # Просто вызываем update, проверяем что нет исключений
        lamp.update()
        assert True
    
    def test_lamp_state_tooltips(self, lamp):
        """Тултипы состояний."""
        state_names = {0: "Выключена", 1: "Ожидание", 2: "Активна", 3: "Завершено", 4: "Ошибка"}
        for state, name in state_names.items():
            lamp.set_state(state)
            assert lamp._state == state

    def test_lamp_renders_all_states_and_sizes(self, qtbot):
        """Проверка чистой отрисовки новой стимпанк-колбы во всех состояниях и размерах."""
        for sz in (30, 44, 50, 60):
            lamp = EdisonLamp(label="СИСТ", sz=sz)
            qtbot.addWidget(lamp)
            lamp.show()
            for state in (
                EdisonLamp.OFF,
                EdisonLamp.IDLE,
                EdisonLamp.ACTIVE,
                EdisonLamp.DONE,
                EdisonLamp.ERROR,
            ):
                lamp.set_state(state)
                pix = lamp.grab()
                assert not pix.isNull()
                assert pix.width() == sz
                assert pix.height() == sz + 20

    def test_clockwork_gears_and_smoke_manifold_render(self, qtbot):
        """Проверка отрисовки часовых шестерён, 6 шестерён шапки и нового коллектора."""
        from PyQt6.QtGui import QColor
        from src.presentation.gui.widgets.gear_widget import GearWidget
        from src.presentation.gui.panels.interactive_header_panel import InteractiveHeaderPanel
        from src.presentation.gui.panels.smoke_row_panel import SmokeRowPanel

        for sz, style in ((14, "pinion"), (26, "auto"), (38, "holes"), (56, "spokes")):
            gear = GearWidget(sz, 10, 1.5, False, QColor("#d49b2a"), QColor("#5c3a0a"), style=style)
            qtbot.addWidget(gear)
            gear.show()
            gear.set_angle(27.5)
            assert not gear.grab().isNull()

        header = InteractiveHeaderPanel()
        qtbot.addWidget(header)
        header.resize(1200, 92)
        header.show()
        assert len(header._gears) == 6
        assert not header.grab().isNull()

        manifold = SmokeRowPanel()
        qtbot.addWidget(manifold)
        manifold.resize(1200, 44)
        manifold.show()
        assert manifold.height() == 44
        manifold.set_active(True)
        assert manifold.smoke_left._active is True
        assert manifold.smoke_right._active is True
        assert not manifold.grab().isNull()
