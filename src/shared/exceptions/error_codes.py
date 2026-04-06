"""
Модуль: error_codes.py
Слой: shared.exceptions
Назначение: Коды ошибок и локализованные сообщения. Базовые классы исключений приложения.
Зависимости: enum, typing
"""

from enum import IntEnum
from typing import Final, Dict

# ----------------------------------------------------------------------
# Коды ошибок приложения (числовые, для логирования и отчётов)
# ----------------------------------------------------------------------
class ErrorCode(IntEnum):
    """Уникальные коды ошибок File Sorter Pro."""

    # Общие ошибки (1–99)
    UNKNOWN = 1
    NOT_IMPLEMENTED = 2
    OPERATION_CANCELLED = 3

    # Ошибки ввода-вывода и файловой системы (100–199)
    FILE_NOT_FOUND = 101
    PERMISSION_DENIED = 102
    DISK_FULL = 103
    FILE_LOCKED = 104
    INVALID_PATH = 105
    PATH_TOO_LONG = 106
    DESTINATION_IS_SUBDIRECTORY = 107

    # Ошибки обработки файлов (200–299)
    UNSUPPORTED_FORMAT = 201
    CORRUPTED_FILE = 202
    METADATA_READ_FAILED = 203
    DUPLICATE_PROCESSING_FAILED = 204
    MEDIA_PROCESSING_FAILED = 205

    # Ошибки валидации и конфигурации (300–399)
    INVALID_SETTINGS = 301
    PROFILE_NOT_FOUND = 302
    SOURCE_FOLDER_NOT_EXIST = 303
    DESTINATION_FOLDER_CREATE_FAILED = 304
    INSUFFICIENT_SPACE = 305

    # Ошибки GUI и пользовательского ввода (400–499)
    GUI_INIT_FAILED = 401
    INVALID_USER_INPUT = 402

    # Системные ошибки (500–599)
    HARDWARE_INFO_FAILED = 501
    GPU_UNAVAILABLE = 502
    OUT_OF_MEMORY = 503

# ----------------------------------------------------------------------
# Локализованные сообщения об ошибках (русский язык)
# ----------------------------------------------------------------------
ERROR_MESSAGES: Final[Dict[ErrorCode, str]] = {
    ErrorCode.UNKNOWN: "Неизвестная ошибка.",
    ErrorCode.NOT_IMPLEMENTED: "Функция ещё не реализована.",
    ErrorCode.OPERATION_CANCELLED: "Операция отменена пользователем.",

    ErrorCode.FILE_NOT_FOUND: "Файл не найден.",
    ErrorCode.PERMISSION_DENIED: "Отказано в доступе.",
    ErrorCode.DISK_FULL: "Недостаточно свободного места на диске.",
    ErrorCode.FILE_LOCKED: "Файл заблокирован другим процессом.",
    ErrorCode.INVALID_PATH: "Некорректный путь к файлу или папке.",
    ErrorCode.PATH_TOO_LONG: "Превышена максимальная длина пути.",
    ErrorCode.DESTINATION_IS_SUBDIRECTORY: "Папка назначения не может быть вложена в исходную папку.",

    ErrorCode.UNSUPPORTED_FORMAT: "Неподдерживаемый формат файла.",
    ErrorCode.CORRUPTED_FILE: "Файл повреждён или имеет некорректную структуру.",
    ErrorCode.METADATA_READ_FAILED: "Не удалось прочитать метаданные файла.",
    ErrorCode.DUPLICATE_PROCESSING_FAILED: "Ошибка при обработке дубликатов.",
    ErrorCode.MEDIA_PROCESSING_FAILED: "Ошибка при обработке медиафайла.",

    ErrorCode.INVALID_SETTINGS: "Некорректные настройки приложения.",
    ErrorCode.PROFILE_NOT_FOUND: "Профиль настроек не найден.",
    ErrorCode.SOURCE_FOLDER_NOT_EXIST: "Исходная папка не существует.",
    ErrorCode.DESTINATION_FOLDER_CREATE_FAILED: "Не удалось создать папку назначения.",
    ErrorCode.INSUFFICIENT_SPACE: "Недостаточно места на целевом диске.",

    ErrorCode.GUI_INIT_FAILED: "Не удалось инициализировать графический интерфейс.",
    ErrorCode.INVALID_USER_INPUT: "Некорректный ввод пользователя.",

    ErrorCode.HARDWARE_INFO_FAILED: "Не удалось получить информацию об оборудовании.",
    ErrorCode.GPU_UNAVAILABLE: "GPU недоступен, используется программная обработка.",
    ErrorCode.OUT_OF_MEMORY: "Недостаточно оперативной памяти.",
}

# ----------------------------------------------------------------------
# Базовые классы исключений приложения
# ----------------------------------------------------------------------
class FileSorterError(Exception):
    """Базовый класс для всех исключений приложения."""
    def __init__(self, code: ErrorCode, message: str = None, *args):
        self.code = code
        if message is None:
            message = ERROR_MESSAGES.get(code, "Неизвестная ошибка.")
        super().__init__(message, *args)

class DomainError(FileSorterError):
    """Исключение, связанное с нарушением бизнес-правил."""
    pass

class InfrastructureError(FileSorterError):
    """Исключение, связанное с ошибками инфраструктуры (файловая система, сеть и т.д.)."""
    pass

__all__ = [
    'ErrorCode',
    'ERROR_MESSAGES',
    'FileSorterError',
    'DomainError',
    'InfrastructureError',
]