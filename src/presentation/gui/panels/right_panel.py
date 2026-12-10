# -*- coding: utf-8 -*-
"""
Модуль: right_panel.py
Слой: presentation.gui.panels
Назначение: Правая панель главного окна. Отображает распределение категорий,
информацию о дисках системы, советы оптимизатора.
REDESIGN v2.0 — Полный стимпанк оверхол: заклёпки, латунные рамки, медные трубы.
"""
import logging
from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy,
    QFrame, QScrollArea
)
from PyQt6.QtGui import (
    QPainter, QBrush, QColor, QPen, QLinearGradient, QRadialGradient,
    QPainterPath
)
from src.presentation.gui.theme import C
from src.presentation.gui.widgets.gear_widget import GearWidget
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.category_row import CategoryRow
from src.presentation.gui.widgets.disk_info_widget import DiskInfoWidget, DiskData
from src.presentation.gui.widgets.optimizer_tips_text_widget import OptimizerTipsTextWidget
from src.presentation.gui.widgets.steampunk_chrome import (
    BrassPanelFrame,
    ChassisBackgroundCache,
    CopperPipeDivider as _CopperPipeDivider,
    RivetedSectionHeader as _RivetedSectionHeader,
    draw_brass_rivet,
)
from src.shared.constants.categories import CATEGORIES

logger = logging.getLogger(__name__)

STEAMPUNK_CATEGORY_LABELS = {
    "Фото и Видео": "Дагеротипы и Кино",
    "Документы": "Манускрипты",
    "Аудио и Музыка": "Фонограф",
    "Архивы": "Сундуки",
    "Программы": "Механизмы",
    "Код": "Чертежи",
    "Прочее": "Разная кладь",
}


# ─────────────────────────────────────────────────────────────────────────────
#  Заголовок правой панели
# ─────────────────────────────────────────────────────────────────────────────

