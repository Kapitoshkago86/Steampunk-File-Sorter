# Инструкция для AI-разработчика: File Sorter Pro — Steampunk Edition (`E:\Steampunk`)

> Этот документ предназначен для локальных и облачных нейросетей-ассистентов.  
> **ЧИТАЙ ВНИМАТЕЛЬНО ПЕРЕД ЛЮБЫМ ИЗМЕНЕНИЕМ КОДА.**

---

## 1. Суть программы

**File Sorter Pro — Steampunk Edition** — настольное Windows-приложение на **Python 3.14 + PyQt6** для сканирования папок, поиска/удаления дубликатов (с опциональным GPU/OpenCL) и транзакционной сортировки файлов по категориям и датам в интерфейсе стимпанк («Аналитическая Машина» с паровозом, манометрами, Nixie-лампами и лампами Эдисона).

- **Главная точка входа:** `launchers/gui_app.py`
- **Сборка зависимостей (DI):** `src/bootstrap/container.py` (`DIContainer`)
- **Каркас окна:** `src/presentation/gui/views/main_window.py` (`AnalyticalEngine`)
- **Основное окно приложения:** `src/presentation/gui/integrated_window.py` (`IntegratedSorterWindow`)
- **Стиль и тема:** `src/presentation/gui/styles.qss`, `src/presentation/gui/theme.py` (`C`), `src/presentation/gui/widgets/steampunk_chrome.py`

---

## 2. Чистая архитектура (Clean Architecture)

Проект разделён на строгие слои. Правила импорта автоматически проверяются скриптом `python scripts/check_architecture.py`.

| Слой | Путь | Разрешено импортировать | СТРОГО ЗАПРЕЩЕНО |
|---|---|---|---|
| **Shared** | `src/shared/` | `stdlib`, `src.shared` | `PyQt6`, `presentation`, `domain`, `application`, `infrastructure`, `bootstrap` |
| **Domain** | `src/domain/` | `stdlib`, `src.domain`, `src.shared` | `PyQt6`, `presentation`, `application`, `infrastructure`, `bootstrap` |
| **Application** | `src/application/` | `stdlib`, `src.domain`, `src.application`, `src.shared` | `PyQt6`, `presentation`, `infrastructure`, `bootstrap` |
| **Infrastructure** | `src/infrastructure/` | `stdlib`, сторонние библиотеки, `src.domain`, `src.application`, `src.infrastructure`, `src.shared` | `presentation`, `bootstrap` |
| **Presentation** | `src/presentation/` | Всё из `src.*` кроме `bootstrap` | Прямая бизнес-логика сортировки/хэширования в виджетах |
| **Bootstrap** | `src/bootstrap/` | Все слои `src.*` (связывает зависимости в `DIContainer`) | GUI-разметка внутри контейнера |

**Ключевой принцип:** слой `application` работает с файловой системой, детекторами, кэшем и процессорами **только через абстрактные интерфейсы** из `src/domain/interfaces/`.

---

## 3. Структура каталогов проекта

```text
E:\Steampunk\
├── launchers/
│   └── gui_app.py                 # Точка входа GUI (QApplication, styles.qss, DIContainer)
├── scripts/
│   ├── check_architecture.py      # Проверка границ слоёв Clean Architecture (exit 1 при ошибке)
│   ├── check_file_sizes.py        # Проверка лимита строк (<= 800 строк на файл)
│   ├── auto_backup.ps1            # Резервное копирование проекта
│   └── build_release.ps1          # Сборка релиза
├── src/
│   ├── shared/                    # Общие утилиты без Qt:
│   │   ├── constants/             # categories.py, months.py, ui_timing.py
│   │   ├── exceptions/            # error_codes.py
│   │   └── utils/                 # path_utils.py, format_utils.py, progress_tracker.py, throttle.py
│   ├── domain/                    # Ядро предметной области:
│   │   ├── entities/              # FileItem
│   │   ├── interfaces/            # ABC/Protocol (detector, file_operations, file_processors, ...)
│   │   └── services/              # Categorizer
│   ├── application/               # Сценарии использования:
│   │   ├── dtos/                  # SortResult
│   │   ├── use_cases/             # scan_folder.py, deduplicate.py, sort_folder.py
│   │   └── orchestrators/         # sorting_orchestrator.py
│   ├── infrastructure/            # Реализации и внешние адаптеры:
│   │   ├── cache/                 # SQLite ScanCache и ScanCacheManager
│   │   ├── config/                # AppSettings, SettingsData
│   │   ├── detectors/             # MimeDetector, SignatureScanner, CompositeDetector
│   │   ├── file_system/           # FileOperations (atomic_move, same-volume os.replace)
│   │   ├── hardware/              # HardwareCollector, HardwareInfoService, DiskDetector
│   │   ├── logging/               # loguru + InterceptHandler
│   │   ├── metadata/              # ExifReader (Pillow, exifread, MediaInfo, mutagen)
│   │   ├── processors/            # GenericProcessor, MediaProcessor, DuplicateRemoverImpl, GPUHasher
│   │   └── services/              # FileSortingService (QThread), TimeService
│   ├── bootstrap/
│   │   └── container.py           # DIContainer
│   └── presentation/gui/          # Интерфейс PyQt6:
│       ├── styles.qss, theme.py   # Стимпанк-палитра C и глобальный QSS
│       ├── integrated_window.py   # Главное окно приложения
│       ├── panels/                # header_panel, smoke_row_panel, left_panel, center_panel, right_panel, bottom_bar
│       ├── views/                 # main_window (AnalyticalEngine), диалоги (expert_mode, event_log, preview, system_summary, backup_warning)
│       ├── widgets/               # NixieDisplay, Manometer, EdisonLamp, GearWidget, SteamButton, LogPanel, steampunk_chrome, ...
│       ├── widgets/locomotive/    # Модульный паровоз: config, kinematics, particles, painters/, widget.py
│       ├── controllers/           # MVC-контроллеры
│       └── utils/                 # hotkeys.py, window_state.py
└── tests/                         # Unit- и интеграционные тесты (pytest)
```

