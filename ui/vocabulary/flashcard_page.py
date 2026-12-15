"""Flashcard: seçilen seviyeden 20 kelimelik çalışma seti (önce tekrar zamanı gelenler, sonra yeniler)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from database.models.base import utcnow
from database.sqlite.content_repository import ContentRepository
from database.sqlite.repository import ProgressRepository
from ui.vocabulary.flashcard_widget import FlashcardWidget
from ui.widgets import make_label

ALL_LEVELS = "Tümü"
SET_SIZE = 20


class FlashcardPage(QWidget):
    def __init__(self, content: ContentRepository, progress: ProgressRepository,
                 clock: Callable[[], dt.datetime] = utcnow, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        self._progress = progress
        self._clock = clock

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label("Flashcard", "PageTitle"))
        layout.addWidget(make_label(
            f"Her set en fazla {SET_SIZE} kelime içerir. Önce tekrar zamanı gelen kelimeler, "
            "sonra yeni kelimeler gelir.", "CardSub"))

        row = QHBoxLayout()
        row.addWidget(QLabel("Seviye:"))
        self._level = QComboBox()
        self._level.addItems([ALL_LEVELS, "A1", "A2", "B1"])
        row.addWidget(self._level)
        row.addStretch(1)
        layout.addLayout(row)

        self._card = FlashcardWidget(self._record)
        self._card.restart_requested.connect(self.start_set)
        layout.addWidget(self._card, 1)

        self.start_set()

    def refresh(self) -> None:
        """Devam eden bir set yoksa (biten ya da boş), yeni set hazırlar."""
        if self._card.current is None:
            self.start_set()

    def start_set(self) -> None:
        level = None if self._level.currentText() == ALL_LEVELS else self._level.currentText()
        cards = self._content.study_deck(self._clock(), level, SET_SIZE)
        self._card.load(cards)

    def _record(self, word_id: int, correct: bool) -> None:
        self._progress.record_vocabulary_answer(word_id, correct, now=self._clock())

    @property
    def card(self) -> FlashcardWidget:
        return self._card

    def set_level(self, level: str) -> None:
        self._level.setCurrentText(level)
