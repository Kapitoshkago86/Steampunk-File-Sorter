"""
Модуль: system_card.py
Слой: presentation.gui.widgets
Назначение: Информационная карточка с заголовком, сворачиваемым содержимым,
           индикатором и контекстным меню. Используется для отображения системной информации
           (ОС, CPU, RAM, GPU, диски, опции). Поддерживает клик, копирование, обновление.
Зависимости: PyQt6, theme, bar_gauge
"""

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPoint
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QPainterPath, QAction, QGuiApplication, QFont
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QMenu, QApplication

from src.presentation.gui.theme import C
from .bar_gauge import BarGauge

class SystemCard(QWidget):
    """Информационная панель с эффектом меди и заклепками. Кликабельна, с контекстным меню и сворачиванием."""

    clicked = pyqtSignal(str)          # клик по заголовку (открыть детали)
    copy_requested = pyqtSignal(str)    # копировать информацию о карточке
    refresh_requested = pyqtSignal(str) # обновить данные карточки
    details_requested = pyqtSignal(str) # показать подробности (дублирует clicked, но оставлено для совместимости)

    def __init__(self, title: str, indicator: QColor = None, parent=None):
        super().__init__(parent)
        self._title = title.strip('⚙ ').strip()
        self._ind_color = indicator or C.BRASS
        self._collapsed = True  # по умолчанию свёрнуто
        self._summary_text = "—"  # краткая информация для свёрнутого состояния

        self.setCursor(Qt.CursorShape.PointingHandCursor)  # курсор-рука
        self.setToolTip("Кликните для подробной информации; стрелка — свернуть/развернуть")

        # Основной layout
        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        # Заголовок (всегда видим)
        self._header = QWidget()
        self._header.setFixedHeight(34)
        self._header.setCursor(Qt.CursorShape.PointingHandCursor)  # для клика
        self._header.mousePressEvent = self._header_mouse_press  # переопределяем обработку мыши
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(12, 0, 12, 0)
        hl.setSpacing(10)

        # Индикатор (цветная точка)
        self._dot = QLabel("●")
        self._dot.setStyleSheet(f"color:{indicator.name() if indicator else '#d4a017'}; font-size:12px; background:transparent;")
        hl.addWidget(self._dot)

        # Заголовок карточки (текст)
        self._title_label = QLabel(title.upper())
        self._title_label.setObjectName("cardTitle")
        hl.addWidget(self._title_label, 1)

        # Краткая информация (будет отображаться справа в свёрнутом состоянии)
        self._summary_label = QLabel(self._summary_text)
        self._summary_label.setObjectName("cardSummary")
        self._summary_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._summary_label.setStyleSheet("font-family:'Courier New'; font-size:11px; color:#d4b060;")
        hl.addWidget(self._summary_label)

        # Кнопка-стрелка для сворачивания/разворачивания (справа, жирная, медная)
        self._collapse_btn = QLabel("↗")
        self._collapse_btn.setFixedWidth(24)
        self._collapse_btn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._collapse_btn.setStyleSheet(f"color:{C.BR_BASE.name()}; font-size:18px; font-weight:bold; background:transparent;")
        self._collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._collapse_btn.mousePressEvent = self._collapse_btn_pressed
        self._collapse_btn.setToolTip("Свернуть/развернуть")
        hl.addWidget(self._collapse_btn)

        vl.addWidget(self._header)

        # Тело (стеклянная подложка) – видимо только когда развёрнуто
        self._body = QWidget()
        self._body.setObjectName("cardBody")
        self._bl = QVBoxLayout(self._body)
        self._bl.setContentsMargins(15, 10, 15, 15)
        self._bl.setSpacing(2)
        vl.addWidget(self._body)

        self._update_collapse_state()

    def _header_mouse_press(self, event):
        """Обрабатывает клик по заголовку (открытие деталей)."""
        if event.button() == Qt.MouseButton.LeftButton:
            # Проверяем, не попали ли мы на кнопку сворачивания
            pos = event.pos()
            # Если клик в области стрелки (справа), игнорируем
            if pos.x() > self._header.width() - 40:
                return
            self.clicked.emit(self._title)
        super().mousePressEvent(event)

    def _collapse_btn_pressed(self, event):
        """Обрабатывает клик по стрелке (сворачивание/разворачивание)."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_collapse()
        event.accept()

    def _toggle_collapse(self):
        """Переключает состояние свёрнуто/развёрнуто."""
        self._collapsed = not self._collapsed
        self._update_collapse_state()

    def _update_collapse_state(self):
        """Обновляет видимость тела и текст стрелки (стрелка не меняется, но можно менять символ)."""
        self._body.setVisible(not self._collapsed)
        self._summary_label.setVisible(self._collapsed)
        # Можно менять символ стрелки для индикации состояния (опционально)
        # self._collapse_btn.setText("▼" if not self._collapsed else "▶")

    def set_summary(self, text: str):
        """Устанавливает краткую информацию для отображения в свёрнутом состоянии."""
        self._summary_text = text
        self._summary_label.setText(text)

    def contextMenuEvent(self, event):
        """Показывает контекстное меню при правом клике."""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1e1006;
                border: 1px solid #6a4808;
                color: #d8c090;
                font-family: Georgia;
            }
            QMenu::item {
                padding: 5px 20px;
            }
            QMenu::item:selected {
                background-color: #3a2808;
            }
        """)

        copy_action = QAction("📋 Копировать информацию", self)
        copy_action.triggered.connect(lambda: self.copy_requested.emit(self._title))
        menu.addAction(copy_action)

        refresh_action = QAction("🔄 Обновить", self)
        refresh_action.triggered.connect(lambda: self.refresh_requested.emit(self._title))
        menu.addAction(refresh_action)

        details_action = QAction("🔍 Подробнее", self)
        details_action.triggered.connect(lambda: self.details_requested.emit(self._title))
        menu.addAction(details_action)

        menu.exec(event.globalPos())

    def clear_content(self):
        """Удаляет все виджеты из тела карточки, оставляя заголовок."""
        while self._bl.count():
            item = self._bl.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def add_row(self, key: str, val: str, style="normal") -> QLabel:
        rw = QWidget()
        rl = QHBoxLayout(rw)
        rl.setContentsMargins(0, 3, 0, 3)
        kl = QLabel(key)
        kl.setObjectName("cardKey")
        kl.setFixedWidth(120)
        vl_ = QLabel(val)
        vl_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        obj = {
            "lit": "cardValLit",
            "green": "cardValGreen",
            "dim": "cardValDim",
        }.get(style, "cardVal")
        vl_.setObjectName(obj)
        rl.addWidget(kl)
        rl.addWidget(vl_, 1)
        self._bl.addWidget(rw)
        return vl_

    def add_bar(self, key: str, val: float, lbl_l="", lbl_r="", color="green") -> BarGauge:
        rw = QWidget()
        rl = QHBoxLayout(rw)
        rl.setContentsMargins(0, 5, 0, 5)
        kl = QLabel(key)
        kl.setObjectName("cardKey")
        kl.setFixedWidth(120)
        g = BarGauge(val, 100, lbl_l, lbl_r, color)
        rl.addWidget(kl)
        rl.addWidget(g, 1)
        self._bl.addWidget(rw)
        return g

    def add_widget(self, w: QWidget):
        self._bl.addWidget(w)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # ── Основание (Дерево) ──
        path = self._get_card_path(w, h)
        p.fillPath(path, QBrush(C.BG_PANEL))
        p.setPen(QPen(C.BG_DARK, 1))
        p.drawPath(path)

        # ── Металлическая пластина (Плита на заклепках) ──
        plate_rect = QRectF(10, 10, w - 20, h - 20)
        plate_path = QPainterPath()
        plate_path.addRoundedRect(plate_rect, 2, 2)

        grad = QLinearGradient(plate_rect.topLeft(), plate_rect.bottomRight())
        grad.setColorAt(0, C.BG_PANEL)
        grad.setColorAt(0.5, C.BG_CARD)
        grad.setColorAt(1, C.BG_PANEL)
        p.fillPath(plate_path, QBrush(grad))

        p.setPen(QPen(C.BR_DARK, 1))
        p.drawPath(plate_path)

        # Заклепки
        p.setBrush(QBrush(C.BR_MID))
        p.setPen(QPen(C.BR_DARK, 0.5))
        s = 5
        for x in [15, w - 15]:
            for y in [15, h - 15]:
                p.drawEllipse(QRectF(x - s/2, y - s/2, s, s))
                p.setPen(QPen(C.BR_SHINE, 0.8))
                p.drawPoint(int(x - 1), int(y - 1))
                p.setPen(QPen(C.BR_DARK, 0.5))

        p.end()

    def _get_card_path(self, w, h):
        path = QPainterPath()
        path.addRoundedRect(QRectF(2, 2, w - 4, h - 4), 0, 0)
        return path