---

## 4. ЧЕГО ДЕЛАТЬ НЕЛЬЗЯ (Запреты)

1. **НЕ превышай лимит 800 строк в одном `.py`-файле.** Если файл близок к 800 строкам (например `integrated_window.py` или `system_summary_dialog.py`), выноси логику в отдельный хелпер/модуль.
2. **НЕ импортируй `PyQt6` или `src.presentation.*` в слои `shared`, `domain`, `application`, `infrastructure`.**
3. **НЕ переписывай файл целиком, если нужно изменить одну функцию.** Делай точечные правки, сохраняя существующие комментарии, сигнатуры методов, имена сигналов и виджетов.
4. **НЕ ломай защиту от многопоточных гонок (TOCTOU):**
   - В `SortFolderUseCase._perform_move` резервирование целевых путей идёт строго под `self._dest_lock` через `normalize_dest_key(...)` и `get_unique_destination(..., reserved=self._reserved_dests)`. Не удаляй эту проверку.
5. **НЕ трогай виджеты Qt напрямую из рабочих потоков** (`ThreadPoolExecutor`, `threading.Thread`, `FileSortingWorker`). Передавай данные в GUI **только через `pyqtSignal`**.
6. **НЕ вызывай `pythoncom.CoInitialize()` / `CoUninitialize()` в главном Qt-потоке** — на Windows это ломает COM/`IUnknown` и приводит к `access violation`. Используй `CoInitialize()` только если `threading.current_thread() is not threading.main_thread()`, предварительно обнуляя WMI-ссылки.
7. **НЕ перехватывай системное копирование `Ctrl+C` в `HotkeyManager`.** Для отмены операций настроены `Escape` и `Ctrl+Shift+C`.
8. **НЕ используй относительные пути вида `Path("logs/...")` или `Path("config/...")`.** Всегда используй `get_app_data_dir()` из `src/shared/utils/path_utils.py`, чтобы приложение работало и в dev-режиме, и после сборки в `.exe` (`PyInstaller` / `sys._MEIPASS`).
9. **НЕ глотай ошибки молча (`except Exception: pass`)** в новой бизнес-логике — логируй через `logger.debug` / `logger.warning` / `logger.error`.
10. **НЕ удаляй существующие тесты** и не заявляй, что всё работает, без запуска проверки.

---

## 5. Как правильно вносить изменения (Пошаговый алгоритм)

1. **Сначала прочитай нужный файл и его тесты** (`tests/`), чтобы понять существующий контракт.
2. **Определи правильный слой:**
   - Работа с путями/форматированием без Qt → `src/shared/utils/`
   - Правила и сущности → `src/domain/`
   - Сценарий операции → `src/application/use_cases/`
   - Работа с ОС/БД/оборудованием → `src/infrastructure/`
   - Кнопки, панели, диалоги → `src/presentation/gui/`
