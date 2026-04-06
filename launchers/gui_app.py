#!/usr/bin/env python3
import sys
import signal
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent

if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# ── Настройка логирования ДО всего остального ──
from src.infrastructure.logging import setup_logging
setup_logging()

from PyQt6.QtWidgets import QApplication, QStyleFactory
from PyQt6.QtGui import QPalette, QColor

from src.bootstrap.container import DIContainer
from src.infrastructure.config.app_settings import app_settings
from src.presentation.gui.integrated_window import IntegratedSorterWindow
from src.infrastructure.services.file_sorting_service import FileSortingService
from src.infrastructure.hardware.hardware_info_service import HardwareInfoService
from src.infrastructure.services.time_service import TimeService

from loguru import logger

def main():
    logger.info("Запуск FileSorterPro")

    # Обработка KeyboardInterrupt (Ctrl+C в консоли)
    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))

    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))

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

    qss_path = root_dir / "src" / "presentation" / "gui" / "styles.qss"
    if qss_path.exists():
        try:
            with open(qss_path, "r", encoding="utf-8") as f:
                app.setStyleSheet(f.read())
            logger.info("Стили загружены из styles.qss")
        except (OSError, UnicodeDecodeError) as e:
            logger.warning(f"Не удалось загрузить стили: {e}")
    else:
        logger.warning("Файл styles.qss не найден, используются стили по умолчанию")

    settings = app_settings.get_all()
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
    exit_code = app.exec()
    logger.info(f"Приложение завершено с кодом {exit_code}")
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
