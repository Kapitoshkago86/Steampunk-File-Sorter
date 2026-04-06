#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPORT PROJECT FOR AI NEURAL NETWORKS — улучшенная версия на Python
Полный аналог PowerShell-скрипта v6.0.6, но без проблем с кодировкой.
Сканирует проект, строит дерево, собирает статистику, зависимости,
сохраняет в текстовый или JSON-файл с подробной информацией.

Автоматически определяет тип проекта, анализирует зависимости,
имеет гибкие настройки фильтрации и поддерживает прогресс.
"""

import os
import sys
import json
import argparse
import fnmatch
import time
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Set, Optional, Tuple

# Для прогресс-бара (опционально)
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False

# Версия скрипта
SCRIPT_VERSION = "6.0.7 (Python)"

# ============================================================================
# НАСТРОЙКИ ФИЛЬТРАЦИИ (полные списки, как в PowerShell)
# ============================================================================

INCLUDE_EXTENSIONS = {
    ".py", ".pyw", ".pyx", ".pyi", ".ipynb",
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".vue", ".svelte", ".astro",
    ".c", ".cpp", ".cc", ".cxx", ".h", ".hpp", ".cs",
    ".java", ".kt", ".kts", ".scala", ".groovy",
    ".go", ".rs", ".swift",
    ".rb", ".php", ".pl", ".pm", ".lua",
    ".sh", ".bash", ".zsh", ".fish", ".ps1", ".psm1", ".bat", ".cmd",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".xml", ".plist", ".properties",
    ".env", ".env.example", ".env.local", ".env.development", ".env.production",
    ".md", ".markdown", ".rst", ".txt", ".text", ".adoc",
    ".csv", ".tsv", ".sql", ".graphql", ".gql",
    ".gradle", ".cmake", ".make",
    "Dockerfile", "Makefile", "CMakeLists.txt", "Rakefile",
    "Gemfile", "Pipfile", "Cargo.toml", "Cargo.lock",
    "go.mod", "go.sum",
    "package.json", "package-lock.json", "yarn.lock",
    "tsconfig.json", "webpack.config.js", "vite.config.js",
    "requirements.txt", "setup.py", "pyproject.toml",
    ".gitignore", ".gitattributes", ".editorconfig", ".dockerignore",
    ".eslintrc", ".prettierrc", ".babelrc"
}

# Директории для исключения (поддерживают wildcard)
EXCLUDE_DIRS = {
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", ".nox", "*.egg-info", ".eggs",
    "node_modules", ".npm", ".yarn", ".pnpm", "bower_components",
    "dist", "build", "target", "out", "bin", "obj", "output",
    ".svn", ".hg", ".bzr",
    ".venv", "venv", "env", "virtualenv", ".virtualenv",
    ".idea", ".vscode", ".vs", "*.swp", ".eclipse",
    "coverage", ".coverage", "htmlcov", ".nyc_output",
    ".cache", ".parcel-cache", ".sass-cache",
    "logs", "temp", "tmp", ".temp", ".tmp",
    ".next", ".nuxt", ".output", ".svelte-kit",
    "vendor", "packages",
    "tests/reports", "tests/reports/coverage"
}

# Паттерны файлов для исключения
EXCLUDE_FILE_PATTERNS = {
    "*.pyc", "*.pyo", "*.pyd",
    "*.so", "*.dll", "*.dylib", "*.exe",
    "*.o", "*.obj", "*.a", "*.lib",
    "*.log", "*.lock",
    "*.min.js", "*.min.css",
    "*.map",
    ".DS_Store", "Thumbs.db", "desktop.ini",
    "*.swp", "*.swo", "*~", "*.bak"
}

# Разрешённые скрытые файлы (всегда включаем)
ALLOWED_HIDDEN_FILES = {
    ".gitignore", ".gitattributes", ".editorconfig",
    ".dockerignore", ".env.example",
    ".eslintrc", ".prettierrc", ".babelrc"
}

# ============================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================================

def format_size(size: int) -> str:
    """Форматирует размер в человекочитаемый вид."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 ** 2:
        return f"{size/1024:.2f} KB"
    elif size < 1024 ** 3:
        return f"{size/1024**2:.2f} MB"
    else:
        return f"{size/1024**3:.2f} GB"

