"""
Модуль: left_panel.py
Слой: presentation.gui.panels
Назначение: Левая панель главного окна. Содержит элементы выбора источника и назначения,
лампы состояний, кнопки управления операциями и системные модули.
ИСПРАВЛЕНИЯ: правильные size policies для масштабирования.
Зависимости: PyQt6, pathlib, виджеты (steam_button, edison_lamp), theme, path_utils
"""
from PyQt6.QtCore import Qt, pyqtSignal, QDir
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QSizePolicy, QCompleter, QMenu
from PyQt6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QFileSystemModel, QPainter
from pathlib import Path
from src.presentation.gui.widgets.steam_button import SteamButton
from src.presentation.gui.widgets.edison_lamp import EdisonLamp
from src.presentation.gui.widgets.steampunk_chrome import (
    BrassPanelFrame,
    ChassisBackgroundCache,
    CopperPipeDivider,
    RivetedSectionHeader,
)
from src.presentation.gui.theme import C

class LeftPanel(QWidget):
    # Сигналы для кнопок
    source_browse = pyqtSignal()
    source_dropped = pyqtSignal(str)
    source_clear = pyqtSignal()
    dest_browse = pyqtSignal()
    dest_clear = pyqtSignal()
    open_dest_clicked = pyqtSignal()
    scan_clicked = pyqtSignal()
    dedup_clicked = pyqtSignal()
    sort_clicked = pyqtSignal()
    undo_clicked = pyqtSignal()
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
        self._bg_cache = ChassisBackgroundCache()
        self._src_path = ""
        self._dest_path = ""
        self._dest_path_valid = False
        self._setup_ui()
        self._setup_tooltips()
        self._setup_autocomplete()
        self._setup_drag_drop()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)

        # ---- СКЛАД ОТПРАВЛЕНИЯ ----
        layout.addWidget(self._section_head("⊛  СКЛАД ОТПРАВЛЕНИЯ"))
        self.src_edit = QLineEdit()
        self.src_edit.setFixedHeight(25)
        self.src_edit.setReadOnly(False)
        self.src_edit.setPlaceholderText("Укажите склад или том (напр. D:\\)...")
        self.src_edit.returnPressed.connect(self._commit_src_edit)
        self.src_edit.editingFinished.connect(self._commit_src_edit)
        layout.addWidget(self.src_edit)
        row1 = QHBoxLayout()
        row1.setSpacing(4)
        self.btn_src = SteamButton("КАРТОТЕКА", SteamButton.BRASS, "⊞", 27)
        self.btn_src.clicked.connect(self.source_browse.emit)
        row1.addWidget(self.btn_src)
        self.btn_src_drive = SteamButton("ТОМ", SteamButton.DARK, "💿", 27)
        self.btn_src_drive.setFixedWidth(72)
        self.btn_src_drive.clicked.connect(self._show_drive_menu)
        row1.addWidget(self.btn_src_drive)
        self.btn_src_clear = SteamButton("✕", SteamButton.DARK, "", 27)
        self.btn_src_clear.setFixedWidth(36)
        self.btn_src_clear.clicked.connect(self.source_clear.emit)
        row1.addWidget(self.btn_src_clear)
        layout.addLayout(row1)
        layout.addWidget(self._divider())

        # ---- АРХИВ НАЗНАЧЕНИЯ ----
        layout.addWidget(self._section_head("⊛  АРХИВ НАЗНАЧЕНИЯ"))
        self.dest_edit = QLineEdit()
        self.dest_edit.setFixedHeight(25)
        self.dest_edit.setReadOnly(False)
        self.dest_edit.setPlaceholderText("Укажите отсек приёмки или выберите...")
        self.dest_edit.textChanged.connect(self._on_dest_text_changed)
        layout.addWidget(self.dest_edit)
        row2 = QHBoxLayout()
        row2.setSpacing(4)
        self.btn_dest = SteamButton("ОТСЕК", SteamButton.DARK, "↗", 27)
        self.btn_dest.clicked.connect(self.dest_browse.emit)
        row2.addWidget(self.btn_dest)
        self.btn_dest_open = SteamButton("📂", SteamButton.DARK, "", 27)
        self.btn_dest_open.setFixedWidth(36)
        self.btn_dest_open.clicked.connect(self.open_dest_clicked.emit)
        row2.addWidget(self.btn_dest_open)
        self.btn_dest_clear = SteamButton("✕", SteamButton.DARK, "", 27)
        self.btn_dest_clear.setFixedWidth(36)
        self.btn_dest_clear.clicked.connect(self.dest_clear.emit)
        row2.addWidget(self.btn_dest_clear)
        layout.addLayout(row2)
        layout.addWidget(self._divider())

        # ---- ЛАМПЫ ЭДИСОНА (латунный корпус-гнездо для 4 колб) ----
        layout.addWidget(self._section_head("⊛  ЛАМПЫ ЭДИСОНА"))
        lamps_w = BrassPanelFrame()
        lamps_lo = QHBoxLayout(lamps_w)
        lamps_lo.setContentsMargins(6, 3, 6, 3)
        lamps_lo.setSpacing(4)
        self.lamp_scan = EdisonLamp("ОПИСЬ", 46)
        self.lamp_dedup = EdisonLamp("ОТСЕВ", 46)
        self.lamp_sort = EdisonLamp("УКЛАД", 46)
        self.lamp_sys = EdisonLamp("КОТЁЛ", 46)
        self.lamp_sys.set_state(EdisonLamp.ACTIVE)
        self.lamp_sys.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lamp_sys.clicked.connect(self.system_info_clicked.emit)
        lamps_lo.addWidget(self.lamp_scan)
        lamps_lo.addWidget(self.lamp_dedup)
        lamps_lo.addWidget(self.lamp_sort)
        lamps_lo.addWidget(self.lamp_sys)
        layout.addWidget(lamps_w)

        # ---- ПРИБОРНАЯ ПАЛУБА ----
        layout.addWidget(self._section_head("⊛  ПРИБОРНАЯ ПАЛУБА"))
        self.system_info_btn = SteamButton("ПАСПОРТ МАШИНЫ", SteamButton.BRASS, "⚙", min_h=28)
        self.system_info_btn.clicked.connect(self.system_info_clicked.emit)
        layout.addWidget(self.system_info_btn)
        self.expert_mode_btn = SteamButton("МАСТЕРСКАЯ МЕХАНИКА", SteamButton.ORANGE, "🔧", min_h=28)
        self.expert_mode_btn.clicked.connect(self.expert_mode_clicked.emit)
        layout.addWidget(self.expert_mode_btn)
        self.log_btn = SteamButton("БОРТОВОЙ САМОПИСЕЦ", SteamButton.TEAL, "📜", min_h=28)
        self.log_btn.clicked.connect(self.log_clicked.emit)
        layout.addWidget(self.log_btn)
        layout.addWidget(self._divider())

        # ---- ПУЛЬТ МАШИНИСТА ----
        layout.addWidget(self._section_head("⊛  ПУЛЬТ МАШИНИСТА"))
        self.btn_scan = SteamButton("СНЯТЬ ОПИСЬ", SteamButton.GREEN, "🔍", 29)
        self.btn_dedup = SteamButton("ОТСЕЯТЬ ДВОЙНИКИ", SteamButton.ORANGE, "🔎", 27)
        self.btn_sort = SteamButton("ДАТЬ ПАР · СОРТИРОВКА", SteamButton.BRASS, "⚙", 31)
        self.btn_pause = SteamButton("МАЛЫЙ ХОД", SteamButton.TEAL, "⏸", 26)
        self.btn_cancel = SteamButton("СТОП-КРАН", SteamButton.RED, "✕", 26)
        self.btn_undo = SteamButton("РЕВЕРС · ОТКАТ", SteamButton.DARK, "↩", 26)
        self.btn_preview = SteamButton("ОКУЛЯР · ОСМОТР", SteamButton.TEAL, "👁", 26)
        self.btn_preview.clicked.connect(self.preview_clicked.emit)
        self.btn_undo.clicked.connect(self.undo_clicked.emit)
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
        layout.addWidget(self.btn_undo)
        layout.addWidget(self.btn_preview)
        layout.addStretch()

    def paintEvent(self, _):
        p = QPainter(self)
        self._bg_cache.draw(self, p, right_pipe=True)
        p.end()

    def _section_head(self, text: str) -> QWidget:
        clean = text.replace("⊛", "").strip()
        return RivetedSectionHeader(clean, "⊛", C.TXT_GOLD)

    def _divider(self) -> QWidget:
        return CopperPipeDivider()

    def _setup_tooltips(self):
        self.btn_src.setToolTip("Выбрать склад отправления (Ctrl+O)\nПеретащите папку или том из проводника")
        self.btn_src_drive.setToolTip("Выбрать целый том/накопитель (C:\\, D:\\, E:\\...) для полной описи")
        self.btn_src_clear.setToolTip("Очистить склад отправления")
        self.btn_dest.setToolTip("Выбрать архив назначения (отсек приёмки)\nИли введите путь вручную")
        self.btn_dest_open.setToolTip("Открыть архив назначения в проводнике")
        self.btn_dest_clear.setToolTip("Очистить архив назначения")
        self.btn_scan.setToolTip("Снять опись перфокарт в источнике (сканирование)\nБезопасный анализ структуры и категорий")
        self.btn_dedup.setToolTip("Отсеять двойники (дубликаты по содержимому)\nТребует предварительной описи")
        self.btn_sort.setToolTip("Дать пар и запустить сортировку (Ctrl+S)\nРаскладка по отсекам-категориям и датам")
        self.btn_pause.setToolTip("Перевести машину на малый ход (пауза) или возобновить")
        self.btn_cancel.setToolTip("Сорвать стоп-кран — остановить операцию (Escape / Ctrl+Shift+C)")
        self.btn_undo.setToolTip("Включить реверс — откатить последнюю сортировку (Ctrl+Z)")
        self.btn_preview.setToolTip("Окуляр осмотра выбранного файла\nФото, видео, текст, архивы")
        self.lamp_scan.setToolTip("Лампа «ОПИСЬ» (сканирование)\n○ Выкл ● Стоянка ◉ В работе ★ Готово ✖ Сбой")
        self.lamp_dedup.setToolTip("Лампа «ОТСЕВ» (дедупликация)\n○ Выкл ● Стоянка ◉ В работе ★ Готово ✖ Сбой")
        self.lamp_sort.setToolTip("Лампа «УКЛАД» (сортировка)\n○ Выкл ● Стоянка ◉ В работе ★ Готово ✖ Сбой")
        self.lamp_sys.setToolTip("Лампа «КОТЁЛ» (система)\n○ Выкл ● Стоянка ◉ Активен ✖ Сбой оборудования")
        self.src_edit.setToolTip("Путь к складу отправления или целому тому (напр. D:\\)")
        self.dest_edit.setToolTip("Путь к архиву назначения (можно ввести вручную или через ОТСЕК)")
        self.system_info_btn.setToolTip("Открыть Паспорт машины (диагностика железа)")
        self.expert_mode_btn.setToolTip("Открыть Мастерскую механика (Ctrl+E)")
        self.log_btn.setToolTip("Открыть Бортовой самописец (Ctrl+L)")

    def _setup_autocomplete(self):
        self.fs_model = QFileSystemModel(self)
        self.fs_model.setRootPath("")
        self.fs_model.setFilter(QDir.Filter.Dirs | QDir.Filter.NoDotAndDotDot)
        self.completer = QCompleter(self)
        self.completer.setModel(self.fs_model)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.dest_edit.setCompleter(self.completer)
        self.src_edit.setCompleter(self.completer)

    @staticmethod
    def _normalize_drive_input(text: str) -> str:
        """Нормализует ввод вида 'D:' в 'D:\\' на Windows."""
        cleaned = text.strip().strip('"')
        if len(cleaned) == 2 and cleaned[0].isalpha() and cleaned[1] == ':':
            return cleaned + "\\"
        return cleaned

    def _commit_src_edit(self) -> None:
        raw = self._normalize_drive_input(self.src_edit.text())
        if not raw or raw == self._src_path:
            return
        p = Path(raw)
        if p.is_file():
            p = p.parent
        if p.is_dir():
            norm = str(p)
            self.src_edit.setText(norm)
            self.source_dropped.emit(norm)

    def _show_drive_menu(self) -> None:
        """Открывает меню быстрого выбора любого подключённого диска целиком."""
        import psutil
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#1a0c04; color:#e0c870; border:1px solid #a07020; }"
            "QMenu::item { padding:6px 14px; }"
            "QMenu::item:selected { background:#5a3210; color:#fff0a0; }"
        )
        added = 0
        try:
            for part in psutil.disk_partitions(all=False):
                mount = part.mountpoint
                if not mount:
                    continue
                label = mount
                try:
                    usage = psutil.disk_usage(mount)
                    total_gb = usage.total / (1024 ** 3)
                    free_gb = usage.free / (1024 ** 3)
                    label = f"💿 {mount}  ({free_gb:.1f} / {total_gb:.1f} ГБ свободно)"
                except OSError:
                    label = f"💿 {mount}"
                act = menu.addAction(label)
                act.triggered.connect(lambda _chk=False, m=mount: self.source_dropped.emit(m))
                added += 1
        except Exception:
            pass
        if added == 0:
            for root_info in QDir.drives():
                mount = root_info.absoluteFilePath()
                act = menu.addAction(f"💿 {mount}")
                act.triggered.connect(lambda _chk=False, m=mount: self.source_dropped.emit(m))
        menu.exec(self.btn_src_drive.mapToGlobal(self.btn_src_drive.rect().bottomLeft()))

    def _setup_drag_drop(self):
        self.src_edit.setAcceptDrops(True)
        self.src_edit.dragEnterEvent = lambda e: self._drag_enter_event(e, self.src_edit)
        self.src_edit.dragLeaveEvent = lambda e: self._drag_leave_event(e, self.src_edit)
        self.src_edit.dropEvent = self._drop_event_source
        self.dest_edit.setAcceptDrops(True)
        self.dest_edit.dragEnterEvent = lambda e: self._drag_enter_event(e, self.dest_edit)
        self.dest_edit.dragLeaveEvent = lambda e: self._drag_leave_event(e, self.dest_edit)
        self.dest_edit.dropEvent = self._drop_event_dest

    @staticmethod
    def _set_line_edit_prop(widget: QLineEdit, prop: str, value: bool) -> None:
        if widget.property(prop) == value:
            return
        widget.setProperty(prop, value)
        style = widget.style()
        if style is not None:
            style.unpolish(widget)
            style.polish(widget)
        widget.update()

    def _set_drop_highlight(self, widget: QLineEdit, active: bool):
        self._set_line_edit_prop(widget, "dropHighlight", active)

    def _drag_enter_event(self, event: QDragEnterEvent, target: QLineEdit = None):
        mime = event.mimeData()
        if mime and mime.hasUrls():
            for url in mime.urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.is_dir():
                        if target is not None:
                            self._set_drop_highlight(target, True)
                        event.acceptProposedAction()
                        return
        event.ignore()

    def _drag_leave_event(self, event: QDragLeaveEvent, target: QLineEdit):
        self._set_drop_highlight(target, False)
        event.accept()

    def _drop_event_source(self, event: QDropEvent):
        import os
        self._set_drop_highlight(self.src_edit, False)
        if event.mimeData() and event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = Path(url.toLocalFile())
                    if path.is_dir():
                        if os.access(str(path), os.R_OK):
                            self.src_edit.setText(str(path))
                            self._src_path = str(path)
                        self.source_dropped.emit(str(path))
                        event.acceptProposedAction()
                        return
        event.ignore()

    def _drop_event_dest(self, event: QDropEvent):
        self._set_drop_highlight(self.dest_edit, False)
        mime = event.mimeData()
        if mime and mime.hasUrls():
            for url in mime.urls():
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
        text = self._normalize_drive_input(self.dest_edit.text())
        if not text:
            self._dest_path = ""
            self._dest_path_valid = False
            self._set_line_edit_prop(self.dest_edit, "error", False)
            return
        try:
            path = Path(text)
            parent = path.parent
            if not path.is_absolute() or (path.exists() and not path.is_dir()) or not parent.exists():
                self._dest_path = ""
                self._dest_path_valid = False
                self._set_line_edit_prop(self.dest_edit, "error", True)
                return
            if not os.access(str(parent), os.W_OK):
                self._dest_path = ""
                self._dest_path_valid = False
                self._set_line_edit_prop(self.dest_edit, "error", True)
                return
            self._dest_path = text
            self._dest_path_valid = True
            self._set_line_edit_prop(self.dest_edit, "error", False)
        except Exception:
            self._dest_path = ""
            self._dest_path_valid = False
            self._set_line_edit_prop(self.dest_edit, "error", True)

    def set_dest_path_error(self, error: bool):
        if error:
            self._dest_path_valid = False
            self._set_line_edit_prop(self.dest_edit, "error", True)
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
        lamp_names = {'scan': 'Опись (сканирование)', 'dedup': 'Отсев (дедупликация)', 'sort': 'Уклад (сортировка)', 'sys': 'Котёл (система)'}
        if lamp in lamp_map:
            lamp_map[lamp].set_state(state)
            state_names = {0: "Выключена", 1: "На стоянке", 2: "Под паром", 3: "Готово", 4: "Сбой"}
            lamp_map[lamp].setToolTip(f"{lamp_names.get(lamp, lamp.upper())}: {state_names.get(state, 'Неизвестно')}")

    def reset_lamps(self):
        """Сбрасывает операционные лампы (scan/dedup/sort) в состояние OFF."""
        for lamp in ('scan', 'dedup', 'sort'):
            self.set_lamp_state(lamp, EdisonLamp.OFF)

    def set_overall_progress(self, value: int):
        """Совместимость с API AnalyticalEngine."""
        pass

    def enable_buttons(self, scan: bool, dedup: bool, sort: bool, cancel: bool,
                       pause: bool = False, pause_text: str = ""):
        self.btn_scan.setEnabled(scan)
        self.btn_dedup.setEnabled(dedup)
        self.btn_sort.setEnabled(sort)
        self.btn_cancel.setEnabled(cancel)
        self.btn_pause.setEnabled(pause)
        if pause_text:
            clean = pause_text.lstrip("⏸▶ ").strip()
            if "▶" in pause_text or "ВОЗОБНОВ" in clean.upper():
                if hasattr(self.btn_pause, "set_icon"):
                    self.btn_pause.set_icon("▶")
            else:
                if hasattr(self.btn_pause, "set_icon"):
                    self.btn_pause.set_icon("⏸")
            self.btn_pause.setText(clean or "МАЛЫЙ ХОД")
        elif not pause:
            if hasattr(self.btn_pause, "set_icon"):
                self.btn_pause.set_icon("⏸")
            self.btn_pause.setText("МАЛЫЙ ХОД")

    def set_animations_enabled(self, enabled: bool) -> None:
        for lamp in (self.lamp_scan, self.lamp_dedup, self.lamp_sort, self.lamp_sys):
            if hasattr(lamp, "set_animations_enabled"):
                lamp.set_animations_enabled(enabled)

    def set_processing_state(self, active: bool):
        self.enable_buttons(scan=not active, dedup=not active, sort=not active, cancel=active, pause=active)
        self.btn_preview.setEnabled(not active)