class _RightPanelHeader(QWidget):
    """Эпичный заголовок правой панели с шестернями, заклёпками и трубами."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("rpHeader")
        self.setFixedHeight(36)
        self._angle = 0.0
        self._animations_enabled = True
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        lo = QHBoxLayout(self)
        lo.setContentsMargins(10, 4, 10, 4)
        lo.setSpacing(6)

        # Левые шестерни
        self._g1 = GearWidget(22, 8, 0.0, False, C.BR_MID, C.BR_DARK)
        self._g2 = GearWidget(16, 6, 0.0, True, C.CU_MID, C.BR_DARK)
        lo.addWidget(self._g1)
        lo.addWidget(self._g2)

        # Разделитель
        sep = QLabel("║")
        sep.setStyleSheet("color:#5a3a10; font-size:13px; background:transparent;")
        lo.addWidget(sep)

        # Заголовочный текст
        title_box = QWidget()
        title_box.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        tbl = QVBoxLayout(title_box)
        tbl.setContentsMargins(0, 0, 0, 0)
        tbl.setSpacing(0)

        t1 = QLabel("⚙  АНАЛИТИЧЕСКИЙ РЕГИСТР")
        t1.setStyleSheet(
            "font-family:Georgia; font-size:9px; font-weight:bold; "
            "color:#e8c848; letter-spacing:2px; background:transparent;"
        )
        t2 = QLabel("ИНСПЕКТОР ПАРОВОЙ МАШИНЫ")
        t2.setStyleSheet(
            "font-family:'Courier New'; font-size:7px; "
            "color:#9a7030; letter-spacing:3px; background:transparent;"
        )
        tbl.addWidget(t1)
        tbl.addWidget(t2)
        lo.addWidget(title_box)
        lo.addStretch()

        # Правые шестерни
        self._g3 = GearWidget(13, 5, 0.0, False, C.CU_LIGHT, C.BG_DARK)
        lo.addWidget(self._g3)

    def showEvent(self, event):
        super().showEvent(event)
        if self._animations_enabled and not self._timer.isActive():
            self._timer.start(120)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if self._animations_enabled:
            if self.isVisible() and not self._timer.isActive():
                self._timer.start(120)
        else:
            if self._timer.isActive():
                self._timer.stop()
        for gear in (self._g1, self._g2, self._g3):
            if hasattr(gear, "set_paused"):
                gear.set_paused(not self._animations_enabled)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self):
        self._angle = (self._angle + 3.0) % 360.0
        # Передаём угол вращения напрямую в GearWidget.set_angle
        self._g1.set_angle(self._angle)
        self._g2.set_angle(-self._angle * 1.44)
        self._g3.set_angle(self._angle * 0.9)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон заголовка
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#2e1a06"))
        bg.setColorAt(0.5, QColor("#241408"))
        bg.setColorAt(1, QColor("#1a0e04"))
        p.fillRect(0, 0, w, h, QBrush(bg))

        # Боковые паровые трубки
        for px in [4, w - 4]:
            pipe_g = QLinearGradient(px - 2, 0, px + 2, 0)
            pipe_g.setColorAt(0, QColor("#3a2008"))
            pipe_g.setColorAt(0.5, QColor("#c87030"))
            pipe_g.setColorAt(1, QColor("#3a2008"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(pipe_g))
            p.drawRect(QRectF(px - 2, 4, 4, h - 8))

        # Нижняя граница с заклёпками
        border_g = QLinearGradient(0, h - 3, 0, h)
        border_g.setColorAt(0, C.BR_BASE)
        border_g.setColorAt(1, C.BR_DARK)
        p.setBrush(QBrush(border_g))
        p.drawRect(0, h - 3, w, 3)

        # Заклёпки по нижней границе
        p.setPen(Qt.PenStyle.NoPen)
        rivet_y = h - 1.5
        for i in range(6):
            rx = 20 + i * (w - 40) / 5
            rg = QRadialGradient(QPointF(rx - 0.8, rivet_y - 0.8), 3)
            rg.setColorAt(0, QColor("#f0d060"))
            rg.setColorAt(1, QColor("#5a3808"))
            p.setBrush(QBrush(rg))
            p.drawEllipse(QPointF(rx, rivet_y), 3, 3)

        # Угловые болты
        for cx, cy in [(10, h // 2), (w - 10, h // 2)]:
            draw_brass_rivet(p, cx, cy, 5)

        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  Главная правая панель
# ─────────────────────────────────────────────────────────────────────────────

class RightPanel(QWidget):
    """Правая панель с категориями, информацией о дисках, советами.
    REDESIGN v2.0 — Полный стимпанк оверхол.
    """
    refresh_clicked = pyqtSignal()
    summary_clicked = pyqtSignal()
    disk_clicked = pyqtSignal(str)
    category_clicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("rightPanel")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumWidth(250)
        self.setMaximumWidth(340)
        self._bg_cache = ChassisBackgroundCache()
        self._setup_ui()

    # ──────────────────────────────────────────────────────────────────────
    #  Построение интерфейса
    # ──────────────────────────────────────────────────────────────────────

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── Заголовок ────────────────────────────────────────────────────
        self._header = _RightPanelHeader(self)
        outer.addWidget(self._header)

        # ── Область прокрутки ────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(self._scroll_style())
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setObjectName("rpContent")
        cl = QVBoxLayout(content)
        cl.setContentsMargins(8, 4, 8, 5)
        cl.setSpacing(0)

        # ── 1. Распределение категорий ───────────────────────────────────
        cl.addWidget(_RivetedSectionHeader(
            "ОПИСЬ ОТСЕКОВ", "⊛", C.TXT_GOLD
        ))
        cl.addSpacing(2)
        self.categories_box = self._build_categories_widget()
        cl.addWidget(self.categories_box)
        cl.addSpacing(2)

        cl.addWidget(_CopperPipeDivider())
        cl.addSpacing(2)

        # ── 2. Диски системы ─────────────────────────────────────────────
        cl.addWidget(_RivetedSectionHeader(
            "БУНКЕРЫ ХРАНЕНИЯ", "◈", C.CU_LIGHT
        ))
        cl.addSpacing(2)
        self.disk_info_widget = DiskInfoWidget()
        self.disk_info_widget.disk_clicked.connect(self.disk_clicked.emit)
        cl.addWidget(self.disk_info_widget)
        cl.addSpacing(2)

        cl.addWidget(_CopperPipeDivider())
        cl.addSpacing(2)

        # ── 3. Советы оптимизатора ───────────────────────────────────────
        cl.addWidget(_RivetedSectionHeader(
            "ЗАМЕТКИ ИНЖЕНЕРА", "◈", C.LED_AMBER
        ))
        cl.addSpacing(2)
        tips_frame = BrassPanelFrame()
        tfl = QVBoxLayout(tips_frame)
        tfl.setContentsMargins(5, 4, 5, 4)
        self.optimizer_tips = OptimizerTipsTextWidget()
        tfl.addWidget(self.optimizer_tips)
        cl.addWidget(tips_frame)
        cl.addSpacing(2)

        cl.addWidget(_CopperPipeDivider())
        cl.addSpacing(3)

        # ── 4. Кнопка обновления и сводка ────────────────────────────────
        self.refresh_button = SteamButton(
            "СНЯТЬ ПОКАЗАНИЯ", SteamButton.DARK, "↻", min_h=27
        )
        self.refresh_button.setToolTip("Снять свежие показания с бункеров и котла (F5)")
        self.refresh_button.clicked.connect(self.refresh_clicked.emit)
        cl.addWidget(self.refresh_button)
        cl.addSpacing(3)

        self.summary_button = SteamButton(
            "ПАСПОРТ МАШИНЫ", SteamButton.BRASS, "📊", min_h=28
        )
        self.summary_button.setToolTip("Открыть Паспорт машины (CPU, RAM, бункеры и GPU)")
        self.summary_button.clicked.connect(self.summary_clicked.emit)
        cl.addWidget(self.summary_button)

        cl.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _build_categories_widget(self) -> QWidget:
        """Создаёт контейнер строк категорий с фоновым виджетом."""
        wrapper = _CategoriesFrame()
        wl = QVBoxLayout(wrapper)
        wl.setContentsMargins(4, 3, 4, 3)
        wl.setSpacing(1)

        self.category_rows = {}
        for name, info in CATEGORIES.items():
            row = CategoryRow(name, info, display_name=STEAMPUNK_CATEGORY_LABELS.get(name, name))
            row.clicked.connect(self.category_clicked.emit)
            self.category_rows[name] = row
            wl.addWidget(row)

        return wrapper

    # ──────────────────────────────────────────────────────────────────────
    #  Стили
    # ──────────────────────────────────────────────────────────────────────

    @staticmethod
    def _scroll_style() -> str:
        return """
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QWidget#rpContent { background: transparent; }