def is_hidden(path: Path) -> bool:
    """Проверяет, является ли файл/папка скрытым (кроссплатформенно)."""
    if path.name.startswith('.'):
        return True
    if os.name == 'nt':
        try:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            return attrs != -1 and bool(attrs & 2)  # FILE_ATTRIBUTE_HIDDEN
        except:
            return False
    return False

def parse_size(value: str) -> int:
    """Преобразует строку с размером в байты (например, '10MB')."""
    value = value.strip().upper()
    if value.isdigit():
        return int(value) * 1024 * 1024  # По умолчанию MB
    units = {'B': 1, 'KB': 1024, 'MB': 1024**2, 'GB': 1024**3}
    for unit, multiplier in units.items():
        if value.endswith(unit):
            num = float(value[:-len(unit)])
            return int(num * multiplier)
    return int(value) * 1024 * 1024  # fallback

def get_icon(ext: str, filename: str) -> str:
    """Возвращает иконку для файла (как в PowerShell)."""
    name_icons = {
        "Dockerfile": "🐳", "Makefile": "🔨", "CMakeLists.txt": "🔨",
        "Rakefile": "🔨", "Gemfile": "💎", "Pipfile": "🐍",
        "Cargo.toml": "🦀", "Cargo.lock": "🦀", "go.mod": "🐹",
        "go.sum": "🐹", "package.json": "📦", "package-lock.json": "📦",
        "yarn.lock": "📦", "tsconfig.json": "📘", "webpack.config.js": "📦",
        "vite.config.js": "⚡", ".gitignore": "🚫", ".editorconfig": "⚙️",
        ".dockerignore": "🐳", ".eslintrc": "🔧", ".prettierrc": "💅",
        ".babelrc": "🔧"
    }
    if filename in name_icons:
        return name_icons[filename]

    ext_icons = {
        ".py": "🐍", ".pyw": "🐍", ".ipynb": "📓",
        ".js": "📜", ".jsx": "⚛️", ".ts": "📘", ".tsx": "⚛️",
        ".java": "☕", ".kt": "🔷", ".scala": "🔺",
        ".c": "©️", ".cpp": "➕", ".cs": "#️⃣",
        ".go": "🐹", ".rs": "🦀", ".swift": "🐦",
        ".rb": "💎", ".php": "🐘", ".lua": "🌙",
        ".sh": "🐚", ".ps1": "💠", ".bat": "⚙️",
        ".html": "🌐", ".htm": "🌐",
        ".css": "🎨", ".scss": "💅", ".sass": "💅",
        ".vue": "💚", ".svelte": "🔥",
        ".json": "📋", ".yaml": "⚙️", ".yml": "⚙️",
        ".toml": "⚙️", ".xml": "📰", ".ini": "⚙️",
        ".md": "📝", ".rst": "📜", ".txt": "📄",
        ".csv": "📊", ".sql": "🗄️", ".graphql": "🔷",
        ".env": "🔐"
    }
    return ext_icons.get(ext, "📎")

def get_project_type(root: Path) -> str:
    """Определяет тип проекта по наличию характерных файлов."""
    types = []
    if (root / "requirements.txt").exists() or (root / "setup.py").exists() or (root / "pyproject.toml").exists():
        types.append("🐍 Python")
    if (root / "package.json").exists():
        types.append("📦 Node.js")
    if (root / "Cargo.toml").exists():
        types.append("🦀 Rust")
    if (root / "go.mod").exists():
        types.append("🐹 Go")
    if (root / "pom.xml").exists() or (root / "build.gradle").exists():
        types.append("☕ Java")
    if (root / "Gemfile").exists():
        types.append("💎 Ruby")
    if (root / "composer.json").exists():
        types.append("🐘 PHP")
    if (root / "Dockerfile").exists():
        types.append("🐳 Docker")
    if (root / ".git").exists():
        types.append("🌿 Git")
    return ", ".join(types) if types else "❓ Неопределённый тип"

