# -*- coding: utf-8 -*-
"""
Модуль: optimizer_tips_text_widget.py
Слой: presentation.gui.widgets
Назначение: Текстовый виджет советов оптимизатора (стиль бортового журнала).
Без карточек, только информационный текст.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QColor, QBrush, QLinearGradient, QPen, QFont
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QLabel, QFrame
from src.presentation.gui.theme import C

class OptimizerTipsTextWidget(QWidget):
    """Текстовый виджет советов оптимизатора (стиль журнала)."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tips = []
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Заголовок
        self.header = QLabel("💡 СОВЕТЫ ОПТИМИЗАТОРА")
        self.header.setFixedHeight(28)
        self.header.setStyleSheet(
            "font-family:Georgia; font-size:14px; font-weight:bold; "
            "color:#e8c848; letter-spacing:2px; background:#1a0c04; "
            "border-bottom:1px solid #3a2008;"
        )
        layout.addWidget(self.header)
        
        # Текстовое поле (стиль лога)
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet("""
QTextEdit {
    background: #0d0804;
    color: #d4b060;
    font-family: 'Courier New';
    font-size: 11px;
    border: none;
    selection-background-color: #3a2808;
}
QScrollBar:vertical {
    background: #0d0804;
    width: 12px;
    border: none;
}
QScrollBar::handle:vertical {
    background: #3a2808;
    border-radius: 3px;
    min-height: 25px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
""")
        self.text_edit.setMinimumHeight(80)
        self.text_edit.setMaximumHeight(150)
        layout.addWidget(self.text_edit, 1)
        
        self.setMinimumHeight(120)
        self.setMaximumHeight(200)
        
    def set_tips(self, tips: list):
        """Устанавливает список советов (текстовые строки)."""
        self._tips = tips
        self._update_display()
        
    def add_tip(self, tip: str):
        """Добавляет один совет."""
        self._tips.append(tip)
        self._update_display()
        
    def clear_tips(self):
        """Очищает все советы."""
        self._tips = []
        self._update_display()
        
    def _update_display(self):
        """Обновляет отображение советов."""
        if not self._tips:
            self.text_edit.setHtml(
                '<span style="color:#6a5030;">[Нет рекомендаций. Система работает оптимально.]</span>'
            )
        else:
            lines = []
            for tip in self._tips:
                # Определяем тип совета по ключевым словам
                if "КРИТИЧНО" in tip or "МАЛО МЕСТА" in tip:
                    color = "#e83010"
                    prefix = "⚠️"
                elif "ВНИМАНИЕ" in tip or "ЗАПОЛНЕНИЕ" in tip:
                    color = "#e8a020"
                    prefix = "⚡"
                else:
                    color = "#40e820"
                    prefix = "✓"
                
                lines.append(f'<span style="color:{color};">{prefix} {tip}</span>')
            
            self.text_edit.setHtml("<br>".join(lines))
            
        # Прокрутка вниз
        scrollbar = self.text_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        
    def paintEvent(self, _):
        p = QPainter(self)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#0d0804"))
        g.setColorAt(1, QColor("#110a04"))
        p.fillRect(0, 0, w, h, QBrush(g))
        p.setPen(QPen(C.BR_SHADOW, 1))
        p.drawRect(0, 0, w - 1, h - 1)
        p.end()
