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
from typing import AbstractSet, Callable, Optional, Tuple, Union
from functools import lru_cache
import uuid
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

    # Удаляем недопустимые символы из имени и расширения
    name = re.sub(INVALID_FS_CHARS, replacement_char, name)
    name = re.sub(rf'{re.escape(replacement_char)}+', replacement_char, name)
    name = name.strip('. ')
    if ext:
        ext_body = re.sub(INVALID_FS_CHARS, replacement_char, ext.lstrip('.')).strip('. ')
        ext = f".{ext_body}" if ext_body else ""

    if not name:
        name = "file"

    # Проверка зарезервированных имён Windows
    base_name = name.upper().split('.')[0]
    if base_name in _RESERVED_NAMES_WIN:
        name = f"_{name}"

    # Обрезка длинных имён
    max_name_length = max_length - len(ext)
    if max_name_length <= 0:
        # Расширение само превышает max_length — обрезаем всю строку безопасно
        return (name + ext)[:max(1, max_length)]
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
        logger.warning("Путь после преобразования пуст или равен '.'")
        return False

    name = path_obj.name
    if re.search(INVALID_FS_CHARS, name):
        logger.error(f"Имя файла содержит недопустимые символы: {name}")
        return False

    # Проверяем промежуточные компоненты пути (без буквы диска и корневого разделителя)
    parts_to_check = path_obj.parts[1:] if (path_obj.drive or path_obj.root) else path_obj.parts
    for part in parts_to_check:
        if re.search(INVALID_FS_CHARS, part):
            logger.error(f"Компонент пути содержит недопустимые символы: {part}")
            return False

    if any(ord(c) < 0x20 for c in path_str):
        logger.error(f"Путь содержит управляющие символы: {path}")
        return False

    base_name = name.upper().split('.')[0]
    if base_name in _RESERVED_NAMES_WIN:
        logger.error(f"Путь содержит зарезервированное имя Windows: {path}")
        return False

    if len(path_str) >= MAX_PATH_WINDOWS:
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


def normalize_drive_input(text: str) -> str:
    """Нормализует ввод вида 'D:' в 'D:\\' на Windows."""
    cleaned = text.strip().strip('"') if text else ""
    if len(cleaned) == 2 and cleaned[0].isalpha() and cleaned[1] == ':':
        return cleaned + "\\"
    return cleaned


def is_drive_root(path: Union[str, Path]) -> bool:
    """Возвращает True, если путь указывает на корень диска (например, C:\\ или D:\\)."""
    try:
        p = Path(path).resolve(strict=False)
        return p.parent == p
    except Exception:
        return False


def is_forbidden_sort_nesting(src: Union[str, Path], dest: Union[str, Path]) -> bool:
    """
    Запрещает совпадение или вложенность путей, но разрешает сортировку
    целого диска (корня тома) в отдельную папку на этом же диске (например D:\\ -> D:\\Sorted).
    """
    src_p = Path(src).resolve(strict=False)
    dest_p = Path(dest).resolve(strict=False)
    if src_p == dest_p:
        return True
    if is_drive_root(src_p) and dest_p.is_relative_to(src_p):
        return False
    return are_paths_nested(src_p, dest_p)

def normalize_dest_key(path: Union[str, Path]) -> str:
    """Детерминированный канонический ключ пути (без гонок Win32 \\\\?\\\\ и регистра)."""
    s = os.path.normpath(os.path.abspath(str(path)))
    if s.startswith(UNC_PREFIX):
        s = '\\\\' + s[len(UNC_PREFIX):]
    elif s.startswith(LONG_PATH_PREFIX):
        s = s[len(LONG_PATH_PREFIX):]
    return os.path.normcase(s)


def _is_dest_available(dest: Path, reserved: Optional[AbstractSet[str]] = None) -> bool:
    if dest.exists():
        return False
    if reserved is None:
        return True
    key = normalize_dest_key(dest)
    return key not in reserved and str(dest) not in reserved


