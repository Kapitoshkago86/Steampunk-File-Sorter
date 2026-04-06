# src/domain/entities/file_item.py
"""
Модуль: file_item.py
Слой: domain.entities
Назначение: Сущность файла с метаданными для системы сортировки.
Зависимости: dataclasses, datetime, pathlib, typing, os, logging
"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
import os
import logging

logger = logging.getLogger(__name__)

@dataclass
class FileItem:
    """
    Сущность файла с полным набором метаданных.

    Attributes:
        path: Абсолютный путь к файлу
        name: Имя файла с расширением
        size: Размер файла в байтах
        extension: Расширение файла (без точки, в нижнем регистре)
        modified_time: Время последнего изменения
        created_time: Время создания файла
        accessed_time: Время последнего доступа
        is_hidden: Флаг скрытого файла
        relative_path: Относительный путь от базовой директории
        error: Сообщение об ошибке при обработке
        category: Категория файла (заполняется Categorizer)
        subcategory: Подкатегория файла (заполняется Categorizer)
        date_taken: Дата съёмки для медиафайлов (из EXIF)
    """
    # === Обязательные поля ===
    path: Path
    name: str
    size: int
    extension: str
    modified_time: datetime
    created_time: datetime
    accessed_time: datetime
    is_hidden: bool

    # === Опциональные поля с значениями по умолчанию ===
    relative_path: Optional[Path] = None
    error: Optional[str] = None
    category: str = "Прочее"
    subcategory: str = "Прочее"
    date_taken: Optional[datetime] = None

    @classmethod
    def from_path(cls, file_path: Path, base_dir: Optional[Path] = None) -> 'FileItem':
        """
        Создаёт FileItem из пути к файлу.

        Args:
            file_path: Путь к файлу
            base_dir: Базовая директория для вычисления относительного пути

        Returns:
            FileItem: Экземпляр сущности файла

        Raises:
            FileNotFoundError: Если файл не существует или не является файлом
        """
        # Проверяем существование файла
        if not file_path.exists():
            raise FileNotFoundError(f"Файл не существует: {file_path}")

        if not file_path.is_file():
            raise FileNotFoundError(f"Не является файлом: {file_path}")

        try:
            # Разрешаем путь (без strict для совместимости с символическими ссылками)
            original_path = file_path.resolve(strict=False)
            name = file_path.name

            # Получаем размер файла
            try:
                size = file_path.stat().st_size
            except (PermissionError, OSError) as e:
                logger.debug(f"Не удалось получить размер {file_path}: {e}")
                size = 0

            # Получаем расширение (без точки, нижний регистр)
            extension = file_path.suffix.lower().lstrip('.')

            # Получаем временные метки
            try:
                stat_info = file_path.stat()
                modified_time = datetime.fromtimestamp(stat_info.st_mtime)
                created_time = datetime.fromtimestamp(stat_info.st_ctime)
                accessed_time = datetime.fromtimestamp(stat_info.st_atime)
            except (PermissionError, OSError, ValueError, OverflowError) as e:
                logger.debug(f"Не удалось получить метаданные времени {file_path}: {e}")
                now = datetime.now()
                modified_time = created_time = accessed_time = now

            # Проверяем скрытый атрибут
            is_hidden = cls._is_file_hidden(file_path)

            # Вычисляем относительный путь
            relative_path = None
            if base_dir:
                try:
                    base_resolved = base_dir.resolve(strict=False)
                    relative_path = original_path.relative_to(base_resolved)
                except ValueError:
                    # Файл не находится внутри base_dir
                    pass

            return cls(
                path=original_path,
                name=name,
                size=size,
                extension=extension,
                modified_time=modified_time,
                created_time=created_time,
                accessed_time=accessed_time,
                is_hidden=is_hidden,
                relative_path=relative_path,
                error=None,
                category="Прочее",
                subcategory="Прочее",
                date_taken=None
            )

        except PermissionError as e:
            # Возвращаем объект с error при ошибке доступа
            logger.warning(f"Нет доступа к файлу {file_path}: {e}")
            return cls(
                path=file_path.resolve(strict=False),
                name=file_path.name,
                size=0,
                extension=file_path.suffix.lower().lstrip('.'),
                modified_time=datetime.now(),
                created_time=datetime.now(),
                accessed_time=datetime.now(),
                is_hidden=False,
                relative_path=None,
                error=f"PermissionError: {e}",
                category="Прочее",
                subcategory="Прочее",
                date_taken=None
            )
        except Exception as e:
            # Ловим любые другие исключения
            logger.error(f"Ошибка создания FileItem для {file_path}: {e}")
            return cls(
                path=file_path.resolve(strict=False),
                name=file_path.name,
                size=0,
                extension=file_path.suffix.lower().lstrip('.'),
                modified_time=datetime.now(),
                created_time=datetime.now(),
                accessed_time=datetime.now(),
                is_hidden=False,
                relative_path=None,
                error=f"{type(e).__name__}: {e}",
                category="Прочее",
                subcategory="Прочее",
                date_taken=None
            )

    @classmethod
    def from_path_with_stat(cls, file_path: Path, stat_info: os.stat_result,
                            base_dir: Optional[Path] = None) -> 'FileItem':
        """
        Создаёт FileItem из пути и готового результата stat().
        Экономит системные вызовы — stat() уже получен вызывающим кодом.

        Args:
            file_path: Путь к файлу
            stat_info: Результат file_path.stat() (уже получен)
            base_dir: Базовая директория для вычисления относительного пути

        Returns:
            FileItem: Экземпляр сущности файла
        """
        try:
            original_path = file_path.resolve(strict=False)
            name = file_path.name
            size = stat_info.st_size
            extension = file_path.suffix.lower().lstrip('.')

            # Временные метки из готового stat_info
            try:
                modified_time = datetime.fromtimestamp(stat_info.st_mtime)
                created_time = datetime.fromtimestamp(stat_info.st_ctime)
                accessed_time = datetime.fromtimestamp(stat_info.st_atime)
            except (ValueError, OverflowError):
                now = datetime.now()
                modified_time = created_time = accessed_time = now

            # Скрытый атрибут из готового stat_info
            is_hidden = cls._is_file_hidden_with_stat(file_path, stat_info)

            # Относительный путь
            relative_path = None
            if base_dir:
                try:
                    base_resolved = base_dir.resolve(strict=False)
                    relative_path = original_path.relative_to(base_resolved)
                except ValueError:
                    pass

            return cls(
                path=original_path,
                name=name,
                size=size,
                extension=extension,
                modified_time=modified_time,
                created_time=created_time,
                accessed_time=accessed_time,
                is_hidden=is_hidden,
                relative_path=relative_path,
                error=None,
                category="Прочее",
                subcategory="Прочее",
                date_taken=None
            )
        except Exception as e:
            logger.error(f"Ошибка создания FileItem (with_stat) для {file_path}: {e}")
            return cls(
                path=file_path.resolve(strict=False),
                name=file_path.name,
                size=0,
                extension=file_path.suffix.lower().lstrip('.'),
                modified_time=datetime.now(),
                created_time=datetime.now(),
                accessed_time=datetime.now(),
                is_hidden=False,
                relative_path=None,
                error=f"{type(e).__name__}: {e}",
                category="Прочее",
                subcategory="Прочее",
                date_taken=None
            )

    @staticmethod
    def _is_file_hidden(path: Path) -> bool:
        """
        Проверяет, является ли файл скрытым.

        Args:
            path: Путь к файлу

        Returns:
            bool: True если файл скрытый
        """
        try:
            if os.name == 'nt':
                # Windows: проверяем FILE_ATTRIBUTE_HIDDEN (0x2)
                attrs = os.stat(path).st_file_attributes
                return bool(attrs & 0x2)
            else:
                # Unix-like: файлы начинающиеся с '.' считаются скрытыми
                return path.name.startswith('.')
        except (AttributeError, OSError, PermissionError):
            # При ошибке считаем файл не скрытым (консервативный подход)
            return path.name.startswith('.')

    @staticmethod
    def _is_file_hidden_with_stat(path: Path, stat_info: os.stat_result) -> bool:
        """
        Проверяет, является ли файл скрытым, используя готовый stat_info.
        Экономит системный вызов — stat() уже получен.

        Args:
            path: Путь к файлу
            stat_info: Результат stat() (уже получен)

        Returns:
            bool: True если файл скрытый
        """
        try:
            if os.name == 'nt':
                # Windows: проверяем FILE_ATTRIBUTE_HIDDEN (0x2) из готового stat_info
                if hasattr(stat_info, 'st_file_attributes'):
                    return bool(stat_info.st_file_attributes & 0x2)
            # Unix-like: файлы начинающиеся с '.' считаются скрытыми
            return path.name.startswith('.')
        except (AttributeError, OSError, PermissionError):
            return path.name.startswith('.')

    @property
    def is_media(self) -> bool:
        """Проверяет, является ли файл медиа (фото/видео)."""
        from src.shared.constants.categories import MEDIA_CATEGORIES
        return self.category in MEDIA_CATEGORIES

    @property
    def mime_type(self) -> Optional[str]:
        """Возвращает MIME-тип на основе расширения (заглушка)."""
        import mimetypes
        mime, _ = mimetypes.guess_type(self.name)
        return mime

    def __str__(self) -> str:
        """Строковое представление для отладки."""
        return f"FileItem(name='{self.name}', size={self.size}, cat='{self.category}/{self.subcategory}')"

    def __repr__(self) -> str:
        """Представление для разработчика."""
        return (f"FileItem(path={self.path}, name='{self.name}', size={self.size}, "
                f"ext='{self.extension}', cat='{self.category}/{self.subcategory}')")
