"""
Модуль: nixie_display.py
Слой: presentation.gui.widgets
Назначение: Виджет Nixie-дисплея для отображения чисел в стиле газоразрядных индикаторов.
           Состоит из отдельных ламп (NixieTube) и контейнера (NixieDisplay).

           УЛУЧШЕНО:
           - Единый таймер мерцания на все лампы (вместо N таймеров)
           - Компактное форматирование больших чисел (1.2K, 3.4M, 5.6B)
           - Защита от стробоскопа (debounce 200 мс)
           - Удалён мёртвый код
           - Оптимизирована перерисовка (batch repaint)
           - Централизованные константы из ui_timing.py

Зависимости: PyQt6, theme, math, time
"""

import math
import time
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor,
    QLinearGradient, QRadialGradient, QFont, QPainterPath
)
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QVBoxLayout

from src.presentation.gui.theme import C
from src.shared.constants.ui_timing import (
    NIXIE_DEBOUNCE_MS,
    NIXIE_FLICKER_INTERVAL_MS
)


class NixieTube(QWidget):
    """
    Одна Nixie-лампа — отображает один символ (цифру, пробел, '-').

    Анимации:
    - Внешнее мерцание управляется родителем (единый таймер)
    - Вспышка при смене символа (150 мс)

    Оптимизация:
    - Нет собственных таймеров — экономия ресурсов
    - Перерисовка только при изменении состояния
    """

    def __init__(self, char: str = "0", tube_w: int = 20, parent=None):
        super().__init__(parent)

        # Валидация
        if tube_w < 12:
            raise ValueError(f"NixieTube: width must be >= 12, got {tube_w}")

        self._char = char
        self._glow = 1.0       # Базовая яркость (0.0-1.0)
        self._flash = 0.0      # Интенсивность вспышки (0.0-1.0)
        self._flash_active = False  # Флаг: идёт ли сейчас вспышка

        self.setFixedSize(tube_w, int(tube_w * 1.9))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)

    def set_char(self, c: str):
        """
        Устанавливает символ в лампе. Вызывает вспышку при изменении.

        Args:
            c: Символ (цифра '0'-'9', пробел ' ', или '-')
        """
        if self._char == c:
            return  # Нет изменений — не перерисовываем

        self._char = c
        self._trigger_flash()
        self.update()

    def _trigger_flash(self):
        """
        Запускает вспышку только если предыдущая завершилась.
        Предотвращает стробоскопический эффект при частых обновлениях.
        """
        if not self._flash_active:
            self._flash = 0.5
            self._flash_active = True
            self._flash_timer.start(150)
            self.update()

    def _clear_flash(self):
        """Гашение вспышки."""
        self._flash = 0.0
        self._flash_active = False
        self.update()

    def set_glow(self, value: float):
        """
        Устанавливает яркость мерцания (вызывается из NixieDisplay).
        НЕ вызывает update() — контейнер сам перерисуется батчем.

        Args:
            value: Яркость 0.0-1.0
        """
        self._glow = max(0.0, min(1.0, value))
        # update() вызывает контейнер, а не каждая лампа отдельно

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # ── Основание (керамика/металл) ──
        base_h = h * 0.15
        p.setBrush(QBrush(C.BG_DARK))
        p.setPen(QPen(C.BR_DARK, 1))
        p.drawRoundedRect(QRectF(w * 0.1, h - base_h - 2, w * 0.8, base_h), 2, 2)

        # ── Стеклянная колба ──
        flask = QPainterPath()
        flask.addRoundedRect(QRectF(2, 2, w - 4, h - base_h - 4), 8, 8)

        fg = QLinearGradient(0, 0, w, 0)
        fg.setColorAt(0, QColor(40, 30, 20, 180))
        fg.setColorAt(0.5, QColor(20, 15, 10, 150))
        fg.setColorAt(1, QColor(40, 30, 20, 180))
        p.fillPath(flask, QBrush(fg))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(100, 80, 60, 100), 1.2))
        p.drawPath(flask)

        # ── Внутренняя сетка (анод) ──
        p.setPen(QPen(QColor(150, 120, 80, 30), 0.5))
        grid_step = 4
        for x in range(int(w * 0.2), int(w * 0.8), grid_step):
            p.drawLine(x, int(h * 0.1), x, int(h * 0.7))
        for y in range(int(h * 0.1), int(h * 0.7), grid_step):
            p.drawLine(int(w * 0.2), y, int(w * 0.8), y)

        # ── Неоновое свечение цифры ──
        if self._char.strip():
            # Яркость = базовая + вспышка (ограничена 1.0)
            brightness = min(1.0, self._glow + self._flash)
            alpha = int(brightness * 255)

            # Заднее широкое свечение
            glow1 = QRadialGradient(QPointF(w / 2, h / 2), w * 0.8)
            glow1.setColorAt(0, QColor(255, 100, 0, int(80 * brightness)))
            glow1.setColorAt(1, QColor(255, 60, 0, 0))
            p.setBrush(QBrush(glow1))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(0, h * 0.1, w, h * 0.6))

            # Шрифт цифры
            f = QFont("Georgia", int(h * 0.45), QFont.Weight.Bold)
            p.setFont(f)

            # Размытый контур (Outer Glow)
            p.setPen(QPen(QColor(255, 120, 0, int(150 * brightness)), 3))
            p.drawText(QRectF(0, h * 0.05, w, h * 0.65),
                       Qt.AlignmentFlag.AlignCenter, self._char)

            # Основная яркая нить
            p.setPen(QPen(QColor(255, 200, 150, alpha)))
            p.drawText(QRectF(0, h * 0.05, w, h * 0.65),
                       Qt.AlignmentFlag.AlignCenter, self._char)

        # ── Стеклянные блики ──
        glare = QLinearGradient(w * 0.2, 0, w * 0.5, 0)
        glare.setColorAt(0, QColor(255, 255, 255, 40))
        glare.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(glare))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(w * 0.15, h * 0.1, w * 0.15, h * 0.5), 4, 4)

        p.end()


