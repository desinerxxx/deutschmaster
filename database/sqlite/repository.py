"""Yerel ilerleme deposu: kayıt, güncelleme ve dashboard özetinin hesaplanması.

Bütün iş kuralları burada toplanır. Her değişiklik, aynı transaction içinde eşitleme
kuyruğuna (sync_outbox) da bir kayıt bırakır.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from core.dashboard_data import DashboardSnapshot, ExamResultView
from database.models.base import new_client_id, utcnow
from database.models.tables import (
    Exam,
    GrammarTopic,
    Lesson,
    StudySession,
    UserExamResult,
    UserGrammarProgress,
    UserLessonProgress,
    UserProgress,
    UserVocabularyProgress,
    Vocabulary,
)
from database.sqlite import outbox

LEVELS = ("A1", "A2", "B1")
GOAL_MIN, GOAL_MAX = 5, 240
MAX_REPETITION_LEVEL = 5
# Kelime bu tekrar seviyesine ulaşınca "öğrenilmiş" sayılır.
LEARNED_REPETITION_LEVEL = 3
# Tekrar seviyesine göre bir sonraki tekrar aralığı (gün). 0 = aynı gün tekrar.
REVIEW_INTERVAL_DAYS = {0: 0, 1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
RECENT_LIMIT = 3


class ProgressRepository:
    def __init__(self, session_factory: sessionmaker[Session]):
        self._sessions = session_factory

    @property
    def session_factory(self) -> sessionmaker[Session]:
        """İstatistik gibi salt okuma sorguları için oturum fabrikası."""
        return self._sessions

    @property
    def session_factory(self) -> sessionmaker[Session]:
        return self._sessions

    # ---- genel ayarlar ----------------------------------------------------
    def get_level(self) -> str:
        with self._sessions() as session:
            return session.get(UserProgress, 1).current_level

    def set_level(self, level: str) -> None:
        if level not in LEVELS:
            raise ValueError(f"Bilinmeyen seviye: {level!r}")
        with self._sessions.begin() as session:
            row = session.get(UserProgress, 1)
            now = utcnow()
            row.current_level = level
            row.updated_at = now
            row.settings_updated_at = now
            outbox.enqueue_settings(session, outbox.settings_payload(level, row.daily_goal_minutes, now))

    def get_daily_goal(self) -> int:
        with self._sessions() as session:
            return session.get(UserProgress, 1).daily_goal_minutes

    def set_daily_goal(self, minutes: int) -> None:
        if not GOAL_MIN <= minutes <= GOAL_MAX:
            raise ValueError(f"Günlük hedef {GOAL_MIN}-{GOAL_MAX} dakika arasında olmalı")
        with self._sessions.begin() as session:
            row = session.get(UserProgress, 1)
            now = utcnow()
            row.daily_goal_minutes = minutes
            row.updated_at = now
            row.settings_updated_at = now
            outbox.enqueue_settings(session, outbox.settings_payload(row.current_level, minutes, now))

    # ---- kayıtlar ---------------------------------------------------------
    def record_study(self, minutes: int, activity: str = "lesson", day: dt.date | None = None) -> None:
        """Çalışma süresini yerel takvim gününe ekler. Dakika pozitif olmalı."""
        if minutes <= 0:
            raise ValueError("Çalışma süresi pozitif olmalı")
        with self._sessions.begin() as session:
            study_day = day or dt.date.today()
            row = StudySession(study_date=study_day, minutes=minutes, activity=activity,
                               client_id=new_client_id())
            session.add(row)
            session.get(UserProgress, 1).updated_at = utcnow()
            session.flush()
            outbox.enqueue(session, outbox.KIND_SESSION, outbox.session_payload(
                row.client_id, study_day, minutes, activity, row.created_at))

    def complete_lesson(self, lesson_id: int) -> bool:
        """Dersi tamamlandı olarak işaretler. Yeni işaretlendiyse True, zaten tamamlıysa False."""
        with self._sessions.begin() as session:
            lesson = session.get(Lesson, lesson_id)
            if lesson is None:
                raise ValueError(f"Ders bulunamadı: {lesson_id}")
            exists = session.scalar(
                select(UserLessonProgress.id).where(UserLessonProgress.lesson_id == lesson_id)
            )
            if exists is not None:
                return False
            completed = utcnow()
            session.add(UserLessonProgress(lesson_id=lesson_id, completed_at=completed))
            outbox.enqueue(session, outbox.KIND_LESSON, outbox.lesson_payload(
                lesson.level, lesson.unit_id, lesson.order_number, completed))
            return True

    def complete_grammar(self, topic_id: int) -> bool:
        with self._sessions.begin() as session:
            topic = session.get(GrammarTopic, topic_id)
            if topic is None:
                raise ValueError(f"Gramer konusu bulunamadı: {topic_id}")
            exists = session.scalar(
                select(UserGrammarProgress.id).where(UserGrammarProgress.grammar_topic_id == topic_id)
            )
            if exists is not None:
                return False
            completed = utcnow()
            session.add(UserGrammarProgress(grammar_topic_id=topic_id, completed_at=completed))
            outbox.enqueue(session, outbox.KIND_GRAMMAR, outbox.grammar_payload(
                topic.level, topic.order_number, completed))
            return True

    def record_exam_result(self, exam_id: int, correct: int, wrong: int) -> int:
        """Sınav sonucunu kaydeder ve yüzde puanı döner."""
        if correct < 0 or wrong < 0 or correct + wrong == 0:
            raise ValueError("Doğru ve yanlış sayıları geçerli olmalı")
        score = round(100 * correct / (correct + wrong))
        with self._sessions.begin() as session:
            exam = session.get(Exam, exam_id)
            if exam is None:
                raise ValueError(f"Sınav bulunamadı: {exam_id}")
            row = UserExamResult(exam_id=exam_id, score=score, correct_answers=correct,
                                 wrong_answers=wrong, completed_at=utcnow(), client_id=new_client_id())
            session.add(row)
            session.flush()
            outbox.enqueue(session, outbox.KIND_EXAM, outbox.exam_payload(
                row.client_id, exam.level, exam.title, score, correct, wrong, row.completed_at))
        return score

    def record_vocabulary_answer(self, vocabulary_id: int, correct: bool, now: dt.datetime | None = None) -> int:
        """Kelime cevabını işler; tekrar seviyesini ve sonraki tekrar zamanını günceller."""
        now = now or utcnow()
        with self._sessions.begin() as session:
            word = session.get(Vocabulary, vocabulary_id)
            if word is None:
                raise ValueError(f"Kelime bulunamadı: {vocabulary_id}")
            row = session.scalar(
                select(UserVocabularyProgress).where(UserVocabularyProgress.vocabulary_id == vocabulary_id)
            )
            if row is None:
                row = UserVocabularyProgress(vocabulary_id=vocabulary_id, repetition_level=0,
                                             correct_count=0, wrong_count=0)
                session.add(row)
            if correct:
                row.correct_count += 1
                row.repetition_level = min(row.repetition_level + 1, MAX_REPETITION_LEVEL)
            else:
                row.wrong_count += 1
                row.repetition_level = 0
            row.last_reviewed_at = now
            row.next_review_at = now + dt.timedelta(days=REVIEW_INTERVAL_DAYS[row.repetition_level])
            session.flush()
            outbox.enqueue(session, outbox.KIND_VOCAB, outbox.vocab_payload(
                word.german_word, word.word_type, row.repetition_level, row.next_review_at,
                row.last_reviewed_at, row.correct_count, row.wrong_count))
            return row.repetition_level

    # ---- dashboard özeti --------------------------------------------------
    def snapshot(self, today: dt.date | None = None, now: dt.datetime | None = None) -> DashboardSnapshot:
        today = today or dt.date.today()
        now = now or utcnow()
        with self._sessions() as session:
            progress = session.get(UserProgress, 1)
            level = progress.current_level
            goal = progress.daily_goal_minutes

            total_lessons = session.scalar(
                select(func.count(Lesson.id)).where(Lesson.is_published.is_(True))
            ) or 0
            completed_lessons = session.scalar(
                select(func.count(UserLessonProgress.id))
                .join(Lesson, Lesson.id == UserLessonProgress.lesson_id)
                .where(Lesson.is_published.is_(True))
            ) or 0
            overall = round(100 * completed_lessons / total_lessons) if total_lessons else 0

            learned = session.scalar(
                select(func.count(UserVocabularyProgress.id)).where(
                    UserVocabularyProgress.repetition_level >= LEARNED_REPETITION_LEVEL
                )
            ) or 0
            review_count = session.scalar(
                select(func.count(UserVocabularyProgress.id)).where(
                    UserVocabularyProgress.next_review_at.is_not(None),
                    UserVocabularyProgress.next_review_at <= now,
                )
            ) or 0

            week_start = today - dt.timedelta(days=today.weekday())
            week_end = week_start + dt.timedelta(days=6)
            week_rows = session.execute(
                select(StudySession.study_date, func.sum(StudySession.minutes))
                .where(StudySession.study_date.between(week_start, week_end))
                .group_by(StudySession.study_date)
            ).all()
            week_totals = {row[0]: int(row[1]) for row in week_rows}
            weekly = tuple(
                week_totals.get(week_start + dt.timedelta(days=i), 0) for i in range(7)
            )
            today_minutes = weekly[today.weekday()]

            studied_days = set(
                session.scalars(
                    select(StudySession.study_date).where(StudySession.minutes > 0).distinct()
                ).all()
            )
            streak = _streak_length(studied_days, today)

            resume_title = session.scalar(
                select(Lesson.title)
                .where(
                    Lesson.level == level,
                    Lesson.is_published.is_(True),
                    Lesson.id.not_in(select(UserLessonProgress.lesson_id)),
                )
                .order_by(Lesson.order_number, Lesson.id)
                .limit(1)
            )

            grammar_titles = tuple(
                session.scalars(
                    select(GrammarTopic.title)
                    .join(UserGrammarProgress, UserGrammarProgress.grammar_topic_id == GrammarTopic.id)
                    .order_by(UserGrammarProgress.completed_at.desc(), UserGrammarProgress.id.desc())
                    .limit(RECENT_LIMIT)
                ).all()
            )

            exam_rows = session.execute(
                select(Exam.title, UserExamResult.score)
                .join(Exam, Exam.id == UserExamResult.exam_id)
                .order_by(UserExamResult.completed_at.desc(), UserExamResult.id.desc())
                .limit(RECENT_LIMIT)
            ).all()

        return DashboardSnapshot(
            current_level=level,
            overall_percent=overall,
            learned_words=int(learned),
            completed_lessons=int(completed_lessons),
            total_lessons=int(total_lessons),
            study_minutes_today=today_minutes,
            daily_goal_minutes=goal,
            streak_days=streak,
            review_count=int(review_count),
            resume_lesson_title=resume_title,
            recent_grammar=grammar_titles,
            recent_exams=tuple(ExamResultView(title=t, score=int(s)) for t, s in exam_rows),
            weekly_minutes=weekly,
        )


def _streak_length(studied_days: set[dt.date], today: dt.date) -> int:
    """Bugün (ya da çalışılmadıysa dün) geriye doğru kesintisiz gün sayısı."""
    day = today if today in studied_days else today - dt.timedelta(days=1)
    count = 0
    while day in studied_days:
        count += 1
        day -= dt.timedelta(days=1)
    return count