QScrollBar:vertical {
    background: #0d0804;
    width: 10px;
    border: none;
    border-left: 1px solid #2a1a06;
}
QScrollBar::handle:vertical {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #3a2008, stop:0.5 #7a5010, stop:1 #3a2008);
    border-radius: 4px;
    min-height: 30px;
    margin: 2px;
}
QScrollBar::handle:vertical:hover {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #4a2a10, stop:0.5 #c89020, stop:1 #4a2a10);
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical { background: transparent; }
"""

    # ──────────────────────────────────────────────────────────────────────
    #  Отрисовка панели
    # ──────────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        self._bg_cache.draw(self, p, left_pipe=True)
        p.end()

    # ──────────────────────────────────────────────────────────────────────
    #  Публичный API (без изменений)
    # ──────────────────────────────────────────────────────────────────────

    def update_disk_info(self, disks: list):
        if not disks:
            self.disk_info_widget.clear_disks()
            return
        disk_data_list = []
        for d in disks:
            disk_data_list.append(DiskData(
                drive=d.get('drive', '?:'),
                label=d.get('label', ''),
                type=d.get('type', 'Неизвестно'),
                total_gb=d.get('total_gb', 0),
                used_gb=d.get('used_gb', 0),
                free_gb=d.get('free_gb', 0),
                used_percent=d.get('used_percent', 0),
                is_system=d.get('is_system', False)
            ))
        self.disk_info_widget.set_disks(disk_data_list)

    def set_animations_enabled(self, enabled: bool) -> None:
        if hasattr(self, "_header") and hasattr(self._header, "set_animations_enabled"):
            self._header.set_animations_enabled(enabled)

    def set_folder_path(self, path: str):
        pass

    def set_folder_size(self, size_str: str):
        pass

    def update_category(self, name: str, count: int, max_count: int, size_b: int):
        if name in self.category_rows:
            self.category_rows[name].update_data(count, max_count, size_b)

    def update_category_from_stats(self, stats):
        """Обновить все категории из статистики."""
        self.reset_categories()
        if not stats or not isinstance(stats, dict):
            return
        items = [
            (k, v[0], v[1])
            for k, v in stats.items()
            if isinstance(v, (list, tuple)) and len(v) >= 2
        ]
        if not items:
            return
        max_count = max((it[1] for it in items), default=1) or 1
        updated = 0
        for name, count, size in items:
            self.update_category(name, count, max_count, size)
            updated += 1
        logger.debug(f"Updated {updated} categories from stats")

    def reset_categories(self):
        for row in self.category_rows.values():
            row.update_data(0, 1, 0)


# ─────────────────────────────────────────────────────────────────────────────
#  Фон контейнера категорий
# ─────────────────────────────────────────────────────────────────────────────

class _CategoriesFrame(QWidget):
    """Фоновая рамка контейнера категорий с внутренними клёпками."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Фон
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, QColor("#140c04"))
        bg.setColorAt(0.5, QColor("#0f0802"))
        bg.setColorAt(1, QColor("#140c04"))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 5, 5)
        p.fillPath(path, QBrush(bg))

        # Рамка
        border_g = QLinearGradient(0, 0, 0, h)
        border_g.setColorAt(0, QColor("#4a2e08"))
        border_g.setColorAt(0.5, QColor("#7a5010"))
        border_g.setColorAt(1, QColor("#3a2008"))
        p.setPen(QPen(QBrush(border_g), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        # Угловые болты
        for (cx, cy) in [(7, 7), (w - 7, 7), (7, h - 7), (w - 7, h - 7)]:
            draw_brass_rivet(p, cx, cy, 3.5)

        p.end()