class NixieDisplay(QWidget):
    """
    Ряд Nixie-ламп для отображения чисел с форматированием и анимацией.

    Улучшения:
    - Единый таймер мерцания на все лампы (вместо N отдельных)
    - Компактное форматирование: 1 234 567 → 1.2M при переполнении
    - Debounce 200 мс для предотвращения стробоскопа
    - Удалён мёртвый код

    Использование:
        display = NixieDisplay("КОЛИЧЕСТВО ФАЙЛОВ", tube_size=20, num_tubes=6)
        display.set_value(123456)  # Обновляет дисплей
    """

    # Константы
    DEBOUNCE_MS = NIXIE_DEBOUNCE_MS              # Минимальный интервал между обновлениями
    FLICKER_INTERVAL_MS = NIXIE_FLICKER_INTERVAL_MS  # Частота обновления мерцания
    MAX_DISPLAY_VALUE = 999999  # Максимум для num_tubes=6 без суффиксов

    def __init__(self, title: str = "", tube_size: int = 20, num_tubes: int = 6, parent=None):
        super().__init__(parent)

        # Валидация
        if num_tubes < 1 or num_tubes > 12:
            raise ValueError(f"NixieDisplay: num_tubes must be 1-12, got {num_tubes}")
        if tube_size < 12:
            raise ValueError(f"NixieDisplay: tube_size must be >= 12, got {tube_size}")

        self._title = title
        self._num_tubes = num_tubes
        self._tube_size = tube_size
        self._value = None

        # Debounce с отложенным доотправлением последнего значения
        self._last_update_time = 0.0
        self._pending_value = None
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._flush_pending_value)

        # Единый таймер мерцания для всех ламп (запускается в showEvent)
        self._animations_enabled = True
        self._flicker_timer = QTimer(self)
        self._flicker_timer.timeout.connect(self._update_flicker)

        # Фазы мерцания для каждой лампы (чтобы мерцали несинхронно)
        self._flicker_phases: list[float] = []

        # ── Вертикальный layout ──
        lo = QVBoxLayout(self)
        lo.setContentsMargins(4, 2, 4, 2)
        lo.setSpacing(1)

        # ── Заголовок ──
        if title:
            tl = QLabel(title)
            tl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl.setStyleSheet(
                "font-family:'Courier New'; font-size:8px; font-weight:bold; "
                "color:#a08050; letter-spacing:1px; background:transparent;"
            )
            lo.addWidget(tl)

        # ── Ряд ламп ──
        tubes_w = QWidget()
        tubes_w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        tl2 = QHBoxLayout(tubes_w)
        tl2.setContentsMargins(0, 0, 0, 0)
        tl2.setSpacing(1)

        self._tubes: list[NixieTube] = []
        for i in range(num_tubes):
            t = NixieTube(" ", tube_size)
            self._tubes.append(t)
            tl2.addWidget(t)
            # Случайная фаза мерцания (0-2π) для каждой лампы
            self._flicker_phases.append(math.pi * 2 * i / num_tubes)

        lo.addWidget(tubes_w)

    def _update_flicker(self):
        """
        Оптимизированное мерцание — один repaint на контейнер вместо N repaint'ов ламп.
        Проверяет изменилась ли яркость достаточно сильно (>0.01) перед обновлением.
        """
        now = time.time()
        needs_repaint = False

        for i, tube in enumerate(self._tubes):
            # Синусоидальное мерцание с индивидуальной фазой
            phase = self._flicker_phases[i] + now * 3.7  # 3.7 Гц
            new_glow = 0.85 + 0.15 * math.sin(phase)  # 0.7-1.0

            # Обновляем только если изменение значительное
            if abs(tube._glow - new_glow) > 0.01:
                tube._glow = new_glow
                needs_repaint = True

        # ОДИН repaint на весь контейнер вместо N repaint'ов ламп
        if needs_repaint:
            self.update()

    def _flush_pending_value(self):
        if self._pending_value is not None:
            val = self._pending_value
            self._pending_value = None
            self.set_value(val, force=True)

    def set_value(self, val, force: bool = False):
        """
        Устанавливает числовое значение с debounce и компактным форматированием.
        Гарантирует доставку последнего значения даже при частых обновлениях.
        """
        now = time.time()
        elapsed_ms = (now - self._last_update_time) * 1000.0
        if not force and elapsed_ms < self.DEBOUNCE_MS:
            self._pending_value = val
            if not self._debounce_timer.isActive():
                self._debounce_timer.start(max(20, int(self.DEBOUNCE_MS - elapsed_ms)))
            return
        self._pending_value = None
        if self._debounce_timer.isActive():
            self._debounce_timer.stop()
        self._last_update_time = now

        # Валидация и преобразование
        if isinstance(val, (int, float)):
            int_val = int(val)
        else:
            try:
                int_val = int(val)
            except (ValueError, TypeError):
                int_val = 0

        # Ограничение диапазона
        int_val = max(0, min(9_999_999_999, int_val))  # 0..9.9B

        if int_val == self._value:
            return  # Нет изменений

        self._value = int_val

        # ── Форматирование ──
        s = self._format_value(int_val)

        # ── Обновление ламп ──
        for i, tube in enumerate(self._tubes):
            char = s[i] if i < len(s) else ' '
            tube.set_char(char)

    def _format_value(self, value: int) -> str:
        """
        Форматирует число для отображения в Nixie-лампах длиной ровно <= num_tubes.
        Исключает обрезку правых разрядов на 5-ламповых дисплеях (12345 -> "12345",
        123456 -> "123K").
        """
        spaced = f"{value:,}".replace(",", " ")
        if len(spaced) <= self._num_tubes:
            return spaced.rjust(self._num_tubes)

        plain = str(value)
        if len(plain) <= self._num_tubes:
            return plain.rjust(self._num_tubes)

        for threshold, suffix in ((1_000_000_000, "G"), (1_000_000, "M"), (1_000, "K")):
            if value >= threshold:
                scaled = value / threshold
                s = f"{scaled:.0f}{suffix}" if scaled >= 10 else f"{scaled:.1f}{suffix}"
                if len(s) > self._num_tubes:
                    s = f"{int(scaled)}{suffix}"
                if len(s) <= self._num_tubes:
                    return s.rjust(self._num_tubes)
                break

        scaled = value / 1_000
        s = f"{int(scaled)}K"
        return s[-self._num_tubes:].rjust(self._num_tubes)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if not self._animations_enabled:
            self._flicker_timer.stop()
            for tube in getattr(self, "_tubes", []):
                tube.set_glow(1.0)
            self.update()
        elif self.isVisible() and not self._flicker_timer.isActive():
            self._flicker_timer.start(self.FLICKER_INTERVAL_MS)

    def flash(self):
        """Принудительная вспышка всех ламп (для привлечения внимания)."""
        for tube in self._tubes:
            tube._trigger_flash()

    def showEvent(self, event):
        """Запускает мерцание когда виджет становится видимым."""
        super().showEvent(event)
        if self._animations_enabled and not self._flicker_timer.isActive():
            self._flicker_timer.start(self.FLICKER_INTERVAL_MS)

    def hideEvent(self, event):
        """Останавливает мерцание когда виджет скрыт (экономия CPU)."""
        super().hideEvent(event)
        self._flicker_timer.stop()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон с градиентом
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#1a0c04"))
        g.setColorAt(1, QColor("#0e0804"))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 6, 6)
        p.fillPath(path, QBrush(g))

        # Рамка
        p.setPen(QPen(C.BR_DARK, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Нижнее свечение
        gg = QLinearGradient(0, h * 0.7, 0, h)
        gg.setColorAt(0, QColor(255, 80, 0, 0))
        gg.setColorAt(1, QColor(255, 80, 0, 30))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(gg))
        p.drawPath(path)

        p.end()
