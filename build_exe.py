#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт сборки File Sorter Pro Steampunk Edition в EXE

Использование:
    python build_exe.py              # Обычная сборка (onefile)
    python build_exe.py --clean      # Очистка перед сборкой
    python build_exe.py --onedir     # Сборка в папку
    python build_exe.py --debug      # Debug режим с консолью
    python build_exe.py --all        # Полная сборка + тесты

Автор: Яковлев Антон | 2026
"""

import sys
import shutil
import subprocess
import argparse
import platform
from pathlib import Path
from datetime import datetime
from typing import List, Tuple

# Конфигурация
CONFIG = {
    "APP_NAME": "FileSorterPro",
    "APP_VERSION": "1.0.0",
    "ENTRY_POINT": "launchers/gui_app.py",
    "SPEC_FILE": "file_sorter_steampunk.spec",
    "DIST_DIR": "dist",
    "BUILD_DIR": "build",
    "ICON_FILE": "assets/icon.ico",
}


class Colors:
    """Цвета для вывода в консоль."""
    HEADER = "\033[95m"
    OKBLUE = "\033[94m"
    OKCYAN = "\033[96m"
    OKGREEN = "\033[92m"
    WARNING = "\033[93m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"


def print_header(text: str):
    """Выводит заголовок."""
    width = 60
    print(f"\n{Colors.HEADER}{'=' * width}{Colors.ENDC}")
    print(f"{Colors.HEADER}  {text.center(width - 2)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{'=' * width}{Colors.ENDC}")


def print_step(step: str, text: str):
    """Выводит шаг выполнения."""
    print(f"\n{Colors.OKCYAN}[{step}]{Colors.ENDC} {text}")


def print_success(text: str):
    """Выводит успешное выполнение."""
    print(f"{Colors.OKGREEN}✅ {text}{Colors.ENDC}")


def print_error(text: str):
    """Выводит ошибку."""
    print(f"{Colors.FAIL}❌ {text}{Colors.ENDC}")


def print_warning(text: str):
    """Выводит предупреждение."""
    print(f"{Colors.WARNING}⚠️  {text}{Colors.ENDC}")


def print_info(text: str):
    """Выводит информацию."""
    print(f"   {text}")


def run_command(cmd: List[str], capture: bool = True) -> Tuple[int, str, str]:
    """Выполняет команду и возвращает результат."""
    try:
        if capture:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            return result.returncode, result.stdout, result.stderr
        else:
            result = subprocess.run(cmd)
            return result.returncode, "", ""
    except Exception as e:
        return -1, "", str(e)


def check_python_version() -> bool:
    """Проверяет версию Python."""
    print_step("1", "Проверка версии Python")
    
    version = sys.version_info
    print_info(f"Python {version.major}.{version.minor}.{version.micro}")
    print_info(f"Платформа: {platform.system()} {platform.machine()}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print_error(f"Требуется Python 3.10+, установлена {version.major}.{version.minor}")
        return False
    
    print_success(f"Python {version.major}.{version.minor}.{version.micro} OK")
    return True


def check_pyinstaller() -> bool:
    """Проверяет установку PyInstaller."""
    print_step("2", "Проверка PyInstaller")
    
    try:
        import PyInstaller
        print_success(f"PyInstaller {PyInstaller.__version__} установлен")
        return True
    except ImportError:
        print_error("PyInstaller не установлен!")
        print_info("Установка: pip install pyinstaller")
        return False


def check_dependencies() -> bool:
    """Проверяет основные зависимости."""
    print_step("3", "Проверка зависимостей")
    
    required = [
        ("PyQt6", "PyQt6", True),
        ("psutil", "psutil", True),
        ("loguru", "loguru", True),
        ("PIL", "Pillow", True),
        ("xxhash", "xxhash", True),
        ("send2trash", "send2trash", True),
        ("filetype", "filetype", False),
        ("puremagic", "puremagic", False),
    ]
    
    missing = []
    for module_name, package_name, required_flag in required:
        try:
            __import__(module_name)
            print_info(f"✓ {package_name}")
        except ImportError:
            status = "✗" if required_flag else "?"
            print_info(f"{status} {package_name} — {'отсутствует' if required_flag else 'опционально'}")
            if required_flag:
                missing.append(package_name)
    
    if missing:
        print_error(f"Отсутствуют обязательные зависимости: {', '.join(missing)}")
        print_info("Установка: pip install -r requirements.txt")
        return False
    
    print_success("Все обязательные зависимости установлены")
    return True


def check_entry_point() -> bool:
    """Проверяет точку входа."""
    print_step("4", "Проверка точки входа")
    
    entry_path = Path(CONFIG["ENTRY_POINT"])
    if not entry_path.exists():
        print_error(f"Файл {CONFIG['ENTRY_POINT']} не найден!")
        return False
    
    print_success(f"Точка входа: {CONFIG['ENTRY_POINT']}")
    return True


def check_imports() -> bool:
    """Проверяет все импорты проекта."""
    print_step("5", "Проверка импортов")
    
    test_imports = [
        "src",
        "src.version",
        "src.domain.services.categorizer",
        "src.shared.constants.categories",
        "src.bootstrap.container",
    ]
    
    failed = []
    for module in test_imports:
        try:
            __import__(module)
            print_info(f"✓ {module}")
        except ImportError as e:
            print_info(f"✗ {module} — {e}")
            failed.append(module)
    
    # PyQt6 может не быть установлен в Linux среде
    pyqt_errors = [m for m in failed if "PyQt" in str(m)]
    other_errors = [m for m in failed if "PyQt" not in str(m)]
    
    if other_errors:
        print_error(f"Критические ошибки импорта: {len(other_errors)}")
        return False
    
    if pyqt_errors:
        print_warning(f"PyQt6 ошибки (нормально для Linux): {len(pyqt_errors)}")
    
    print_success("Импорты проверены")
    return True


def clean_build() -> bool:
    """Очищает директории сборки."""
    print_step("6", "Очистка директорий сборки")
    
    dirs_to_clean = [CONFIG["DIST_DIR"], CONFIG["BUILD_DIR"]]
    
    for dir_name in dirs_to_clean:
        dir_path = Path(dir_name)
        if dir_path.exists():
            try:
                shutil.rmtree(dir_path)
                print_info(f"Удалено: {dir_name}/")
            except Exception as e:
                print_warning(f"Не удалось удалить {dir_name}: {e}")
    
    # Удаляем spec файлы если есть (кроме нашего)
    for spec in Path(".").glob("*.spec"):
        if spec.name != CONFIG["SPEC_FILE"]:
            try:
                spec.unlink()
                print_info(f"Удалено: {spec}")
            except Exception:
                pass
    
    # Удаляем __pycache__
    for pycache in Path(".").rglob("__pycache__"):
        try:
            shutil.rmtree(pycache)
        except Exception:
            pass
    
    print_success("Очистка завершена")
    return True


def build_exe(onedir: bool = False, debug: bool = False) -> bool:
    """Собирает EXE файл."""
    print_step("7", "Сборка EXE")
    
    # Формируем команду
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", CONFIG["APP_NAME"],
        "--noconfirm",
        "--paths", ".",
    ]

    # Режим сборки
    if onedir:
        cmd.append("--onedir")
        print_info("Режим: onedir (папка)")
    else:
        cmd.append("--onefile")
        print_info("Режим: onefile (один файл)")

    # Окно/консоль
    if not debug:
        cmd.append("--windowed")
        print_info("Окно: windowed (без консоли)")
    else:
        cmd.append("--console")
        print_info("Окно: console (отладка)")

    # Иконка
    if CONFIG["ICON_FILE"] and Path(CONFIG["ICON_FILE"]).exists():
        cmd.extend(["--icon", CONFIG["ICON_FILE"]])
        print_info(f"Иконка: {CONFIG['ICON_FILE']}")

    # Данные и бинарники сторонних детекторов форматов (исправляет FileNotFoundError puremagic/magic_data.json)
    for pkg in ("puremagic", "filetype"):
        try:
            __import__(pkg)
            cmd.extend(["--collect-data", pkg])
            print_info(f"Данные пакета: {pkg}")
        except Exception:
            pass
    try:
        import magic  # noqa: F401
        cmd.extend(["--collect-binaries", "magic"])
        print_info("Бинарники пакета: magic")
    except Exception:
        pass

    # Ресурсы (иконка, гном, паровоз, стили QSS)
    sep = ";" if platform.system() == "Windows" else ":"
    if Path("assets").exists():
        cmd.extend(["--add-data", f"assets{sep}assets"])
        print_info("Ресурсы: assets/")
    qss_file = Path("src/presentation/gui/styles.qss")
    if qss_file.exists():
        cmd.extend(["--add-data", f"{qss_file}{sep}src/presentation/gui"])
        print_info("Стили: styles.qss")

    # Скрытые импорты
    hidden_imports = [
        "PyQt6", "PyQt6.QtCore", "PyQt6.QtGui", "PyQt6.QtWidgets",
        "src", "src.version",
        "src.domain", "src.domain.entities", "src.domain.services",
        "src.application", "src.infrastructure", "src.presentation", "src.shared",
        "src.presentation.gui.widgets.locomotive",
        "src.presentation.gui.views.steampunk_dialog_widgets",
        "src.presentation.gui.views.system_summary_rec_tab",
        "src.presentation.gui.views.window_actions",
        "src.bootstrap.container",
        "psutil", "loguru", "xxhash", "send2trash", "PIL", "PIL.Image",
        "filetype", "puremagic", "exifread", "mutagen", "py7zr",
        "wmi", "pythoncom", "win32com", "GPUtil", "pynvml",
    ]

    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])

    # Исключения (тяжёлые неиспользуемые/опциональные научные пакеты не раздувают ОЗУ/EXE)
    excludes = [
        "tkinter", "matplotlib", "numpy", "pandas", "scipy",
        "pyopencl", "IPython", "jupyter", "pytest", "sphinx", "docutils",
        "xmlrpc", "unittest",
    ]
    
    for exc in excludes:
        cmd.extend(["--exclude-module", exc])
    
    # Точка входа
    cmd.append(CONFIG["ENTRY_POINT"])
    
    print_info(f"\n   Команда: pyinstaller {' '.join(cmd[3:6])}...")
    
    # Запускаем сборку
    start_time = datetime.now()
    
    returncode, stdout, stderr = run_command(cmd, capture=True)
    
    elapsed = datetime.now() - start_time
    
    if returncode != 0:
        print_error("Ошибка сборки!")
        if stderr:
            print_info(f"STDERR: {stderr[-2000:]}")
        return False
    
    print_success(f"Сборка завершена за {elapsed}")
    return True


def verify_exe(onedir: bool = False) -> bool:
    """Проверяет созданный EXE."""
    print_step("8", "Проверка результата")
    
    if onedir:
        exe_path = Path(CONFIG["DIST_DIR"]) / CONFIG["APP_NAME"] / f"{CONFIG['APP_NAME']}.exe"
    else:
        exe_path = Path(CONFIG["DIST_DIR"]) / f"{CONFIG['APP_NAME']}.exe"
    
    if not exe_path.exists():
        # Попробуем найти exe в dist
        exe_files = list(Path(CONFIG["DIST_DIR"]).rglob("*.exe"))
        if exe_files:
            exe_path = exe_files[0]
        else:
            print_error(f"EXE не создан: {exe_path}")
            return False
    
    # Размер файла
    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print_success(f"EXE создан: {exe_path}")
    print_info(f"Размер: {size_mb:.1f} MB")
    
    # Предупреждения о размере
    if size_mb > 100:
        print_warning("Размер файла большой (>100 MB). Возможно, включены лишние зависимости.")
    elif size_mb < 5:
        print_warning("Размер файла слишком маленький (<5 MB). Возможно, что-то не включено.")
    elif size_mb < 30:
        print_info("Размер оптимален для onefile")
    
    return True


def run_tests() -> bool:
    """Запускает тесты."""
    print_step("T", "Запуск тестов")
    
    cmd = [sys.executable, "-m", "pytest", "tests/unit", "-v", "--tb=short"]
    returncode, stdout, stderr = run_command(cmd)
    
    if returncode != 0:
        print_warning("Некоторые тесты не прошли")
        return False
    
    print_success("Все тесты прошли")
    return True


def print_final_info(onedir: bool = False):
    """Выводит финальную информацию."""
    print_header("СБОРКА ЗАВЕРШЕНА")
    
    exe_name = f"{CONFIG['APP_NAME']}.exe"
    if onedir:
        exe_path = f"dist/{CONFIG['APP_NAME']}/{exe_name}"
    else:
        exe_path = f"dist/{exe_name}"
    
    print(f"""
   {Colors.OKGREEN}📁 Готовый файл:{Colors.ENDC} {exe_path}
   
   {Colors.OKCYAN}🚀 Запуск:{Colors.ENDC}
      - Двойной клик на файле
      - Или из командной строки: {exe_path}
   
   {Colors.OKBLUE}📦 Распространение:{Colors.ENDC}
      - Файл полностью автономный
      - Не требует установки Python
      - Работает на Windows 10/11
   
   {Colors.WARNING}⚠️  Примечания:{Colors.ENDC}
      - Первый запуск может занять 3-10 секунд
      - Антивирус может потребовать подтверждение
      - Рекомендуется подписать файл кодовой подписью
    """)


def main():
    """Главная функция."""
    parser = argparse.ArgumentParser(
        description=f"Сборка {CONFIG['APP_NAME']} в EXE",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python build_exe.py              # Обычная сборка
  python build_exe.py --clean      # Очистка + сборка
  python build_exe.py --onedir     # Сборка в папку
  python build_exe.py --debug      # Debug режим
  python build_exe.py --all        # Полная проверка + сборка
        """
    )
    parser.add_argument(
        "--clean", 
        action="store_true",
        help="Очистить директории перед сборкой"
    )
    parser.add_argument(
        "--onedir",
        action="store_true",
        help="Собрать в папку (вместо одного файла)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Режим отладки (с консолью)"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Полная проверка + тесты + сборка"
    )
    parser.add_argument(
        "--no-check",
        action="store_true",
        help="Пропустить проверки"
    )
    
    args = parser.parse_args()
    
    print_header(f"{CONFIG['APP_NAME']} — СБОРКА EXE")
    print_info(f"Версия: {CONFIG['APP_VERSION']}")
    print_info(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Проверки
    if not args.no_check:
        checks = [
            ("Python версия", check_python_version),
            ("PyInstaller", check_pyinstaller),
            ("Зависимости", check_dependencies),
            ("Точка входа", check_entry_point),
            ("Импорты", check_imports),
        ]
        
        for name, check_func in checks:
            if not check_func():
                print_error(f"Проверка '{name}' не пройдена!")
                sys.exit(1)
    
    # Тесты
    if args.all:
        run_tests()
    
    # Очистка
    if args.clean or args.all:
        clean_build()
    
    # Сборка
    if not build_exe(onedir=args.onedir, debug=args.debug):
        print_error("Сборка не удалась!")
        sys.exit(1)
    
    # Проверка результата
    if not verify_exe(onedir=args.onedir):
        print_error("Результат не верифицирован!")
        sys.exit(1)
    
    # Финальная информация
    print_final_info(onedir=args.onedir)


if __name__ == "__main__":
    main()
