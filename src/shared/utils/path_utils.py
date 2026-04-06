"""
Модуль: path_utils.py
Слой: shared.utils
Назначение: Утилиты для безопасной работы с путями файловой системы.
Поддержка длинных путей Windows, санитизация имён, проверка вложенности.
Зависимости: os, sys, pathlib, functools, logging
"""
import os
import re
import sys
from pathlib import Path
from typing import Union, Optional, Callable, Tuple
from functools import lru_cache
try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

INVALID_FS_CHARS = r'[<>:"/\\|?*\x00-\x1f]'
_RESERVED_NAMES_WIN = {
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
}
MAX_FILENAME_LENGTH = 255
MAX_PATH_WINDOWS = 260
LONG_PATH_PREFIX = '\\\\?\\'
UNC_PREFIX = '\\\\?\\UNC\\'
_MAX_EXTENDED_PATH_LENGTH = 32767

def _is_windows() -> bool:
    return sys.platform == 'win32'

def ensure_max_path(path: Union[str, Path]) -> Path:
    """Добавляет префикс для длинных путей на Windows."""
    if not _is_windows():
        return Path(path)

    path = Path(path).resolve(strict=False)
    path_str = str(path)

    if path_str.startswith(LONG_PATH_PREFIX) or path_str.startswith(UNC_PREFIX):
        return path

    if path_str.startswith('\\\\'):
        unc_path = path_str[2:]
        return Path(f"{UNC_PREFIX}{unc_path}")

    return Path(f"{LONG_PATH_PREFIX}{path_str}")

def sanitize_filename(filename: str, max_length: int = MAX_FILENAME_LENGTH,
                      replacement_char: str = '_') -> str:
    """Очищает имя файла от недопустимых символов."""
    if not filename:
        return "unnamed_file"

    name, ext = os.path.splitext(filename)

    # Удаляем недопустимые символы
    name = re.sub(INVALID_FS_CHARS, replacement_char, name)
    name = re.sub(rf'{re.escape(replacement_char)}+', replacement_char, name)
    name = name.strip('. ')

    if not name:
        name = "file"

    # Проверка зарезервированных имён Windows
    base_name = name.upper().split('.')[0]
    if base_name in _RESERVED_NAMES_WIN:
        name = f"_{name}"

    # Обрезка длинных имён
    max_name_length = max_length - len(ext)
    if len(name) > max_name_length:
        logger.debug(f"Имя файла обрезано с {len(name)} до {max_name_length} символов")
        if max_name_length > 10:
            keep_start = max_name_length // 2 - 2
            keep_end = max_name_length // 2 - 2
            name = name[:keep_start] + '…' + name[-keep_end:]
        else:
            name = name[:max_name_length]

    safe_name = name + ext
    if not safe_name or safe_name == ext:
        safe_name = f"file{ext}"

    return safe_name

def validate_path(path: Union[str, Path], check_exists: bool = False) -> bool:
    """Проверяет корректность пути."""
    if isinstance(path, str) and not path.strip():
        logger.warning("Путь пустой (строка)")
        return False

    path_obj = Path(path)
    path_str = str(path_obj)

    if path_str in ('', '.'):
        logger.warning(f"Путь после преобразования пуст или равен '.'")
        return False

    name = path_obj.name
    if re.search(INVALID_FS_CHARS, name):
        logger.error(f"Имя файла содержит недопустимые символы: {name}")
        return False

    if any(ord(c) < 0x20 for c in path_str):
        logger.error(f"Путь содержит управляющие символы: {path}")
        return False

    base_name = name.upper().split('.')[0]
    if base_name in _RESERVED_NAMES_WIN:
        logger.error(f"Путь содержит зарезервированное имя Windows: {path}")
        return False

    if len(path_str) > MAX_PATH_WINDOWS:
        extended = ensure_max_path(path_obj)
        if len(str(extended)) > _MAX_EXTENDED_PATH_LENGTH:
            logger.error(f"Путь превышает максимальную длину даже с префиксом \\?\\: {path}")
            return False

    if check_exists and not path_obj.exists():
        logger.warning(f"Путь не существует: {path}")
        return False

    return True

