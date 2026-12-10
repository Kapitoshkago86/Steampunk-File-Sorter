# 🎯 ПЛАН УЛУЧШЕНИЯ ВЕРХНЕЙ ПАНЕЛИ (HEADER)
**Дата:** 6 апреля 2026 г.  
**Область:** `header_panel.py`, `interactive_header_panel.py`, `gear_widget.py`, `edison_lamp.py`, `nixie_display.py`  
**Цель:** Улучшить дизайн, код и интерактивность до уровня 9/10

---

## 📊 ТЕКУЩЕЕ СОСТОЯНИЕ

| Аспект | Оценка | Проблема |
|--------|--------|----------|
| Визуальный дизайн | 9/10 | Отлично, но нет анимации нагрева |
| Качество кода | 7/10 | Хардкод, нет валидации |
| Интерактивность | 5/10 | Нет обратной связи при клике |
| Информативность | 6/10 | Мало метрик, нет подписей |

**Итого:** 6.8/10 → **Цель:** 9.0/10

---

# 🎨 ЧАСТЬ 1: УЛУЧШЕНИЕ ДИЗАЙНА

## 1.1. Анимация нагрева заклёпок

### Что сейчас:
- Заклёпки статичны, всегда одного цвета

### Что будет:
- При активной операции заклёпки "нагреваются" (от тёмного к оранжевому)
- Интенсивность зависит от загрузки (progress %)

### Реализация:
```python
# В header_panel.py, метод paintEvent:
def paintEvent(self, event):
    # ... существующий код ...
    
    # Цвет заклёпок зависит от активности
    if hasattr(self, '_activity_level'):
        # 0.0 = холодные, 1.0 = раскалённые
        heat = self._activity_level
        r = int(100 + heat * 155)  # 100 → 255
        g = int(60 + heat * 140)   # 60 → 200
        b = int(10 + heat * 20)    # 10 → 30
        rivet_color = QColor(r, g, b)
    else:
        rivet_color = QColor("#f8e878")
    
    # Используем rivet_color в градиенте
    rg.setColorAt(0.0, rivet_color.lighter(120))
    rg.setColorAt(1.0, rivet_color.darker(160))
```

### Метод обновления:
```python
def set_activity_level(self, level: float):
    """Устанавливает уровень активности (0.0-1.0) для нагрева заклёпок."""
    self._activity_level = max(0.0, min(1.0, level))
    self.update()
```

---

## 1.2. Пульсация медных труб

### Что сейчас:
- Трубы статичны, градиент фиксированный

### Что будет:
- Лёгкая пульсация блика (синусоида, период 3 сек)
- Создаёт эффект "работающего механизма"

### Реализация:
```python
# В header_panel.py, __init__:
from PyQt6.QtCore import QTimer
import math
import time

self._pipe_timer = QTimer(self)
self._pipe_timer.timeout.connect(self._animate_pipes)
self._pipe_timer.start(50)  # 20 FPS

def _animate_pipes(self):
    """Обновляет фазу пульсации труб."""
    self._pipe_phase = (math.sin(time.time() * 2) + 1) / 2  # 0.0-1.0
    self.update()

# В paintEvent, при рисовании труб:
# Пульсирующий блик
glow_alpha = int(30 + self._pipe_phase * 40)  # 30-70
pipe_highlight = QColor(255, 220, 100, glow_alpha)
p.fillRect(pipe_area, QBrush(pipe_highlight))
```

---

## 1.3. Улучшенная лампа статуса

### Что сейчас:
- Мгновенная смена цвета без перехода
- ERROR/DONE без специальной анимации

### Что будет:
- Плавный градиентный переход (300 мс)
- ERROR — быстрое мигание (тревожный сигнал)
- DONE — плавное затухание за 2 сек
- Подпись под лампой с расшифровкой

