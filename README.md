# 🎩 File Sorter Pro Steampunk

Механический Сортировщик Файлов в стиле стимпанк (PyQt6 + Clean Architecture).

## Запуск

### Способ 1 — двойной клик (Windows)
Запустите `E:\Steampunk\run.bat`.

### Способ 2 — из терминала (PowerShell / CMD)
```powershell
cd E:\Steampunk
python launchers/gui_app.py
```

## Установка зависимостей
```powershell
cd E:\Steampunk
pip install -r requirements.txt
```

## Функции
- ⚙️ Сортировка файлов по категориям и датам
- 🔎 Поиск и удаление дубликатов
- 📊 Мониторинг оборудования (CPU, RAM, Disk, GPU)
- 🚂 Анимированный паровоз прогресса, Nixie-дисплеи и часы

## Требования
- Python 3.10+ (проверено на Python 3.14.3)
- Windows 10/11
- PyQt6 и зависимости из `requirements.txt`

## Структура проекта `E:\Steampunk`
- `launchers/` — точки входа (`gui_app.py`)
- `src/` — код приложения (Clean Architecture: `domain`, `application`, `infrastructure`, `presentation`, `shared`, `bootstrap`)
- `assets/` — иконки и графика (`icon.ico`, `locomotive.png`)
- `scripts/` — проверки архитектуры, размеров файлов и утилиты (`auto_backup.ps1`)
- `tests/` — модульные и интеграционные тесты (`pytest`)
- `docs/` — документация и руководства
- `run.bat` — быстрый запуск GUI

## Автор
Яковлев Антон | 2026
