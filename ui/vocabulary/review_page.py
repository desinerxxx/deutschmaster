"""Günlük Tekrar: bugün tekrar zamanı gelmiş kelimeler."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from database.models.base import utcnow
from database.sqlite.content_repository import ContentRepository
from database.sqlite.repository import ProgressRepository
from ui.vocabulary.flashcard_widget import FlashcardWidget
from ui.widgets import make_label

REVIEW_LIMIT = 50


class ReviewPage(QWidget):
    def __init__(self, content: ContentRepository, progress: ProgressRepository,
                 clock: Callable[[], dt.datetime] = utcnow, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        self._progress = progress
        self._clock = clock
        self._session_active = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label("Günlük Tekrar", "PageTitle"))
        self._info = make_label("", "CardSub")
        layout.addWidget(self._info)

        row = QHBoxLayout()
        self._start_btn = QPushButton("Tekrarı başlat")
        self._start_btn.setObjectName("Primary")
        self._start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._start_btn.clicked.connect(lambda _checked=False: self.start_review())
        row.addWidget(self._start_btn)
        row.addStretch(1)
        layout.addLayout(row)

        self._card = FlashcardWidget(self._record)
        self._card.restart_requested.connect(self.start_review)
        self._card.finished.connect(lambda _c, _t: self.refresh())
        layout.addWidget(self._card, 1)

        self.refresh()

    def refresh(self) -> None:
        """Tekrar sayısını ve düğme durumunu günceller. Oturum yoksa kart gizlenir."""
        due = self._content.due_count(self._clock())
        self._card.setVisible(self._session_active)
        if self._session_active:
            self._info.setText(f"Bu oturumda {self._card.total} kelime. Bugün kalan tekrar: {due}.")
        elif due:
            self._info.setText(f"Bugün tekrar edilecek {due} kelime.")
        else:
            self._info.setText("Bugün için tekrar zamanı gelmiş kelime yok.")
        self._start_btn.setEnabled(due > 0)

    def start_review(self) -> None:
        cards = self._content.due_words(self._clock(), limit=REVIEW_LIMIT)
        self._session_active = True
        self._card.load(cards)
        self.refresh()

    def _record(self, word_id: int, correct: bool) -> None:
        self._progress.record_vocabulary_answer(word_id, correct, now=self._clock())

    @property
    def card(self) -> FlashcardWidget:
        return self._card
