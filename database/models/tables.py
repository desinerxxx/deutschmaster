"""Yerel SQLite şeması.

Tablo adları ve alanları Supabase şemasıyla (supabase/migrations, Aşama 4) uyumlu
tutulur; böylece Aşama 5'teki senkronizasyon aynı kayıtları taşıyabilir.

Misafir kullanımında tek bir yerel profil vardır. Hesap bağlanınca kayıtlar
user_id ile ayrılacaktır (Aşama 5).
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from database.models.base import Base, new_client_id, utcnow

LEVEL_CHECK = "level IN ('A1', 'A2', 'B1')"


class SchemaMeta(Base):
    """Şema sürümü gibi iç bilgiler için anahtar-değer tablosu."""

    __tablename__ = "schema_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(256), nullable=False)


class UserProgress(Base):
    """Tek satırlık (id = 1) genel ilerleme ve ayarlar."""

    __tablename__ = "user_progress"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_user_progress_singleton"),
        CheckConstraint("current_level IN ('A1', 'A2', 'B1')", name="ck_user_progress_level"),
        CheckConstraint("daily_goal_minutes BETWEEN 5 AND 240", name="ck_user_progress_goal"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    current_level: Mapped[str] = mapped_column(String(2), nullable=False, default="A1")
    daily_goal_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    # Ayar değişikliğinin zamanı (eşitlemede "son yazan kazanır" kuralı için). updated_at
    # ise her türlü ilerleme kaydında değiştiğinden bu amaçla kullanılmaz.
    settings_updated_at: Mapped[dt.datetime | None] = mapped_column(DateTime)


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        UniqueConstraint("level", "unit_id", "order_number", name="uq_lessons_position"),
        CheckConstraint(LEVEL_CHECK, name="ck_lessons_level"),
        CheckConstraint("version >= 1", name="ck_lessons_version"),
        Index("ix_lessons_level_published", "level", "is_published"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    order_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class GrammarTopic(Base):
    __tablename__ = "grammar_topics"
    __table_args__ = (
        UniqueConstraint("level", "order_number", name="uq_grammar_position"),
        CheckConstraint(LEVEL_CHECK, name="ck_grammar_level"),
        Index("ix_grammar_level_published", "level", "is_published"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    examples: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    common_mistakes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    exercises: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    order_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Vocabulary(Base):
    __tablename__ = "vocabulary"
    __table_args__ = (
        UniqueConstraint("german_word", "word_type", name="uq_vocabulary_word"),
        CheckConstraint(LEVEL_CHECK, name="ck_vocabulary_level"),
        Index("ix_vocabulary_level", "level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    german_word: Mapped[str] = mapped_column(String(120), nullable=False)
    turkish_meaning: Mapped[str] = mapped_column(String(200), nullable=False)
    article: Mapped[str | None] = mapped_column(String(3))
    plural: Mapped[str | None] = mapped_column(String(120))
    word_type: Mapped[str] = mapped_column(String(32), nullable=False)
    example_sentence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    example_translation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="Günlük yaşam")
    audio_url: Mapped[str | None] = mapped_column(String(500))


class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint(LEVEL_CHECK, name="ck_exams_level"),
        CheckConstraint("passing_score BETWEEN 0 AND 100", name="ck_exams_passing"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    level: Mapped[str] = mapped_column(String(2), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    questions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    passing_score: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class UserLessonProgress(Base):
    __tablename__ = "user_lesson_progress"
    __table_args__ = (UniqueConstraint("lesson_id", name="uq_user_lesson"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    completed_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class UserGrammarProgress(Base):
    __tablename__ = "user_grammar_progress"
    __table_args__ = (UniqueConstraint("grammar_topic_id", name="uq_user_grammar"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    grammar_topic_id: Mapped[int] = mapped_column(
        ForeignKey("grammar_topics.id", ondelete="CASCADE"), nullable=False
    )
    completed_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class UserExamResult(Base):
    __tablename__ = "user_exam_results"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_exam_result_score"),
        CheckConstraint("correct_answers >= 0 AND wrong_answers >= 0", name="ck_exam_result_counts"),
        Index("ix_exam_results_completed", "completed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, default=new_client_id)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    wrong_answers: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class UserVocabularyProgress(Base):
    __tablename__ = "user_vocabulary_progress"
    __table_args__ = (
        UniqueConstraint("vocabulary_id", name="uq_user_vocabulary"),
        CheckConstraint("repetition_level >= 0", name="ck_uvp_level"),
        CheckConstraint("correct_count >= 0 AND wrong_count >= 0", name="ck_uvp_counts"),
        Index("ix_uvp_next_review", "next_review_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vocabulary_id: Mapped[int] = mapped_column(ForeignKey("vocabulary.id", ondelete="CASCADE"), nullable=False)
    repetition_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_review_at: Mapped[dt.datetime | None] = mapped_column(DateTime)
    last_reviewed_at: Mapped[dt.datetime | None] = mapped_column(DateTime)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class StudySession(Base):
    """Günlük çalışma süresi kaydı. Tarih yerel takvim gününe göre tutulur."""

    __tablename__ = "study_sessions"
    __table_args__ = (
        CheckConstraint("minutes >= 0", name="ck_study_minutes"),
        Index("ix_study_sessions_day", "study_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, default=new_client_id)
    study_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    activity: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class SyncOutbox(Base):
    """Sunucuya henüz gönderilmemiş değişiklikler. Başarılı gönderimden sonra silinir."""

    __tablename__ = "sync_outbox"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('settings', 'lesson_completion', 'grammar_completion', "
            "'study_session', 'exam_result', 'vocabulary_progress')",
            name="ck_sync_outbox_kind",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
