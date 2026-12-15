"""Gramer Merkezi ekranı: konu listesi, açıklama, örnekler, sık hatalar ve alıştırmalar."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QVBoxLayout, QWidget

from database.sqlite.content_repository import ContentRepository, GrammarDetail
from database.sqlite.repository import ProgressRepository
from ui.learning.rendering import bullets, heading, paragraph, table
from ui.learning.two_pane_page import DetailData, ListEntry, ListGroup, TwoPaneLearningPage
from ui.widgets import make_label


def grammar_html(detail: GrammarDetail) -> str:
    parts = [paragraph(detail.explanation)]
    if detail.examples:
        parts.append(heading("Örnekler"))
        parts.append(table(["Almanca", "Türkçe"],
                           [[example["de"], example["tr"]] for example in detail.examples]))
    if detail.common_mistakes:
        parts.append(heading("Sık yapılan hatalar"))
        parts.append(bullets(detail.common_mistakes))
    return "".join(parts)


class GrammarSource:
    def __init__(self, level: str, content: ContentRepository, progress: ProgressRepository) -> None:
        self._level = level
        self._content = content
        self._progress = progress

    @property
    def level(self) -> str:
        return self._level

    def set_level(self, level: str) -> None:
        self._level = level

    def summary(self) -> str:
        p = self._content.grammar_progress(self._level)
        if p.total == 0:
            return "Bu seviyede henüz yayımlanmış gramer konusu yok."
        return f"{p.done} / {p.total} konu tamamlandı (%{p.percent})"

    def groups(self) -> Sequence[ListGroup]:
        entries = tuple(
            ListEntry(item.id, f"{item.order_number}. {item.title}", item.completed)
            for item in self._content.list_grammar(self._level)
        )
        if not entries:
            return ()
        return (ListGroup(heading=f"{self._level} gramer konuları", entries=entries),)

    def detail(self, item_id: int) -> DetailData:
        topic = self._content.get_grammar(item_id)
        return DetailData(
            item_id=topic.id,
            title=topic.title,
            subtitle=f"{self._level} · Gramer",
            html=grammar_html(topic),
            exercises=topic.exercises,
            completed=topic.completed,
            previous_id=topic.previous_id,
            next_id=topic.next_id,
        )

    def complete(self, item_id: int) -> None:
        self._progress.complete_grammar(item_id)


class GrammarHostPage(QWidget):
    """Seviye seçicili gramer sayfası. Seçilen seviyenin konuları listelenir."""

    def __init__(self, levels: Sequence[str], content: ContentRepository,
                 progress: ProgressRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if not levels:
            raise ValueError("En az bir seviye gerekli")
        self._source = GrammarSource(levels[0], content, progress)
        self._page = TwoPaneLearningPage("Gramer Merkezi", self._source)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.setContentsMargins(32, 20, 32, 0)
        row.addWidget(make_label("Seviye:", "CardSub"))
        self._combo = QComboBox()
        self._combo.addItems(list(levels))
        self._combo.currentTextChanged.connect(self._on_level_changed)
        row.addWidget(self._combo)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addWidget(self._page, 1)

    @property
    def level(self) -> str:
        return self._source.level

    def refresh(self) -> None:
        self._page.show_list()

    def open_item(self, item_id: int) -> None:
        self._page.open_item(item_id)

    @property
    def detail_view(self):
        return self._page.detail_view

    def _on_level_changed(self, level: str) -> None:
        self._source.set_level(level)
        self._page.show_list()


def create_grammar_page(levels: Sequence[str], content: ContentRepository, progress: ProgressRepository,
                        parent: QWidget | None = None) -> GrammarHostPage:
    return GrammarHostPage(levels, content, progress, parent)