def safe_relative_path(child: Union[str, Path], parent: Union[str, Path]) -> Optional[Path]:
    """Безопасно вычисляет относительный путь."""
    try:
        parent_abs = Path(parent).resolve(strict=False)
        child_abs = Path(child).resolve(strict=False)
        rel_path = child_abs.relative_to(parent_abs)

        if '..' in str(rel_path).split(os.sep):
            logger.warning(f"Обнаружена попытка обхода через '..' в пути: {child}")
            return None

        return rel_path
    except ValueError:
        logger.warning(f"Путь выходит за пределы родительской директории: {child} не внутри {parent}")
        return None
    except Exception as e:
        logger.error(f"Ошибка при вычислении относительного пути {child} → {parent}: {e}")
        return None

@lru_cache(maxsize=128)
def is_subpath(parent: Union[str, Path], child: Union[str, Path]) -> bool:
    """Проверяет, является ли child подпапкой parent."""
    try:
        parent_abs = Path(parent).resolve(strict=False)
        child_abs = Path(child).resolve(strict=False)
        return child_abs.is_relative_to(parent_abs)
    except Exception:
        return False

def are_paths_nested(path1: Union[str, Path], path2: Union[str, Path]) -> bool:
    """
    Проверяет, вложены ли пути друг в друга (независимо от порядка).
    Возвращает True, если один из путей является подпапкой другого.
    """
    return is_subpath(path1, path2) or is_subpath(path2, path1)

def get_unique_destination(
    target_dir: Union[str, Path],
    filename: str,
    max_attempts: int = 100,
    template: Optional[Callable[[str, int], str]] = None
) -> Path:
    """Генерирует уникальное имя файла, если файл уже существует."""
    target_dir = Path(target_dir)
    dest = target_dir / filename

    if not dest.exists():
        return dest

    stem = dest.stem
    suffix = dest.suffix

    for attempt in range(1, max_attempts + 1):
        if template is None:
            new_name = f"{stem} ({attempt}){suffix}"
        else:
            new_name = template(filename, attempt)
        dest = target_dir / new_name
        if not dest.exists():
            return dest

    raise RuntimeError(
        f"Не удалось сгенерировать уникальное имя для {filename} "
        f"после {max_attempts} попыток"
    )

def split_extension(filename: str) -> Tuple[str, str]:
    """Разделяет имя файла и расширение (поддерживает составные расширения)."""
    compound_exts = ['.tar.gz', '.tar.bz2', '.tar.xz', '.log.1', '.log.2']
    for ext in compound_exts:
        if filename.endswith(ext):
            return filename[:-len(ext)], ext

    p = Path(filename)
    return p.stem, p.suffix

def normalize_path(path: Union[str, Path]) -> Path:
    """Нормализует путь (разрешает символы, убирает относительные компоненты)."""
    return Path(path).resolve(strict=False)

def get_safe_filename_from_path(path: Union[str, Path]) -> str:
    """Получает безопасное имя файла из полного пути."""
    filename = Path(path).name
    if len(filename) > 100:
        name, ext = os.path.splitext(filename)
        if len(name) > 90:
            filename = name[:45] + '…' + name[-45:] + ext
        else:
            filename = filename[:97] + '…' + filename[-3:]
    return filename

def is_valid_filename(filename: str) -> bool:
    """Проверяет, является ли имя файла допустимым."""
    if re.search(INVALID_FS_CHARS, filename):
        return False

    name = filename.upper().split('.')[0]
    if name in _RESERVED_NAMES_WIN:
        return False

    if len(filename) > MAX_FILENAME_LENGTH:
        return False

    return True

def resolve_and_validate_path(
    path: Union[str, Path],
    base_dir: Optional[Union[str, Path]] = None
) -> Optional[Path]:
    """Разрешает и валидирует путь с опциональной базовой директорией."""
    try:
        p = normalize_path(path)
        if not validate_path(p, check_exists=False):
            return None

        if base_dir is not None:
            base_abs = normalize_path(base_dir)
            if not is_subpath(base_abs, p):
                logger.warning(f"Путь выходит за пределы базовой директории: {p} не внутри {base_abs}")
                return None

        return p
    except Exception as e:
        logger.error(f"Ошибка валидации пути {path}: {e}")
        return None

__all__ = [
    'ensure_max_path',
    'sanitize_filename',
    'validate_path',
    'safe_relative_path',
    'is_subpath',
    'are_paths_nested',
    'get_unique_destination',
    'split_extension',
    'normalize_path',
    'get_safe_filename_from_path',
    'is_valid_filename',
    'resolve_and_validate_path',
]