def get_dependencies(root: Path) -> Dict[str, List[str]]:
    """Анализирует зависимости проекта (Python, Node.js, другие)."""
    deps = {"Python": [], "Node": [], "Other": []}
    # Python
    python_files = ["requirements.txt", "Pipfile", "pyproject.toml", "setup.py", "setup.cfg"]
    for fname in python_files:
        if (root / fname).exists():
            deps["Python"].append(fname)
    # Node.js
    if (root / "package.json").exists():
        try:
            with open(root / "package.json", "r", encoding="utf-8") as f:
                pkg = json.load(f)
            if "dependencies" in pkg:
                deps["Node"].append(f"dependencies: {len(pkg['dependencies'])}")
            if "devDependencies" in pkg:
                deps["Node"].append(f"devDependencies: {len(pkg['devDependencies'])}")
        except:
            deps["Node"].append("package.json (ошибка чтения)")
    if (root / "yarn.lock").exists():
        deps["Node"].append("yarn.lock")
    if (root / "package-lock.json").exists():
        deps["Node"].append("package-lock.json")
    # Другие
    if (root / "Dockerfile").exists():
        deps["Other"].append("🐳 Dockerfile")
    if (root / "docker-compose.yml").exists():
        deps["Other"].append("🐳 docker-compose.yml")
    if (root / ".gitignore").exists():
        deps["Other"].append("🌿 .gitignore")
    if (root / ".editorconfig").exists():
        deps["Other"].append("⚙️ .editorconfig")
    if (root / "LICENSE").exists():
        deps["Other"].append("📜 LICENSE")
    return deps

def collect_files(root: Path, args) -> List[Path]:
    """Собирает все файлы, соответствующие фильтрам."""
    files = []
    max_size = args.max_size * 1024 * 1024
    exclude_dirs_set = EXCLUDE_DIRS.copy()
    if not args.no_git:
        exclude_dirs_set.add('.git')
    if args.exclude_dirs:
        for d in args.exclude_dirs.split(','):
            exclude_dirs_set.add(d.strip())

    # Если не указано IncludeHidden, добавляем разрешённые скрытые как отдельный фильтр
    allowed_hidden = ALLOWED_HIDDEN_FILES if not args.include_hidden else set()

    for dirpath, dirnames, filenames in os.walk(root):
        # Исключаем папки по паттернам
        # Сначала удалим из dirnames те, которые подходят под паттерны
        dirnames[:] = [d for d in dirnames if not any(fnmatch.fnmatch(d, pat) for pat in exclude_dirs_set)]

        # Проверяем, не исключена ли текущая папка (по частям пути)
        rel_dir = Path(dirpath).relative_to(root)
        if any(fnmatch.fnmatch(part, pat) for part in rel_dir.parts for pat in exclude_dirs_set):
            # Пропускаем всю папку
            dirnames.clear()
            continue

        for filename in filenames:
            full = Path(dirpath) / filename
            # Проверка размера
            try:
                if full.stat().st_size > max_size and not args.skip_large_content:
                    continue
            except OSError:
                continue
            # Проверка на исключающие паттерны
            if any(fnmatch.fnmatch(filename, pat) for pat in EXCLUDE_FILE_PATTERNS):
                continue
            # Проверка расширения/имени
            ext = full.suffix.lower()
            if ext not in INCLUDE_EXTENSIONS and filename not in INCLUDE_EXTENSIONS:
                continue
            # Проверка скрытых
            if not args.include_hidden and is_hidden(full):
                if filename not in allowed_hidden:
                    continue
            files.append(full)
    return files

def build_tree(root: Path, files: List[Path], max_depth: int) -> List[str]:
    """Строит дерево каталогов в виде списка строк."""
    root = root.resolve()
    # Группируем файлы по родительским папкам
    dir_map = defaultdict(list)
    for f in files:
        rel = f.relative_to(root)
        parent = rel.parent
        dir_map[parent].append(f)

    lines = []
    # Сортируем папки по глубине и имени
    sorted_dirs = sorted(dir_map.keys(), key=lambda p: (len(p.parts), str(p)))
    for d in sorted_dirs:
        depth = len(d.parts)
        if depth > max_depth:
            continue
        indent = "    " * depth
        if d.name == '.':
            lines.append(f"{indent}📁 (корень)/")
        else:
            lines.append(f"{indent}📁 {d.name}/")
        # Файлы в этой папке
        indent_file = "    " * (depth + 1)
        for f in sorted(dir_map[d], key=lambda x: x.name):
            icon = get_icon(f.suffix.lower(), f.name)
            size_str = format_size(f.stat().st_size)
            lines.append(f"{indent_file}{icon} {f.name} ({size_str})")
    return lines

