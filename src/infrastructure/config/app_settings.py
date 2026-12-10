# -*- coding: utf-8 -*-
"""
Модуль: app_settings.py
Слой: infrastructure.config
Назначение: Управление настройками приложения: загрузка, сохранение, сброс, работа с профилями.
           Содержит класс SettingsData (структура настроек) и синглтон AppSettings.
Зависимости: json, pathlib, loguru
"""

import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Dict, Any, List
from dataclasses import dataclass, asdict
from src.shared.utils.path_utils import get_app_data_dir

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

@dataclass
class SettingsData:
    """
    Структура настроек приложения со значениями по умолчанию.
    """
    # --- Основные настройки ---
    remove_duplicates: bool = True
    rename_media: bool = True
    preserve_exif: bool = True
    keep_subfolders: bool = True
    preview_mode: bool = False
    backup_before_processing: bool = False
    rollback_on_error: bool = False
    show_backup_warning: bool = True
    skip_backup_warning: bool = False
    duplicate_keep_strategy: str = "best_quality"

    # --- Производительность ---
    auto_hardware_tuning: bool = True
    thread_count: int = 0  # 0 = авто
    io_buffer_size_kb: int = 64
    use_gpu: bool = False
    hash_algorithm: str = "xxhash"

    # --- Файловая система ---
    max_path_length: int = 260
    auto_shorten_long_paths: bool = True
    skip_system_files: bool = False
    skip_locked_files: bool = False
    excluded_extensions: str = ".tmp .temp .bak .old .backup"
    max_file_size_mb: int = 0
    max_scan_depth: int = 0  # 0 = без ограничений
    conflict_strategy: str = "suffix"
    min_free_space_mb: int = 100
    enable_cache: bool = True
    use_recycle_bin: bool = True

    # --- Форматы и редкие файлы ---
    protect_unknown_from_dedup: bool = True
    group_unknown_by_extension: bool = True
    deep_signature_detection: bool = True
    custom_extension_rules: str = ""

    # --- Безопасность и журналирование ---
    create_system_restore_point: bool = False
    enable_detailed_logging: bool = True
    log_max_size_mb: int = 100
    backup_before_duplicate_removal: bool = False
    backup_folder: str = ""
    save_original_locations: bool = True
    original_location_format: str = "JSON"
    log_retention_days: int = 30
    confirm_large_operations: bool = False
    large_operation_threshold: int = 1000
    read_only_mode: bool = False

    # --- Интерфейс ---
    enable_animations: bool = True
    sound_notifications: bool = False
    minimize_to_tray: bool = False
    close_to_tray: bool = False

    # --- Планировщик (не используется, оставлено для совместимости) ---
    scheduler_check_interval_min: int = 5
    background_priority: bool = True
    auto_start_with_windows: bool = False

