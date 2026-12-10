# -*- coding: utf-8 -*-
"""
Модуль: categorizer.py
Слой: domain.services
Назначение: Определение категории файла по расширению.

УЛУЧШЕНО (ЭТАП 1.2):
- Обратный индекс ext→category — O(1) вместо O(N) цикла
- lru_cache для расширения — кэширование результатов
- Оптимизированная категоризация без лишних вызовов
- Thread-safe debug stats (threading.Lock для многопоточности)

ДОБАВЛЕНО: Отладочное логирование для анализа проблем категоризации.
"""
import logging
import json
import threading
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, Optional, Tuple
from src.domain.interfaces.detector import Detector
from src.domain.entities.file_item import FileItem
from src.shared.constants.categories import (
    EXT_TO_CATEGORY,
    MIME_TO_CATEGORY,
    MIME_PREFIX_FALLBACK,
    CATEGORIES,
    CATEGORY_OTHER,
    SPECIAL_FILENAMES_TO_CATEGORY,
    SUBCATEGORY_MAPPING,
    parse_custom_extension_rules,
)

from src.shared.utils.path_utils import get_app_data_dir, split_extension

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# ОТЛАДОЧНОЕ ЛОГИРОВАНИЕ (Thread-Safe)
# ═══════════════════════════════════════════════════════════════
DEBUG_LOG_PATH = get_app_data_dir(Path(__file__).resolve().parent.parent.parent.parent) / "logs" / "debug_categorization.json"

# Thread-safe lock для защиты DEBUG_STATS при многопоточном сканировании
_DEBUG_STATS_LOCK = threading.Lock()

DEBUG_STATS = {
    "total_files": 0,
    "by_extension": {},
    "by_category": {},
    "other_files": [],  # Файлы которые попали в "Прочее"
    "start_time": None,
    "end_time": None
}

def reset_debug_stats():
    """Сбрасывает статистику перед новым сканированием. Thread-safe."""
    global DEBUG_STATS
    with _DEBUG_STATS_LOCK:
        DEBUG_STATS = {
            "total_files": 0,
            "by_extension": {},
            "by_category": {},
            "other_files": [],
            "start_time": datetime.now().isoformat(),
            "end_time": None
        }

def save_debug_stats():
    """Сохраняет отладочную статистику в JSON файл. Thread-safe."""
    with _DEBUG_STATS_LOCK:
        DEBUG_STATS["end_time"] = datetime.now().isoformat()

        # Сортируем расширения по количеству
        sorted_ext = dict(
            sorted(DEBUG_STATS["by_extension"].items(),
                   key=lambda x: x[1]["count"],
                   reverse=True)
        )

        sorted_cat = dict(
            sorted(DEBUG_STATS["by_category"].items(),
                   key=lambda x: x[1]["count"],
                   reverse=True)
        )

        # Ограничиваем список "Прочее" первыми 100 файлами
        limited_other = DEBUG_STATS["other_files"][:100]

        # Конвертируем set в list для JSON-сериализации
        stats_to_save = {
            "total_files": DEBUG_STATS["total_files"],
            "start_time": DEBUG_STATS["start_time"],
            "end_time": DEBUG_STATS["end_time"],
            "by_extension": sorted_ext,
            "by_category": {},
            "other_files": limited_other
        }

        for cat, cat_data in sorted_cat.items():
            cat_copy = dict(cat_data)
            if "extensions" in cat_copy and isinstance(cat_copy["extensions"], set):
                cat_copy["extensions"] = list(cat_copy["extensions"])
            stats_to_save["by_category"][cat] = cat_copy

    # Запись в файл вне lock'а (I/O операция)
    try:
        DEBUG_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(DEBUG_LOG_PATH, 'w', encoding='utf-8') as f:
            json.dump(stats_to_save, f, ensure_ascii=False, indent=2)
        logger.info(f"Отладочная статистика сохранена: {DEBUG_LOG_PATH}")
    except Exception as e:
        logger.error(f"Ошибка сохранения отладочной статистики: {e}")

def log_categorization(file_item: FileItem, category: str, ext: str):
    """
    Логирует информацию о категоризации файла. Thread-safe.
    Вызывается из многопоточного сканирования — защищена lock'ом.
    """
    with _DEBUG_STATS_LOCK:
        DEBUG_STATS["total_files"] += 1

        # Статистика по расширениям
        if ext not in DEBUG_STATS["by_extension"]:
            DEBUG_STATS["by_extension"][ext] = {
                "count": 0,
                "category": category,
                "sample_files": []
            }
        DEBUG_STATS["by_extension"][ext]["count"] += 1

        # Сохраняем примеры файлов для каждого расширения (максимум 3)
        if len(DEBUG_STATS["by_extension"][ext]["sample_files"]) < 3:
            DEBUG_STATS["by_extension"][ext]["sample_files"].append(
                file_item.path.name
            )

        # Статистика по категориям
        if category not in DEBUG_STATS["by_category"]:
            DEBUG_STATS["by_category"][category] = {
                "count": 0,
                "extensions": set()
            }
        DEBUG_STATS["by_category"][category]["count"] += 1
        DEBUG_STATS["by_category"][category]["extensions"].add(ext)

        # Особое внимание файлам в "Прочее" (ограничено 100 файлами)
        if category == CATEGORY_OTHER:
            if len(DEBUG_STATS["other_files"]) < 100:
                DEBUG_STATS["other_files"].append({
                    "filename": file_item.path.name,
                    "extension": ext,
                    "size": file_item.size,
                    "path": str(file_item.path)
                })