### Реализация:
```python
# В edison_lamp.py:
from PyQt6.QtCore import QPropertyAnimation, QEasingCurve

class EdisonLamp(QWidget):
    # Новые состояния анимации
    def __init__(self, label="", sz=42, parent=None):
        super().__init__(parent)
        # ... существующий код ...
        
        # Анимация перехода цвета
        self._transition_duration = 300  # мс
        self._target_color = None
        self._current_color = QColor("#0a0604")
        
        # Подпись состояния
        self._status_label = QLabel("", self)
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setStyleSheet(
            "font-family: 'Courier New'; font-size: 7px; "
            "color: #a08050; background: transparent;"
        )
        
    def set_state(self, state: int):
        old_state = self._state
        self._state = state
        
        # Анимация перехода
        self._animate_color_transition(state)
        
        # Обновляем подпись
        self._update_status_label(state)
        
        # Специальная анимация для ERROR/DONE
        if state == self.ERROR:
            self._start_error_animation()
        elif state == self.DONE:
            self._start_done_fadeout()
    
    def _animate_color_transition(self, state):
        """Плавный переход цвета за 300 мс."""
        target = self._get_color_for_state(state)
        
        # Создаём анимацию
        self._color_anim = QPropertyAnimation(self, b"_color_interpolant")
        self._color_anim.setDuration(self._transition_duration)
        self._color_anim.setStartValue(0.0)
        self._color_anim.setEndValue(1.0)
        self._color_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._color_anim.start()
        
        self._from_color = self._current_color
        self._to_color = target
    
    def _update_status_label(self, state):
        """Обновляет текстовую подпись состояния."""
        status_map = {
            self.OFF:    ("ВЫКЛ", "#666"),
            self.IDLE:   ("ОЖИДАНИЕ", "#c89020"),
            self.ACTIVE: ("АКТИВНО", "#ff8c00"),
            self.DONE:   ("ЗАВЕРШЕНО", "#40e820"),
            self.ERROR:  ("ОШИБКА", "#e83010"),
        }
        text, color = status_map.get(state, ("???", "#fff"))
        self._status_label.setText(text)
        self._status_label.setStyleSheet(
            f"color: {color}; font-weight: bold;"
        )
```

---

## 1.4. Дополнительные Nixie-дисплеи

### Что сейчас:
- 4 дисплея: ФАЙЛОВ, МБ ВСЕГО, ДУБЛИКАТ, КБ/С

### Что будет:
- 6 дисплеев: + ETA (минуты), % (прогресс)
- Tooltip с расшифровкой для каждого
- Sparkline-мини-график под каждым (опционально)

### Реализация:
```python
# В header_panel.py, __init__:
# Добавляем 2 новых дисплея
self.nixie_eta = NixieDisplay(title="ETA МИН", tube_size=22, num_tubes=4, parent=self)
self.nixie_percent = NixieDisplay(title="%", tube_size=20, num_tubes=3, parent=self)

# Добавляем в layout
nixie_layout.addWidget(self.nixie_eta)
nixie_layout.addWidget(self.nixie_percent)

# Методы обновления
def set_eta_minutes(self, minutes: int):
    self.nixie_eta.set_value(minutes)
    self.nixie_eta.setToolTip(f"Осталось времени: {minutes} мин")

def set_progress_percent(self, percent: int):
    self.nixie_percent.set_value(percent)
    self.nixie_percent.setToolTip(f"Выполнено: {percent}%")
```

---

## 1.5. Улучшённый заголовок

### Что сейчас:
- 3 строки текста, все статичны
- Третья строка дублирует первую

### Что будет:
- 2 строки: название + версия (динамическая)
- Клик → About Dialog
- Оперативная информация в реальном времени

### Реализация:
```python
# В _TitleWidget, __init__:
from src.version import __version__

# УДАЛЯЕМ: title_third (дублирующая строка)

# ОБНОВЛЯЕМ: title_sub с динамической версией
self.title_sub.setText(
    f"ПАРОВАЯ ВЫЧИСЛИТЕЛЬНАЯ МАШИНА  ·  ВЕРСИЯ {__version__}  ·  Yakovlev Anton"
)

# ДОБАВЛЯЕМ: строка статуса операции
self.status_line = QLabel("⚙ Готов к работе  |  Выберите папку для обработки")
self.status_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
self.status_line.setStyleSheet(
    "font-family: 'Courier New'; font-size: 9px; "
    "color: #c09050; background: transparent;"
)
layout.addWidget(self.status_line)

# Клик → About Dialog
def mousePressEvent(self, event):
    if event.button() == Qt.MouseButton.LeftButton:
        # Сигнал для открытия About
        self.show_about_requested.emit()

show_about_requested = pyqtSignal()

# Метод обновления статуса
def set_operation_status(self, text: str):
    self.status_line.setText(text)
```

