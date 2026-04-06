# -*- coding: utf-8 -*-
"""Скрипт проверки зависимостей Clean Architecture."""
import re
from pathlib import Path

LAYER_RULES = {
    "domain": ["domain"],
    "application": ["domain", "application"],
    "infrastructure": ["domain", "application", "infrastructure"],
    "presentation": ["domain", "application", "infrastructure", "presentation"],
}

def check_architecture(root_dir: Path):
    violations = []
    src_dir = root_dir / "src"

    for layer, allowed in LAYER_RULES.items():
        layer_path = src_dir / layer
        if not layer_path.exists():
            continue

        for py_file in layer_path.rglob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            rel_path = py_file.relative_to(root_dir)

            for check_layer in LAYER_RULES.keys():
                if check_layer != layer and check_layer not in allowed:
                    pattern = rf"from src\.{check_layer}|import src\.{check_layer}"
                    if re.search(pattern, content):
                        violations.append({
                            "file": str(rel_path),
                            "from": layer,
                            "to": check_layer,
                        })

    return violations

if __name__ == "__main__":
    root = Path(__file__).parent.parent
    violations = check_architecture(root)

    if violations:
        print(f"❌ Найдено {len(violations)} нарушений:")
        for v in violations:
            print(f"  • {v['file']}: {v['from']} → {v['to']}")
    else:
        print("✅ Нарушений Clean Architecture не найдено")