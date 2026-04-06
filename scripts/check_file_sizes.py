# -*- coding: utf-8 -*-
"""
Скрипт: check_file_sizes.py
Назначение: Проверка размера файлов проекта на соответствие лимитам
"""
from pathlib import Path
from typing import List, Dict, Tuple

# Лимиты
MAX_FILE_LINES = 800
MAX_CLASS_LINES = 300
MAX_METHOD_LINES = 50

# Разрешённые монолиты (до 4000 строк)
ALLOWED_MONOLITHS = [
    "src/infrastructure/hardware/hardware_provider.py",
]

def count_lines(file_path: Path) -> Tuple[int, int, int]:
    """
    Подсчитать строки в файле.

    Returns:
        Tuple[int, int, int]: (всего строк, код, комментарии)
    """
    total = 0
    code = 0
    comments = 0

    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            total += 1
            stripped = line.strip()
            if stripped.startswith('#') or stripped.startswith('"""'):
                comments += 1
            elif stripped:
                code += 1

    return total, code, comments

def check_file_sizes(root_dir: Path) -> List[Dict]:
    """
    Проверить размеры всех файлов проекта.

    Returns:
        List[Dict]: Список файлов с нарушениями
    """
    violations = []
    src_dir = root_dir / "src"

    for py_file in src_dir.rglob("*.py"):
        rel_path = str(py_file.relative_to(root_dir)).replace("\\", "/")
        total, code, comments = count_lines(py_file)

        # Пропускаем разрешённые монолиты
        if rel_path in ALLOWED_MONOLITHS:
            if total <= 4000:
                continue

        # Проверяем лимит
        if total > MAX_FILE_LINES:
            violations.append({
                "file": rel_path,
                "lines": total,
                "code": code,
                "comments": comments,
                "limit": MAX_FILE_LINES,
            })

    return violations

if __name__ == "__main__":
    root = Path(__file__).parent.parent
    violations = check_file_sizes(root)

    if violations:
        print(f"❌ Найдено {len(violations)} файлов с превышением лимита:\n")
        print(f"{'Файл':<60} {'Строк':<10} {'Лимит':<10}")
        print("-" * 80)
        for v in sorted(violations, key=lambda x: x['lines'], reverse=True):
            print(f"{v['file']:<60} {v['lines']:<10} {v['limit']:<10}")
    else:
        print(f"✅ Все файлы в пределах нормы (≤{MAX_FILE_LINES} строк)")