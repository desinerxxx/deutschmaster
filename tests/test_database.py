"""Aşama 3 testleri: SQLite şeması, kısıtlar, ilerleme hesapları, yedekleme ve geri yükleme."""

from __future__ import annotations

import datetime as dt
import sqlite3

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database.models.tables import (
    Exam,
    GrammarTopic,
    Lesson,
    UserLessonProgress,
    UserProgress,
    Vocabulary,
)
from database.sqlite import backup
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import (
    LEARNED_REPETITION_LEVEL,
    ProgressRepository,
    _streak_length,
)

TODAY = dt.date(2026, 12, 15)  # Salı
NOW = dt.datetime(2026, 12, 15, 12, 0, 0)


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    local = tmp_path / "local"
    local.mkdir()
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    return local / "DeutschMaster"


@pytest.fixture
def db(data_dir):
    """Yeni bir veritabanı, şema ve depo. Test sonunda engine kapatılır."""
    db_path = data_dir / "progress.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_db_engine(db_path)
    initialize_schema(engine)
    factory = make_session_factory(engine)
    yield engine, factory, ProgressRepository(factory), db_path
    engine.dispose()


def _seed_lessons(factory, count: int, level: str = "A1", published: bool = True,
                  unit: str = "u1") -> list[int]:
    with factory.begin() as session:
        ids = []
        for n in range(1, count + 1):
            lesson = Lesson(
                level=level, unit_id=unit, title=f"Ders {n}", order_number=n,
                is_published=published,
            )
            session.add(lesson)
            session.flush()
            ids.append(lesson.id)
        return ids


# ---- şema ------------------------------------------------------------------
def test_initialize_schema_creates_singleton_and_is_idempotent(db):
    engine, factory, repo, _ = db
    initialize_schema(engine)  # ikinci kez çağrı hata vermemeli
    with factory() as session:
        rows = session.scalars(select(UserProgress)).all()
    assert len(rows) == 1 and rows[0].id == 1
    assert rows[0].current_level == "A1"
    assert rows[0].daily_goal_minutes == 20


def test_foreign_keys_are_enforced(db):
    _, factory, _, _ = db
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(UserLessonProgress(lesson_id=999))


def test_duplicate_lesson_completion_is_blocked_by_unique_constraint(db):
    _, factory, repo, _ = db
    (lesson_id,) = _seed_lessons(factory, 1)
    assert repo.complete_lesson(lesson_id) is True
    assert repo.complete_lesson(lesson_id) is False  # idempotent


def test_second_singleton_row_is_rejected(db):
    _, factory, _, _ = db
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(UserProgress(id=2))


# ---- ayarlar ve doğrulama ----------------------------------------------------
def test_level_and_goal_are_validated(db):
    _, _, repo, _ = db
    repo.set_level("B1")
    assert repo.get_level() == "B1"
    repo.set_daily_goal(45)
    assert repo.get_daily_goal() == 45
    with pytest.raises(ValueError):
        repo.set_level("C2")
    with pytest.raises(ValueError):
        repo.set_daily_goal(1)
    with pytest.raises(ValueError):
        repo.set_daily_goal(999)


def test_record_study_rejects_non_positive(db):
    _, _, repo, _ = db
    with pytest.raises(ValueError):
        repo.record_study(0)


def test_exam_result_computes_score_and_validates(db):
    _, factory, repo, _ = db
    with factory.begin() as session:
        exam = Exam(level="A1", title="A1 Mini Sınav", passing_score=60)
        session.add(exam)
        session.flush()
        exam_id = exam.id
    assert repo.record_exam_result(exam_id, correct=3, wrong=1) == 75
    with pytest.raises(ValueError):
        repo.record_exam_result(exam_id, correct=0, wrong=0)


