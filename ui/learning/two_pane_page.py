"""Liste + ayrıntı sayfası: ders ve gramer ekranlarının ortak yapısı.

Kaynak (LearningSource) veriyi ve tamamlama işlemini sağlar; bu sınıf yalnızca gösterir.
Arayüz iş mantığı içermez: tamamlama koşulu alıştırma setinden gelir, kayıt depoya yazılır.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any, Protocol

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ui.learning.exercise_set import ExerciseSet
from ui.widgets import Card, make_label


@dataclass(frozen=True)
class DetailData:
    item_id: int
    title: str
    subtitle: str
    html: str
    exercises: tuple[dict[str, Any], ...]
    completed: bool
    previous_id: int | None
    next_id: int | None


@dataclass(frozen=True)
class ListEntry:
    item_id: int
    label: str
    completed: bool


@dataclass(frozen=True)
class ListGroup:
    heading: str
    entries: tuple[ListEntry, ...]


class LearningSource(Protocol):
    def summary(self) -> str: ...
    def groups(self) -> Sequence[ListGroup]: ...
    def detail(self, item_id: int) -> DetailData: ...
    def complete(self, item_id: int) -> None: ...


class LearningDetailView(QWidget):
    back_requested = Signal()
    previous_requested = Signal(int)
    next_requested = Signal(int)
    complete_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data: DetailData | None = None
        self._all_correct = False
        self._exercises: ExerciseSet | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        nav = QHBoxLayout()
        self._back = self._button("← Listeye dön", self.back_requested.emit)
        self._prev = self._button("‹ Önceki", self._go_previous)
        self._next = self._button("Sonraki ›", self._go_next)
        nav.addWidget(self._back)
        nav.addStretch(1)
        nav.addWidget(self._prev)
        nav.addWidget(self._next)
        outer.addLayout(nav)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(4, 8, 16, 16)
        layout.setSpacing(12)

        self._title = make_label("", "PageTitle")
        self._subtitle = make_label("", "CardSub")
        self._body = QLabel()
        self._body.setWordWrap(True)
        self._body.setTextFormat(Qt.TextFormat.RichText)
        self._body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._exercise_heading = make_label("Alıştırmalar", "CardTitle")
        self._exercise_host = QVBoxLayout()
        self._hint = make_label("", "CardSub")
        self._complete = self._button("Tamamla", self.complete_requested.emit)
        self._complete.setObjectName("Primary")

        footer = QHBoxLayout()
        footer.addWidget(self._complete)
        footer.addStretch(1)

        layout.addWidget(self._title)
        layout.addWidget(self._subtitle)
        layout.addWidget(self._body)
        layout.addWidget(self._exercise_heading)
        layout.addLayout(self._exercise_host)
        layout.addWidget(self._hint)
        layout.addLayout(footer)
        layout.addStretch(1)

        scroll.setWidget(host)
        outer.addWidget(scroll, 1)

    # ---- gösterim ---------------------------------------------------------------
    def show_detail(self, data: DetailData) -> None:
        self._data = data
        self._title.setText(data.title)
        self._subtitle.setText(data.subtitle)
        self._body.setText(data.html)
        self._prev.setEnabled(data.previous_id is not None)
        self._next.setEnabled(data.next_id is not None)
        self._all_correct = False
        self._replace_exercises(data.exercises)
        self._update_complete_state()

    def set_completed(self) -> None:
        if self._data is not None:
            self._data = replace(self._data, completed=True)
        self._update_complete_state()

    @property
    def data(self) -> DetailData | None:
        return self._data

    @property
    def exercises(self) -> ExerciseSet | None:
        return self._exercises

    # ---- iç işleyiş -------------------------------------------------------------
    def _replace_exercises(self, exercises: Sequence[dict[str, Any]]) -> None:
        while self._exercise_host.count():
            widget = self._exercise_host.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self._exercises = ExerciseSet(exercises)
        self._exercises.changed.connect(self._on_exercises_changed)
        self._exercise_host.addWidget(self._exercises)

    def _on_exercises_changed(self, all_correct: bool) -> None:
        self._all_correct = all_correct
        self._update_complete_state()

    def _update_complete_state(self) -> None:
        completed = bool(self._data and self._data.completed)
        if completed:
            self._complete.setText("Tamamlandı ✓")
            self._complete.setEnabled(False)
            self._hint.setText("Bu içerik tamamlandı.")
            return
        self._complete.setText("Tamamla")
        self._complete.setEnabled(self._all_correct)
        self._hint.setText(
            "" if self._all_correct
            else "Tamamlamak için tüm soruları doğru yanıtlayın ve Kontrol et'e basın."
        )

    def _go_previous(self) -> None:
        if self._data is not None and self._data.previous_id is not None:
            self.previous_requested.emit(self._data.previous_id)

    def _go_next(self) -> None:
        if self._data is not None and self._data.next_id is not None:
            self.next_requested.emit(self._data.next_id)

    @staticmethod
    def _button(text: str, slot: Any) -> QPushButton:
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button


class TwoPaneLearningPage(QWidget):
    def __init__(self, title: str, source: LearningSource, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._source = source
        self._open_id: int | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._stack = QStackedWidget()
        outer.addWidget(self._stack)

        self._list_scroll = QScrollArea()
        self._list_scroll.setWidgetResizable(True)
        self._list_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._stack.addWidget(self._list_scroll)

        self._detail = LearningDetailView()
        self._detail.back_requested.connect(self.show_list)
        self._detail.previous_requested.connect(self.open_item)
        self._detail.next_requested.connect(self.open_item)
        self._detail.complete_requested.connect(self._on_complete)
        self._stack.addWidget(self._detail)

        self.refresh()

    # ---- liste ----------------------------------------------------------------
    def refresh(self) -> None:
        """Liste ve tamamlanma işaretlerini kaynaktan yeniden yükler."""
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)
        layout.addWidget(make_label(self._title, "PageTitle"))
        layout.addWidget(make_label(self._source.summary(), "CardSub"))
        for group in self._source.groups():
            card = Card(group.heading)
            for entry in group.entries:
                mark = "✓" if entry.completed else "○"
                button = QPushButton(f"{mark}   {entry.label}")
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setStyleSheet("text-align: left; padding: 8px 12px;")
                button.clicked.connect(
                    lambda _checked=False, item_id=entry.item_id: self.open_item(item_id))
                card.add(button)
            layout.addWidget(card)
        layout.addStretch(1)
        self._list_scroll.setWidget(host)
        # Sayfaya her girişte ders listesi açılır; önceki ayrıntı ekranı kalmaz.
        self._open_id = None
        self._stack.setCurrentWidget(self._list_scroll)

    def show_list(self) -> None:
        self.refresh()

    # ---- ayrıntı --------------------------------------------------------------
    def open_item(self, item_id: int) -> None:
        self._open_id = item_id
        self._detail.show_detail(self._source.detail(item_id))
        self._stack.setCurrentWidget(self._detail)

    def _on_complete(self) -> None:
        if self._open_id is None:
            return
        self._source.complete(self._open_id)
        self._detail.set_completed()

    # ---- test ve durum -------------------------------------------------------
    @property
    def detail_view(self) -> LearningDetailView:
        return self._detail

    @property
    def showing_detail(self) -> bool:
        return self._stack.currentWidget() is self._detail
