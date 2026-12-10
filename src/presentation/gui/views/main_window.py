# -*- coding: utf-8 -*-
"""
Модуль: main_window.py
Слой: presentation.gui.views
Назначение: Базовый класс AnalyticalEngine с дизайном и панелями. Наследник QMainWindow.
Содержит всю статическую разметку, таймеры и базовые методы обновления.
Зависимости: PyQt6, presentation.gui.theme, presentation.gui.panels
"""
import shutil
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QGuiApplication
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFileDialog, QSizePolicy, QScrollArea, QSplitter,
)
from loguru import logger
from src.presentation.gui.theme import C
from src.presentation.gui.panels.left_panel import LeftPanel
from src.presentation.gui.panels.interactive_header_panel import InteractiveHeaderPanel
from src.presentation.gui.panels.smoke_row_panel import SmokeRowPanel
from src.presentation.gui.panels.center_panel import CenterPanel
from src.presentation.gui.panels.right_panel import RightPanel
from src.presentation.gui.panels.bottom_bar import BottomBar


class AnalyticalEngine(QMainWindow):
    """Каркас главного окна «Механический Сортировщик Файлов»."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("«Механический Сортировщик Файлов»")
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else None
        min_w = min(1080, max(900, geo.width() - 40)) if geo else 1080
        min_h = min(720, max(560, geo.height() - 40)) if geo else 720
        self.setMinimumSize(min_w, min_h)
        self.resize(1520, 1000)
        self._src_path = ""
        self._dest_path = ""
        self._stats: dict = {}
        self._total_files = 0
        self._total_size = 0
        self._build_ui()
        self._build_timers()
        QTimer.singleShot(100, lambda: self._log("Аналитическая Машина инициализирована. Котёл под давлением.", "DONE"))
        QTimer.singleShot(100, lambda: self._log("Выберите исходную папку и нажмите СКАНИРОВАТЬ.", "INFO"))

    def _build_ui(self):
        app = QApplication.instance()
        if app is not None and not app.styleSheet():
            qss_path = Path(__file__).resolve().parent.parent / "styles.qss"
            if qss_path.exists():
                try:
                    app.setStyleSheet(qss_path.read_text(encoding="utf-8"))
                except Exception as e:
                    logger.debug(f"Не удалось загрузить styles.qss: {e}")

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header (фиксированная высота)
        self.header = InteractiveHeaderPanel()
        self.header.setFixedHeight(92)
        root.addWidget(self.header)

        # Smoke row (фиксированная высота)
        self.smoke_row = SmokeRowPanel()
        self.smoke_row.setFixedHeight(44)
        root.addWidget(self.smoke_row)

        # Основная область с панелями
        body = QWidget()
        body_lo = QHBoxLayout(body)
        body_lo.setContentsMargins(6, 0, 6, 0)
        body_lo.setSpacing(6)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Левая панель
        self.left_panel = LeftPanel()
        self.left_panel.setMinimumWidth(265)
        self.left_panel.setMaximumWidth(360)
        splitter.addWidget(self.left_panel)

        # Центральная панель (растягивается)
        self.center_panel = CenterPanel()
        self.center_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        splitter.addWidget(self.center_panel)

        # Правая панель
        self.right_panel = RightPanel()
        self.right_panel.setMinimumWidth(250)
        self.right_panel.setMaximumWidth(340)
        splitter.addWidget(self.right_panel)

        # Stretch factors для правильного распределения
        splitter.setStretchFactor(0, 2)  # Left
        splitter.setStretchFactor(1, 6)  # Center (основная)
        splitter.setStretchFactor(2, 2)  # Right
        splitter.setSizes([285, 790, 290])

        body_lo.addWidget(splitter, 1)

        # Scroll area для основной области
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(body)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        scroll_area.setMinimumHeight(400)
        root.addWidget(scroll_area, 1)

        # Bottom bar (фиксированная высота)
        self.bottom_bar = BottomBar()
        self.bottom_bar.setFixedHeight(100)
        root.addWidget(self.bottom_bar)

        # Подключения
        self.left_panel.source_browse.connect(self._choose_source)
        self.left_panel.source_clear.connect(self._clear_source)
        self.left_panel.dest_browse.connect(self._choose_dest)

    def _build_timers(self):
        self._lamp_on = True

    def _blink_lamp(self):
        pass

    def _log(self, text: str, level="INFO"):
        self.center_panel.log(text, level)

    def _set_progress(self, key: str, pct: int):
        self.center_panel.set_progress(key, pct)

    def _set_stat(self, key: str, text: str):
        self.center_panel.set_stat(key, text)

    def _set_overall(self, pct: int):
        self.bottom_bar.set_overall_progress(pct)
        self.left_panel.set_overall_progress(pct)

    def _update_disk_info(self):
        try:
            path = self._src_path or "/"
            usage = shutil.disk_usage(path)
            total = usage.total / 1024**3
            used = usage.used / 1024**3
            free = usage.free / 1024**3
            pct = int(usage.used / usage.total * 100)
            disk_data = {
                'drive': path, 'label': "Основной", 'type': "HDD",
                'total_gb': round(total, 1), 'used_gb': round(used, 1),
                'free_gb': round(free, 1), 'used_percent': pct, 'is_system': True
            }
            self.right_panel.update_disk_info([disk_data])
        except Exception as e:
            logger.debug(f"Disk info update error: {e}")

    def _generate_advice(self, total, free, pct):
        if pct > 90:
            return "⚠ КРИТИЧНО: диск заполнен на >90%! Немедленно запустите сортировку."
        if pct > 75:
            return "⚡ ВНИМАНИЕ: диск заполнен на 75%. Рекомендована дедупликация."
        if free < 5:
            return "⚠ Осталось <5 ГБ. Пора чистить хранилище."
        return f"✓ Диск в норме. Свободно {free:.1f} ГБ из {total:.1f} ГБ."

    def _choose_source(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите исходную папку", "", QFileDialog.Option.ShowDirsOnly)
        if path:
            self._src_path = path
            self.left_panel.set_src_path(path)
            self._log(f"Источник установлен: {path}", "INFO")
            QTimer.singleShot(100, self._update_disk_info)

    def _clear_source(self):
        self._src_path = ""
        self.left_panel.set_src_path("")
        self._log("Источник очищен", "INFO")

    def _choose_dest(self):
        start_dir = self._dest_path or self._src_path or ""
        path = QFileDialog.getExistingDirectory(
            self, "Выберите папку назначения", start_dir, QFileDialog.Option.ShowDirsOnly
        )
        if path:
            self._dest_path = path
            self.left_panel.set_dest_path(path)
            self._log(f"Назначение: {path}", "INFO")

    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#2a1408"))
        g.setColorAt(0.3, QColor("#1e0e04"))
        g.setColorAt(0.7, QColor("#150c04"))
        g.setColorAt(1, QColor("#0d0804"))
        p.fillRect(0, 0, w, h, QBrush(g))
        hg = QLinearGradient(0, 0, 0, 95)
        hg.setColorAt(0, QColor("#4a2210"))
        hg.setColorAt(0.4, QColor("#3a1a08"))
        hg.setColorAt(0.7, QColor("#281408"))
        hg.setColorAt(1, QColor("#1a0c04"))
        p.fillRect(0, 0, w, 95, QBrush(hg))
        ag = QLinearGradient(0, 0, w, 0)
        ag.setColorAt(0, QColor(0, 0, 0, 0))
        ag.setColorAt(.15, C.BR_MID)
        ag.setColorAt(.5, C.BR_GLOW)
        ag.setColorAt(.85, C.BR_MID)
        ag.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(QPen(QBrush(ag), 2))
        p.drawLine(0, 93, w, 93)
        p.setPen(QPen(C.BR_SHADOW, 4))
        p.drawLine(0, 95, w, 95)
        bg2 = QLinearGradient(0, h - 50, 0, h)
        bg2.setColorAt(0, QColor("#1e1006"))
        bg2.setColorAt(1, QColor("#2a1608"))
        p.fillRect(0, h - 50, w, 50, QBrush(bg2))
        p.setPen(QPen(C.BR_SHADOW, 2))
        p.drawLine(0, h - 50, w, h - 50)
        p.end()
