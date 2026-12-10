# -*- coding: utf-8 -*-
"""
Модуль: gnome_assistant.py
Слой: presentation.gui.widgets
Назначение: Интерактивный стимпанк-гномик-машинист с умным пергаментным облачком
            (вопросы/ответы, 24-шаговый интерактивный тур по каждому элементу,
            подсказки при наведении) и живой подсветкой через SpotlightHighlightOverlay.
"""
import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QMenu, QScrollArea, QSplitter, QWidget

from src.presentation.gui.theme import C
from src.presentation.gui.widgets.gnome_bubble import GnomeSpeechBubble, mood_color as _mood_color
from src.presentation.gui.widgets.gnome_guide import (
    CYCLE_TIPS,
    TOUR_STEPS,
    WIDGET_HOVER_TIPS,
    GnomeAdvice,
    GnomeMood,
    answer_question,
    compute_contextual_advice,
)
from src.presentation.gui.widgets.gnome_spotlight import SpotlightHighlightOverlay


def _resolve_gnome_asset() -> Path:
    """Находит assets/gnome_assistant.png в dev-режиме и в PyInstaller-сборке."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = Path(getattr(sys, "_MEIPASS")) / "assets" / "gnome_assistant.png"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[4] / "assets" / "gnome_assistant.png"


class GnomeAssistantWidget(QWidget):
    """Интерактивный стимпанк-гномик-машинист поверх главного окна."""

    clicked = pyqtSignal()
    minimize_toggled = pyqtSignal(bool)
    hover_tips_toggled = pyqtSignal(bool)
    spotlight_toggled = pyqtSignal(bool)
    tour_requested = pyqtSignal()
    toggle_bubble_requested = pyqtSignal()

    FULL_SIZE = QSize(116, 126)
    MINI_SIZE = QSize(48, 48)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(self.FULL_SIZE)
        self.setAccessibleName("Гном-помощник машинист")
        self.setToolTip("Гном-техник: клик — подсказка/вопросы, правый клик — тур и подсветка")

        self._mood = GnomeMood.GUIDE
        self._minimized = False
        self._hover = False
        self._hover_tips_enabled = True
        self._spotlight_enabled = True
        self._animations_enabled = True
        self._phase = 0.0
        self._click_bounce = 0.0
        self._sparks: List[Tuple[float, float, float, float]] = []
        self._was_hidden_bubble = False

        self._pixmap = self._load_pixmap()
        self._bubble = GnomeSpeechBubble(parent)
        self._bubble.closed_clicked.connect(self._on_bubble_closed)

        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self.hide_bubble)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._last_t = time.monotonic()

    @classmethod
    def _load_pixmap(cls) -> QPixmap:
        path = _resolve_gnome_asset()
        if path.exists():
            pm = QPixmap(str(path))
            if not pm.isNull():
                target_w = cls.FULL_SIZE.width() * 2
                target_h = cls.FULL_SIZE.height() * 2
                if pm.width() > target_w or pm.height() > target_h:
                    pm = pm.scaled(
                        target_w,
                        target_h,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                return pm
        return QPixmap()

    def speech_bubble(self) -> GnomeSpeechBubble:
        return self._bubble

    def _on_bubble_closed(self) -> None:
        self._was_hidden_bubble = True

    def is_minimized(self) -> bool:
        return self._minimized

    def set_minimized(self, minimized: bool) -> None:
        self._minimized = bool(minimized)
        self.setFixedSize(self.MINI_SIZE if self._minimized else self.FULL_SIZE)
        if self._minimized:
            self._bubble.hide()
        self.reposition()
        self.update()
        self.minimize_toggled.emit(self._minimized)

    def set_hover_tips_enabled(self, enabled: bool) -> None:
        self._hover_tips_enabled = bool(enabled)
        self.hover_tips_toggled.emit(self._hover_tips_enabled)

    def set_spotlight_enabled(self, enabled: bool) -> None:
        self._spotlight_enabled = bool(enabled)
        self.spotlight_toggled.emit(self._spotlight_enabled)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        self._sync_timer()
        self.update()

    def set_mood(self, mood: GnomeMood) -> None:
        if self._mood != mood:
            self._mood = mood
            self.update()

    def show_tip(
        self,
        title: str,
        text: str,
        mood: Optional[GnomeMood] = None,
        auto_hide_ms: int = 0,
    ) -> None:
        if mood is not None:
            self._mood = mood
        self._bubble.set_content(title, text, self._mood)
        if self._minimized:
            return
        parent = self.parentWidget()
        if not self.isVisible() and (parent is None or parent.isVisible()):
            self.show()
        self._was_hidden_bubble = False
        self._position_bubble()
        self._bubble.show()
        self._bubble.raise_()
        self.raise_()
        if auto_hide_ms > 0:
            self._auto_hide_timer.start(auto_hide_ms)
        else:
            self._auto_hide_timer.stop()

    def hide_bubble(self) -> None:
        self._auto_hide_timer.stop()
        self._bubble.hide()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        center = getattr(parent, "center_panel", None)
        bottom = getattr(parent, "bottom_bar", None)
        if center is not None and center.isVisible() and bottom is not None and bottom.isVisible():
            c_br = center.mapTo(parent, center.rect().bottomRight())
            b_tl = bottom.mapTo(parent, bottom.rect().topLeft())
            x = c_br.x() - self.width() - 6
            y = b_tl.y() - self.height() + 4
        else:
            x = parent.width() - self.width() - 24
            y = parent.height() - self.height() - 104
        x = max(8, min(parent.width() - self.width() - 8, x))
        y = max(8, min(parent.height() - self.height() - 8, y))
        self.move(x, y)
        self.raise_()
        if self._bubble.isVisible():
            self._position_bubble()
            self._bubble.raise_()

    def _position_bubble(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        bw, bh = self._bubble.width(), self._bubble.height()
        bx = self.x() - bw + int(self.width() * 0.45)
        by = self.y() - bh + 18
        bx = max(10, min(parent.width() - bw - 10, bx))
        by = max(10, min(parent.height() - bh - 12, by))
        self._bubble.move(bx, by)

    def _sync_timer(self) -> None:
        if self._animations_enabled and self.isVisible():
            if not self._timer.isActive():
                self._last_t = time.monotonic()
                self._timer.start(120)
        else:
            self._timer.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.reposition()
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._timer.stop()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._click_bounce = 1.0
            if self._minimized:
                self.set_minimized(False)
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background:#1a0c04; color:#e0c870; border:1px solid #a07020; }"
            "QMenu::item { padding:6px 14px; }"
            "QMenu::item:selected { background:#5a3210; color:#fff0a0; }"
        )
        act_tour = menu.addAction("🎓 Тур по программе")
        act_spot = menu.addAction("✨ Подсвечивать кнопки")
        act_spot.setCheckable(True)
        act_spot.setChecked(self._spotlight_enabled)
        act_hover = menu.addAction("Подсказки при наведении")
        act_hover.setCheckable(True)
        act_hover.setChecked(self._hover_tips_enabled)
        act_bubble = menu.addAction(
            "Скрыть подсказку" if self._bubble.isVisible() else "Показать подсказку"
        )
        act_mini = menu.addAction(
            "Развернуть гнома" if self._minimized else "Свернуть в медальон"
        )
        chosen = menu.exec(event.globalPos())
        if chosen is act_tour:
            self.tour_requested.emit()
        elif chosen is act_spot:
            self.set_spotlight_enabled(act_spot.isChecked())
        elif chosen is act_hover:
            self.set_hover_tips_enabled(act_hover.isChecked())
        elif chosen is act_bubble:
            self.toggle_bubble_requested.emit()
        elif chosen is act_mini:
            self.set_minimized(not self._minimized)

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(0.08, max(0.005, now - self._last_t))
        self._last_t = now
        speed = 3.2 if self._mood == GnomeMood.WORKING else (2.4 if self._mood == GnomeMood.SUCCESS else 1.5)
        self._phase += dt * speed
        self._click_bounce = max(0.0, self._click_bounce - dt * 3.5)

        if self._mood in (GnomeMood.WORKING, GnomeMood.SUCCESS) and not self._minimized:
            if len(self._sparks) < 7 and random.random() < 0.22:
                self._sparks.append((random.uniform(22.0, 92.0), random.uniform(20.0, 48.0), random.uniform(-24.0, -12.0), 1.0))
        next_sparks: List[Tuple[float, float, float, float]] = []
        for sx, sy, vy, life in self._sparks:
            nl = life - dt * 1.15
            if nl > 0.0:
                next_sparks.append((sx + math.sin(nl * 8.0) * 8.0 * dt, sy + vy * dt, vy, nl))
        self._sparks = next_sparks
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        if not p.isActive():
            return
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            w, h = float(self.width()), float(self.height())
            if self._minimized:
                self._paint_medallion(p, w, h)
                return

            accent = _mood_color(self._mood)
            halo_r = min(w, h) * 0.48
            pulse = 0.85 + 0.15 * math.sin(self._phase * 1.8) if self._animations_enabled else 1.0
            halo = QRadialGradient(QPointF(w * 0.5, h * 0.54), halo_r)
            c0 = QColor(accent)
            c0.setAlpha(max(0, min(255, int((78 if self._hover else 48) * pulse))))
            c1 = QColor(accent)
            c1.setAlpha(0)
            halo.setColorAt(0.0, c0)
            halo.setColorAt(1.0, c1)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(halo))
            p.drawEllipse(QPointF(w * 0.5, h * 0.54), halo_r, halo_r)

            bob_y = (math.sin(self._phase * 2.0) * (2.6 if self._mood == GnomeMood.WORKING else 1.8)) if self._animations_enabled else 0.0
            bob_y -= math.sin(self._click_bounce * math.pi) * 6.0
            tilt = (math.sin(self._phase * 1.3) * 1.4) if self._animations_enabled else 0.0
            scale = 1.05 if self._hover else 1.0

            p.save()
            p.translate(w * 0.5, h - 8.0 + bob_y)
            p.rotate(tilt)
            p.scale(scale, scale)

            if not self._pixmap.isNull():
                pw, ph = self._pixmap.width(), self._pixmap.height()
                fit_scale = min((w - 10.0) / max(1, pw), (h - 10.0) / max(1, ph))
                dw, dh = pw * fit_scale, ph * fit_scale
                p.drawPixmap(QRectF(-dw * 0.5, -dh, dw, dh), self._pixmap, QRectF(0, 0, pw, ph))
            else:
                p.setBrush(QBrush(C.BR_BASE))
                p.setPen(QPen(C.BR_SHINE, 2.0))
                p.drawEllipse(QPointF(0, -45), 32, 32)
            p.restore()

            p.setPen(Qt.PenStyle.NoPen)
            for sx, sy, _, life in self._sparks:
                col = QColor(255, 230, 125) if self._mood == GnomeMood.SUCCESS else QColor(235, 240, 250)
                col.setAlpha(max(0, min(255, int(life * 200))))
                p.setBrush(QBrush(col))
                r = 2.6 if self._mood == GnomeMood.SUCCESS else (3.5 * (1.2 - life))
                p.drawEllipse(QPointF(sx, sy), r, r)
        finally:
            if p.isActive():
                p.end()

    def _paint_medallion(self, p: QPainter, w: float, h: float) -> None:
        c = QPointF(w * 0.5, h * 0.5)
        r = min(w, h) * 0.44
        accent = _mood_color(self._mood)
        rg = QRadialGradient(c - QPointF(4, 4), r * 1.4)
        rg.setColorAt(0.0, accent if self._hover else C.BR_SHINE)
        rg.setColorAt(0.55, C.BR_BASE)
        rg.setColorAt(1.0, C.BR_DARK)
        p.setBrush(QBrush(rg))
        p.setPen(QPen(accent, 2.0))
        p.drawEllipse(c, r, r)
        if not self._pixmap.isNull():
            clip = QPainterPath()
            clip.addEllipse(c, r - 4.0, r - 4.0)
            p.save()
            p.setClipPath(clip)
            pw, ph = self._pixmap.width(), self._pixmap.height()
            p.drawPixmap(QRectF(4, 4, w - 8, h - 8), self._pixmap, QRectF(pw * 0.22, 0, pw * 0.58, ph * 0.55))
            p.restore()


class GnomeAssistantController(QObject):
    """Управляет гномом, подсветкой кнопок, туром и базой знаний по всей программе."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self._window = window
        self._spotlight = SpotlightHighlightOverlay(window)
        self._widget = GnomeAssistantWidget(window)
        bubble = self._widget.speech_bubble()

        self._widget.clicked.connect(self._on_gnome_clicked)
        self._widget.toggle_bubble_requested.connect(self._on_toggle_bubble)
        self._widget.minimize_toggled.connect(self._on_minimize_toggled)
        self._widget.spotlight_toggled.connect(self._on_spotlight_toggled)
        self._widget.tour_requested.connect(self.start_tour)

        bubble.closed_clicked.connect(self._spotlight.clear)
        bubble.question_asked.connect(self.ask)
        bubble.tour_requested.connect(self.start_tour)
        bubble.tour_next_requested.connect(self.next_tour_step)
        bubble.tour_prev_requested.connect(self.prev_tour_step)
        bubble.contextual_requested.connect(self._on_contextual_requested)

        self._key_to_widget: Dict[str, QWidget] = {}
        self._widget_to_key: Dict[QObject, str] = {}
        self._cycle_index = -1
        self._tour_index = -1
        self._last_error = ""
        self._restore_timer = QTimer(self)
        self._restore_timer.setSingleShot(True)
        self._restore_timer.timeout.connect(self._restore_contextual)

        window.installEventFilter(self)
        for splitter in window.findChildren(QSplitter):
            splitter.splitterMoved.connect(self._on_splitter_moved)
        self._register_widgets()
        self._widget.show()
        self._widget.reposition()
        self.sync()
        self._raise_layers()

    def widget(self) -> GnomeAssistantWidget:
        return self._widget

    def spotlight(self) -> SpotlightHighlightOverlay:
        return self._spotlight

    def _register_widgets(self) -> None:
        panel_attrs: Tuple[Tuple[str, Tuple[Tuple[str, str], ...]], ...] = (
            ("left_panel", tuple((k, k) for k in (
                "btn_src", "btn_src_drive", "btn_src_clear", "src_edit",
                "btn_dest", "btn_dest_open", "btn_dest_clear", "dest_edit",
                "btn_scan", "btn_dedup", "btn_sort", "btn_pause",
                "btn_cancel", "btn_undo", "btn_preview",
                "system_info_btn", "expert_mode_btn", "log_btn",
                "lamp_scan", "lamp_dedup", "lamp_sort", "lamp_sys",
            ))),
            ("right_panel", tuple((k, k) for k in (
                "categories_box", "disk_info_widget", "optimizer_tips",
                "refresh_button", "summary_button",
            ))),
            ("center_panel", tuple((k, k) for k in (
                "ticker", "status_lbl", "cpu_gauge", "pressure_gauge",
                "search_edit", "error_check", "warn_check", "info_check",
                "done_check", "log_panel",
            ))),
            ("header", (
                ("nixie_files", "nixie_files"), ("nixie_size", "nixie_size"),
                ("nixie_dupes", "nixie_dupes"), ("nixie_speed", "nixie_speed"),
                ("_gear_big_l", "gear_big_l"), ("_gear_mid_l", "gear_mid_l"),
                ("_gear_small_l", "gear_small_l"), ("_gear_small_r", "gear_small_r"),
                ("_gear_mid_r", "gear_mid_r"), ("_gear_big_r", "gear_big_r"),
            )),
            ("bottom_bar", (
                ("progress", "locomotive"), ("percent_display", "percent_display"),
                ("eta_display", "eta_display"), ("datetime_display", "datetime_display"),
            )),
        )
        for panel_attr, mappings in panel_attrs:
            panel = getattr(self._window, panel_attr, None)
            if panel is None:
                continue
            for attr_name, key in mappings:
                w = getattr(panel, attr_name, None)
                if isinstance(w, QWidget):
                    self._bind_registered_widget(key, w)

        center = getattr(self._window, "center_panel", None)
        bars = getattr(center, "_bars", None) if center is not None else None
        if isinstance(bars, dict):
            for bar_key, key in (("scan", "bar_scan"), ("dedup", "bar_dedup"), ("sort", "bar_sort")):
                w = bars.get(bar_key)
                if isinstance(w, QWidget):
                    self._bind_registered_widget(key, w)

    def _bind_registered_widget(self, key: str, widget: QWidget) -> None:
        self._key_to_widget[key] = widget
        if key in WIDGET_HOVER_TIPS and widget not in self._widget_to_key:
            self._widget_to_key[widget] = key
            widget.installEventFilter(self)

    def _resolve_targets(self, keys: Tuple[str, ...]) -> List[QWidget]:
        return [self._key_to_widget[k] for k in keys if k in self._key_to_widget]

    @staticmethod
    def _ensure_targets_visible(targets: List[QWidget]) -> None:
        for target in targets:
            ancestor = target.parentWidget()
            while ancestor is not None:
                if isinstance(ancestor, QScrollArea):
                    ancestor.ensureWidgetVisible(target, 20, 20)
                ancestor = ancestor.parentWidget()

    def _on_splitter_moved(self, _pos: int, _index: int) -> None:
        self._sync_layout_overlay()

    def _sync_layout_overlay(self) -> None:
        self._spotlight.sync_geometry()
        self._widget.reposition()
        self._raise_layers()

    def _raise_layers(self) -> None:
        if self._window.isVisible() and not self._widget.isVisible():
            self._widget.show()
        self._spotlight.raise_()
        if self._widget.speech_bubble().isVisible():
            self._widget.speech_bubble().raise_()
        self._widget.raise_()

    def _apply_advice(self, advice: GnomeAdvice, force_show: bool = False, scroll_into_view: bool = False) -> None:
        self._widget.set_mood(advice.mood)
        should_show = force_show or not self._widget._was_hidden_bubble
        if should_show and not self._widget.is_minimized():
            targets = self._resolve_targets(advice.targets)
            if scroll_into_view and targets:
                self._ensure_targets_visible(targets)
            self._widget.show_tip(advice.title, advice.text, advice.mood)
            self._spotlight.set_targets(targets, _mood_color(advice.mood))
            self._raise_layers()
        else:
            self._spotlight.clear()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        etype = event.type()
        if obj is self._window and etype in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.WindowStateChange):
            self._sync_layout_overlay()
            QTimer.singleShot(0, self._sync_layout_overlay)
        elif obj in self._widget_to_key and self._widget._hover_tips_enabled and not self._widget.is_minimized():
            key = self._widget_to_key[obj]
            if etype == QEvent.Type.Enter:
                self._restore_timer.stop()
                if self._tour_index < 0 and not self._widget._was_hidden_bubble:
                    title, text = WIDGET_HOVER_TIPS[key]
                    self._apply_advice(GnomeAdvice(GnomeMood.GUIDE, title, text, (key,)))
            elif etype == QEvent.Type.Leave:
                if self._tour_index < 0 and not self._widget._was_hidden_bubble:
                    self._restore_timer.start(220)
        return False

    def start_tour(self) -> None:
        self._restore_timer.stop()
        if self._widget.is_minimized():
            self._widget.set_minimized(False)
        self._tour_index = 0
        self._show_tour_step()

    def next_tour_step(self) -> None:
        if self._tour_index < 0:
            self.start_tour()
            return
        if self._tour_index + 1 >= len(TOUR_STEPS):
            self.stop_tour()
            return
        self._tour_index += 1
        self._show_tour_step()

    def prev_tour_step(self) -> None:
        if self._tour_index <= 0:
            self._tour_index = 0
        else:
            self._tour_index -= 1
        self._show_tour_step()

    def stop_tour(self) -> None:
        self._tour_index = -1
        self._widget.speech_bubble().set_tour_progress(-1, len(TOUR_STEPS))
        self.sync(force_show=True)

    def _show_tour_step(self) -> None:
        step = TOUR_STEPS[self._tour_index]
        self._widget.speech_bubble().set_tour_progress(self._tour_index, len(TOUR_STEPS))
        self._apply_advice(step, force_show=True, scroll_into_view=True)

    def ask(self, query: str) -> GnomeAdvice:
        self._restore_timer.stop()
        self._tour_index = -1
        self._widget.speech_bubble().set_tour_progress(-1, len(TOUR_STEPS))
        lp = getattr(self._window, "left_panel", None)
        dest_valid = lp.is_dest_path_valid() if lp and hasattr(lp, "is_dest_path_valid") else True
        scan_res = getattr(self._window, "_last_scan_result", None)
        adv = answer_question(
            query,
            src_path=getattr(self._window, "_src_path", "") or "",
            dest_path=getattr(self._window, "_dest_path", "") or "",
            dest_valid=dest_valid,
            has_scan=scan_res is not None,
            scan_count=len(scan_res) if scan_res is not None else 0,
            operation_active=bool(getattr(self._window, "_operation_active", False)),
            paused=bool(getattr(self._window, "_paused", False)),
            current_mode=getattr(self._window, "_current_mode", None),
            completed_stages=set(getattr(self._window, "_completed_stages", set())),
        )
        self._apply_advice(adv, force_show=True, scroll_into_view=True)
        return adv

    def _on_gnome_clicked(self) -> None:
        self._restore_timer.stop()
        if not self._widget.speech_bubble().isVisible():
            self._cycle_index = -1
            self.sync(force_show=True)
            return
        if self._tour_index >= 0:
            self.next_tour_step()
            return
        self._cycle_index = (self._cycle_index + 1) % (len(CYCLE_TIPS) + 1)
        if self._cycle_index < len(CYCLE_TIPS):
            title, text = CYCLE_TIPS[self._cycle_index]
            self._apply_advice(GnomeAdvice(GnomeMood.GUIDE, title, text, ("btn_src", "btn_scan")), force_show=True)
        else:
            self.sync(force_show=True)

    def _on_toggle_bubble(self) -> None:
        if self._widget.speech_bubble().isVisible():
            self._widget.hide_bubble()
            self._spotlight.clear()
        else:
            self.sync(force_show=True)

    def _on_contextual_requested(self) -> None:
        self._tour_index = -1
        self._widget.speech_bubble().set_tour_progress(-1, len(TOUR_STEPS))
        self.sync(force_show=True)

    def _on_minimize_toggled(self, minimized: bool) -> None:
        if minimized:
            self._spotlight.clear()
        else:
            self.sync(force_show=True)

    def _on_spotlight_toggled(self, enabled: bool) -> None:
        self._spotlight.set_highlight_enabled(enabled)
        if enabled and self._widget.speech_bubble().isVisible():
            self._raise_layers()

    def _restore_contextual(self) -> None:
        if self._tour_index < 0 and not self._widget._was_hidden_bubble:
            self.sync()

    def set_animations_enabled(self, enabled: bool) -> None:
        self._widget.set_animations_enabled(enabled)
        self._spotlight.set_animations_enabled(enabled)

    def sync(self, last_error: Optional[str] = None, force_show: bool = False) -> None:
        if last_error is not None:
            self._last_error = last_error
        elif getattr(self._window, "_operation_active", False) or not getattr(self._window, "_src_path", ""):
            self._last_error = ""

        if self._tour_index >= 0 and not force_show:
            return

        lp = getattr(self._window, "left_panel", None)
        dest_valid = lp.is_dest_path_valid() if lp and hasattr(lp, "is_dest_path_valid") else True
        scan_res = getattr(self._window, "_last_scan_result", None)
        adv = compute_contextual_advice(
            src_path=getattr(self._window, "_src_path", "") or "",
            dest_path=getattr(self._window, "_dest_path", "") or "",
            dest_valid=dest_valid,
            has_scan=scan_res is not None,
            scan_count=len(scan_res) if scan_res is not None else 0,
            operation_active=bool(getattr(self._window, "_operation_active", False)),
            paused=bool(getattr(self._window, "_paused", False)),
            current_mode=getattr(self._window, "_current_mode", None),
            completed_stages=set(getattr(self._window, "_completed_stages", set())),
            last_error=self._last_error,
        )
        self._apply_advice(adv, force_show=force_show)


def attach_gnome_assistant(window) -> GnomeAssistantController:
    """Создаёт и привязывает умного гномика-помощника и подсветку к главному окну."""
    return GnomeAssistantController(window)
