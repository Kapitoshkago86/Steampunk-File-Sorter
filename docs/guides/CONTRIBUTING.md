# 🤝 Руководство для контрибьюторов

Благодарим за интерес к проекту **File Sorter Pro — Steampunk Edition**!

Этот документ содержит правила и рекомендации для внесения вклада в проект.

## 📖 Содержание

1. [Как начать](#как-начать)
2. [Правила кода](#правила-кода)
3. [Процесс внесения изменений](#процесс-внесения-изменений)
4. [Тестирование](#тестирование)
5. [Документация](#документация)

---

## 🚀 Как начать

### 1. Форк репозитория

```bash
# Нажмите кнопку "Fork" на GitHub
```

### 2. Клонирование

```bash
git clone https://github.com/YOUR_USERNAME/Steampunk.git
cd Steampunk
```

### 3. Установка зависимостей

```bash
pip install -r requirements.txt
pip install -e ".[dev]"
```

### 4. Настройка pre-commit хуков

```bash
pre-commit install
```

---

## 📝 Правила кода

### Стиль кода

- **PEP 8** — базовый стандарт
- **Type hints** — обязательны для всех публичных API
- **Docstrings** — обязательны для классов и публичных методов
- **Максимальная длина строки** — 100 символов

### Структура кода

```python
# ✅ ПРАВИЛЬНО
def calculate_hash(file_path: Path, algorithm: str = 'xxhash') -> str:
    """
    Вычисляет хеш файла.
    
    Args:
        file_path: Путь к файлу
        algorithm: Алгоритм хеширования
        
    Returns:
        str: Хеш в hex-формате
    """
    ...

# ❌ НЕПРАВИЛЬНО
def calc_hash(p, alg='xx'):  # Нет типов, нет docstring
    ...
```

### Именование

| Объект | Стиль | Пример |
|--------|-------|--------|
| Переменные | snake_case | `file_path`, `total_size` |
| Функции | snake_case | `calculate_hash`, `move_file` |
| Классы | PascalCase | `FileItem`, `MediaProcessor` |
| Константы | UPPER_SNAKE_CASE | `MAX_PATH_LENGTH` |
| Приватные | _prefix | `_internal_method` |

---

## 🔄 Процесс внесения изменений

### 1. Создайте ветку

```bash
git checkout -b feature/your-feature-name
# или
git checkout -b fix/bug-description
```

### 2. Внесите изменения

- Следуйте правилам кода
- Пишите тесты для нового функционала
- Обновляйте документацию

### 3. Запустите тесты

```bash
# Все тесты
pytest

# С покрытием
pytest --cov=src --cov-report=html

# Конкретный файл
pytest tests/test_categorizer.py -v
```

### 4. Проверьте код

```bash
# Линтеры
flake8 src/
mypy src/

# Форматирование
black src/
isort src/
```

### 5. Закоммитьте изменения

```bash
git add .
git commit -m "feat: описание изменений"
```

### 6. Создайте Pull Request

- Опишите изменения
- Приложите скриншоты (для UI)
- Убедитесь, что все тесты проходят

---

## 🧪 Тестирование

### Типы тестов

| Тип | Расположение | Описание |
|-----|--------------|----------|
| Unit | `tests/test_*.py` | Тесты отдельных модулей |
| Integration | `tests/test_integration/` | Тесты взаимодействия модулей |
| Functional | `tests/test_functional/` | Тесты полного цикла |

### Написание тестов

```python
import pytest
from src.domain.services.categorizer import Categorizer

class TestCategorizer:
    """Тесты для Categorizer."""
    
    def test_categorize_jpg(self):
        """Тест категоризации JPG файлов."""
        # Arrange
        file_item = FileItem(...)
        
        # Act
        category, subcategory = categorizer.categorize(file_item)
        
        # Assert
        assert category == CATEGORY_PHOTO_VIDEO
```

### Покрытие тестами

- **Минимальное покрытие**: 80%
- **Критичные модули**: 95%+

---

## 📚 Документация

### Формат docstrings

```python
def function_name(param1: str, param2: int) -> bool:
    """
    Краткое описание функции.
    
    Подробное описание (если нужно).
    
    Args:
        param1: Описание параметра
        param2: Описание параметра
        
    Returns:
        bool: Описание возвращаемого значения
        
    Raises:
        ValueError: Когда параметр некорректен
    """
```

### Обновление документации

При добавлении нового функционала:

1. Обновите `README.md`
2. Добавьте запись в `CHANGELOG.md`
3. Обновите `ARCHITECTURE.md` (если изменилась архитектура)

---

## 📋 Чек-лист перед PR

- [ ] Код следует правилам стиля
- [ ] Все тесты проходят
- [ ] Покрытие тестами не уменьшилось
- [ ] Документация обновлена
- [ ] Изменения задокументированы в CHANGELOG.md
- [ ] Нет предупреждений от линтеров

---

## 🎯 Приоритетные задачи

Ищите задачи с лейблами:

- `good first issue` — для новичков
- `help wanted` — требуется помощь
- `bug` — исправление ошибок
- `enhancement` — улучшения

---

## 📞 Контакты

- **Email**: a89006238686@gmail.com
- **GitHub Issues**: https://github.com/YOUR_USERNAME/Steampunk/issues

---

## 🏆 Контрибьюторы

Спасибо всем, кто вносит вклад в проект!

<!-- Список контрибьюторов будет добавлен автоматически -->

---

**Лицензия:** MIT  
**Автор:** Яковлев Антон Дмитриевич