def get_unique_destination(
    target_dir: Union[str, Path],
    filename: str,
    max_attempts: int = 100,
    template: Optional[Callable[[str, int], str]] = None,
    reserved: Optional[AbstractSet[str]] = None,
) -> Path:
    """Генерирует уникальное имя файла, если файл уже существует или зарезервирован."""
    target_dir = Path(target_dir)
    dest = target_dir / filename

    if _is_dest_available(dest, reserved):
        return dest

    stem, suffix = split_extension(filename)

    for attempt in range(1, max_attempts + 1):
        if template is None:
            new_name = f"{stem} ({attempt}){suffix}"
        else:
            new_name = template(filename, attempt)
        dest = target_dir / new_name
        if _is_dest_available(dest, reserved):
            return dest

    if template is None:
        for _ in range(16):
            dest = target_dir / f"{stem}_{uuid.uuid4().hex[:8]}{suffix}"
            if _is_dest_available(dest, reserved):
                return dest

    raise RuntimeError(
        f"Не удалось сгенерировать уникальное имя для {filename} "
        f"после {max_attempts} попыток"
    )

def split_extension(filename: str) -> Tuple[str, str]:
    """Разделяет имя файла и расширение (поддерживает составные расширения)."""
    compound_exts = (
        '.tar.gz', '.tar.bz2', '.tar.xz', '.tar.zst', '.tar.lz', '.tar.lzma',
        '.fb2.zip', '.d.ts', '.d.mts', '.d.cts', '.log.1', '.log.2',
    )
    lower_name = filename.lower()
    for ext in compound_exts:
        if lower_name.endswith(ext) and len(filename) > len(ext):
            return filename[:-len(ext)], filename[-len(ext):]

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
    if not filename or filename in ('.', '..'):
        return False

    if filename.endswith((' ', '.')):
        return False

    if re.search(INVALID_FS_CHARS, filename):
        return False

    name = filename.upper().split('.')[0]
    if name in _RESERVED_NAMES_WIN:
        return False

    if len(filename) > MAX_FILENAME_LENGTH:
        return False

    return True


def shorten_path_if_needed(dest: Union[str, Path], max_length: int = MAX_PATH_WINDOWS) -> Path:
    """Безопасно укорачивает имя файла, если полный путь превышает max_length."""
    dest_path = Path(dest)
    if max_length <= 0 or len(str(dest_path)) <= max_length:
        return dest_path

    parent_len = len(str(dest_path.parent)) + 1  # +1 для разделителя
    avail_name_len = max_length - parent_len
    if avail_name_len <= 8:
        return dest_path

    shortened_name = sanitize_filename(dest_path.name, max_length=avail_name_len)
    return dest_path.parent / shortened_name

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

def get_app_data_dir(project_root: Optional[Path] = None) -> Path:
    """
    Возвращает каталог для пользовательских данных (настройки, кэш, логи).
    В frozen PyInstaller-сборке использует пользовательский каталог (%LOCALAPPDATA%),
    в dev-режиме — корень проекта.
    """
    if getattr(sys, "frozen", False):
        if sys.platform == "win32":
            base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        else:
            base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        return base / "FileSorterPro"
    if project_root is not None:
        return Path(project_root)
    return Path(__file__).resolve().parent.parent.parent.parent


__all__ = [
    'ensure_max_path',
    'sanitize_filename',
    'validate_path',
    'safe_relative_path',
    'is_subpath',
    'are_paths_nested',
    'normalize_drive_input',
    'is_drive_root',
    'is_forbidden_sort_nesting',
    'get_unique_destination',
    'normalize_dest_key',
    'split_extension',
    'normalize_path',
    'get_safe_filename_from_path',
    'is_valid_filename',
    'shorten_path_if_needed',
    'resolve_and_validate_path',
    'get_app_data_dir',
]