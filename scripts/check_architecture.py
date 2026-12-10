# -*- coding: utf-8 -*-
"""Скрипт проверки зависимостей Clean Architecture."""
import re
import sys
from pathlib import Path

LAYER_RULES = {
    "shared": ["shared"],
    "domain": ["domain", "shared"],
    "application": ["domain", "application", "shared"],
    "infrastructure": ["domain", "application", "infrastructure", "shared"],
    "presentation": ["domain", "application", "infrastructure", "presentation", "shared"],
    "bootstrap": ["domain", "application", "infrastructure", "presentation", "shared", "bootstrap"],
}


def check_architecture(root_dir: Path):
    violations = []
    src_dir = root_dir / "src"

    for layer, allowed in LAYER_RULES.items():
        layer_path = src_dir / layer
        if not layer_path.exists():
            continue

        for py_file in layer_path.rglob("*.py"):
            content = "\n".join(
                line for line in py_file.read_text(encoding="utf-8").splitlines()
                if not line.lstrip().startswith("#")
            )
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

            if layer in ("shared", "domain", "application") or str(rel_path).replace("\\", "/").startswith("src/infrastructure/logging/"):
                if re.search(r"^\s*(from\s+PyQt6|import\s+PyQt6)", content, re.MULTILINE):
                    violations.append({
                        "file": str(rel_path),
                        "from": layer,
                        "to": "PyQt6",
                    })

    return violations


if __name__ == "__main__":
    root = Path(__file__).parent.parent
    violations = check_architecture(root)

    if violations:
        print(f"❌ Найдено {len(violations)} нарушений:")
        for v in violations:
            print(f"  • {v['file']}: {v['from']} → {v['to']}")
        sys.exit(1)
    else:
        print("✅ Нарушений Clean Architecture не найдено")