class Categorizer:
    """
    Категоризатор файлов с оптимизированным поиском по расширению.

    Улучшения (ЭТАП 1.2):
    - Обратный индекс _ext_index: ext → (category, subcategory) — O(1)
    - lru_cache для повторных расширений
    """

    def __init__(
        self,
        detector: Detector,
        deep_signature_detection: bool = True,
        custom_rules: Optional[Dict[str, str]] = None,
    ):
        self._detector = detector
        self._deep_signature_detection = deep_signature_detection
        self._custom_rules: Dict[str, str] = {
            k.lower().lstrip('.'): v for k, v in (custom_rules or {}).items()
        }

        # ── Обратный индекс: расширение → (category, subcategory) ──
        # Строится один раз при инициализации, O(1) lookup вместо O(N) цикла
        self._ext_index: dict[str, Tuple[str, str]] = {}
        self._build_ext_index()

    def update_settings(self, settings: Dict[str, Any]) -> None:
        """Обновляет правила пользовательских расширений и флаг глубокого анализа."""
        if "deep_signature_detection" in settings:
            self._deep_signature_detection = bool(settings["deep_signature_detection"])
        if "custom_extension_rules" in settings:
            raw = settings.get("custom_extension_rules", "")
            self._custom_rules = parse_custom_extension_rules(str(raw or ""))

    def _build_ext_index(self):
        """
        Строит обратный индекс расширений.
        Вызывается один раз при инициализации.
        """
        # Сначала EXT_TO_CATEGORY (приоритет 1)
        for ext, category in EXT_TO_CATEGORY.items():
            subcategory = SUBCATEGORY_MAPPING.get(ext, "Прочее")
            self._ext_index[ext.lower()] = (category, subcategory)

        # Затем CATEGORIES (приоритет 2) — только если ещё не добавлено
        for cat_name, cat_info in CATEGORIES.items():
            if cat_name == CATEGORY_OTHER:
                continue
            for ext in cat_info.get("exts", set()):
                ext_lower = ext.lower()
                if ext_lower not in self._ext_index:
                    subcategory = SUBCATEGORY_MAPPING.get(ext_lower, "Прочее")
                    self._ext_index[ext_lower] = (cat_name, subcategory)

        # Также добавляем MIME-типы в индекс (для файлов без расширения)
        for mime, category in MIME_TO_CATEGORY.items():
            subcategory = SUBCATEGORY_MAPPING.get(mime, "Прочее")
            self._ext_index[f"mime:{mime}"] = (category, subcategory)

    @staticmethod
    def reset_debug_stats():
        """Сбрасывает статистику. Вызывается явно перед сканированием."""
        reset_debug_stats()

    def _categorize_by_extension(self, ext: str) -> Tuple[str, str]:
        """
        Категоризация по расширению — O(1) lookup в обратном индексе.

        Args:
            ext: Расширение файла (без точки, в нижнем регистре) или "mime:тип"

        Returns:
            (category, subcategory)
        """
        if ext and ext in self._ext_index:
            return self._ext_index[ext]

        return (CATEGORY_OTHER, "Прочее")

    def categorize(self, file_item: FileItem) -> Tuple[str, str]:
        """
        Определяет категорию и подкатегорию файла:
        0. Пользовательские правила (custom_rules)
        1. Известные файлы без расширения (Dockerfile, Makefile, README, ...)
        2. Обратный индекс расширений (включая составные вроде tar.gz, fb2.zip)
        3. Глубокий анализ MIME/сигнатур + префиксный фоллбэк (image/*, video/*, ...)
        4. «Прочее»
        """
        compound_ext = split_extension(file_item.name)[1].lower().lstrip('.')
        ext = compound_ext or file_item.extension.lower().lstrip('.')
        name_lower = file_item.name.lower()

        # 0. Пользовательские правила имеют высший приоритет
        if ext and ext in self._custom_rules:
            cat = self._custom_rules[ext]
            log_categorization(file_item, cat, ext)
            return cat, "Пользовательские"

        # 1. Именные файлы без расширения или с точкой в начале
        if name_lower in SPECIAL_FILENAMES_TO_CATEGORY:
            cat, sub = SPECIAL_FILENAMES_TO_CATEGORY[name_lower]
            log_categorization(file_item, cat, name_lower)
            return cat, sub

        # 2. Обратный индекс по расширению (+ фоллбэк на последний суффикс для x.custom.pdf)
        if ext:
            category, subcategory = self._categorize_by_extension(ext)
            if category == CATEGORY_OTHER and '.' in ext:
                category, subcategory = self._categorize_by_extension(ext.rsplit('.', 1)[-1])
            if category != CATEGORY_OTHER:
                log_categorization(file_item, category, ext)
                return category, subcategory

        # 3. MIME / сигнатурный детектор
        if self._deep_signature_detection and self._detector is not None:
            mime = self._detector.detect(file_item.path)
            if mime:
                mime_clean = str(mime).split(';')[0].strip().lower()
                category, subcategory = self._categorize_by_extension(f"mime:{mime_clean}")
                if category == CATEGORY_OTHER:
                    for prefix, target in MIME_PREFIX_FALLBACK.items():
                        if mime_clean.startswith(prefix):
                            category, subcategory = target
                            break
                if category != CATEGORY_OTHER:
                    log_categorization(file_item, category, f"MIME:{mime_clean}")
                    return category, subcategory

        # 4. Если ничего не подошло → Прочее
        category = CATEGORY_OTHER
        subcategory = "Прочее"
        log_categorization(file_item, category, ext if ext else "БЕЗ_РАСШИРЕНИЯ")
        return category, subcategory
