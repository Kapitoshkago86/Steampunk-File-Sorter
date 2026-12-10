#!/usr/bin/env python3
import sys
import signal
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent
resource_dir = Path(getattr(sys, "_MEIPASS", root_dir))

if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# ── Настройка логирования по параметрам из app_settings ──
from src.infrastructure.config.app_settings import app_settings
from src.infrastructure.logging import setup_logging
_init_settings = app_settings.get_all()
setup_logging(
    level="DEBUG" if _init_settings.get("enable_detailed_logging", True) else "INFO",
    rotation_mb=max(1, int(_init_settings.get("log_max_size_mb", 10) or 10)),
    retention_days=max(1, int(_init_settings.get("log_retention_days", 30) or 30)),
)

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QStyleFactory
from PyQt6.QtGui import QPalette, QColor, QIcon

from src.bootstrap.container import DIContainer
from src.presentation.gui.integrated_window import IntegratedSorterWindow
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.time_service import TimeService

from loguru import logger

def main():
    logger.info("Запуск FileSorterPro")

    app = QApplication(sys.argv)
    # Мягкая обработка KeyboardInterrupt (Ctrl+C в консоли) через цикл событий Qt
    signal.signal(signal.SIGINT, lambda _s, _f: QTimer.singleShot(0, app.quit))
    app.setStyle(QStyleFactory.create("Fusion"))

    icon_path = resource_dir / "assets" / "icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,          QColor("#150c04"))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor("#e0c870"))
    pal.setColor(QPalette.ColorRole.Base,            QColor("#0d0804"))
    pal.setColor(QPalette.ColorRole.AlternateBase,   QColor("#1e1006"))
    pal.setColor(QPalette.ColorRole.Text,            QColor("#d4b860"))
    pal.setColor(QPalette.ColorRole.Button,          QColor("#2a1408"))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor("#d4b860"))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor("#6a4010"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#f5e040"))
    app.setPalette(pal)

    qss_path = resource_dir / "src" / "presentation" / "gui" / "styles.qss"
    if qss_path.exists():
        try:
            with open(qss_path, "r", encoding="utf-8") as f:
                app.setStyleSheet(f.read())
            logger.info("Стили загружены из styles.qss")
        except (OSError, UnicodeDecodeError) as e:
            logger.warning(f"Не удалось загрузить стили: {e}")
    else:
        logger.warning("Файл styles.qss не найден, используются стили по умолчанию")

    settings = dict(_init_settings)
    container = DIContainer(settings=settings)

    # Создаём сервисы для IntegratedSorterWindow
    sorting_service = FileSortingService(container.sorting_orchestrator)
    hardware_service = HardwareInfoService()
    time_service = TimeService()

    window = IntegratedSorterWindow(
        sorting_service=sorting_service,
        hardware_service=hardware_service,
        time_service=time_service,
        settings=settings
    )

    window.show()
    logger.info("Окно отображено, запуск цикла событий")
    smoke_mode = "--smoke-test" in sys.argv
    if smoke_mode:
        QTimer.singleShot(500, app.quit)
    try:
        exit_code = app.exec()
    finally:
        for label, action in (
            ("time_service", time_service.cleanup),
            ("hardware_service", hardware_service.cleanup),
            ("sorting_service", sorting_service.cleanup),
            ("scan_cache_manager", container.scan_cache_manager.close_all),
        ):
            try:
                action()
            except Exception as exc:
                logger.warning(f"Ошибка при очистке {label}: {exc}")
        dup_rem = getattr(container, "_cache", {}).get("duplicate_remover")
        if dup_rem is not None and hasattr(dup_rem, "cleanup"):
            try:
                dup_rem.cleanup()
            except Exception as exc:
                logger.warning(f"Ошибка при очистке duplicate_remover: {exc}")
    logger.info(f"Приложение завершено с кодом {exit_code}")
    return exit_code


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    try:
        sys.exit(main())
    except Exception as exc:
        logger.exception("Критическая ошибка запуска FileSorterPro")
        sys.stderr.write(f"FATAL: {exc}\n")
        sys.exit(1)
