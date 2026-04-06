# -*- coding: utf-8 -*-
"""
Модуль: categorizer.py
Слой: domain.services
Назначение: Определение категории файла по расширению.
ИСПРАВЛЕНО: Полная проверка расширений через EXT_TO_CATEGORY и CATEGORIES.
ДОБАВЛЕНО: Отладочное логирование для анализа проблем категоризации.
"""
import os
import json
from pathlib import Path
from datetime import datetime
from src.domain.interfaces.detector import Detector
from src.domain.entities.file_item import FileItem
from src.shared.constants.categories import (
    EXT_TO_CATEGORY,
    CATEGORIES,
    CATEGORY_OTHER,
    SUBCATEGORY_MAPPING
)

# ═══════════════════════════════════════════════════════════════
# ОТЛАДОЧНОЕ ЛОГИРОВАНИЕ
# ═══════════════════════════════════════════════════════════════
DEBUG_LOG_PATH = Path("C:/Steampunk/debug_categorization.json")
DEBUG_STATS = {
    "total_files": 0,
    "by_extension": {},
    "by_category": {},
    "other_files": [],  # Файлы которые попали в "Прочее"
    "start_time": None,
    "end_time": None
}

def reset_debug_stats():
    """Сбрасывает статистику перед новым сканированием."""
    global DEBUG_STATS
    DEBUG_STATS = {
        "total_files": 0,
        "by_extension": {},
        "by_category": {},
        "other_files": [],
        "start_time": datetime.now().isoformat(),
        "end_time": None
    }

def save_debug_stats():
    """Сохраняет отладочную статистику в JSON файл."""
    global DEBUG_STATS
    DEBUG_STATS["end_time"] = datetime.now().isoformat()
    
    # Сортируем расширения по количеству
    DEBUG_STATS["by_extension"] = dict(
        sorted(DEBUG_STATS["by_extension"].items(), 
               key=lambda x: x[1]["count"], 
               reverse=True)
    )
    
    DEBUG_STATS["by_category"] = dict(
        sorted(DEBUG_STATS["by_category"].items(), 
               key=lambda x: x[1]["count"], 
               reverse=True)
    )
    
    # Ограничиваем список "Прочее" первыми 100 файлами
    DEBUG_STATS["other_files"] = DEBUG_STATS["other_files"][:100]
    
    try:
        with open(DEBUG_LOG_PATH, 'w', encoding='utf-8') as f:
            json.dump(DEBUG_STATS, f, ensure_ascii=False, indent=2)
        print(f"✅ Отладочная статистика сохранена: {DEBUG_LOG_PATH}")
    except Exception as e:
        print(f"❌ Ошибка сохранения отладочной статистики: {e}")

def log_categorization(file_item: FileItem, category: str, ext: str):
    """Логирует информацию о категоризации файла."""
    global DEBUG_STATS
    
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
    
    # Особое внимание файлам в "Прочее"
    if category == CATEGORY_OTHER:
        DEBUG_STATS["other_files"].append({
            "filename": file_item.path.name,
            "extension": ext,
            "size": file_item.size,
            "path": str(file_item.path)
        })

class Categorizer:
    def __init__(self, detector: Detector):
        self._detector = detector
        # Сбрасываем статистику при создании нового категоризатора
        reset_debug_stats()
    
    def categorize(self, file_item: FileItem) -> tuple[str, str]:
        """
        Определяет категорию и подкатегорию файла.
        Returns:
            tuple[str, str]: (category, subcategory)
        """
        # Получаем расширение (без точки, в нижнем регистре)
        ext = file_item.extension.lower().lstrip('.')
        
        # ═══════════════════════════════════════════════════════════════
        # ПРИОРИТЕТ 1: Проверяем EXT_TO_CATEGORY (самый надёжный способ)
        # ═══════════════════════════════════════════════════════════════
        if ext and ext in EXT_TO_CATEGORY:
            category = EXT_TO_CATEGORY[ext]
            subcategory = SUBCATEGORY_MAPPING.get(ext, "Прочее")
            # Логируем
            log_categorization(file_item, category, ext)
            return category, subcategory
        
        # ═══════════════════════════════════════════════════════════════
        # ПРИОРИТЕТ 2: Проверяем все категории по расширениям
        # ═══════════════════════════════════════════════════════════════
        if ext:
            for cat_name, cat_info in CATEGORIES.items():
                if cat_name != CATEGORY_OTHER:
                    if ext in cat_info.get("exts", set()):
                        subcategory = SUBCATEGORY_MAPPING.get(ext, "Прочее")
                        # Логируем
                        log_categorization(file_item, cat_name, ext)
                        return cat_name, subcategory
        
        # ═══════════════════════════════════════════════════════════════
        # ПРИОРИТЕТ 3: Пробуем MIME-тип (если расширение не помогло)
        # ═══════════════════════════════════════════════════════════════
        mime = self._detector.detect(file_item.path)
        if mime and mime in EXT_TO_CATEGORY:
            category = EXT_TO_CATEGORY[mime]
            subcategory = SUBCATEGORY_MAPPING.get(mime, "Прочее")
            # Логируем с пометкой что использовался MIME
            log_categorization(file_item, category, f"MIME:{mime}")
            return category, subcategory
        
        # ═══════════════════════════════════════════════════════════════
        # ЕСЛИ НИЧЕГО НЕ ПОДОШЛО → Прочее
        # ═══════════════════════════════════════════════════════════════
        category = CATEGORY_OTHER
        subcategory = "Прочее"
        # Логируем файл в "Прочее"
        log_categorization(file_item, category, ext if ext else "БЕЗ_РАСШИРЕНИЯ")
        return category, subcategory
