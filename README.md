# 🎩 File Sorter Pro Steampunk

Механический Сортировщик Файлов в стиле стимпанк (PyQt6 + Clean Architecture).

## Запуск

### Вариант 1 — Готовый EXE для Windows (без установки Python)
1. Перейдите в раздел релизов: https://github.com/Kapitoshkago86/Steampunk-File-Sorter/releases/latest
2. Скачайте файл **`FileSorterPro.exe`**.
3. Запустите его двойным кликом.

### Вариант 2 — Из исходников Python (для разработки и правок)
1. Клонируйте репозиторий или скачайте ZIP-архив:
```powershell
git clone https://github.com/Kapitoshkago86/Steampunk-File-Sorter.git
cd Steampunk-File-Sorter
```
2. Установите зависимости (один раз):
```powershell
pip install -r requirements.txt
```
3. Запустите программу двойным кликом по **`run.bat`** или из терминала:
```powershell
python launchers/gui_app.py
```

Для самостоятельной пересборки `.exe` используйте:
```powershell
python build_exe.py --clean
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
