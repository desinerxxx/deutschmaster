"""İçerik okuma katmanı: dersler ve gramer konuları, tamamlanma durumu ve ilerleme özeti.

Yalnızca yayımlanmış içerik döner. Tamamlama yazma işlemleri ProgressRepository'dedir.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

import datetime as dt

from config.settings import LEVELS
from core.practice import Question
from database.models.tables import (
    Exam,
    GrammarTopic,
    Lesson,
    UserGrammarProgress,
    UserLessonProgress,
    UserVocabularyProgress,
    Vocabulary,
)
from database.sqlite.repository import LEARNED_REPETITION_LEVEL

@dataclass(frozen=True)
class ExamItem:
    id: int
    level: str
    title: str
    description: str
    passing_score: int
    questions: tuple[Question, ...]


@dataclass(frozen=True)
class DialogueLine:
    speaker: str
    de: str
    tr: str


@dataclass(frozen=True)
class Dialogue:
    key: str
    level: str
    lesson_title: str
    heading: str
    lines: tuple[DialogueLine, ...]

    @property
    def title(self) -> str:
        return f"{self.lesson_title} · {self.heading}"


STATUS_NEW = "yeni"
STATUS_LEARNING = "öğreniliyor"
STATUS_LEARNED = "öğrenildi"


@dataclass(frozen=True)
class WordItem:
    id: int
    german_word: str
    article: str | None
    plural: str | None
    word_type: str
    turkish_meaning: str
    example_sentence: str
    example_translation: str
    category: str
    level: str
    status: str
    next_review_at: dt.datetime | None

    @property
    def display(self) -> str:
        return f"{self.article} {self.german_word}" if self.article else self.german_word


@dataclass(frozen=True)
class LessonItem:
    id: int
    unit_id: str
    unit_title: str
    unit_order: int
    order_number: int
    title: str
    completed: bool


@dataclass(frozen=True)
class LessonDetail:
    id: int
    unit_title: str
    title: str
    description: str
    sections: tuple[dict[str, Any], ...]
    exercises: tuple[dict[str, Any], ...]
    completed: bool
    previous_id: int | None
    next_id: int | None


@dataclass(frozen=True)
class GrammarItem:
    id: int
    order_number: int
    title: str
    completed: bool


@dataclass(frozen=True)
class GrammarDetail:
    id: int
    title: str
    explanation: str
    examples: tuple[dict[str, str], ...]
    common_mistakes: tuple[str, ...]
    exercises: tuple[dict[str, Any], ...]
    completed: bool
    previous_id: int | None
    next_id: int | None


@dataclass(frozen=True)
class Progress:
    done: int
    total: int

    @property
    def percent(self) -> int:
        return round(self.done * 100 / self.total) if self.total else 0


class ContentRepository:
    def __init__(self, session_factory: sessionmaker[Session]):
        self._sessions = session_factory

    def levels_with_content(self) -> tuple[str, ...]:
        """İçinde yayımlanmış ders veya gramer konusu bulunan seviyeler (LEVELS sırasında)."""
        with self._sessions() as session:
            lesson_levels = set(session.scalars(
                select(Lesson.level).where(Lesson.is_published.is_(True))).all())
            grammar_levels = set(session.scalars(
                select(GrammarTopic.level).where(GrammarTopic.is_published.is_(True))).all())
        found = lesson_levels | grammar_levels
        return tuple(level for level in LEVELS if level in found)

    # ---- dersler ------------------------------------------------------------
    def list_lessons(self, level: str) -> tuple[LessonItem, ...]:
        with self._sessions() as session:
            rows = self._published_lessons(session, level)
            done = self._completed_lesson_ids(session)
        return tuple(
            LessonItem(
                id=lesson.id,
                unit_id=lesson.unit_id,
                unit_title=content["unit_title"],
                unit_order=content["unit_order"],
                order_number=lesson.order_number,
                title=lesson.title,
                completed=lesson.id in done,
            )
            for lesson, content in rows
        )

    def get_lesson(self, lesson_id: int) -> LessonDetail:
        with self._sessions() as session:
            lesson = session.get(Lesson, lesson_id)
            if lesson is None or not lesson.is_published:
                raise KeyError(lesson_id)
            rows = self._published_lessons(session, lesson.level)
            done = self._completed_lesson_ids(session)
        ids = [row.id for row, _ in rows]
        position = ids.index(lesson_id)
        content = json.loads(lesson.content)
        return LessonDetail(
            id=lesson.id,
            unit_title=content["unit_title"],
            title=lesson.title,
            description=lesson.description,
            sections=tuple(content["sections"]),
            exercises=tuple(content["exercises"]),
            completed=lesson_id in done,
            previous_id=ids[position - 1] if position > 0 else None,
            next_id=ids[position + 1] if position + 1 < len(ids) else None,
        )

    def lesson_progress(self, level: str) -> Progress:
        items = self.list_lessons(level)
        return Progress(done=sum(1 for i in items if i.completed), total=len(items))

    # ---- gramer -------------------------------------------------------------
    def list_grammar(self, level: str) -> tuple[GrammarItem, ...]:
        with self._sessions() as session:
            topics = self._published_topics(session, level)
            done = self._completed_topic_ids(session)
        return tuple(
            GrammarItem(id=t.id, order_number=t.order_number, title=t.title, completed=t.id in done)
            for t in topics
        )

    def get_grammar(self, topic_id: int) -> GrammarDetail:
        with self._sessions() as session:
            topic = session.get(GrammarTopic, topic_id)
            if topic is None or not topic.is_published:
                raise KeyError(topic_id)
            topics = self._published_topics(session, topic.level)
            done = self._completed_topic_ids(session)
        ids = [t.id for t in topics]
        position = ids.index(topic_id)
        return GrammarDetail(
            id=topic.id,
            title=topic.title,
            explanation=topic.explanation,
            examples=tuple(json.loads(topic.examples)),
            common_mistakes=tuple(json.loads(topic.common_mistakes)),
            exercises=tuple(json.loads(topic.exercises)),
            completed=topic_id in done,
            previous_id=ids[position - 1] if position > 0 else None,
            next_id=ids[position + 1] if position + 1 < len(ids) else None,
        )

    def grammar_progress(self, level: str) -> Progress:
        items = self.list_grammar(level)
        return Progress(done=sum(1 for i in items if i.completed), total=len(items))

    # ---- sınavlar --------------------------------------------------------------
    def exams(self, level: str) -> tuple[ExamItem, ...]:
        with self._sessions() as session:
            rows = session.scalars(
                select(Exam).where(Exam.level == level, Exam.is_published.is_(True)).order_by(Exam.id)
            ).all()
            return tuple(
                ExamItem(
                    id=row.id,
                    level=row.level,
                    title=row.title,
                    description=row.description,
                    passing_score=row.passing_score,
                    questions=tuple(
                        Question(question=q["question"], options=tuple(q["options"]),
                                 answer=q["answer"], explanation=q["explanation"])
                        for q in json.loads(row.questions)
                    ),
                )
                for row in rows
            )

    # ---- diyaloglar (dinleme ve konuşma) -------------------------------------
    def dialogues(self, level: str) -> tuple[Dialogue, ...]:
        """Seviyedeki tüm ders diyalogları, ders sırasına göre."""
        with self._sessions() as session:
            rows = self._published_lessons(session, level)
        result: list[Dialogue] = []
        for lesson, content in rows:
            for section in content["sections"]:
                if section.get("type") != "dialogue":
                    continue
                lines = tuple(
                    DialogueLine(speaker=line["speaker"], de=line["de"], tr=line["tr"])
                    for line in section["lines"]
                )
                result.append(Dialogue(
                    key=f"{lesson.id}:{len(result)}",
                    level=level,
                    lesson_title=lesson.title,
                    heading=section.get("heading", "Diyalog"),
                    lines=lines,
                ))
        return tuple(result)

    # ---- kelimeler ----------------------------------------------------------
    def words(self, level: str | None = None, search: str = "") -> tuple[WordItem, ...]:
        """Kelimeler, öğrenme durumuyla birlikte. Seviye ve arama metni isteğe bağlıdır."""
        needle = search.strip().casefold()
        items = [w for w in self._all_words() if level is None or w.level == level]
        if needle:
            items = [w for w in items
                     if needle in w.german_word.casefold() or needle in w.turkish_meaning.casefold()]
        return tuple(items)

    def word_summary(self, level: str | None = None) -> dict[str, int]:
        counts = {STATUS_NEW: 0, STATUS_LEARNING: 0, STATUS_LEARNED: 0}
        for word in self.words(level):
            counts[word.status] += 1
        counts["toplam"] = sum(counts.values())
        return counts

    def due_count(self, now: dt.datetime, level: str | None = None) -> int:
        return len(self.due_words(now, level))

    def due_words(self, now: dt.datetime, level: str | None = None,
                  limit: int | None = None) -> tuple[WordItem, ...]:
        """Tekrar zamanı gelmiş kelimeler, en eskiden en yeniye sıralı."""
        due = [w for w in self._all_words()
               if w.next_review_at is not None and w.next_review_at <= now
               and (level is None or w.level == level)]
        due.sort(key=lambda w: w.next_review_at)
        return tuple(due[:limit] if limit else due)

    def study_deck(self, now: dt.datetime, level: str | None = None,
                   limit: int = 20) -> tuple[WordItem, ...]:
        """Önce tekrar zamanı gelen kelimeler, sonra yeni kelimeler; en fazla limit kadar."""
        due = list(self.due_words(now, level))
        new = [w for w in self._all_words()
               if w.status == STATUS_NEW and (level is None or w.level == level)]
        return tuple((due + new)[:limit])

    def _all_words(self) -> list[WordItem]:
        with self._sessions() as session:
            rows = session.execute(
                select(Vocabulary, UserVocabularyProgress)
                .outerjoin(UserVocabularyProgress,
                           UserVocabularyProgress.vocabulary_id == Vocabulary.id)
                .order_by(Vocabulary.level, Vocabulary.german_word)
            ).all()
        items: list[WordItem] = []
        for word, progress in rows:
            if progress is None:
                status, next_review = STATUS_NEW, None
            elif progress.repetition_level >= LEARNED_REPETITION_LEVEL:
                status, next_review = STATUS_LEARNED, progress.next_review_at
            else:
                status, next_review = STATUS_LEARNING, progress.next_review_at
            items.append(WordItem(
                id=word.id, german_word=word.german_word, article=word.article,
                plural=word.plural, word_type=word.word_type,
                turkish_meaning=word.turkish_meaning, example_sentence=word.example_sentence,
                example_translation=word.example_translation, category=word.category,
                level=word.level, status=status, next_review_at=next_review,
            ))
        return items

    # ---- yardımcılar --------------------------------------------------------
    @staticmethod
    def _published_lessons(session: Session, level: str) -> list[tuple[Lesson, dict[str, Any]]]:
        lessons = session.scalars(
            select(Lesson).where(Lesson.level == level, Lesson.is_published.is_(True))
        ).all()
        pairs = [(lesson, json.loads(lesson.content)) for lesson in lessons]
        pairs.sort(key=lambda p: (p[1]["unit_order"], p[0].order_number))
        return pairs

    @staticmethod
    def _published_topics(session: Session, level: str) -> list[GrammarTopic]:
        return list(session.scalars(
            select(GrammarTopic)
            .where(GrammarTopic.level == level, GrammarTopic.is_published.is_(True))
            .order_by(GrammarTopic.order_number)
        ).all())

    @staticmethod
    def _completed_lesson_ids(session: Session) -> set[int]:
        return set(session.scalars(select(UserLessonProgress.lesson_id)).all())

    @staticmethod
    def _completed_topic_ids(session: Session) -> set[int]:
        return set(session.scalars(select(UserGrammarProgress.grammar_topic_id)).all())
