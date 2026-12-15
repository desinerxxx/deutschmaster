"""Almanca Öğren: seviyelerin özeti ve ilgili bölümlere geçiş."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget

from config.settings import LEVELS
from database.sqlite.content_repository import ContentRepository
from ui.widgets import Card, make_label

# Seviyenin ders ekranının menü anahtarı.
LEVEL_NAV = {"A1": "a1", "A2": "a2", "B1": "b1"}


class LearnPage(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, content: ContentRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self._scroll)
        self.refresh()

    def refresh(self) -> None:
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)
        layout.addWidget(make_label("Almanca Öğren", "PageTitle"))
        layout.addWidget(make_label("Seviyeni seç, derslerini ve gramer konularını takip et.", "CardSub"))
        for level in LEVELS:
            layout.addWidget(self._level_card(level))
        layout.addStretch(1)
        self._scroll.setWidget(host)

    def _level_card(self, level: str) -> Card:
        lessons = self._content.lesson_progress(level)
        grammar = self._content.grammar_progress(level)
        card = Card(f"{level} Seviyesi")
        card.add(make_label(f"Dersler: {lessons.done} / {lessons.total}", "CardSub"))
        card.add(self._bar(lessons.percent))
        card.add(make_label(f"Gramer konuları: {grammar.done} / {grammar.total}", "CardSub"))
        card.add(self._bar(grammar.percent))
        row = QHBoxLayout()
        nav_key = LEVEL_NAV[level]
        row.addWidget(self._button(f"{level} derslerine git", lambda: self.navigate_requested.emit(nav_key)))
        row.addWidget(self._button("Gramer merkezine git", lambda: self.navigate_requested.emit("grammar")))
        row.addStretch(1)
        card.add(row)
        return card

    @staticmethod
    def _bar(percent: int) -> QProgressBar:
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(percent)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        return bar

    @staticmethod
    def _button(text: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button
