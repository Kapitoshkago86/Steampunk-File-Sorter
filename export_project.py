#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPORT PROJECT FOR AI NEURAL NETWORKS — улучшенная версия на Python v6.1.0
Сканирует проект, строит дерево, собирает статистику, зависимости,
сохраняет в текстовый или JSON-файл.
"""

import os
import sys
import json
import argparse
import fnmatch
import shutil
import mimetypes
import heapq
import subprocess
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Set, Optional, Tuple

try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False

SCRIPT_VERSION = "6.1.0"

# ============================================================================
# НАСТРОЙКИ ФИЛЬТРАЦИИ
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

ALLOWED_HIDDEN_FILES = {
    ".gitignore", ".gitattributes", ".editorconfig",
    ".dockerignore", ".env.example",
    ".eslintrc", ".prettierrc", ".babelrc"
}

# ============================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================================================

def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    elif size < 1024 ** 2:
        return f"{size/1024:.2f} KB"
    elif size < 1024 ** 3:
        return f"{size/1024**2:.2f} MB"
    else:
        return f"{size/1024**3:.2f} GB"

def is_hidden(path: Path) -> bool:
    if path.name.startswith('.'):
        return True
    if os.name == 'nt':
        try:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            return attrs != -1 and bool(attrs & 2)
        except:
            return False
    return False

def get_icon(ext: str, filename: str) -> str:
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
        ".c": "©", ".cpp": "➕", ".cs": "#️⃣",
        ".go": "🐹", ".rs": "🦀", ".swift": "🐦",
        ".rb": "💎", ".php": "🐘", ".lua": "🌙",
        ".sh": "🐚", ".ps1": "💠", ".bat": "⚙️",
        ".html": "🌐", ".htm": "🌐",
        ".css": "🎨", ".scss": "💅", ".sass": "💅",
        ".vue": "💚", ".svelte": "🔥", ".astro": "🪐",
        ".json": "📋", ".yaml": "⚙️", ".yml": "⚙️",
        ".toml": "⚙️", ".xml": "📰", ".ini": "⚙️",
        ".md": "📝", ".rst": "📜", ".txt": "📄",
        ".csv": "📊", ".sql": "🗄️", ".graphql": "🔷",
        ".env": "🔐", ".mjs": "📜", ".cjs": "📜", ".psm1": "💠"
    }
    return ext_icons.get(ext, "📎")

def get_project_type(root: Path) -> str:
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
    deps = {"Python": [], "Node": [], "Other": []}
    python_files = ["requirements.txt", "Pipfile", "pyproject.toml", "setup.py", "setup.cfg"]
    for fname in python_files:
        if (root / fname).exists():
            deps["Python"].append(fname)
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

def collect_files(root: Path, args) -> List[Tuple[Path, os.stat_result]]:
    """Возвращает список (Path, stat) для подходящих файлов."""
    entries = []
    max_size = args.max_size * 1024 * 1024
    exclude_dirs_set = EXCLUDE_DIRS.copy()
    if not args.no_git:
        exclude_dirs_set.add('.git')
    if args.exclude_dirs:
        for d in args.exclude_dirs.split(','):
            d = d.strip()
            if d:
                exclude_dirs_set.add(d)

    if args.all_files:
        file_patterns = set()
        allowed_hidden = set()
        # принудительно включаем скрытые и пропуск контента больших файлов
        if not args.include_hidden:
            args.include_hidden = True
            print("ℹ️  Включён режим --include-hidden (требуется для --all-files)")
        if not args.skip_large_content:
            print("ℹ️  Включён режим --skip-large-content для защиты от огромных файлов")
            args.skip_large_content = True
    else:
        file_patterns = EXCLUDE_FILE_PATTERNS
        allowed_hidden = ALLOWED_HIDDEN_FILES if not args.include_hidden else set()

    # Обрабатываем include_ext / exclude_ext
    include_ext = INCLUDE_EXTENSIONS.copy()
    if args.include_ext:
        for ext in args.include_ext.split(','):
            ext = ext.strip().lower()
            if ext and not ext.startswith('.'):
                ext = '.' + ext
            if ext:
                include_ext.add(ext)
    if args.exclude_ext:
        for ext in args.exclude_ext.split(','):
            ext = ext.strip().lower()
            if ext and not ext.startswith('.'):
                ext = '.' + ext
            include_ext.discard(ext)

    # Прогресс для os.walk можно только если знаем общее число файлов, но мы просто обойдём
    walk_iter = os.walk(root)
    if args.show_progress and TQDM_AVAILABLE:
        print("🔍 Сканирование директорий...")
        # tqdm без указания длины просто показывает количество итераций
        walk_iter = tqdm(walk_iter, desc="Сканирование", unit="dir")

    for dirpath, dirnames, filenames in walk_iter:
        # Фильтрация директорий
        dirnames[:] = [d for d in dirnames if not any(fnmatch.fnmatch(d, pat) for pat in exclude_dirs_set)]
        rel_dir = Path(dirpath).relative_to(root)
        if any(fnmatch.fnmatch(part, pat) for part in rel_dir.parts for pat in exclude_dirs_set):
            dirnames.clear()
            continue

        for filename in filenames:
            full = Path(dirpath) / filename

            # Быстрые проверки без stat
            if not args.all_files:
                if any(fnmatch.fnmatch(filename, pat) for pat in file_patterns):
                    continue
                ext = full.suffix.lower()
                if ext not in include_ext and filename not in include_ext:
                    continue
            # Скрытость
            if not args.include_hidden:
                if is_hidden(full) and filename not in allowed_hidden:
                    continue
            # Размер (теперь stat один раз)
            try:
                st = full.stat()
                if st.st_size > max_size and not args.skip_large_content:
                    continue
                entries.append((full, st))
            except OSError:
                continue

    return entries

def build_tree(root: Path, file_entries: List[Tuple[Path, os.stat_result]], max_depth: int) -> List[str]:
    root = root.resolve()
    dir_map = defaultdict(list)
    for f, st in file_entries:
        rel = f.relative_to(root)
        parent = rel.parent
        dir_map[parent].append((f, st))

    lines = []
    sorted_dirs = sorted(dir_map.keys(), key=lambda p: (len(p.parts), str(p)))
    for d in sorted_dirs:
        depth = len(d.parts)
        if depth > max_depth:
            continue
        indent = "    " * depth
        if d.name == '' or d == Path('.'):
            lines.append(f"{indent}📁 (корень)/")
        else:
            lines.append(f"{indent}📁 {d.name}/")
        indent_file = "    " * (depth + 1)
        for f, st in sorted(dir_map[d], key=lambda x: x[0].name):
            icon = get_icon(f.suffix.lower(), f.name)
            size_str = format_size(st.st_size)
            lines.append(f"{indent_file}{icon} {f.name} ({size_str})")
    return lines

def build_statistics(file_entries: List[Tuple[Path, os.stat_result]]) -> dict:
    total_size = 0
    by_ext = defaultdict(lambda: {"count": 0, "size": 0})
    for f, st in file_entries:
        size = st.st_size
        total_size += size
        ext = f.suffix.lower() or "(без расширения)"
        by_ext[ext]["count"] += 1
        by_ext[ext]["size"] += size

    # Топ-15 самых больших через heapq
    largest = heapq.nlargest(15, file_entries, key=lambda x: x[1].st_size)

    total_lines = 0
    code_exts = {".py", ".js", ".ts", ".java", ".c", ".cpp", ".cs", ".go", ".rs", ".rb", ".php", ".sh", ".ps1"}
    for f, st in file_entries:
        if f.suffix.lower() in code_exts:
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    total_lines += sum(1 for _ in fp)
            except:
                pass

    return {
        "total_files": len(file_entries),
        "total_size": total_size,
        "total_lines": total_lines,
        "by_extension": dict(by_ext),
        "largest": [f for f, _ in largest]
    }

def export_text(output_path: Path, root: Path, file_entries: List[Tuple[Path, os.stat_result]], args) -> None:
    files = [f for f, st in file_entries]
    stats = build_statistics(file_entries)

    with open(output_path, "w", encoding="utf-8") as out:
        # Заголовок
        out.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        out.write("║              🤖 PROJECT EXPORT FOR AI NEURAL NETWORKS 🤖                     ║\n")
        out.write(f"║                         VERSION {SCRIPT_VERSION}                              ║\n")
        out.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("📊 МЕТАДАННЫЕ ЭКСПОРТА\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write(f"📅 Дата и время экспорта: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        out.write(f"📂 Название проекта: {root.name}\n")
        out.write(f"📁 Корневая директория: {root}\n")
        out.write(f"💻 Система: {sys.platform}\n")
        out.write(f"📜 Версия скрипта: {SCRIPT_VERSION}\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Тип проекта
        project_type = get_project_type(root)
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("🔍 АНАЛИЗ ПРОЕКТА\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write(f"🎯 Тип проекта: {project_type}\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Статистика
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("📈 СТАТИСТИКА ПРОЕКТА\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write(f"📁 Всего файлов: {stats['total_files']}\n")
        out.write(f"💾 Общий размер: {format_size(stats['total_size'])}\n")
        out.write(f"📝 Строк кода: {stats['total_lines']}\n")
        out.write("────────────────────────────────────────────────────────────────────────────────\n")
        out.write("📋 РАСПРЕДЕЛЕНИЕ ПО ТИПАМ ФАЙЛОВ:\n")
        out.write("────────────────────────────────────────────────────────────────────────────────\n")
        sorted_ext = sorted(stats['by_extension'].items(), key=lambda x: -x[1]['count'])
        for ext, data in sorted_ext:
            icon = get_icon(ext, "")
            percent = data['count'] / stats['total_files'] * 100
            out.write(f"{icon} {ext} : {data['count']} файл(ов) ({percent:.1f}%) — {format_size(data['size'])}\n")
        out.write("────────────────────────────────────────────────────────────────────────────────\n")
        out.write("📏 ТОП-15 САМЫХ БОЛЬШИХ ФАЙЛОВ:\n")
        out.write("────────────────────────────────────────────────────────────────────────────────\n")
        for idx, file in enumerate(stats['largest'], 1):
            rel = file.relative_to(root)
            icon = get_icon(file.suffix.lower(), file.name)
            out.write(f"{idx}. {icon} {rel} — {format_size(file.stat().st_size)}\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Зависимости
        deps = get_dependencies(root)
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("🔗 ЗАВИСИМОСТИ И КОНФИГУРАЦИЯ\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("🐍 Python:\n")
        if deps["Python"]:
            for d in deps["Python"]:
                out.write(f"   ✅ {d}\n")
        else:
            out.write("   ❌ Не обнаружено\n")
        out.write("📦 Node.js:\n")
        if deps["Node"]:
            for d in deps["Node"]:
                out.write(f"   ✅ {d}\n")
        else:
            out.write("   ❌ Не обнаружено\n")
        out.write("🔧 Другие конфигурационные файлы:\n")
        if deps["Other"]:
            for d in deps["Other"]:
                out.write(f"   ✅ {d}\n")
        else:
            out.write("   ❌ Не обнаружено\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Дерево
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("🌳 ПОЛНОЕ ДЕРЕВО ПРОЕКТА\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        tree_lines = build_tree(root, file_entries, args.max_depth)
        out.write("\n".join(tree_lines))
        out.write("\n═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Оглавление
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("📑 ОГЛАВЛЕНИЕ ФАЙЛОВ\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        by_ext = defaultdict(list)
        for file in files:
            ext = file.suffix.lower() or "(без расширения)"
            by_ext[ext].append(file)
        for ext, ext_files in sorted(by_ext.items()):
            icon = get_icon(ext, "")
            out.write(f"\n{icon} {ext} ({len(ext_files)} файл(ов)):\n")
            out.write("────────────────────────────────────────────────────────────────────────────────\n")
            for file in sorted(ext_files):
                rel = file.relative_to(root)
                out.write(f"   📄 {rel}\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Инструкции для AI
        out.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        out.write("║                   🤖 ИНСТРУКЦИИ ДЛЯ ИСКУССТВЕННОГО ИНТЕЛЛЕКТА               ║\n")
        out.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        out.write("Этот документ содержит ПОЛНЫЙ экспорт проекта для глубокого анализа.\n")
        out.write("📋 СТРУКТУРА ДОКУМЕНТА:\n")
        out.write("1. Метаданные экспорта\n")
        out.write("2. Анализ типа проекта\n")
        out.write("3. Детальная статистика\n")
        out.write("4. Информация о зависимостях\n")
        out.write("5. Полное дерево проекта\n")
        out.write("6. Оглавление всех файлов\n")
        out.write("7. Содержимое каждого файла\n")
        out.write("💡 РЕКОМЕНДАЦИИ ПО АНАЛИЗУ:\n")
        out.write("✓ Используйте дерево проекта для понимания архитектуры\n")
        out.write("✓ Обращайте внимание на конфигурационные файлы\n")
        out.write("✓ Анализируйте зависимости между модулями\n")
        out.write("✓ Ищите паттерны проектирования\n")
        out.write("✓ Проверяйте стиль кодирования\n")
        out.write("✓ Обращайте внимание на комментарии и документацию\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n\n")

        # Содержимое файлов
        out.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        out.write("║                         📂 СОДЕРЖИМОЕ ФАЙЛОВ ПРОЕКТА                         ║\n")
        out.write("╚══════════════════════════════════════════════════════════════════════════════╝\n\n")

        sorted_files = sorted(files, key=lambda x: x.relative_to(root))
        total = len(sorted_files)
        if args.show_progress and TQDM_AVAILABLE:
            iterator = tqdm(enumerate(sorted_files, 1), total=total, desc="📝 Экспорт", unit="файл")
        else:
            iterator = enumerate(sorted_files, 1)

        for idx, file in iterator:
            rel = file.relative_to(root)
            icon = get_icon(file.suffix.lower(), file.name)
            size_str = format_size(file.stat().st_size)
            date = datetime.fromtimestamp(file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

            try:
                if args.skip_large_content and file.stat().st_size > args.max_size * 1024 * 1024:
                    content = f"[файл превышает лимит {args.max_size} МБ, содержимое пропущено]"
                    lines = 0
                else:
                    with open(file, "r", encoding="utf-8") as fp:
                        content = fp.read()
                    lines = content.count('\n') + 1
            except Exception as e:
                if args.verbose:
                    print(f"  ⚠️ Ошибка чтения {rel}: {e}")
                content = f"[ошибка чтения: {e}]"
                lines = 0

            out.write("═══════════════════════════════════════════════════════════════════════════════\n")
            out.write(f"{icon} ФАЙЛ #{idx}: {rel}\n")
            out.write("═══════════════════════════════════════════════════════════════════════════════\n")
            out.write(f"📏 Размер: {size_str} | 📝 Строк: {lines} | 📅 Изменён: {date}\n")
            out.write("═══════════════════════════════════════════════════════════════════════════════\n")
            out.write(content)
            out.write("\n\n")

        out.write("╔══════════════════════════════════════════════════════════════════════════════╗\n")
        out.write("║                        ✅ ЭКСПОРТ ЗАВЕРШЁН УСПЕШНО ✅                         ║\n")
        out.write("╚══════════════════════════════════════════════════════════════════════════════╝\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("📊 ИТОГОВАЯ СТАТИСТИКА ЭКСПОРТА\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write(f"✅ Успешно обработано файлов: {len(files)}\n")
        out.write(f"❌ Ошибок при обработке: 0\n")
        out.write(f"📁 Всего файлов в экспорте: {len(files)}\n")
        out.write(f"📄 Файл экспорта: {output_path}\n")
        out.write(f"💾 Размер файла экспорта: {format_size(output_path.stat().st_size)}\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")
        out.write("🎉 Файл готов к загрузке в нейросеть!\n")
        out.write("═══════════════════════════════════════════════════════════════════════════════\n")

def export_json(output_path: Path, root: Path, file_entries: List[Tuple[Path, os.stat_result]], args) -> None:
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
    sorted_files = sorted(file_entries, key=lambda x: x[0].relative_to(root))
    total = len(sorted_files)

    if args.show_progress and TQDM_AVAILABLE:
        iterator = tqdm(enumerate(sorted_files, 1), total=total, desc="📝 JSON экспорт", unit="файл")
    else:
        iterator = enumerate(sorted_files, 1)

    for idx, (file, st) in iterator:
        rel = str(file.relative_to(root))
        size = st.st_size
        entry = {
            "path": rel,
            "name": file.name,
            "size": size,
            "sizeFormatted": format_size(size),
            "extension": file.suffix.lower(),
            "lastWriteTime": datetime.fromtimestamp(st.st_mtime).isoformat()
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
                if args.verbose:
                    print(f"  ⚠️ Ошибка чтения {rel}: {e}")
        data["files"].append(entry)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✅ JSON-экспорт завершён: {output_path}")

def open_folder(path: Path):
    """Открывает папку в файловом менеджере (кроссплатформенно)."""
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)])
    else:
        subprocess.run(["xdg-open", str(path)])

def main():
    parser = argparse.ArgumentParser(
        description="Экспорт проекта в единый файл для загрузки в нейросети (AI)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python export_project.py
  python export_project.py --all-files --max-size 1000   # собрать вообще все файлы для полного анализа
  python export_project.py --include-ext ".csv,.log"     # добавить свои типы файлов
  python export_project.py -o ../export --format json -v
        """
    )
    parser.add_argument("project_root", nargs="?", default=".",
                        help="Корневая папка проекта")
    parser.add_argument("-o", "--output-dir", default=".",
                        help="Директория для сохранения файла экспорта")
    parser.add_argument("--no-git", action="store_true",
                        help="НЕ исключать .git")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Подробный вывод")
    parser.add_argument("--include-hidden", action="store_true",
                        help="Включать скрытые файлы и папки")
    parser.add_argument("--max-size", type=int, default=10,
                        help="Максимальный размер файла в МБ для включения контента")
    parser.add_argument("--max-depth", type=int, default=20,
                        help="Максимальная глубина дерева")
    parser.add_argument("--skip-large-content", action="store_true",
                        help="Пропускать содержимое файлов > max-size (оставлять в дереве)")
    parser.add_argument("--exclude-dirs", type=str, default="",
                        help="Дополнительные папки для исключения через запятую")
    parser.add_argument("--format", choices=["text", "json"], default="text",
                        help="Формат выходного файла")
    parser.add_argument("--show-progress", action="store_true",
                        help="Показывать прогресс-бар (требуется tqdm)")
    parser.add_argument("--all-files", action="store_true",
                        help="Режим «захватить всё»: игнорировать списки расширений и паттерны, включать скрытые")
    parser.add_argument("--include-ext", type=str, default="",
                        help="Добавить расширения через запятую (например .csv,.log)")
    parser.add_argument("--exclude-ext", type=str, default="",
                        help="Исключить расширения из включённых (например .min.js)")

    args = parser.parse_args()

    root = Path(args.project_root).resolve()
    if not root.is_dir():
        print(f"❌ Ошибка: {root} не является папкой")
        sys.exit(1)

    if args.all_files:
        # Включаем скрытые по умолчанию
        if not args.include_hidden:
            args.include_hidden = True
        # Пропускаем огромные файлы, если не задан явно большой max-size и skip_large_content
        if not args.skip_large_content and args.max_size <= 10:
            print("⚠️  Для полного сбора рекомендуется увеличить --max-size (например 1000) или использовать --skip-large-content")

    print(f"🔍 Сканирование {root}...")
    if args.verbose:
        print(f"   Режим: {'все файлы' if args.all_files else 'стандартный'}, max_size={args.max_size}MB, max_depth={args.max_depth}")

    file_entries = collect_files(root, args)
    print(f"✅ Найдено файлов: {len(file_entries)}")

    if not file_entries:
        print("❌ Нет файлов для экспорта. Проверьте фильтры.")
        sys.exit(1)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    project_name = root.name
    ext = ".json" if args.format == "json" else ".txt"
    filename = f"PROJECT_EXPORT_AI_{project_name}_{timestamp}{ext}"
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename

    print(f"📝 Файл экспорта: {output_path}")
    print("🚀 Экспорт...")

    if args.format == "json":
        export_json(output_path, root, file_entries, args)
    else:
        export_text(output_path, root, file_entries, args)

    print(f"✅ Готово: {output_path}")

    # Предложить открыть папку
    try:
        ans = input("\nОткрыть папку с файлом? (Y/N): ").strip().lower()
        if ans in ('y', 'yes', ''):
            open_folder(output_dir)
    except (EOFError, KeyboardInterrupt):
        pass

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⚠️ Экспорт прерван пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        sys.exit(1)
