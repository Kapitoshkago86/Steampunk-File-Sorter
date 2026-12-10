# 📊 API.md — Документация публичного API

## Обзор

Этот документ описывает публичный API проекта File Sorter Pro — Steampunk Edition.

---

## 📦 Основные модули

### Domain Layer

#### `src.domain.entities.file_item`

**FileItem** — сущность файла с метаданными.

```python
from src.domain.entities.file_item import FileItem
from pathlib import Path

# Создание из пути
file_item = FileItem.from_path(Path("test.jpg"), base_dir=Path("/data"))

# Атрибуты
file_item.path          # Path: Полный путь
file_item.name          # str: Имя файла
file_item.size          # int: Размер в байтах
file_item.extension     # str: Расширение
file_item.category      # str: Категория
file_item.subcategory   # str: Подкатегория
file_item.date_taken    # datetime: Дата съёмки (для медиа)

# Свойства
file_item.is_media      # bool: Является ли медиафайлом
file_item.mime_type     # str: MIME-тип
```

#### `src.domain.services.categorizer`

**Categorizer** — сервис категоризации файлов.

```python
from src.domain.services.categorizer import Categorizer
from src.infrastructure.detectors.composite_detector import CompositeDetector

# Создание
detector = CompositeDetector([mime_detector, signature_scanner])
categorizer = Categorizer(detector)

# Категоризация
category, subcategory = categorizer.categorize(file_item)
```

---

### Application Layer

#### `src.application.orchestrators.sorting_orchestrator`

**SortingOrchestrator** — координатор операций сортировки.

```python
from src.application.orchestrators.sorting_orchestrator import SortingOrchestrator

# Создание
orchestrator = SortingOrchestrator(
    categorizer=categorizer,
    metadata_reader=metadata_reader,
    media_processor=media_processor,
    generic_processor=generic_processor,
    file_ops=file_ops,
    duplicate_remover=duplicate_remover,
    settings=settings
)

# Операции
files = orchestrator.execute_scan(Path("/data"), progress_callback)
found, removed, saved, errors = orchestrator.execute_dedup(files, progress_callback)
result = orchestrator.execute_sort(files, Path("/sorted"), progress_callback)

# Управление
orchestrator.pause()
orchestrator.resume()
orchestrator.cancel()

# Статистика
stats = orchestrator.get_current_category_stats()
```

---

### Infrastructure Layer

#### `src.infrastructure.detectors.signature_scanner`

**SignatureScanner** — сканер сигнатур файлов.

```python
from src.infrastructure.detectors.signature_scanner import SignatureScanner

scanner = SignatureScanner(enable_cache=True)

# Определение MIME-типа
mime = scanner.detect(Path("file.jpg"))  # 'image/jpeg'

# Получение расширения
ext = scanner.get_extension(Path("file.jpg"))  # 'jpg'

# Получение обоих
mime, ext = scanner.get_mime_and_extension(Path("file.jpg"))
```

#### `src.infrastructure.processors.duplicate_remover`

**DuplicateRemover** — удаление дубликатов.

```python
from src.infrastructure.processors.duplicate_remover import DuplicateRemover

remover = DuplicateRemover(
    hash_algo='xxhash',
    use_trash=True,
    treat_empty_as_unique=True
)

# Поиск дубликатов
groups = remover.find_duplicates([Path("file1.txt"), Path("file2.txt")])

# Удаление
removed, freed_bytes, errors = remover.remove_duplicates(
    groups,
    keep_strategy='oldest',
    progress_callback=lambda cur, tot: print(f"{cur}/{tot}"),
    cancel_check=lambda: False
)
```

#### `src.infrastructure.file_system.file_operations`

**FileOperations** — операции с файлами.

```python
from src.infrastructure.file_system.file_operations import FileOperations

ops = FileOperations()

# Атомарное перемещение
result = ops.atomic_move(
    src=Path("source.txt"),
    dst=Path("dest.txt"),
    min_free_space_mb=100,
    secure_hash=False,
    preserve_metadata=True
)

# Проверка места
free = ops.get_free_space(Path("/"))

# Создание директории
ops.create_directory(Path("/new/folder"))
```

---

### Infrastructure Services

#### `src.infrastructure.services.session_recovery`

**SessionRecovery** — восстановление сессий.

```python
from src.infrastructure.services.session_recovery import SessionRecovery

recovery = SessionRecovery()

# Создание сессии
session_id = recovery.create_session(
    source_path=Path("/data"),
    dest_path=Path("/sorted"),
    mode='sort',
    settings=settings
)

# Обновление прогресса
recovery.update_progress(processed=500, total=1000, current_file="file.jpg")

# Обновление статистики
recovery.update_statistics(
    files_moved=400,
    errors_count=5
)

# Сохранение
recovery.save_session()

# Завершение
recovery.mark_completed()
recovery.mark_failed("Error message")
recovery.mark_stopped()

# Восстановление
session = recovery.load_last_session()
data = recovery.continue_session()
```

