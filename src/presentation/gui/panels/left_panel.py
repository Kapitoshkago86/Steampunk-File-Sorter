"""
Модуль: left_panel.py
Слой: presentation.gui.panels
Назначение: Левая панель главного окна. Содержит элементы выбора источника и назначения,
лампы состояний, кнопки управления операциями и системные модули.
ИСПРАВЛЕНИЯ: правильные size policies для масштабирования.
Зависимости: PyQt6, pathlib, виджеты (steam_button, edison_lamp), theme, path_utils
"""
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QDir, QUrl
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QFrame, QSizePolicy, QCompleter, QApplication
from PyQt6.QtGui import QPainter, QBrush, QColor, QDragEnterEvent, QDropEvent, QFont, QFileSystemModel, QPalette
from pathlib import Path
import sys
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.edison_lamp import EdisonLamp
from src.presentation.gui.theme import C
from src.shared.utils.path_utils import is_subpath, are_paths_nested

class LeftPanel(QWidget):
    # Сигналы для кнопок
    source_browse = pyqtSignal()
    source_clear = pyqtSignal()
    dest_browse = pyqtSignal()
    dest_clear = pyqtSignal()
    scan_clicked = pyqtSignal()
    dedup_clicked = pyqtSignal()
    sort_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    preview_clicked = pyqtSignal()
    # Сигналы системных модулей
    system_info_clicked = pyqtSignal()
    expert_mode_clicked = pyqtSignal()
    log_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(270)
        self.setMaximumWidth(400)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._src_path = ""
        self._dest_path = ""
        self._dest_path_valid = False
        self._setup_ui()
        self._connect_buttons()
        self._setup_tooltips()
        self._setup_autocomplete()
        self._setup_drag_drop()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)

        # ---- ХРАНИЛИЩЕ — ИСТОЧНИК ----
        layout.addWidget(self._section_head("⊛  ХРАНИЛИЩЕ — ИСТОЧНИК"))
        self.src_edit = QLineEdit()
        self.src_edit.setReadOnly(True)
        self.src_edit.setPlaceholderText("Не выбрано...")
        self.src_edit.setStyleSheet(
            "QLineEdit{background:#0d0804;border:1.5px solid #5a3808;border-radius:4px;color:#d8c060;font-family:'Courier New';font-size:11px;padding:5px 8px;} "
            "QLineEdit:focus{border-color:#c89020;}"
        )
        layout.addWidget(self.src_edit)
        row1 = QHBoxLayout()
        row1.setSpacing(5)
        self.btn_src = SteamButton("ОБЗОР", SteamButton.BRASS, "⊞", 32)
        self.btn_src.clicked.connect(self.source_browse.emit)
        row1.addWidget(self.btn_src)
        self.btn_src_clear = SteamButton("✕", SteamButton.DARK, "", 32)
        self.btn_src_clear.setFixedWidth(38)
        self.btn_src_clear.clicked.connect(self.source_clear.emit)
        row1.addWidget(self.btn_src_clear)
        layout.addLayout(row1)
        layout.addWidget(self._divider())

        # ---- ХРАНИЛИЩЕ — НАЗНАЧЕНИЕ ----
        layout.addWidget(self._section_head("⊛  ХРАНИЛИЩЕ — НАЗНАЧЕНИЕ"))
        self.dest_edit = QLineEdit()
        self.dest_edit.setReadOnly(False)
        self.dest_edit.setPlaceholderText("Введите путь или выберите через обзор...")
        self.dest_edit.setStyleSheet(
            "QLineEdit{background:#0d0804;border:1.5px solid #5a3808;border-radius:4px;color:#d8c060;font-family:'Courier New';font-size:11px;padding:5px 8px;} "
            "QLineEdit:focus{border-color:#c89020;}"
        )
        self.dest_edit.textChanged.connect(self._on_dest_text_changed)
        layout.addWidget(self.dest_edit)
        row2 = QHBoxLayout()
        row2.setSpacing(5)
        self.btn_dest = SteamButton("ОБЗОР", SteamButton.DARK, "↗", 32)
        self.btn_dest.clicked.connect(self.dest_browse.emit)
        row2.addWidget(self.btn_dest)
        self.btn_dest_clear = SteamButton("✕", SteamButton.DARK, "", 32)
        self.btn_dest_clear.setFixedWidth(38)
        self.btn_dest_clear.clicked.connect(self.dest_clear.emit)
        row2.addWidget(self.btn_dest_clear)
        layout.addLayout(row2)
        layout.addWidget(self._divider())

        # ---- МОДУЛИ МАШИНЫ ----
        layout.addWidget(self._section_head("⊛  МОДУЛИ МАШИНЫ"))
        lamps_w = QWidget()
        lamps_lo = QHBoxLayout(lamps_w)
        lamps_lo.setContentsMargins(4, 4, 4, 4)
        lamps_lo.setSpacing(6)
        self.lamp_scan = EdisonLamp("СКАН", 44)
        self.lamp_dedup = EdisonLamp("ДЕДУП", 44)
        self.lamp_sort = EdisonLamp("СОРТ", 44)
        self.lamp_sys = EdisonLamp("СИСТ", 44)
        self.lamp_sys.set_state(EdisonLamp.ACTIVE)
        lamps_lo.addWidget(self.lamp_scan)
        lamps_lo.addWidget(self.lamp_dedup)
        lamps_lo.addWidget(self.lamp_sort)
        lamps_lo.addWidget(self.lamp_sys)
        layout.addWidget(lamps_w)

        # ---- СИСТЕМНЫЕ МОДУЛИ ----
        layout.addWidget(self._section_head("⊛  СИСТЕМНЫЕ МОДУЛИ"))
        self.system_info_btn = SteamButton("СИСТЕМНАЯ ИНФОРМАЦИЯ", SteamButton.BRASS, "⚙", min_h=40)
        self.system_info_btn.clicked.connect(self.system_info_clicked.emit)
        layout.addWidget(self.system_info_btn)
        self.expert_mode_btn = SteamButton("ЭКСПЕРТНЫЙ РЕЖИМ", SteamButton.ORANGE, "🔧", min_h=40)
        self.expert_mode_btn.clicked.connect(self.expert_mode_clicked.emit)
        layout.addWidget(self.expert_mode_btn)
        self.log_btn = SteamButton("БОРТОВОЙ САМОПИСЕЦ", SteamButton.TEAL, "📜", min_h=40)
        self.log_btn.clicked.connect(self.log_clicked.emit)
        layout.addWidget(self.log_btn)
        layout.addWidget(self._divider())

        # ---- УПРАВЛЕНИЕ МАШИНОЙ ----
        layout.addWidget(self._section_head("⊛  УПРАВЛЕНИЕ МАШИНОЙ"))
        self.btn_scan = SteamButton("СКАНИРОВАТЬ", SteamButton.GREEN, "🔍", 40)
        self.btn_dedup = SteamButton("ДЕДУПЛИКАЦИЯ", SteamButton.ORANGE, "🔎", 38)
        self.btn_sort = SteamButton("ЗАПУСТИТЬ СОРТИРОВКУ", SteamButton.BRASS, "⚙", 44)
        self.btn_pause = SteamButton("⏸ ПАУЗА", SteamButton.TEAL, "⏸", 34)
        self.btn_cancel = SteamButton("ОСТАНОВИТЬ", SteamButton.RED, "✕", 34)
        self.btn_preview = SteamButton("ПРЕДПРОСМОТР", SteamButton.TEAL, "👁", 34)
        self.btn_preview.clicked.connect(self.preview_clicked.emit)
        layout.addWidget(self.btn_preview)
        self.btn_dedup.setEnabled(False)
        self.btn_sort.setEnabled(False)
        self.btn_pause.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.btn_scan.clicked.connect(self.scan_clicked.emit)
        self.btn_dedup.clicked.connect(self.dedup_clicked.emit)
        self.btn_sort.clicked.connect(self.sort_clicked.emit)
        self.btn_pause.clicked.connect(self.pause_clicked.emit)
        self.btn_cancel.clicked.connect(self.cancel_clicked.emit)
        layout.addWidget(self.btn_scan)
        layout.addWidget(self.btn_dedup)
        layout.addWidget(self.btn_sort)
        layout.addWidget(self.btn_pause)
        layout.addWidget(self.btn_cancel)
        layout.addStretch()

    def _connect_buttons(self):
        pass

    def _section_head(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("font-family:Georgia; font-size:9px; font-weight:bold; color:#e8c848; letter-spacing:2px; background:transparent; margin-top:2px;")
        return lbl

    def _divider(self) -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        f.setFixedHeight(1)
        f.setStyleSheet("background:#2a1808; border:none; margin:2px 0;")
        return f

    def _setup_tooltips(self):
        self.btn_src.setToolTip("Выбрать исходную папку (Ctrl+O)\nПеретащите папку из проводника")
        self.btn_src_clear.setToolTip("Очистить путь источника")
        self.btn_dest.setToolTip("Выбрать папку назначения\nИли введите путь вручную")
        self.btn_dest_clear.setToolTip("Очистить путь назначения")
        self.btn_scan.setToolTip("Начать сканирование выбранной папки\nАнализ структуры и категорий")
        self.btn_dedup.setToolTip("Запустить поиск и удаление дубликатов\nТребует предварительного сканирования")
        self.btn_sort.setToolTip("Запустить сортировку файлов (Ctrl+S)\nПеремещение по категориям и датам")
        self.btn_cancel.setToolTip("Остановить текущую операцию (Ctrl+C)\nНемедленная отмена")
        self.btn_preview.setToolTip("Предпросмотр выбранного файла\nИзображения, видео, текст")
        self.lamp_scan.setToolTip("Состояние сканирования\n○ Выкл ● Ожидание ◉ Активно ★ Завершено ✖ Ошибка")
        self.lamp_dedup.setToolTip("Состояние дедупликации\n○ Выкл ● Ожидание ◉ Активно ★ Завершено ✖ Ошибка")
        self.lamp_sort.setToolTip("Состояние сортировки\n○ Выкл ● Ожидание ◉ Активно ★ Завершено ✖ Ошибка")
        self.lamp_sys.setToolTip("Состояние системы\n○ Выкл ● Ожидание ◉ Активно ✖ Ошибка оборудования")
        self.src_edit.setToolTip("Путь к исходной папке\nТолько для чтения, выбирается через ОБЗОР")
        self.dest_edit.setToolTip("Путь к папке назначения\nМожно ввести вручную или выбрать через ОБЗОР")
        self.system_info_btn.setToolTip("Открыть подробную информацию о системе")
        self.expert_mode_btn.setToolTip("Настройки экспертного режима")
        self.log_btn.setToolTip("Открыть журнал событий")

    def _setup_autocomplete(self):
        self.fs_model = QFileSystemModel()
        self.fs_model.setRootPath("")
        self.fs_model.setFilter(QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot)
        self.completer = QCompleter()
        self.completer.setModel(self.fs_model)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.dest_edit.setCompleter(self.completer)

    def _setup_drag_drop(self):
        self.src_edit.setAcceptDrops(True)
        self.src_edit.dragEnterEvent = self._drag_enter_event
        self.src_edit.dropEvent = self._drop_event_source
        self.dest_edit.setAcceptDrops(True)
        self.dest_edit.dragEnterEvent = self._drag_enter_event
        self.dest_edit.dropEvent = self._drop_event_dest

    def _drag_enter_event(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.is_dir():
                        event.acceptProposedAction()
                        return
        event.ignore()

    def _drop_event_source(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.is_dir():
                        self.src_edit.setText(str(path))
                        self._src_path = str(path)
                        self.source_browse.emit()
                        event.acceptProposedAction()
                        return
        event.ignore()

    def _drop_event_dest(self, event: QDropEvent):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.is_dir():
                        self.dest_edit.setText(str(path))
                        self._validate_dest_path()
                        event.acceptProposedAction()
                        return
        event.ignore()

    def _on_dest_text_changed(self, text: str):
        self._validate_dest_path()

    def _validate_dest_path(self):
        import os
        text = self.dest_edit.text().strip()
        if not text:
            self._dest_path_valid = False
            self.dest_edit.setStyleSheet(self.dest_edit.styleSheet().replace("color:#ff6060;", "color:#d8c060;"))
            return
        try:
            path = Path(text)
            parent = path.parent
            if not parent.exists():
                self._dest_path_valid = False
                self.dest_edit.setStyleSheet(
                    self.dest_edit.styleSheet().replace("color:#d8c060;", "color:#ff6060;")
                )
                return
            # Проверка прав записи через os.access (вместо создания файла)
            if parent.exists() and not os.access(str(parent), os.W_OK):
                self._dest_path_valid = False
                self.dest_edit.setStyleSheet(
                    self.dest_edit.styleSheet().replace("color:#d8c060;", "color:#ff6060;")
                )
                return
            self._dest_path_valid = True
            self.dest_edit.setStyleSheet(
                self.dest_edit.styleSheet().replace("color:#ff6060;", "color:#d8c060;")
            )
        except Exception:
            self._dest_path_valid = False
            self.dest_edit.setStyleSheet(
                self.dest_edit.styleSheet().replace("color:#d8c060;", "color:#ff6060;")
            )

    def set_dest_path_error(self, error: bool):
        if error:
            self._dest_path_valid = False
            self.dest_edit.setStyleSheet(self.dest_edit.styleSheet().replace("color:#d8c060;", "color:#ff6060;"))
        else:
            self._validate_dest_path()

    def is_dest_path_valid(self) -> bool:
        return self._dest_path_valid

    def set_src_path(self, path: str):
        self.src_edit.setText(path)
        self._src_path = path

    def set_dest_path(self, path: str):
        self.dest_edit.setText(path)
        self._dest_path = path
        self._validate_dest_path()

    def get_src_path(self) -> str:
        return self._src_path

    def get_dest_path(self) -> str:
        return self._dest_path if self._dest_path_valid else ""

    def set_lamp_state(self, lamp: str, state: int):
        lamp_map = {'scan': self.lamp_scan, 'dedup': self.lamp_dedup, 'sort': self.lamp_sort, 'sys': self.lamp_sys}
        if lamp in lamp_map:
            lamp_map[lamp].set_state(state)
            state_names = {0: "Выключена", 1: "Ожидание", 2: "Активна", 3: "Завершено", 4: "Ошибка"}
            lamp_map[lamp].setToolTip(f"{lamp.upper()}: {state_names.get(state, 'Неизвестно')}")

    def set_overall_progress(self, value: int):
        pass

    def enable_buttons(self, scan: bool, dedup: bool, sort: bool, cancel: bool,
                       pause: bool = False, pause_text: str = ""):
        self.btn_scan.setEnabled(scan)
        self.btn_dedup.setEnabled(dedup)
        self.btn_sort.setEnabled(sort)
        self.btn_cancel.setEnabled(cancel)
        self.btn_pause.setEnabled(pause)
        if pause_text:
            self.btn_pause.setText(pause_text)

    def set_processing_state(self, active: bool):
        self.enable_buttons(scan=not active, dedup=not active, sort=not active, cancel=active)
        self.btn_preview.setEnabled(not active)