class AppSettings:
    """
    Управление настройками приложения: загрузка, сохранение, сброс, профили.
    Реализован как синглтон.
    """

    _instance = None
    _instance_lock = threading.RLock()
    _base_dir = get_app_data_dir(Path(__file__).resolve().parent.parent.parent.parent)
    _settings_file = _base_dir / "config" / "settings.json"
    _presets_dir = _base_dir / "config" / "presets"

    def __new__(cls):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        with self._instance_lock:
            if self._initialized:
                return
            self._initialized = True
            self._lock = threading.RLock()
            self._data = SettingsData()
            self._ensure_config_dir()
            self.load()

    def _ensure_config_dir(self):
        self._settings_file.parent.mkdir(parents=True, exist_ok=True)
        self._presets_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> bool:
        with self._lock:
            if not self._settings_file.exists():
                logger.info("Файл настроек не найден, используются значения по умолчанию.")
                self.reset()
                return False
            try:
                with open(self._settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                current = asdict(self._data)
                for key, value in data.items():
                    if key in current:
                        setattr(self._data, key, value)
                logger.debug(f"Настройки загружены из {self._settings_file}")
                return True
            except Exception as e:
                logger.error(f"Ошибка загрузки настроек: {e}. Используются значения по умолчанию.")
                self.reset()
                return False

    def save(self) -> bool:
        with self._lock:
            tmp_path = None
            try:
                self._settings_file.parent.mkdir(parents=True, exist_ok=True)
                data = asdict(self._data)
                fd, tmp_name = tempfile.mkstemp(
                    dir=str(self._settings_file.parent),
                    prefix=".settings_",
                    suffix=".tmp",
                )
                tmp_path = Path(tmp_name)
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                os.replace(str(tmp_path), str(self._settings_file))
                logger.debug(f"Настройки сохранены в {self._settings_file}")
                return True
            except Exception as e:
                if tmp_path is not None and tmp_path.exists():
                    try:
                        tmp_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                logger.error(f"Ошибка сохранения настроек: {e}")
                return False

    def reset(self):
        with self._lock:
            self._data = SettingsData()
            logger.debug("Настройки сброшены к значениям по умолчанию")

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return getattr(self._data, key, default)

    def set(self, key: str, value: Any) -> bool:
        with self._lock:
            if hasattr(self._data, key):
                setattr(self._data, key, value)
                return True
            logger.warning(f"Попытка установить несуществующую настройку: {key}")
            return False

    def set_many(self, settings: Dict[str, Any]) -> int:
        with self._lock:
            count = 0
            for key, value in settings.items():
                if self.set(key, value):
                    count += 1
            return count

    def get_all(self) -> Dict[str, Any]:
        with self._lock:
            return asdict(self._data).copy()

    # --- Работа с профилями ---
    def list_profiles(self) -> List[str]:
        if not self._presets_dir.exists():
            return []
        return [f.stem for f in self._presets_dir.glob("*.json")]

    @staticmethod
    def _sanitize_profile_name(profile_name: str) -> str:
        """Санитизирует имя профиля, запрещая path traversal."""
        # Запрещаем опасные символы
        if any(c in profile_name for c in ('..', '/', '\\', '\x00')):
            raise ValueError(f"Недопустимое имя профиля: {profile_name}")
        # Оставляем только безопасные символы (буквы, цифры, дефис, подчёркивание)
        cleaned = re.sub(r'[^\w\-_]', '_', profile_name)
        if not cleaned:
            raise ValueError("Пустое имя профиля")
        return cleaned

    def load_profile(self, profile_name: str) -> bool:
        try:
            safe_name = self._sanitize_profile_name(profile_name)
        except ValueError as e:
            logger.error(str(e))
            return False
        profile_path = self._presets_dir / f"{safe_name}.json"
        # Дополнительная проверка: путь должен быть внутри presets_dir
        try:
            profile_path.resolve().relative_to(self._presets_dir.resolve())
        except ValueError:
            logger.error(f"Path traversal attempt: {profile_name}")
            return False
        if not profile_path.exists():
            logger.warning(f"Профиль {safe_name} не найден")
            return False
        try:
            with open(profile_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                logger.error(f"Профиль '{safe_name}' повреждён: ожидался JSON-объект")
                return False
            self.set_many(data)
            logger.info(f"Профиль '{safe_name}' загружен")
            return True
        except Exception as e:
            logger.error(f"Ошибка загрузки профиля {safe_name}: {e}")
            return False

    def save_profile(self, profile_name: str) -> bool:
        import os
        import tempfile
        try:
            safe_name = self._sanitize_profile_name(profile_name)
        except ValueError as e:
            logger.error(str(e))
            return False
        self._presets_dir.mkdir(parents=True, exist_ok=True)
        profile_path = self._presets_dir / f"{safe_name}.json"
        try:
            profile_path.resolve().relative_to(self._presets_dir.resolve())
        except ValueError:
            logger.error(f"Path traversal attempt: {profile_name}")
            return False
        tmp_path = None
        try:
            with self._lock:
                data = asdict(self._data)
            fd, raw_tmp = tempfile.mkstemp(dir=str(self._presets_dir), prefix=f".{safe_name}_", suffix=".tmp")
            tmp_path = Path(raw_tmp)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(str(tmp_path), str(profile_path))
            tmp_path = None
            logger.info(f"Профиль '{safe_name}' сохранён")
            return True
        except Exception as e:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            logger.error(f"Ошибка сохранения профиля {safe_name}: {e}")
            return False

    def delete_profile(self, profile_name: str) -> bool:
        try:
            safe_name = self._sanitize_profile_name(profile_name)
        except ValueError as e:
            logger.error(str(e))
            return False
        profile_path = self._presets_dir / f"{safe_name}.json"
        # Дополнительная проверка: путь должен быть внутри presets_dir
        try:
            profile_path.resolve().relative_to(self._presets_dir.resolve())
        except ValueError:
            logger.error(f"Path traversal attempt: {profile_name}")
            return False
        if profile_path.exists():
            try:
                profile_path.unlink()
                logger.info(f"Профиль '{safe_name}' удалён")
                return True
            except Exception as e:
                logger.error(f"Ошибка удаления профиля {safe_name}: {e}")
                return False
        return False

# Глобальный экземпляр настроек (для удобства импорта)
app_settings = AppSettings()

__all__ = [
    'AppSettings',
    'app_settings',
    'SettingsData',
]