#### `src.infrastructure.logging.deleted_duplicates_log`

**DeletedDuplicatesLogger** — журнал удалений.

```python
from src.infrastructure.logging.deleted_duplicates_log import DeletedDuplicatesLogger

logger = DeletedDuplicatesLogger()

# Запись удаления
logger.log_deletion(
    file_path=Path("dup1.txt"),
    file_hash="abc123...",
    hash_algorithm="xxhash",
    group_id="group_1",
    originalkept_path=Path("original.txt"),
    size_bytes=1024,
    category="Документы",
    modified_time=datetime.now(),
    created_time=datetime.now(),
    reason="Дубликат"
)

# Статистика
stats = logger.get_statistics()

# Последние удаления
recent = logger.get_recent_deletions(limit=50)

# Экспорт
logger.export_to_csv(Path("deletions.csv"))
```

---

## 🔧 Утилиты

### `src.shared.utils.path_utils`

```python
from src.shared.utils.path_utils import (
    sanitize_filename,
    validate_path,
    is_subpath,
    get_unique_destination,
    ensure_max_path
)

# Санитизация имени
safe_name = sanitize_filename("file<>.txt")  # 'file__.txt'

# Валидация пути
is_valid = validate_path("C:/Users/test")

# Проверка вложенности
nested = is_subpath(Path("/parent"), Path("/parent/child"))

# Уникальное имя
unique_path = get_unique_destination(
    target_dir=Path("/dest"),
    filename="file.txt"
)  # Path("/dest/file (1).txt")

# Длинные пути (Windows)
long_path = ensure_max_path(Path("C:/very/long/path"))
```

### `src.shared.constants.categories`

```python
from src.shared.constants.categories import (
    CATEGORY_PHOTO_VIDEO,
    CATEGORY_DOCUMENTS,
    CATEGORY_AUDIO,
    CATEGORY_ARCHIVES,
    CATEGORY_INSTALLERS,
    CATEGORY_CODE,
    CATEGORY_OTHER,
    EXT_TO_CATEGORY,
    MIME_TO_CATEGORY,
    human_size,
    human_speed
)

# Категоризация по расширению
category = EXT_TO_CATEGORY.get('jpg')  # 'Фото и Видео'

# Категоризация по MIME
category = MIME_TO_CATEGORY.get('image/jpeg')  # 'Фото и Видео'

# Форматирование размера
size_str = human_size(1024 * 1024 * 500)  # '500 МБ'

# Форматирование скорости
speed_str = human_speed(1024 * 1024 * 50)  # '50.0 МБ/с'
```

---

## 📊 DI Container

### `src.bootstrap.container`

```python
from src.bootstrap.container import DIContainer

# Создание
container = DIContainer(settings=settings)

# Получение компонентов
detector = container.detector
categorizer = container.categorizer
metadata_reader = container.metadata_reader
media_processor = container.media_processor
generic_processor = container.generic_processor
duplicate_remover = container.duplicate_remover
file_ops = container.file_operations
sorting_orchestrator = container.sorting_orchestrator

# Все для окна
components = container.get_all_for_window()
```

---

## 🧪 Валидатор

### `src.bootstrap.validator`

```python
from src.bootstrap.validator import (
    validate_dependencies,
    validate_environment,
    print_validation_report
)

# Проверка зависимостей
result = validate_dependencies()

if not result.is_valid:
    print("Missing:", result.missing_critical)

# Полная проверка
result = validate_environment()
print_validation_report(result)
```

---

## 📋 Примеры использования

### Полный цикл сортировки

```python
from pathlib import Path
from src.bootstrap.container import DIContainer
from src.infrastructure.services.session_recovery import SessionRecovery

# Инициализация
container = DIContainer(settings={'remove_duplicates': True})
recovery = SessionRecovery()

# Создание сессии
session_id = recovery.create_session(
    source_path=Path("/data"),
    dest_path=Path("/sorted"),
    mode='sort',
    settings={}
)

# Сканирование
def progress_callback(current, total, stage, filename):
    print(f"{stage}: {current}/{total}")

files = container.sorting_orchestrator.execute_scan(
    Path("/data"),
    progress_callback
)

# Дедупликация
found, removed, saved, errors = container.sorting_orchestrator.execute_dedup(
    files,
    progress_callback
)

# Сортировка
result = container.sorting_orchestrator.execute_sort(
    files,
    Path("/sorted"),
    progress_callback
)

# Завершение
recovery.mark_completed()
```

---

**Версия API:** 1.1.0  
**Дата обновления:** 2026-03-19