---

# 💻 ЧАСТЬ 2: УЛУЧШЕНИЕ КОДА

## 2.1. Устранение хардкода

### Проблема:
- Версия "I.0" захардкожена
- Дата "XIII.IX.MCMLXXXVI" захардкодена
- Цвета в нескольких местах дублируются

### Решение:
```python
# Создать config файл: header_config.py
HEADER_CONFIG = {
    "title_main": "МЕХАНИЧЕСКИЙ СОРТИРОВЩИК ФАЙЛОВ",
    "title_sub_template": "ПАРОВАЯ ВЫЧИСЛИТЕЛЬНАЯ МАШИНА  ·  ВЕРСИЯ {version}  ·  {author}",
    "author": "Yakovlev Anton",
    "colors": {
        "pipe_base": "#1a0e00",
        "pipe_highlight": "#f0d060",
        "rivet_cold": "#f8e878",
        "rivet_hot": "#ff6400",
    },
    "animation": {
        "pipe_pulse_period": 3.0,  # секунды
        "color_transition_ms": 300,
        "error_blink_hz": 2.0,
    },
    "layout": {
        "gear_left_count": 3,
        "gear_right_count": 3,
        "nixie_tube_size": 22,
    }
}

# Использовать в коде:
from .header_config import HEADER_CONFIG

self.title_sub.setText(
    HEADER_CONFIG["title_sub_template"].format(
        version=__version__,
        author=HEADER_CONFIG["author"]
    )
)
```

---

## 2.2. Валидация входных данных

### Проблема:
- NixieDisplay.set_value() не проверяет тип
- GearWidget.size может быть < 10
- EdisonLamp.state может быть вне диапазона

### Решение:
```python
# В nixie_display.py:
def set_value(self, val):
    """Устанавливает числовое значение с валидацией."""
    if not isinstance(val, (int, float)):
        try:
            val = float(val)
        except (ValueError, TypeError):
            logger.warning(f"NixieDisplay: invalid value {val}, using 0")
            val = 0
    
    if val < -9999999 or val > 99999999:
        logger.warning(f"NixieDisplay: value {val} out of range, showing ---")
        self._show_error()
        return
    
    self._value = int(val)
    # ... остальной код ...

# В gear_widget.py:
def __init__(self, size: int = 40, ...):
    if size < 10:
        raise ValueError(f"Gear size must be >= 10, got {size}")
    if num_teeth < 4:
        raise ValueError(f"Gear must have >= 4 teeth, got {num_teeth}")
    # ... остальной код ...

# В edison_lamp.py:
def set_state(self, state: int):
    valid_states = {self.OFF, self.IDLE, self.ACTIVE, self.DONE, self.ERROR}
    if state not in valid_states:
        logger.warning(f"EdisonLamp: invalid state {state}, using OFF")
        state = self.OFF
    self._state = state
    self.update()
```

---

## 2.3. Логирование

### Проблема:
- Нет логирования ошибок
- Невозможно отладить проблемы

### Решение:
```python
# Добавить во все виджеты:
from loguru import logger

class GearWidget(QWidget):
    def __init__(self, ...):
        logger.debug(f"GearWidget init: size={size}, teeth={num_teeth}")
        # ...
    
    def mousePressEvent(self, event):
        logger.debug(f"GearWidget clicked: {self._label}")
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

class NixieDisplay(QWidget):
    def set_value(self, val):
        logger.debug(f"NixieDisplay set_value: {val}")
        # ...
```

---

## 2.4. Оптимизация производительности

### Проблема:
- Шестерни вращаются постоянно (30 FPS), даже когда не видны
- Nixie мерцание работает всегда

