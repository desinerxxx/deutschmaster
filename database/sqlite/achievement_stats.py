"""Başarılar için istatistikleri veritabanından okur (yalnızca okuma)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from core.achievements import AchievementStats
from database.models.tables import (
    Exam,
    StudySession,
    UserExamResult,
    UserGrammarProgress,
    UserLessonProgress,
    UserVocabularyProgress,
)

LEARNED_REPETITION_LEVEL = 3  # kelime bu seviyeye ulaşınca "öğrenilmiş" sayılır (repository ile aynı)


def collect_achievement_stats(session_factory: sessionmaker[Session], streak_days: int) -> AchievementStats:
    """Başarı istatistiklerini toplar. Seri günü, ilerleme özetindeki hesapla aynı olmalıdır."""
    with session_factory() as session:
        lessons = session.scalar(select(func.count()).select_from(UserLessonProgress)) or 0
        grammar = session.scalar(select(func.count()).select_from(UserGrammarProgress)) or 0
        words = session.scalar(
            select(func.count()).select_from(UserVocabularyProgress)
            .where(UserVocabularyProgress.repetition_level >= LEARNED_REPETITION_LEVEL)
        ) or 0
        passed = session.scalar(
            select(func.count())
            .select_from(UserExamResult)
            .join(Exam, Exam.id == UserExamResult.exam_id)
            .where(UserExamResult.score >= Exam.passing_score)
        ) or 0
        minutes = session.scalar(select(func.coalesce(func.sum(StudySession.minutes), 0))) or 0
    return AchievementStats(
        completed_lessons=int(lessons),
        completed_grammar=int(grammar),
        learned_words=int(words),
        exams_passed=int(passed),
        streak_days=int(streak_days),
        total_minutes=int(minutes),
    )
