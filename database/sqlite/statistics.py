"""İstatistikler: seviye bazlı ilerleme, çalışma süresi ve sınav geçmişi. Yalnızca okuma yapar."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from config.settings import LEVELS
from database.models.tables import (
    Exam,
    Lesson,
    StudySession,
    UserExamResult,
    UserGrammarProgress,
    UserLessonProgress,
    UserVocabularyProgress,
    Vocabulary,
    GrammarTopic,
)
from database.sqlite.repository import LEARNED_REPETITION_LEVEL


@dataclass(frozen=True)
class LevelStats:
    level: str
    lessons_done: int
    lessons_total: int
    grammar_done: int
    grammar_total: int
    words_learned: int
    words_total: int


@dataclass(frozen=True)
class ExamAttempt:
    level: str
    exam_title: str
    score: int
    passing_score: int
    completed_at: dt.datetime

    @property
    def passed(self) -> bool:
        return self.score >= self.passing_score


@dataclass(frozen=True)
class Statistics:
    levels: tuple[LevelStats, ...]
    total_minutes: int
    minutes_last_7_days: int
    study_days: int
    attempts: tuple[ExamAttempt, ...]

    @property
    def average_score(self) -> float | None:
        if not self.attempts:
            return None
        return sum(a.score for a in self.attempts) / len(self.attempts)

    @property
    def best_score(self) -> int | None:
        return max((a.score for a in self.attempts), default=None)


def build_statistics(sessions: sessionmaker[Session], today: dt.date | None = None) -> Statistics:
    today = today or dt.date.today()
    since = today - dt.timedelta(days=6)
    with sessions() as session:
        levels = tuple(_level_stats(session, level) for level in LEVELS)
        total_minutes = session.scalar(select(func.coalesce(func.sum(StudySession.minutes), 0))) or 0
        last_week = session.scalar(
            select(func.coalesce(func.sum(StudySession.minutes), 0))
            .where(StudySession.study_date >= since)
        ) or 0
        study_days = session.scalar(select(func.count(func.distinct(StudySession.study_date)))) or 0
        rows = session.execute(
            select(UserExamResult, Exam)
            .join(Exam, Exam.id == UserExamResult.exam_id)
            .order_by(UserExamResult.completed_at.desc(), UserExamResult.id.desc())
        ).all()
        attempts = tuple(
            ExamAttempt(level=exam.level, exam_title=exam.title, score=result.score,
                        passing_score=exam.passing_score, completed_at=result.completed_at)
            for result, exam in rows
        )
    return Statistics(
        levels=levels,
        total_minutes=int(total_minutes),
        minutes_last_7_days=int(last_week),
        study_days=int(study_days),
        attempts=attempts,
    )


def _level_stats(session: Session, level: str) -> LevelStats:
    lessons_total = session.scalar(select(func.count(Lesson.id)).where(
        Lesson.level == level, Lesson.is_published.is_(True))) or 0
    lessons_done = session.scalar(
        select(func.count(UserLessonProgress.id))
        .join(Lesson, Lesson.id == UserLessonProgress.lesson_id)
        .where(Lesson.level == level)) or 0
    grammar_total = session.scalar(select(func.count(GrammarTopic.id)).where(
        GrammarTopic.level == level, GrammarTopic.is_published.is_(True))) or 0
    grammar_done = session.scalar(
        select(func.count(UserGrammarProgress.id))
        .join(GrammarTopic, GrammarTopic.id == UserGrammarProgress.grammar_topic_id)
        .where(GrammarTopic.level == level)) or 0
    words_total = session.scalar(select(func.count(Vocabulary.id)).where(Vocabulary.level == level)) or 0
    words_learned = session.scalar(
        select(func.count(UserVocabularyProgress.id))
        .join(Vocabulary, Vocabulary.id == UserVocabularyProgress.vocabulary_id)
        .where(Vocabulary.level == level,
               UserVocabularyProgress.repetition_level >= LEARNED_REPETITION_LEVEL)) or 0
    return LevelStats(
        level=level,
        lessons_done=int(lessons_done), lessons_total=int(lessons_total),
        grammar_done=int(grammar_done), grammar_total=int(grammar_total),
        words_learned=int(words_learned), words_total=int(words_total),
    )
