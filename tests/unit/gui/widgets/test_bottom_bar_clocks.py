# -*- coding: utf-8 -*-
"""Тесты стимпанк-панелей нижней строки: Выполнено, Осталось (ETA) и Хронометр."""
from datetime import datetime

from src.presentation.gui.widgets.steampunk_datetime_widget import SteampunkDateTimeWidget
from src.presentation.gui.widgets.steampunk_eta_widget import SteampunkEtaWidget
from src.presentation.gui.widgets.steampunk_percent_widget import SteampunkPercentWidget


def test_percent_widget_renders_all_ranges(qtbot):
    w = SteampunkPercentWidget()
    qtbot.addWidget(w)
    w.resize(196, 80)
    w.show()
    assert w.height() == 80

    for val, expected in ((-5, 0), (0, 0), (1, 1), (64, 64), (100, 100), (140, 100)):
        w.set_value(val)
        assert w._value == expected
        pix = w.grab()
        assert not pix.isNull()


def test_eta_widget_renders_digital_clock_and_formats(qtbot):
    w = SteampunkEtaWidget()
    qtbot.addWidget(w)
    w.resize(226, 80)
    w.show()
    assert w.height() == 80

    assert w._format_eta(0) == "—"
    assert "45 с" == w._format_eta(45)
    assert "1 ч 2 м 5 с" == w._format_eta(3725)

    for secs, digits in ((0, "--:--:--"), (45, "00:00:45"), (3725, "01:02:05"), (999999, "99:59:59")):
        w.set_eta_seconds(secs)
        assert w._clock_digits() == digits
        assert not w.grab().isNull()


def test_datetime_widget_renders_chronometer_and_pulse(qtbot):
    w = SteampunkDateTimeWidget()
    qtbot.addWidget(w)
    w.resize(232, 80)
    w.show()
    assert w.height() == 80

    for sec in (32, 33):
        dt = datetime(2026, 12, 10, 2, 48, sec)
        w.set_time(dt)
        assert w._current_time == dt
        assert not w.grab().isNull()