def test_vocabulary_answer_updates_level_and_review_time(db):
    _, factory, repo, _ = db
    with factory.begin() as session:
        word = Vocabulary(german_word="Haus", turkish_meaning="ev", word_type="Nomen",
                          article="das", level="A1")
        session.add(word)
        session.flush()
        word_id = word.id
    assert repo.record_vocabulary_answer(word_id, True, now=NOW) == 1
    assert repo.record_vocabulary_answer(word_id, True, now=NOW) == 2
    assert repo.record_vocabulary_answer(word_id, False, now=NOW) == 0
    assert repo.record_vocabulary_answer(word_id, True, now=NOW) == 1


# ---- dashboard özeti ---------------------------------------------------------
def test_empty_database_snapshot_is_all_zero(db):
    _, _, repo, _ = db
    snap = repo.snapshot(today=TODAY, now=NOW)
    assert snap.learned_words == 0
    assert snap.completed_lessons == 0 and snap.total_lessons == 0
    assert snap.overall_percent == 0
    assert snap.streak_days == 0
    assert snap.resume_lesson_title is None
    assert snap.recent_exams == () and snap.recent_grammar == ()
    assert snap.weekly_minutes == (0, 0, 0, 0, 0, 0, 0)


def test_snapshot_reflects_real_progress(db):
    _, factory, repo, _ = db
    lesson_ids = _seed_lessons(factory, 4)
    repo.complete_lesson(lesson_ids[0])
    repo.complete_lesson(lesson_ids[1])
    # Yayımlanmamış ders toplama dahil edilmez
    _seed_lessons(factory, 1, published=False, unit="taslak")

    repo.record_study(15, day=TODAY)           # bugün (Salı)
    repo.record_study(10, day=TODAY)           # bugün, ikinci oturum
    repo.record_study(30, day=TODAY - dt.timedelta(days=1))  # dün
    repo.set_daily_goal(30)

    with factory.begin() as session:
        word = Vocabulary(german_word="Hund", turkish_meaning="köpek", word_type="Nomen",
                          article="der", level="A1")
        session.add(word)
        session.flush()
        word_id = word.id
    for _ in range(LEARNED_REPETITION_LEVEL):
        repo.record_vocabulary_answer(word_id, True, now=NOW)

    snap = repo.snapshot(today=TODAY, now=NOW)
    assert snap.total_lessons == 4
    assert snap.completed_lessons == 2
    assert snap.overall_percent == 50
    assert snap.study_minutes_today == 25
    assert snap.daily_goal_minutes == 30
    assert snap.streak_days == 2  # bugün ve dün
    assert snap.learned_words == 1
    assert snap.resume_lesson_title == "Ders 3"
    # Pazartesi'den başlayan hafta: dün (Pzt) 30 dk, bugün (Sal) 25 dk
    assert snap.weekly_minutes == (30, 25, 0, 0, 0, 0, 0)


def test_weekly_minutes_only_count_current_week(db):
    _, _, repo, _ = db
    repo.record_study(12, day=TODAY - dt.timedelta(days=7))  # geçen hafta
    repo.record_study(8, day=TODAY - dt.timedelta(days=TODAY.weekday()))  # Pazartesi
    snap = repo.snapshot(today=TODAY, now=NOW)
    assert snap.weekly_minutes[0] == 8
    assert sum(snap.weekly_minutes) == 8


def test_review_count_counts_due_words_only(db):
    _, factory, repo, _ = db
    with factory.begin() as session:
        words = [Vocabulary(german_word=w, turkish_meaning="x", word_type="Nomen", level="A1")
                 for w in ("Tisch", "Stuhl")]
        session.add_all(words)
        session.flush()
        ids = [w.id for w in words]
    repo.record_vocabulary_answer(ids[0], False, now=NOW)  # yarın yeniden: aralık 0 gün -> hemen due
    repo.record_vocabulary_answer(ids[1], True, now=NOW)   # seviye 1 -> 1 gün sonra
    snap = repo.snapshot(today=TODAY, now=NOW)
    assert snap.review_count == 1


