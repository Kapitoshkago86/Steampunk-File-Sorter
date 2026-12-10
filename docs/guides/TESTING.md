# 🧪 TESTING.md — Руководство по тестированию

**Версия:** 1.1.0  
**Дата обновления:** 2026-03-21  
**Статус:** Актуально

---

## 📋 Содержание

1. [Быстрый старт](#быстрый-старт)
2. [Типы тестов](#типы-тестов)
3. [Написание тестов](#написание-тестов)
4. [Запуск тестов](#запуск-тестов)
5. [Покрытие кода](#покрытие-кода)
6. [Интеграционное тестирование](#интеграционное-тестирование)
7. [CI/CD](#ci/cd)
8. [Лучшие практики](#лучшие-практики)

---

## 🚀 Быстрый старт

### Запуск всех тестов

```bash
pytest
```

### Запуск с подробным выводом

```bash
pytest -v
```

### Запуск с покрытием

```bash
pytest --cov=src --cov-report=html
```

### Запуск конкретных тестов

```bash
# Конкретный файл
pytest tests/test_categorizer.py -v

# Конкретный тест
pytest tests/test_categorizer.py::TestCategorizer::test_categorize_jpg -v

# По имени теста
pytest -k "test_categorize" -v
```

---

## 📊 Типы тестов

### Unit-тесты

Тестируют отдельные модули и функции.

**Расположение:** `tests/test_*.py`

**Пример:**
```python
# tests/test_categorizer.py
def test_categorize_jpg(categorizer, temp_image_file):
    file_item = FileItem.from_path(temp_image_file)
    category, subcategory = categorizer.categorize(file_item)
    assert category == CATEGORY_PHOTO_VIDEO
```

### Integration-тесты

Тестируют взаимодействие модулей.

**Расположение:** `tests/test_acceptance.py`

**Пример:**
```python
# tests/test_acceptance.py
def test_T1_photo_with_exif_date(temp_dir, categorizer, metadata_reader):
    """Тест T1: Фото с EXIF датой должно быть отсортировано по дате съёмки."""
    # Создаётся тестовое изображение с EXIF
    # Запускается сканирование
    # Проверяется что файл перемещён в папку с датой из EXIF
```

### Performance-тесты

Тестируют производительность.

**Расположение:** `tests/test_performance.py`

**Пример:**
```python
# tests/test_performance.py
def test_categorization_speed(categorizer, mixed_files_factory):
    """Тест скорости категоризации."""
    files = mixed_files_factory()
    start = time.time()
    for file_path in files:
        file_item = FileItem.from_path(file_path)
        categorizer.categorize(file_item)
    elapsed = time.time() - start
    assert elapsed < 1.0  # Менее 1 секунды
```

---

## ✍️ Написание тестов

### Структура теста (AAA Pattern)

```python
# tests/test_categorizer.py
class TestCategorizer:
    """Тесты для Categorizer."""

    def test_categorize_jpg(self, categorizer, temp_image_file):
        """Тест категоризации JPG файлов."""
        # Arrange (Подготовка)
        file_item = FileItem.from_path(temp_image_file)

        # Act (Действие)
        category, subcategory = categorizer.categorize(file_item)

        # Assert (Проверка)
        assert category == CATEGORY_PHOTO_VIDEO
        assert subcategory == "Фотографии"
```

### Фикстуры

Используйте готовые фикстуры из `conftest.py`:

| Фикстура | Описание |
|----------|----------|
| `temp_dir` | Временная директория |
| `temp_file` | Временный файл |
| `temp_image_file` | Временное изображение (JPEG) |
| `temp_pdf_file` | Временный PDF файл |
| `categorizer` | Настроенный Categorizer |
| `mime_detector` | MimeDetector |
| `signature_scanner` | SignatureScanner |
| `composite_detector` | CompositeDetector |
| `default_settings` | Настройки по умолчанию |
| `sample_file_item` | Тестовый FileItem |
| `mock_file_item_factory` | Фабрика FileItem |
| `duplicate_files_factory` | Фабрика дубликатов |
| `mixed_files_factory` | Фабрика смешанных файлов |

**Пример использования:**
```python
def test_example(
    temp_dir,              # Временная директория
    temp_image_file,       # Временное изображение
    categorizer,           # Настроенный Categorizer
    default_settings,      # Настройки по умолчанию
):
    ...
```

### Параметризированные тесты

```python
@pytest.mark.parametrize('ext,expected_category,expected_subcategory', [
    ('jpg', CATEGORY_PHOTO_VIDEO, 'Фотографии'),
    ('png', CATEGORY_PHOTO_VIDEO, 'Фотографии'),
    ('mp4', CATEGORY_PHOTO_VIDEO, 'Видео'),
    ('docx', CATEGORY_DOCUMENTS, 'Текстовые документы'),
    ('pdf', CATEGORY_DOCUMENTS, 'PDF'),
    ('mp3', CATEGORY_AUDIO, 'Музыка'),
    ('flac', CATEGORY_AUDIO, 'Аудио высокого качества'),
    ('zip', CATEGORY_ARCHIVES, 'Архивы'),
    ('py', CATEGORY_CODE, 'Python'),
    ('xyz', CATEGORY_OTHER, 'Прочее'),
])
def test_categorize_extensions(self, categorizer, ext, expected_category, expected_subcategory):
    """Тест категоризации различных расширений."""
    file_item = mock_file_item_factory(extension=ext)
    category, subcategory = categorizer.categorize(file_item)
    assert category == expected_category
    assert subcategory == expected_subcategory
```

### Тесты исключений

```python
def test_file_not_exists(self):
    """Тест: файл не существует."""
    with pytest.raises(FileNotFoundError):
        FileItem.from_path(Path("nonexistent.txt"))

def test_permission_error(self, mocker):
    """Тест: ошибка доступа к файлу."""
    mocker.patch('pathlib.Path.stat', side_effect=PermissionError)
    file_item = FileItem.from_path(Path("protected.txt"))
    assert file_item.error is not None
```

### Моки и патчи

```python
def test_with_mock(self, mocker):
    """Тест с использованием моков."""
    # Мок функции
    mock_func = mocker.patch('module.function', return_value=42)
    
    # Мок объекта
    mock_obj = mocker.Mock()
    mock_obj.method.return_value = "result"
    
    # Assert
    mock_func.assert_called_once()
```

---

## ▶️ Запуск тестов

### Базовые команды

```bash
# Все тесты
pytest

# С выводом
pytest -v

# С остановкой на первой ошибке
pytest -x

# Вывод локальных переменных при ошибке
pytest -l

# Только упавшие тесты (после первого прогона)
pytest --lf
```

### Запуск конкретных тестов

```bash
# Конкретный файл
pytest tests/test_categorizer.py

# Конкретный класс
pytest tests/test_categorizer.py::TestCategorizer

# Конкретный тест
pytest tests/test_categorizer.py::TestCategorizer::test_categorize_jpg

# По имени теста
pytest -k "test_categorize"

# По маркеру
pytest -m "not slow"
```

### Параллельный запуск

```bash
# Установка pytest-xdist
pip install pytest-xdist

# Запуск в 4 потока
pytest -n 4

# Авто-определение количества потоков
pytest -n auto
```

---

## 📈 Покрытие кода

### Базовое использование

```bash
# С отчётом в терминале
pytest --cov=src

# С HTML отчётом
pytest --cov=src --cov-report=html

# С XML отчётом (для CI)
pytest --cov=src --cov-report=xml

# Комбинированный отчёт
pytest --cov=src --cov-report=term-missing --cov-report=html
```

### Конфигурация coverage

Создайте `.coveragerc`:

```ini
[run]
source = src
omit = 
    */tests/*
    */__pycache__/*
    */conftest.py
    */site-packages/*

[report]
exclude_lines =
    pragma: no cover
    def __repr__
    raise NotImplementedError
    if TYPE_CHECKING:
    if __name__ == .__main__.:

[html]
directory = htmlcov
```

### Минимальное покрытие

```bash
# Требовать минимум 80% покрытия
pytest --cov=src --cov-fail-under=80
```

---

## 🔗 Интеграционное тестирование

### Тест полного цикла

```python
# tests/test_integration/test_full_workflow.py
import pytest
from pathlib import Path
from src.bootstrap.container import DIContainer

class TestFullWorkflow:
    """Интеграционные тесты полного цикла."""
    
    def test_scan_dedup_sort(self, temp_dir, default_settings):
        """Тест: сканирование → дедупликация → сортировка."""
        # Подготовка тестовых файлов
        self._create_test_files(temp_dir)
        
        # Инициализация
        container = DIContainer(settings=default_settings)
        
        # Сканирование
        files = container.sorting_orchestrator.execute_scan(temp_dir)
        assert len(files) > 0
        
        # Дедупликация
        found, removed, saved, errors = container.sorting_orchestrator.execute_dedup(files)
        assert found >= 0
        
        # Сортировка
        result = container.sorting_orchestrator.execute_sort(files, temp_dir / "sorted")
        assert result.files_moved > 0
```

### Фикстуры для интеграционных тестов

```python
# tests/test_integration/conftest.py
import pytest
from pathlib import Path

@pytest.fixture
def integration_environment(temp_dir):
    """Создаёт окружение для интеграционных тестов."""
    # Создание структуры файлов
    (temp_dir / "images").mkdir()
    (temp_dir / "documents").mkdir()
    (temp_dir / "mixed").mkdir()
    
    return {
        'source': temp_dir,
        'dest': temp_dir / "sorted",
        'logs': temp_dir / "logs"
    }
```

---

## 🔄 CI/CD

### GitHub Actions

```yaml
# .github/workflows/tests.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: windows-latest
    strategy:
      matrix:
        python-version: ["3.10", "3.11"]
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest pytest-cov
    
    - name: Run tests
      run: |
        pytest --cov=src --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml
```

### Pre-commit хуки

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-json
  
  - repo: https://github.com/psf/black
    rev: 23.12.0
    hooks:
      - id: black
  
  - repo: https://github.com/pycqa/isort
    rev: 5.13.2
    hooks:
      - id: isort
  
  - repo: https://github.com/pycqa/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
  
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.7.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
```

---

## 🐛 Отладка тестов

### Вывод отладочной информации

```python
def test_debug_example(caplog):
    import logging
    caplog.set_level(logging.DEBUG)
    
    # Логирование в тесте
    logger.debug("Отладочное сообщение")
    
    # Проверка логов
    assert "Отладочное сообщение" in caplog.text
```

### Пост-мортем отладка

```bash
# Остановка на ошибке для отладки
pytest --pdb

# Отладка конкретного теста
pytest --pdb tests/test_example.py::test_example
```

---

## 📊 Метрики качества

### Чек-лист перед коммитом

- [ ] Все тесты проходят
- [ ] Покрытие не уменьшилось
- [ ] Нет предупреждений от линтеров
- [ ] Документация обновлена

### Команды для проверки

```bash
# Все тесты
pytest

# Покрытие
pytest --cov=src --cov-fail-under=80

# Линтеры
flake8 src/ tests/
mypy src/
black --check src/ tests/
isort --check-only src/ tests/

# Всё вместе
pre-commit run --all-files
```

---

**Версия документа:** 1.1.0  
**Дата обновления:** 2026-03-21  
**Авторы:** Яковлев Антон Дмитриевич

---

## 🚂 ПЛАНЫ НА ПАРОВОЗ (detailed_train_progress.py)

**Файл:** `src/presentation/gui/widgets/detailed_train_progress.py`  
**Строк:** 1341  
**Статус:** ⚠️ НЕ ТРОГАТЬ ПО ЗАПРОСУ ПОЛЬЗОВАТЕЛЯ

### Что планировалось сделать:

1. **Разделить на модули (4 часа):**
   - `train_base.py` — базовый класс паровоза
   - `train_graphics.py` — графика и отрисовка
   - `train_animation.py` — анимация движения
   - `train_particles.py` — система частиц (дым, пар)
   - `train_config.py` — конфигурация и настройки

2. **Улучшить производительность (2 часа):**
   - Оптимизировать отрисовку (кэширование поверхностей)
   - Уменьшить количество перерисовок
   - Добавить FPS limiter

3. **Добавить тесты (2 часа):**
   - Unit-тесты для системы частиц
   - Integration-тесты для анимации
   - Performance-тесты для FPS

4. **Добавить документацию (1 час):**
   - Docstrings для всех публичных методов
   - Примеры использования
   - Комментарии к сложной логике

### Почему не трогать:

- Паровоз — это **ключевая особенность UI** в стиле стимпанк
- Сложная анимация требует тщательной проработки
- Риск нарушить визуальную составляющую приложения
- Требуется дополнительное тестирование на разных разрешениях

### Когда можно улучшить:

- После завершения всех критических исправлений
- При добавлении новых функций (например, разные типы паровозов)
- При возникновении проблем с производительностью
- По запросу пользователя

---

**Конец документа**
