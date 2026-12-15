"""Tek kart akışı: kelimeyi göster, anlamını aç, bildin mi bilmedin mi işaretle.

Her cevap `record(word_id, correct)` ile kaydedilir; aralıklı tekrar mantığı depodadır.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from database.sqlite.content_repository import WordItem
from ui.widgets import Card, make_label


class FlashcardWidget(QWidget):
    finished = Signal(int, int)  # doğru sayısı, toplam
    restart_requested = Signal()

    def __init__(self, record: Callable[[int, bool], None], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._record = record
        self._cards: list[WordItem] = []
        self._index = 0
        self._correct = 0
        self._revealed = False
        self._done = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self._progress = make_label("", "CardSub")
        layout.addWidget(self._progress)

        card = Card("Kart")
        self._front = make_label("", "CardValue")
        self._meta = make_label("", "CardSub")
        self._back = make_label("", "CardTitle")
        self._example = make_label("", "CardSub")
        for widget in (self._front, self._meta, self._back, self._example):
            card.add(widget)
        card.add_stretch()
        layout.addWidget(card)

        row = QHBoxLayout()
        self._reveal_btn = self._button("Anlamı göster", "Primary", self.reveal)
        self._know_btn = self._button("Bildim", None, lambda: self.answer(True))
        self._miss_btn = self._button("Bilemedim", None, lambda: self.answer(False))
        self._restart_btn = self._button("Yeni set başlat", "Primary", self.restart_requested.emit)
        for btn in (self._reveal_btn, self._know_btn, self._miss_btn, self._restart_btn):
            row.addWidget(btn)
        row.addStretch(1)
        layout.addLayout(row)

        self._summary = make_label("", "CardTitle")
        layout.addWidget(self._summary)
        layout.addStretch(1)

        self.load([])

    # ---- durum ---------------------------------------------------------------
    @property
    def current(self) -> WordItem | None:
        if self._done or self._index >= len(self._cards):
            return None
        return self._cards[self._index]

    @property
    def revealed(self) -> bool:
        return self._revealed

    @property
    def correct_count(self) -> int:
        return self._correct

    @property
    def is_finished(self) -> bool:
        return self._done

    @property
    def total(self) -> int:
        return len(self._cards)

    # ---- akış ------------------------------------------------------------------
    def load(self, cards: Sequence[WordItem]) -> None:
        self._cards = list(cards)
        self._index = 0
        self._correct = 0
        self._revealed = False
        self._done = False
        self._summary.setText("")
        self._restart_btn.setVisible(False)
        if not self._cards:
            self._front.setText("Kart yok")
            self._meta.setText("Bu seçimde gösterilecek kelime bulunamadı.")
            self._progress.setText("")
            self._back.setText("")
            self._example.setText("")
            self._set_buttons(reveal=False, answer=False)
            return
        self._show_current()

    def reveal(self) -> None:
        card = self.current
        if card is None or self._revealed:
            return
        self._revealed = True
        self._back.setText(card.turkish_meaning)
        self._example.setText(f"{card.example_sentence}\n{card.example_translation}")
        self._set_buttons(reveal=False, answer=True)

    def answer(self, correct: bool) -> None:
        card = self.current
        if card is None or not self._revealed:
            return
        self._record(card.id, correct)
        if correct:
            self._correct += 1
        self._index += 1
        self._revealed = False
        if self._index >= len(self._cards):
            self._finish()
        else:
            self._show_current()

    # ---- iç işleyiş -------------------------------------------------------------
    def _show_current(self) -> None:
        card = self._cards[self._index]
        self._progress.setText(f"{self._index + 1} / {len(self._cards)}")
        self._front.setText(card.display)
        meta = f"{card.word_type} · {card.category} · {card.level}"
        if card.plural:
            meta += f" · Çoğul: {card.plural}"
        self._meta.setText(meta)
        self._back.setText("")
        self._example.setText("")
        self._set_buttons(reveal=True, answer=False)

    def _finish(self) -> None:
        self._done = True
        total = len(self._cards)
        self._front.setText("Set tamamlandı")
        self._meta.setText("")
        self._back.setText("")
        self._example.setText("")
        self._progress.setText("")
        self._summary.setText(f"{self._correct} / {total} kelimeyi bildiniz.")
        self._set_buttons(reveal=False, answer=False)
        self._restart_btn.setVisible(True)
        self.finished.emit(self._correct, total)

    def _set_buttons(self, *, reveal: bool, answer: bool) -> None:
        self._reveal_btn.setEnabled(reveal)
        self._know_btn.setEnabled(answer)
        self._miss_btn.setEnabled(answer)
        self._reveal_btn.setVisible(not self._done)
        self._know_btn.setVisible(not self._done)
        self._miss_btn.setVisible(not self._done)

    @staticmethod
    def _button(text: str, object_name: str | None, slot: Callable[[], None]) -> QPushButton:
        button = QPushButton(text)
        if object_name:
            button.setObjectName(object_name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button
