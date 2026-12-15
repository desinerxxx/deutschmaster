"""Dinleme ve Konuşma: ders diyaloglarını Almanca sesle dinleme ve satır satır yüksek sesle tekrar.

Konuşmanız değerlendirilmez. Uygulama yalnızca metni okur; tekrarı siz kendiniz kontrol edersiniz.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import LEVELS
from core.speech import SpeechService
from database.sqlite.content_repository import ContentRepository, Dialogue
from ui.widgets import Card, make_label

NO_DIALOGUE = "Bu seviyede diyalog bulunamadı."
SPEECH_NOTE = "Konuşmanız değerlendirilmez: satırı yüksek sesle tekrar edin, sonra kendiniz kontrol edin."


MODE_TITLES = {
    "listening": ("Dinleme", "Satırı dinleyin, sonra çeviriyle karşılaştırın."),
    "speaking": ("Konuşma", "Satırı dinleyip yüksek sesle tekrar edin, ardından sonraki satıra geçin."),
}


class ListenSpeakPage(QWidget):
    def __init__(self, content: ContentRepository, speech: SpeechService,
                 mode: str = "listening", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        self._speech = speech
        self._dialogues: tuple[Dialogue, ...] = ()
        self._index = 0
        self._show_translation = False
        title, hint = MODE_TITLES.get(mode, MODE_TITLES["listening"])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label(title, "PageTitle"))
        layout.addWidget(make_label(hint, "CardSub", wrap=True))
        self._speech_status = make_label("", "CardSub", wrap=True)
        layout.addWidget(self._speech_status)

        row = QHBoxLayout()
        self._level = QComboBox()
        self._level.addItems(list(LEVELS))
        self._level.currentIndexChanged.connect(lambda _i: self._load_level())
        self._dialogue = QComboBox()
        self._dialogue.currentIndexChanged.connect(lambda _i: self._select_dialogue())
        row.addWidget(QLabel("Seviye:"))
        row.addWidget(self._level)
        row.addWidget(QLabel("Diyalog:"))
        row.addWidget(self._dialogue, 1)
        layout.addLayout(row)

        card = Card("Satır")
        self._position = make_label("", "CardSub")
        self._speaker = make_label("", "CardTitle")
        self._line = make_label("", "CardValue", wrap=True)
        self._translation = make_label("", "CardSub", wrap=True)
        for widget in (self._position, self._speaker, self._line, self._translation):
            card.add(widget)
        card.add_stretch()
        layout.addWidget(card, 1)

        controls = QHBoxLayout()
        self._prev_btn = self._button("Önceki satır", self.previous_line)
        self._listen_btn = self._button("Satırı dinle", self.listen_line, primary=True)
        self._next_btn = self._button("Sonraki satır", self.next_line)
        self._toggle_btn = self._button("Çeviriyi göster", self.toggle_translation)
        self._all_btn = self._button("Tüm diyaloğu dinle", self.listen_dialogue)
        for btn in (self._prev_btn, self._listen_btn, self._next_btn, self._toggle_btn, self._all_btn):
            controls.addWidget(btn)
        controls.addStretch(1)
        layout.addLayout(controls)

        layout.addWidget(make_label(SPEECH_NOTE, "CardSub", wrap=True))

        self._speech_status.setText(
            "Almanca ses hazır." if self._speech.available else self._speech.unavailable_reason
        )
        self._listen_btn.setEnabled(self._speech.available)
        self._all_btn.setEnabled(self._speech.available)
        self._load_level()

    # ---- veri ----------------------------------------------------------------
    def refresh(self) -> None:
        self._load_level(keep_selection=True)

    def _load_level(self, keep_selection: bool = False) -> None:
        previous = self._current_key() if keep_selection else None
        self._dialogues = self._content.dialogues(self._level.currentText())
        self._dialogue.blockSignals(True)
        self._dialogue.clear()
        for dialogue in self._dialogues:
            self._dialogue.addItem(dialogue.title)
        self._dialogue.blockSignals(False)
        if previous is not None:
            keys = [d.key for d in self._dialogues]
            if previous in keys:
                self._dialogue.setCurrentIndex(keys.index(previous))
        self._index = 0
        self._select_dialogue()

    def _current_key(self) -> str | None:
        current = self.current_dialogue
        return current.key if current else None

    @property
    def current_dialogue(self) -> Dialogue | None:
        row = self._dialogue.currentIndex()
        if 0 <= row < len(self._dialogues):
            return self._dialogues[row]
        return None

    @property
    def line_index(self) -> int:
        return self._index

    # ---- gezinme ---------------------------------------------------------------
    def _select_dialogue(self) -> None:
        self._index = 0
        self._show_translation = False
        self._render()

    def next_line(self) -> None:
        dialogue = self.current_dialogue
        if dialogue and self._index < len(dialogue.lines) - 1:
            self._index += 1
            self._show_translation = False
            self._render()

    def previous_line(self) -> None:
        if self._index > 0:
            self._index -= 1
            self._show_translation = False
            self._render()

    def toggle_translation(self) -> None:
        self._show_translation = not self._show_translation
        self._render()

    # ---- ses -------------------------------------------------------------------
    def listen_line(self) -> None:
        dialogue = self.current_dialogue
        if dialogue:
            self._speech.say(dialogue.lines[self._index].de)

    def listen_dialogue(self) -> None:
        dialogue = self.current_dialogue
        if dialogue:
            self._speech.say(". ".join(line.de for line in dialogue.lines))

    # ---- görünüm ---------------------------------------------------------------
    def _render(self) -> None:
        dialogue = self.current_dialogue
        has = dialogue is not None
        if not has:
            self._position.setText(NO_DIALOGUE)
            self._speaker.setText("")
            self._line.setText("")
            self._translation.setText("")
        else:
            line = dialogue.lines[self._index]
            total = len(dialogue.lines)
            self._position.setText(f"Satır {self._index + 1} / {total}")
            self._speaker.setText(line.speaker)
            self._line.setText(line.de)
            self._translation.setText(line.tr if self._show_translation else "")
        self._toggle_btn.setText("Çeviriyi gizle" if self._show_translation else "Çeviriyi göster")
        self._prev_btn.setEnabled(has and self._index > 0)
        self._next_btn.setEnabled(has and self._index < len(dialogue.lines) - 1)
        self._listen_btn.setEnabled(has and self._speech.available)
        self._all_btn.setEnabled(has and self._speech.available)
        self._toggle_btn.setEnabled(has)

    @staticmethod
    def _button(text: str, slot, primary: bool = False) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setObjectName("Primary")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button
