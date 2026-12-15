"""Başarılar: saf hesaplama, gerçek veritabanından istatistik toplama ve sayfa."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import select

from config.settings import RESOURCE_ROOT
from core.achievements import AchievementStats, evaluate, unlocked_count
from database.models.tables import Exam
from database.sqlite.achievement_stats import collect_achievement_stats
from database.sqlite.content_importer import import_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository


def by_key(achievements):
    return {a.key: a for a in achievements}


# ---- saf hesaplama ------------------------------------------------------------------
def test_nothing_is_unlocked_for_empty_stats():
    achievements = evaluate(AchievementStats())
    assert unlocked_count(achievements) == 0
    assert all(a.fraction == 0 for a in achievements)


def test_first_lesson_unlocks_at_exactly_one():
    achievements = by_key(evaluate(AchievementStats(completed_lessons=1)))
    assert achievements["first_lesson"].unlocked is True
    assert achievements["ten_lessons"].unlocked is False
    assert achievements["ten_lessons"].current == 1


def test_thresholds_are_inclusive_and_progress_is_capped():
    achievements = by_key(evaluate(AchievementStats(learned_words=80, total_minutes=600, streak_days=7)))
    assert achievements["words_50"].unlocked and achievements["words_50"].fraction == 1.0
    assert achievements["minutes_600"].unlocked
    assert achievements["streak_7"].unlocked
    assert achievements["streak_7"].fraction == 1.0


def test_fraction_is_partial_before_target():
    achievements = by_key(evaluate(AchievementStats(total_minutes=300)))
    assert achievements["minutes_600"].fraction == pytest.approx(0.5)
    assert not achievements["minutes_600"].unlocked


# ---- gerçek veritabanından toplama ----------------------------------------------------------
@pytest.fixture
def factory(tmp_path):
    engine = create_db_engine(tmp_path / "ach.db")
    initialize_schema(engine)
    session_factory = make_session_factory(engine)
    import_package(session_factory, RESOURCE_ROOT / "content" / "A1")
    yield session_factory
    engine.dispose()


def test_stats_come_from_real_records(factory):
    progress = ProgressRepository(factory)
    lessons = ContentRepository(factory).list_lessons("A1")
    for lesson in lessons[:3]:
        progress.complete_lesson(lesson.id)
    progress.record_study(45)
    with factory() as session:
        exam_id = session.scalar(select(Exam.id).order_by(Exam.id))
        passing = session.scalar(select(Exam.passing_score).where(Exam.id == exam_id))
    progress.record_exam_result(exam_id, correct=passing, wrong=100 - passing)  # tam eşik: geçer
    progress.record_exam_result(exam_id, correct=0, wrong=10)  # geçmez

    stats = collect_achievement_stats(factory, streak_days=2)
    assert stats.completed_lessons == 3
    assert stats.total_minutes == 45
    assert stats.exams_passed == 1
    assert stats.streak_days == 2
    achievements = by_key(evaluate(stats))
    assert achievements["ten_lessons"].current == 3
    assert achievements["exam_pass"].unlocked


def test_failing_exam_does_not_count_as_passed(factory):
    progress = ProgressRepository(factory)
    with factory() as session:
        exam_id = session.scalar(select(Exam.id).order_by(Exam.id))
    progress.record_exam_result(exam_id, correct=1, wrong=9)
    assert collect_achievement_stats(factory, streak_days=0).exams_passed == 0


# ---- sayfa ----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_page_shows_unlocked_count_from_real_data(qapp, factory):
    from ui.achievements.achievements_page import AchievementsPage

    progress = ProgressRepository(factory)
    first = ContentRepository(factory).list_lessons("A1")[0]
    progress.complete_lesson(first.id)
    page = AchievementsPage(progress)
    page.refresh()
    assert page._summary.text() == "1 / 7 başarı kazanıldı."
    page.close()