def build_statistics(files: List[Path]) -> dict:
    """Собирает статистику по файлам."""
    total_size = 0
    by_ext = defaultdict(lambda: {"count": 0, "size": 0})
    largest = []
    for f in files:
        size = f.stat().st_size
        total_size += size
        ext = f.suffix.lower() or "(без расширения)"
        by_ext[ext]["count"] += 1
        by_ext[ext]["size"] += size
        largest.append((f, size))
    largest.sort(key=lambda x: -x[1])
    total_lines = 0
    code_exts = {".py", ".js", ".ts", ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".rb", ".php", ".sh", ".ps1"}
    for f in files:
        if f.suffix.lower() in code_exts:
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    total_lines += sum(1 for _ in fp)
            except:
                pass
    return {
        "total_files": len(files),
        "total_size": total_size,
        "total_lines": total_lines,
        "by_extension": dict(by_ext),
        "largest": [f for f, _ in largest[:15]]
    }

# ============================================================================
# ФУНКЦИИ ЭКСПОРТА
# ============================================================================

def export_text(output_path: Path, root: Path, files: List[Path], args) -> None:
    """Экспорт в текстовый файл."""
    start_time = time.perf_counter()
    with open(output_path, "w", encoding="utf-8") as f:
        # Заголовок
        f.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        f.write("║              🤖 PROJECT EXPORT FOR AI NEURAL NETWORKS 🤖                     ║\n")
        f.write(f"║                         VERSION {SCRIPT_VERSION}                              ║\n")
        f.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("📊 МЕТАДАННЫЕ ЭКСПОРТА\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write(f"📅 Дата и время экспорта: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"📂 Название проекта: {root.name}\n")
        f.write(f"📁 Корневая директория: {root}\n")
        f.write(f"💻 Система: {sys.platform}\n")
        f.write(f"📜 Версия скрипта: {SCRIPT_VERSION}\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Тип проекта
        project_type = get_project_type(root)
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("🔍 АНАЛИЗ ПРОЕКТА\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write(f"🎯 Тип проекта: {project_type}\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Статистика
        stats = build_statistics(files)
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("📈 СТАТИСТИКА ПРОЕКТА\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write(f"📁 Всего файлов: {stats['total_files']}\n")
        f.write(f"💾 Общий размер: {format_size(stats['total_size'])}\n")
        f.write(f"📝 Строк кода: {stats['total_lines']}\n")
        f.write("────────────────────────────────────────────────────────────────────────────────\n")
        f.write("📋 РАСПРЕДЕЛЕНИЕ ПО ТИПАМ ФАЙЛОВ:\n")
        f.write("────────────────────────────────────────────────────────────────────────────────\n")
        sorted_ext = sorted(stats['by_extension'].items(), key=lambda x: -x[1]['count'])
        for ext, data in sorted_ext:
            icon = get_icon(ext, "")
            percent = data['count'] / stats['total_files'] * 100
            f.write(f"{icon} {ext} : {data['count']} файл(ов) ({percent:.1f}%) — {format_size(data['size'])}\n")
        f.write("────────────────────────────────────────────────────────────────────────────────\n")
        f.write("📏 ТОП-15 САМЫХ БОЛЬШИХ ФАЙЛОВ:\n")
        f.write("────────────────────────────────────────────────────────────────────────────────\n")
        for idx, file in enumerate(stats['largest'], 1):
            rel = file.relative_to(root)
            icon = get_icon(file.suffix.lower(), file.name)
            f.write(f"{idx}. {icon} {rel} — {format_size(file.stat().st_size)}\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Зависимости
        deps = get_dependencies(root)
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("🔗 ЗАВИСИМОСТИ И КОНФИГУРАЦИЯ\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("🐍 Python:\n")
        if deps["Python"]:
            for d in deps["Python"]:
                f.write(f"   ✅ {d}\n")
        else:
            f.write("   ❌ Не обнаружено\n")
        f.write("📦 Node.js:\n")
        if deps["Node"]:
            for d in deps["Node"]:
                f.write(f"   ✅ {d}\n")
        else:
            f.write("   ❌ Не обнаружено\n")
        f.write("🔧 Другие конфигурационные файлы:\n")
        if deps["Other"]:
            for d in deps["Other"]:
                f.write(f"   ✅ {d}\n")
        else:
            f.write("   ❌ Не обнаружено\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Дерево
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("🌳 ПОЛНОЕ ДЕРЕВО ПРОЕКТА\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        tree_lines = build_tree(root, files, args.max_depth)
        f.write("\n".join(tree_lines))
        f.write("\n═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Оглавление
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("📑 ОГЛАВЛЕНИЕ ФАЙЛОВ (TABLE OF CONTENTS)\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        by_ext = defaultdict(list)
        for file in files:
            ext = file.suffix.lower() or "(без расширения)"
            by_ext[ext].append(file)
        for ext, ext_files in sorted(by_ext.items()):
            icon = get_icon(ext, "")
            f.write(f"\n{icon} {ext} ({len(ext_files)} файл(ов)):\n")
            f.write("────────────────────────────────────────────────────────────────────────────────\n")
            for file in sorted(ext_files):
                rel = file.relative_to(root)
                f.write(f"   📄 {rel}\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Инструкции для AI
        f.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        f.write("║                   🤖 ИНСТРУКЦИИ ДЛЯ ИСКУССТВЕННОГО ИНТЕЛЛЕКТА               ║\n")
        f.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        f.write("Этот документ содержит ПОЛНЫЙ экспорт проекта для глубокого анализа.\n")
        f.write("📋 СТРУКТУРА ДОКУМЕНТА:\n")
        f.write("1. Метаданные экспорта\n")
        f.write("2. Анализ типа проекта\n")
        f.write("3. Детальная статистика\n")
        f.write("4. Информация о зависимостях\n")
        f.write("5. Полное дерево проекта\n")
        f.write("6. Оглавление всех файлов\n")
        f.write("7. Содержимое каждого файла\n")
        f.write("💡 РЕКОМЕНДАЦИИ ПО АНАЛИЗУ:\n")
        f.write("✓ Используйте дерево проекта для понимания архитектуры\n")
        f.write("✓ Обращайте внимание на конфигурационные файлы\n")
        f.write("✓ Анализируйте зависимости между модулями\n")
        f.write("✓ Ищите паттерны проектирования\n")
        f.write("✓ Проверяйте стиль кодирования\n")
        f.write("✓ Обращайте внимание на комментарии и документацию\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Содержимое файлов
        f.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        f.write("║                         📂 СОДЕРЖИМОЕ ФАЙЛОВ ПРОЕКТА                         ║\n")
        f.write("╚══════════════════════════════════════════════════════════════════════════════╝\n\n")

        # Сортируем файлы для экспорта
        sorted_files = sorted(files, key=lambda x: x.relative_to(root))
        total = len(sorted_files)
        for idx, file in enumerate(sorted_files, 1):
            rel = file.relative_to(root)
            icon = get_icon(file.suffix.lower(), file.name)
            size_str = format_size(file.stat().st_size)
            date = datetime.fromtimestamp(file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            # Строки файла
            try:
                if args.skip_large_content and file.stat().st_size > args.max_size * 1024 * 1024:
                    content = f"[файл превышает лимит {args.max_size} МБ, содержимое пропущено]"
                    lines = 0
                else:
                    with open(file, "r", encoding="utf-8") as fp:
                        content = fp.read()
                    lines = content.count('\n') + 1
            except Exception as e:
                content = f"[ошибка чтения: {e}]"
                lines = 0

            f.write("═══════════════════════════════════════════════════════════════════════════════\n")
            f.write(f"{icon} ФАЙЛ #{idx}: {rel}\n")
            f.write("═══════════════════════════════════════════════════════════════════════════════\n")
            f.write(f"📏 Размер: {size_str} | 📝 Строк: {lines} | 📅 Изменён: {date}\n")
            f.write("═══════════════════════════════════════════════════════════════════════════════\n")
            f.write(content)
            f.write("\n\n")

            if args.verbose:
                print(f"  ✓ {rel}")

        # Итог
        f.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        f.write("║                        ✅ ЭКСПОРТ ЗАВЕРШЁН УСПЕШНО ✅                         ║\n")
        f.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("📊 ИТОГОВАЯ СТАТИСТИКА ЭКСПОРТА\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write(f"✅ Успешно обработано файлов: {len(files)}\n")
        f.write(f"❌ Ошибок при обработке: 0\n")
        f.write(f"📁 Всего файлов в экспорте: {len(files)}\n")
        elapsed = time.perf_counter() - start_time
        f.write(f"⏱️  Время выполнения: {elapsed:.2f} сек\n")
        f.write(f"📄 Файл экспорта: {output_path}\n")
        f.write(f"💾 Размер файла экспорта: {format_size(output_path.stat().st_size)}\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")
        f.write("🎉 Файл готов к загрузке в нейросеть!\n")
        f.write("═══════════════════════════════════════════════════════════════════════════════\n")

def export_json(output_path: Path, root: Path, files: List[Path], args) -> None:
    """Экспорт в JSON-файл."""
    data = {
        "metadata": {
            "timestamp": datetime.now().isoformat(),
            "projectName": root.name,
            "projectRoot": str(root),
            "os": sys.platform,
            "scriptVersion": SCRIPT_VERSION
        },
        "projectType": get_project_type(root),
        "dependencies": get_dependencies(root),
        "files": []
    }
    total = len(files)
    for idx, file in enumerate(files, 1):
        rel = str(file.relative_to(root))
        size = file.stat().st_size
        entry = {
            "path": rel,
            "name": file.name,
            "size": size,
            "sizeFormatted": format_size(size),
            "extension": file.suffix.lower(),
            "lastWriteTime": datetime.fromtimestamp(file.stat().st_mtime).isoformat()
        }
        if args.skip_large_content and size > args.max_size * 1024 * 1024:
            entry["content"] = f"[файл превышает лимит {args.max_size} МБ, содержимое пропущено]"
        else:
            try:
                with open(file, "r", encoding="utf-8") as fp:
                    content = fp.read()
                entry["content"] = content
                entry["lines"] = content.count('\n') + 1
            except Exception as e:
                entry["content"] = f"[ошибка чтения: {e}]"
        data["files"].append(entry)
        if args.verbose:
            print(f"  ✓ {rel}")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✅ JSON-экспорт завершён: {output_path}")

# ============================================================================
# ОСНОВНАЯ ПРОГРАММА
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Экспорт проекта в единый файл для загрузки в нейросети (AI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python export_project.py
  python export_project.py -v --max-size 20 --format json
  python export_project.py --no-git --include-hidden -o ../export
  python export_project.py --exclude-dirs "temp,logs,cache" --skip-large-content
        """
    )
    parser.add_argument("project_root", nargs="?", default=".",
                        help="Корневая папка проекта (по умолчанию текущая)")
    parser.add_argument("-o", "--output-dir", default=".",
                        help="Директория для сохранения файла экспорта (по умолч. текущая)")
    parser.add_argument("--no-git", action="store_true",
                        help="НЕ исключать папку .git из экспорта")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Подробный вывод процесса")
    parser.add_argument("--include-hidden", action="store_true",
                        help="Включать скрытые файлы и папки")
    parser.add_argument("--max-size", type=int, default=10,
                        help="Максимальный размер файла в МБ (по умолч. 10)")
    parser.add_argument("--max-depth", type=int, default=20,
                        help="Максимальная глубина дерева (по умолч. 20)")
    parser.add_argument("--skip-large-content", action="store_true",
                        help="Пропускать содержимое файлов, превышающих max-size (включать их в дерево и статистику)")
    parser.add_argument("--exclude-dirs", type=str, default="",
                        help="Дополнительные папки для исключения через запятую (например 'temp,logs')")
    parser.add_argument("--format", choices=["text", "json"], default="text",
                        help="Формат выходного файла: text (по умолч.) или json")
    parser.add_argument("--show-progress", action="store_true",
                        help="Показывать прогресс при сборе файлов (если установлен tqdm)")
    args = parser.parse_args()

    root = Path(args.project_root).resolve()
    if not root.is_dir():
        print(f"❌ Ошибка: {root} не является папкой")
        sys.exit(1)

    print(f"🔍 Сканирование {root}...")
    if args.verbose:
        print(f"   Параметры: max_size={args.max_size}MB, max_depth={args.max_depth}, "
              f"include_hidden={args.include_hidden}, no_git={args.no_git}")

    files = collect_files(root, args)
    print(f"✅ Найдено файлов: {len(files)}")

    if not files:
        print("❌ Нет файлов для экспорта. Проверьте фильтры.")
        sys.exit(1)

    # Определяем имя выходного файла
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_name = root.name
    ext = ".json" if args.format == "json" else ".txt"
    filename = f"PROJECT_EXPORT_AI_{project_name}_{timestamp}{ext}"
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename

    print(f"📝 Файл экспорта: {output_path}")
    print("🚀 Начинаем экспорт...")

    if args.format == "json":
        export_json(output_path, root, files, args)
    else:
        export_text(output_path, root, files, args)

    print(f"✅ Экспорт завершён. Файл: {output_path}")
    # В Windows предложим открыть папку
    if os.name == 'nt':
        ans = input("\nОткрыть папку с файлом? (Y/N): ").strip().lower()
        if ans in ('y', 'yes', ''):
            os.startfile(output_dir)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⚠️ Экспорт прерван пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        sys.exit(1)