### Решение:
```python
# В GearWidget:
def showEvent(self, event):
    """Запускает анимацию когда виджет виден."""
    super().showEvent(event)
    self._timer.start(33)

def hideEvent(self, event):
    """Останавливает анимацию когда виджет скрыт."""
    super().hideEvent(event)
    self._timer.stop()

# В NixieTube:
def showEvent(self, event):
    super().showEvent(event)
    self._flicker_t.start(random.randint(3000, 6000))

def hideEvent(self, event):
    super().hideEvent(event)
    self._flicker_t.stop()
```

---

## 2.5. Type Hints и Docstrings

### Проблема:
- Не все методы имеют type hints
- Docstrings неполные

### Решение:
```python
from typing import Optional, Dict, Any, Tuple

class HeaderPanel(QWidget):
    """
    Верхняя панель главного окна.
    
    Содержит:
    - Декоративные шестерни (6 шт)
    - Лампу состояния Эдисона
    - Заголовок программы
    - Nixie-дисплеи с метриками
    
    Сигналы:
    - expert_mode_requested: при клике на большие шестерни
    - log_requested: при клике на средние шестерни
    """
    
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        """
        Инициализация верхней панели.
        
        Args:
            parent: Родительский виджет (обычно QMainWindow)
        """
        super().__init__(parent)
        # ...
    
    def set_files(self, count: int) -> None:
        """
        Обновляет счётчик файлов на Nixie-дисплее.
        
        Args:
            count: Количество обработанных файлов
        """
        self.nixie_files.set_value(count)
```

---

# 🔘 ЧАСТЬ 3: УЛУЧШЕНИЕ ИНТЕРАКТИВНОСТИ (КНОПКИ)

## 3.1. Шестерни: Визуальная обратная связь при клике

### Что сейчас:
- Клик обрабатывается, но визуально ничего не меняется

### Что будет:
- При нажатии шестерня "вдавливается" (сдвиг на 2px)
- Цвет меняется на более тёмный на 150 мс
- Звук щелчка механизма (опционально)

### Реализация:
```python
# В gear_widget.py:
class GearWidget(QWidget):
    clicked = pyqtSignal()
    
    def __init__(self, ...):
        super().__init__()
        # ... существующий код ...
        
        # Состояния взаимодействия
        self._is_pressed = False
        self._is_hovered = False
        
        # Звук клика (опционально)
        self._click_sound = None
        try:
            from PyQt6.QtMultimedia import QSoundEffect
            from PyQt6.QtCore import QUrl
            self._click_sound = QSoundEffect()
            sound_path = Path(__file__).parent.parent.parent.parent / "sounds" / "gear_click.wav"
            if sound_path.exists():
                self._click_sound.setSource(QUrl.fromLocalFile(str(sound_path)))
        except ImportError:
            pass  # Звук не доступен
    
    def mousePressEvent(self, event):
        """Обработка нажатия с визуальным эффектом."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_pressed = True
            self.update()  # Перерисовать в "нажатом" состоянии
            
            # Воспроизвести звук
            if self._click_sound and self._click_sound.isLoaded():
                self._click_sound.play()
            
            # Отправить сигнал клика
            self.clicked.emit()
            
            # Вернуть в нормальное состояние через 150 мс
            QTimer.singleShot(150, self._release_press)
        
        super().mousePressEvent(event)
    
    def _release_press(self):
        """Возвращает шестерню в нормальное состояние."""
        self._is_pressed = False
        self.update()
    
    def enterEvent(self, event):
        """Обработка наведения мыши."""
        self._is_hovered = True
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()
    
    def leaveEvent(self, event):
        """Обработка ухода мыши."""
        self._is_hovered = False
        self.update()
    
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        sz = min(self.width(), self.height())
        outer = sz * 0.48
        body = sz * 0.35
        
        # Смещение при нажатии
        if self._is_pressed:
            p.translate(2, 2)  # Сдвиг "вдавливания"
        
        # Усиление блика при наведении
        if self._is_hovered:
            highlight_alpha = 80
        else:
            highlight_alpha = 55
        
        # ... остальной код рисования с учётом highlight_alpha ...
        
        # Фаска-блик (верхняя дуга)
        p.setPen(QPen(QColor(255, 255, 255, highlight_alpha), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(
            QRectF(-body + 1.5, -body + 1.5, body * 2 - 3, body * 2 - 3),
            50 * 16, 170 * 16
        )
        
        p.end()
```

---