def test_recent_grammar_and_exams_are_listed_latest_first(db):
    _, factory, repo, _ = db
    with factory.begin() as session:
        topics = [GrammarTopic(level="A1", title=f"Konu {n}", order_number=n) for n in (1, 2)]
        session.add_all(topics)
        session.flush()
        topic_ids = [t.id for t in topics]
        exam = Exam(level="A1", title="A1 Sınavı", passing_score=60)
        session.add(exam)
        session.flush()
        exam_id = exam.id
    repo.complete_grammar(topic_ids[0])
    repo.complete_grammar(topic_ids[1])
    repo.record_exam_result(exam_id, 5, 5)
    snap = repo.snapshot(today=TODAY, now=NOW)
    assert snap.recent_grammar == ("Konu 2", "Konu 1")
    assert snap.recent_exams[0].title == "A1 Sınavı"
    assert snap.recent_exams[0].score == 50


@pytest.mark.parametrize(
    "studied, expected",
    [
        ({dt.date(2026, 12, 15), dt.date(2026, 12, 14)}, 2),
        ({dt.date(2026, 12, 14)}, 1),          # bugün yok, dün var: seri hâlâ yaşıyor
        ({dt.date(2026, 12, 13)}, 0),          # iki gün önce: seri koptu
        (set(), 0),
    ],
)
def test_streak_length(studied, expected):
    assert _streak_length(studied, TODAY) == expected


# ---- yedekleme ----------------------------------------------------------------
def test_backup_restore_roundtrip_keeps_safety_copy(db, data_dir):
    engine, factory, repo, db_path = db
    repo.set_daily_goal(40)
    repo.record_study(12, day=TODAY)
    backup_dir = data_dir / "backups"

    good_backup = backup.create_backup(db_path, backup_dir)
    assert good_backup.exists()

    # Yedekten sonra değişiklik yap
    repo.set_daily_goal(90)
    engine.dispose()

    staged = backup.stage_restore(good_backup)
    assert staged.exists() and backup.has_pending_restore()

    safety = backup.apply_pending_restore(db_path, backup_dir)
    assert safety is not None and safety.exists()
    assert not backup.has_pending_restore()

    restored_engine = create_db_engine(db_path)
    try:
        restored = ProgressRepository(make_session_factory(restored_engine))
        assert restored.get_daily_goal() == 40  # yedekteki değer geri geldi
        assert restored.snapshot(today=TODAY, now=NOW).study_minutes_today == 12
    finally:
        restored_engine.dispose()

    # Güvenlik yedeği, geri yüklemeden önceki (90 dakikalı) hâli saklamalı
    with sqlite3.connect(safety) as conn:
        goal = conn.execute("SELECT daily_goal_minutes FROM user_progress WHERE id = 1").fetchone()[0]
    assert goal == 90


def test_apply_without_pending_restore_does_nothing(db, data_dir):
    _, _, _, db_path = db
    assert backup.apply_pending_restore(db_path, data_dir / "backups") is None


def test_validate_rejects_non_sqlite_file(tmp_path):
    bogus = tmp_path / "bogus.db"
    bogus.write_bytes(b"bu bir sqlite dosyasi degil" * 10)
    with pytest.raises(backup.BackupError):
        backup.validate_backup(bogus)


def test_validate_rejects_database_without_app_tables(tmp_path):
    other = tmp_path / "other.db"
    with sqlite3.connect(other) as conn:
        conn.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")
    with pytest.raises(backup.BackupError, match="eksik tablolar"):
        backup.validate_backup(other)


def test_create_backup_requires_existing_database(tmp_path):
    with pytest.raises(backup.BackupError):
        backup.create_backup(tmp_path / "yok.db", tmp_path / "b")


def test_list_backups_newest_first(db, data_dir):
    _, _, _, db_path = db
    backup_dir = data_dir / "backups"
    first = backup.create_backup(db_path, backup_dir)
    second = backup.create_backup(db_path, backup_dir)
    listed = backup.list_backups(backup_dir)
    assert listed[0] == max(first, second) and len(listed) == 2