3. **Соблюдай единый стимпанк-дизайн GUI:**
   - Цвета бери из `src/presentation/gui/theme.py` (`C.BR_BASE`, `C.CU_MID`, `C.TXT_GOLD`, `C.LED_*`, `C.BG_*`).
   - Для рамок, клёпаных заголовков, медных разделителей и тумблеров используй `src/presentation/gui/widgets/steampunk_chrome.py` (`RivetedSectionHeader`, `CopperPipeDivider`, `BrassPanelFrame`, `StatusPlaque`, `LedFilterCheckBox`).
   - Для кнопок используй `SteamButton`, для уведомлений — `SteamMessageBox`.
4. **Проверь изменения обязательным набором команд** (см. раздел 7).

---

## 6. Что ещё можно и нужно улучшить в программе (План развития)

Если пользователь просит «улучшить программу», бери задачи из этого списка приоритетов:

### Приоритет A — Доработка подключённых настроек и функционала
- **Неиспользуемые настройки `SettingsData` (`src/infrastructure/config/app_settings.py`):**
  - `preview_mode` и `read_only_mode`: сейчас поддерживаются в `DeduplicateUseCase` и `integrated_window.py`; нужно полноценно поддержать dry-run в `SortFolderUseCase` (симуляция перемещения с показом плана без реального переноса).
  - `io_buffer_size_kb`: передавать размер буфера чтения из настроек в `FileOperations` и `DuplicateRemoverImpl`.
  - `skip_locked_files`: пропускать заблокированные файлы при сортировке/сканировании с подсчётом в `files_skipped`, не запуская откат.
  - `auto_shorten_long_paths` и `max_path_length`: при превышении порога безопасно укорачивать имя файла перед записью.
  - `minimize_to_tray` и `close_to_tray`: реализовать `QSystemTrayIcon` в `IntegratedSorterWindow`.
  - `enable_animations`: управлять таймерами анимации `GearWidget`, `EdisonLamp`, `Manometer`, `DetailedSteamLocomotive` в зависимости от настройки.
- **Журнал операций (`FileOperations.journal_path`):** реализовать запись реально выполненных перемещений в JSONL-журнал для истории и ручного/повторного отката.

### Приоритет B — UX, диалоги и доступность
- **`PreviewDialog` (`src/presentation/gui/views/preview_dialog.py`):** расширить предпросмотр текста/кода, аудио-тегов (`mutagen`) и PDF.
- **Клавиатурная доступность:** добавить `Qt.FocusPolicy.TabFocus`, обработку `Space`/`Enter` и `accessibleName` в `GearWidget`, `EdisonLamp`, `CategoryRow`, `DiskCard`, а также визуальную рамку фокуса в `SteamButton.paintEvent`.
- **`LeftPanel` QSS:** заменить замену строк `.replace("color:#ff6060;", ...)` на динамическое Qt-свойство `setProperty("error", True/False)` + правило из `styles.qss`.
- **`BackupWarningDialog`:** привести внутренний стиль диалога к цветам из `theme.py` и `styles.qss`.

### Приоритет C — Декомпозиция, чистка кода и тесты
- **Декомпозиция крупных файлов** (поддерживая запас ниже 800 строк): разгрузить `integrated_window.py` (794 строки) и `system_summary_dialog.py` (790 строк), вынеся вспомогательные классы/потоки в отдельные модули.
- **Удаление осиротевших виджетов после проверки:** в `src/presentation/gui/widgets/` лежат неиспользуемые старые виджеты (`steampunk_eta_display.py`, `percentage_display.py`, `steampunk_clock.py`, `green_nixie_tube.py`, `bar_gauge.py`, `system_card.py`), заменённые на `SteampunkEtaWidget`, `SteampunkPercentWidget`, `SteampunkDateTimeWidget`, `NixieDisplay`.
- **Чистка импортов и типизации:** убирать неиспользуемые импорты (`flake8` `F401`) и ошибки `mypy`.
- **Покрытие тестами:** расширять unit-тесты для `hardware_provider.py`, `disk_detector.py`, `exif_reader.py`, `preview_dialog.py`, `gpu_hasher.py`.

---

## 7. Обязательные команды проверки (Windows PowerShell)

Запускай **после каждой правки**:

```powershell
# 1. Проверка синтаксиса всех Python-файлов
$pyFiles = Get-ChildItem -Path src,launchers,scripts,tests -Recurse -Filter *.py | ForEach-Object { $_.FullName }
python -m py_compile $pyFiles

# 2. Критические ошибки линтера
python -m flake8 src launchers --count --select=E9,F63,F7,F82 --show-source --statistics

# 3. Проверка Clean Architecture и лимита 800 строк
python scripts/check_architecture.py
python scripts/check_file_sizes.py

# 4. Полный прогон тестов (headless Qt)
$env:QT_QPA_PLATFORM="offscreen"
python -m pytest tests/ --tb=short -q
```