## 3.2. Шестерни: Информативные Tooltip

### Что сейчас:
- "Декоративная шестерня" — бесполезно

### Что будет:
- "⚙ Экспертный режим — Нажмите для настроек"
- "📋 Бортовой журнал — Нажмите для просмотра событий"
- "⚙ Декоративный элемент — Вращается для красоты"

### Реализация:
```python
# В interactive_header_panel.py:
def __init__(self, parent=None):
    super().__init__(parent)
    
    # Собираем шестерни
    self._gears: list[GearWidget] = []
    self._collect_gears(self.layout())
    
    if len(self._gears) >= 6:
        # Большие шестерни (0 и 5) → Экспертный режим
        expert_tooltip = (
            "⚙ ЭКСПЕРТНЫЙ РЕЖИМ\n\n"
            "Нажмите для открытия расширенных настроек:\n"
            "• Обработка файлов\n"
            "• Производительность\n"
            "• Медиафайлы"
        )
        self._gears[0].setToolTip(expert_tooltip)
        self._gears[5].setToolTip(expert_tooltip)
        self._gears[0].clicked.connect(self.expert_mode_requested.emit)
        self._gears[5].clicked.connect(self.expert_mode_requested.emit)
        
        # Средние шестерни (1 и 4) → Журнал событий
        log_tooltip = (
            "📋 БОРТОВОЙ ЖУРНАЛ\n\n"
            "Нажмите для просмотра событий:\n"
            "• Ошибки и предупреждения\n"
            "• Информация о файлах\n"
            "• Экспорт в CSV/HTML"
        )
        self._gears[1].setToolTip(log_tooltip)
        self._gears[4].setToolTip(log_tooltip)
        self._gears[1].clicked.connect(self.log_requested.emit)
        self._gears[4].clicked.connect(self.log_requested.emit)
        
        # Маленькие шестерни (2 и 3) → Декоративные
        decor_tooltip = (
            "⚙ ДЕКОРАТИВНЫЙ ЭЛЕМЕНТ\n\n"
            "Эта шестерня вращается для создания\n"
            "атмосферы работающего механизма.\n"
            "Клик не выполняет действий."
        )
        self._gears[2].setToolTip(decor_tooltip)
        self._gears[3].setToolTip(decor_tooltip)
```

---

## 3.3. Лампа статуса: Клик → Расшифровка

### Что сейчас:
- Лампа просто светится, нет взаимодействия

### Что будет:
- Клик по лампе → Tooltip с подробной расшифровкой
- Двойной клик → Диалог статуса системы

### Реализация:
```python
# В edison_lamp.py:
class EdisonLamp(QWidget):
    status_details_requested = pyqtSignal()
    
    def __init__(self, label="", sz=42, parent=None):
        super().__init__(parent)
        # ... существующий код ...
        
        # Включаем отслеживание двойного клика
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._on_single_click)
        self._click_count = 0
    
    def mousePressEvent(self, event):
        """Обработка кликов с различением одинарного/двойного."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_count += 1
            
            if self._click_count == 1:
                # Запускаем таймер ожидания второго клика
                self._click_timer.start(300)  # 300 мс на двойной клик
            elif self._click_count >= 2:
                # Двойной клик
                self._click_timer.stop()
                self._click_count = 0
                self.status_details_requested.emit()
    
    def _on_single_click(self):
        """Одинарный клик — показать подробный tooltip."""
        self._click_count = 0
        
        status_info = {
            self.OFF:    "ВЫКЛЮЧЕНА\nСистема не активна",
            self.IDLE:   "ОЖИДАНИЕ\nГотова к работе. Выберите папку.",
            self.ACTIVE: "АКТИВНА\nИдёт обработка файлов...",
            self.DONE:   "ЗАВЕРШЕНО\nОперация выполнена успешно!",
            self.ERROR:  "ОШИБКА\nПроизошла ошибка. Проверьте журнал.",
        }
        
        detailed_tooltip = status_info.get(self._state, "НЕИЗВЕСТНО")
        self.setToolTip(detailed_tooltip)
        QToolTip.showText(self.mapToGlobal(self.rect().center()), detailed_tooltip)
    
    def set_state(self, state: int):
        """Обновляет состояние и стандартный tooltip."""
        self._state = state
        self.update()
        
        # Базовый tooltip
        state_names = {
            self.OFF:    "⭕ Выключена",
            self.IDLE:   "🟡 Ожидание",
            self.ACTIVE: "🟠 Активна",
            self.DONE:   "🟢 Завершено",
            self.ERROR:  "🔴 Ошибка",
        }
        self.setToolTip(state_names.get(state, "❓ Неизвестно"))
```

