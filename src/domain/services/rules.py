# -*- coding: utf-8 -*-
"""
Модуль: rules.py
Слой: domain.services
Назначение: Бизнес-правила для работы с путями.

ПРЕДУПРЕЖДЕНИЕ: Функция are_paths_nested дублирует
src.shared.utils.path_utils.are_paths_nested.
Этот файл оставлен для обратной совместимости.
Используйте напрямую: from src.shared.utils.path_utils import are_paths_nested
"""
from pathlib import Path
# Реэкспорт из path_utils для обратной совместимости
from src.shared.utils.path_utils import are_paths_nested

# Удалено: локальная копия are_paths_nested — используйте версию из path_utils
