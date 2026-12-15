"""Seviye ders ekranı (A1 Seviyesi): üniteler, dersler ve tamamlama."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import QWidget

from database.sqlite.content_repository import ContentRepository
from database.sqlite.repository import ProgressRepository
from ui.learning.rendering import sections_to_html
from ui.learning.two_pane_page import DetailData, ListEntry, ListGroup, TwoPaneLearningPage


class LessonSource:
    def __init__(self, level: str, content: ContentRepository, progress: ProgressRepository) -> None:
        self._level = level
        self._content = content
        self._progress = progress

    def summary(self) -> str:
        p = self._content.lesson_progress(self._level)
        if p.total == 0:
            return "Bu seviyede henüz yayımlanmış ders yok."
        return f"{p.done} / {p.total} ders tamamlandı (%{p.percent})"

    def groups(self) -> Sequence[ListGroup]:
        groups: dict[str, list[ListEntry]] = {}
        headings: dict[str, str] = {}
        for item in self._content.list_lessons(self._level):
            headings[item.unit_id] = item.unit_title
            groups.setdefault(item.unit_id, []).append(
                ListEntry(item.id, f"{item.order_number}. {item.title}", item.completed))
        return [ListGroup(heading=headings[unit], entries=tuple(entries))
                for unit, entries in groups.items()]

    def detail(self, item_id: int) -> DetailData:
        lesson = self._content.get_lesson(item_id)
        subtitle = lesson.unit_title
        if lesson.description:
            subtitle = f"{subtitle} · {lesson.description}"
        return DetailData(
            item_id=lesson.id,
            title=lesson.title,
            subtitle=subtitle,
            html=sections_to_html(lesson.sections),
            exercises=lesson.exercises,
            completed=lesson.completed,
            previous_id=lesson.previous_id,
            next_id=lesson.next_id,
        )

    def complete(self, item_id: int) -> None:
        self._progress.complete_lesson(item_id)


def create_lessons_page(level: str, content: ContentRepository, progress: ProgressRepository,
                        parent: QWidget | None = None) -> TwoPaneLearningPage:
    return TwoPaneLearningPage(f"{level} Seviyesi – Dersler",
                               LessonSource(level, content, progress), parent)