---

## 3.4. Nixie-дисплеи: Клик → Подробная информация

### Что сейчас:
- Просто показывают числа

### Что будет:
- Клик → Tooltip с детальной расшифровкой
- Двойной клик → Диалог с историей значений

### Реализация:
```python
# В nixie_display.py:
class NixieDisplay(QWidget):
    detail_requested = pyqtSignal(str)  # сигнал с именем метрики
    
    def __init__(self, title="", tube_size=26, num_tubes=6, parent=None):
        super().__init__(parent)
        # ... существующий код ...
        
        # История значений (последние 20)
        self._value_history: list[int] = []
        self._max_history = 20
        
        # Клик для подробностей
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._show_detail_tooltip)
        self._click_count = 0
    
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_count += 1
            if self._click_count == 1:
                self._click_timer.start(300)
            elif self._click_count >= 2:
                self._click_timer.stop()
                self._click_count = 0
                # Сигнал для открытия диалога истории
                self.detail_requested.emit(self._title)
    
    def set_value(self, val):
        """Устанавливает значение и сохраняет в историю."""
        # ... существующий код ...
        
        # Сохраняем в историю
        self._value_history.append(int_val)
        if len(self._value_history) > self._max_history:
            self._value_history.pop(0)
    
    def _show_detail_tooltip(self):
        """Показывает подробный tooltip с историей."""
        self._click_count = 0
        
        # Строим tooltip
        tooltip_lines = [
            f"📊 {self._title.upper()}",
            f"Текущее значение: {self._value:,}",
            f"Минимум: {min(self._value_history):,}" if self._value_history else "",
            f"Максимум: {max(self._value_history):,}" if self._value_history else "",
        ]
        
        if len(self._value_history) >= 2:
            trend = self._value_history[-1] - self._value_history[-2]
            if trend > 0:
                tooltip_lines.append(f"Тренд: ↑ +{trend:,}")
            elif trend < 0:
                tooltip_lines.append(f"Тренд: ↓ {trend:,}")
            else:
                tooltip_lines.append("Тренд: → без изменений")
        
        tooltip = "\n".join(filter(None, tooltip_lines))
        self.setToolTip(tooltip)
        QToolTip.showText(self.mapToGlobal(self.rect().center()), tooltip)
```

---

## 3.5. Заголовок: Клик → About Dialog

### Что сейчас:
- Заголовок не интерактивный

### Что будет:
- Клик → About Dialog с информацией о программе
- Hover → Подсветка рамки

### Реализация:
```python
# В header_panel.py:
class _TitleWidget(QWidget):
    about_requested = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        # ... существующий код ...
        
        self._is_hovered = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    
    def enterEvent(self, event):
        self._is_hovered = True
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()
    
    def leaveEvent(self, event):
        self._is_hovered = False
        self.update()
    
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.about_requested.emit()
    
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        
        # Пергаментный градиент
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.00, QColor("#1e1204"))
        bg.setColorAt(0.30, QColor("#2c1a08"))
        bg.setColorAt(0.50, QColor("#2a1806"))
        bg.setColorAt(0.70, QColor("#261408"))
        bg.setColorAt(1.00, QColor("#1a0e04"))
        p.setBrush(QBrush(bg))
        
        # Рамка (усиливается при наведении)
        if self._is_hovered:
            border_color = QColor("#e8c848")
            border_width = 2
        else:
            border_color = QColor("#7a5010")
            border_width = 1
        
        p.setPen(QPen(border_color, border_width))
        p.drawRoundedRect(1, 1, w - 2, h - 2, 4, 4)
        
        # ... остальной код ...
        
        p.end()
```

---

# 📅 ПЛАН РЕАЛИЗАЦИИ

## Этап 1: Критические улучшения (1-2 дня)

### Задачи:
- [ ] 1.1 Визуальная обратная связь шестерней при клике
- [ ] 1.2 Информативные tooltip для шестерней
- [ ] 1.3 Подпись у лампы статуса
- [ ] 1.4 Валидация входных данных

### Результат:
- Пользователь видит эффект от кликов
- Понятно, что делает каждая шестерня
- Лампа показывает текстовый статус

---

## Этап 2: Важные улучшения (2-3 дня)

### Задачи:
- [ ] 2.1 Динамическая версия в заголовке
- [ ] 2.2 Анимация переходов лампы (300 мс)
- [ ] 2.3 ERROR — быстрое мигание
- [ ] 2.4 DONE — плавное затухание
- [ ] 2.5 Логирование во всех виджетах

### Результат:
- Плавные анимации состояний
- Версия обновляется автоматически
- Ошибки логируются

---

## Этап 3: Визуальные улучшения (2-3 дня)

### Задачи:
- [ ] 3.1 Анимация нагрева заклёпок
- [ ] 3.2 Пульсация медных труб
- [ ] 3.3 Дополнительные Nixie-дисплеи (ETA, %)
- [ ] 3.4 Улучшенный заголовок (2 строки + статус)

### Результат:
- "Живой" механизм с нагревом
- Больше метрик на виду
- Оперативный статус в заголовке

---

## Этап 4: Расширенная интерактивность (2-3 дня)

### Задачи:
- [ ] 4.1 Клик по лампе → Расшифровка состояния
- [ ] 4.2 Двойной клик по лампе → Диалог статуса
- [ ] 4.3 Клик по Nixie → Tooltip с историей
- [ ] 4.4 Двойной клик по Nixie → Диалог истории
- [ ] 4.5 Клик по заголовку → About Dialog

### Результат:
- Каждый элемент кликабельный
- Подробная информация по клику
- История значений в графиках

---

## Этап 5: Оптимизация и полировка (1-2 дня)

### Задачи:
- [ ] 5.1 Пауза анимации при невидимости
- [ ] 5.2 Type Hints везде
- [ ] 5.3 Docstrings во всех методах
- [ ] 5.4 Header Config файл
- [ ] 5.5 Тестирование на разных разрешениях

### Результат:
- Меньше CPU потребления
- Читаемый код
- Конфигурация в одном месте

---

# 📊 ОЖИДАЕМЫЕ РЕЗУЛЬТАТЫ

| Аспект | Было | Станет |
|--------|------|--------|
| Визуальный дизайн | 9/10 | **9.5/10** |
| Качество кода | 7/10 | **9/10** |
| Интерактивность | 5/10 | **9/10** |
| Информативность | 6/10 | **9/10** |
| Производительность | 7/10 | **9/10** |

### **ИТОГО: 6.8/10 → 9.1/10** ✅

---

# 🎯 ИТОГОВЫЙ ЧЕК-ЛИСТ

## Дизайн:
- [ ] Заклёпки нагреваются при активности
- [ ] Трубы пульсируют (3 сек период)
- [ ] Лампа: плавные переходы состояний
- [ ] ERROR мигает, DONE затухает
- [ ] 6 Nixie-дисплеев (+ ETA, %)
- [ ] Заголовок: 2 строки + оперативный статус

## Код:
- [ ] Config файл для констант
- [ ] Валидация всех входных данных
- [ ] Логирование в каждом виджете
- [ ] Type Hints во всех методах
- [ ] Docstrings в классах и методах
- [ ] Пауза анимации при hideEvent

## Интерактивность:
- [ ] Шестерни: эффект нажатия (150 мс)
- [ ] Шестерни: звук щелчка
- [ ] Шестерни: информативные tooltip
- [ ] Лампа: клик → расшифровка
- [ ] Лампа: двойной клик → диалог
- [ ] Nixie: клик → история значений
- [ ] Nixie: двойной клик → диалог истории
- [ ] Заголовок: клик → About Dialog

---

**Всего задач:** 28  
**Оценка времени:** 8-13 дней  
**Приоритет:** Этапы 1-2 (критические) → 3-4 (важные) → 5 (полировка)
