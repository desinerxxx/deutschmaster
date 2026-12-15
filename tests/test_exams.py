"""Aşama 12 testleri: sınav paketleri, sınav akışı, istatistikler ve istatistik ekranı."""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil

import pytest

from config.settings import RESOURCE_ROOT
from database.sqlite.content_importer import ContentError, import_package, load_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository
from database.sqlite.statistics import build_statistics

CONTENT = RESOURCE_ROOT / "content"
NOW = dt.datetime(2026, 12, 15, 10, 0)
TODAY = dt.date(2026, 12, 15)


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


@pytest.fixture
def stores(tmp_path):
    engine = create_db_engine(tmp_path / "exam.db")
    initialize_schema(engine)
    factory = make_session_factory(engine)
    for level in ("A1", "A2", "B1"):
        import_package(factory, CONTENT / level)
    yield ContentRepository(factory), ProgressRepository(factory)
    engine.dispose()


# ---- paket ----------------------------------------------------------------------
@pytest.mark.parametrize("level", ["A1", "A2", "B1"])
def test_real_exam_packages_are_valid(level):
    package = load_package(CONTENT / level)
    assert len(package.exams) == 1
    exam = package.exams[0]
    assert exam["passing_score"] == 60
    assert len(exam["questions"]) == 10
    for question in exam["questions"]:
        assert 0 <= question["answer"] < len(question["options"])


def _package_with(tmp_path, level, mutate):
    target = tmp_path / level
    shutil.copytree(CONTENT / level, target)
    data = json.loads((target / "exams.json").read_text(encoding="utf-8"))
    mutate(data)
    (target / "exams.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return target


def test_exam_with_too_few_questions_is_rejected(tmp_path):
    path = _package_with(tmp_path, "A1", lambda d: d["exams"][0].update(questions=d["exams"][0]["questions"][:3]))
    with pytest.raises(ContentError, match="en az 5 soru"):
        load_package(path)


def test_passing_score_out_of_range_is_rejected(tmp_path):
    path = _package_with(tmp_path, "A1", lambda d: d["exams"][0].update(passing_score=150))
    with pytest.raises(ContentError, match="passing_score"):
        load_package(path)


def test_answer_index_out_of_range_is_rejected(tmp_path):
    def mutate(d):
        d["exams"][0]["questions"][0]["answer"] = 7
    with pytest.raises(ContentError, match="answer"):
        load_package(_package_with(tmp_path, "A1", mutate))


def test_exam_level_must_match_lessons(tmp_path):
    path = _package_with(tmp_path, "A1", lambda d: d.update(level="A2"))
    with pytest.raises(ContentError, match="seviye"):
        load_package(path)


def test_exam_import_is_idempotent(stores):
    content, _progress = stores
    exams = content.exams("A1")
    assert len(exams) == 1
    assert exams[0].title == "A1 Seviye Sınavı"
    assert len(exams[0].questions) == 10
    assert all(hasattr(q, "options") for q in exams[0].questions)


# ---- sınav akışı -------------------------------------------------------------------
def test_exam_page_scores_and_records_result(qapp, stores):
    from ui.exams.exam_page import ExamPage

    content, progress = stores
    page = ExamPage(content, progress)
    page.start_exam()
    assert page.question_count == 10
    exam = content.exams("A1")[0]
    for index, question in enumerate(exam.questions):
        page.answer(index, question.answer)
    score = page.finish_exam()
    assert score == 100
    assert "100" in page.result_text and "Geçtiniz" in page.result_text
    attempts = build_statistics(progress.session_factory).attempts
    assert len(attempts) == 1 and attempts[0].passed
    page.close()


def test_exam_page_requires_all_questions(qapp, stores):
    from ui.exams.exam_page import ExamPage

    content, progress = stores
    page = ExamPage(content, progress)
    page.start_exam()
    exam = content.exams("A1")[0]
    page.answer(0, exam.questions[0].answer)
    assert page.finish_exam() is None
    assert "Cevaplanmayan: 9" in page.result_text
    assert build_statistics(progress.session_factory).attempts == ()
    page.close()


def test_exam_page_counts_wrong_answers_for_failing_score(qapp, stores):
    from ui.exams.exam_page import ExamPage

    content, progress = stores
    page = ExamPage(content, progress)
    page.start_exam()
    exam = content.exams("A1")[0]
    for index, question in enumerate(exam.questions):
        wrong = (question.answer + 1) % len(question.options)
        page.answer(index, wrong if index < 5 else question.answer)  # 5/10 doğru
    score = page.finish_exam()
    assert score == 50
    assert "Kaldınız" in page.result_text
    page.close()


def test_finish_without_starting_does_nothing(qapp, stores):
    from ui.exams.exam_page import ExamPage

    content, progress = stores
    page = ExamPage(content, progress)
    assert page.finish_exam() is None
    page.close()


# ---- istatistikler -------------------------------------------------------------------
def test_statistics_start_empty(stores):
    _content, progress = stores
    stats = build_statistics(progress.session_factory, today=TODAY)
    assert stats.total_minutes == 0
    assert stats.attempts == ()
    assert stats.average_score is None and stats.best_score is None
    a1 = next(level for level in stats.levels if level.level == "A1")
    assert a1.lessons_done == 0 and a1.lessons_total == 12
    assert a1.words_total == 24 and a1.words_learned == 0


def test_statistics_reflect_progress_and_study_time(stores):
    content, progress = stores
    lesson_id = content.list_lessons("A1")[0].id
    progress.complete_lesson(lesson_id)
    word_id = content.words("A1")[0].id
    for day in range(3):
        progress.record_vocabulary_answer(word_id, True, now=NOW + dt.timedelta(days=day * 10))
    progress.record_study(15, day=TODAY)
    progress.record_study(10, day=TODAY - dt.timedelta(days=20))
    progress.record_exam_result(content.exams("A1")[0].id, correct=7, wrong=3)

    stats = build_statistics(progress.session_factory, today=TODAY)
    a1 = next(level for level in stats.levels if level.level == "A1")
    assert a1.lessons_done == 1
    assert a1.words_learned == 1
    assert stats.total_minutes == 25
    assert stats.minutes_last_7_days == 15
    assert stats.study_days == 2
    assert stats.best_score == 70
    assert stats.average_score == 70
    assert stats.attempts[0].passed is True


def test_attempt_pass_fail_uses_passing_score(stores):
    content, progress = stores
    progress.record_exam_result(content.exams("A1")[0].id, correct=5, wrong=5)  # 50 < 60
    attempt = build_statistics(progress.session_factory).attempts[0]
    assert attempt.score == 50 and not attempt.passed


def test_statistics_page_shows_levels_and_attempts(qapp, stores):
    from ui.statistics.statistics_page import StatisticsPage

    content, progress = stores
    progress.record_exam_result(content.exams("A1")[0].id, correct=9, wrong=1)
    page = StatisticsPage(progress)
    assert page._levels.rowCount() == 3
    assert page._attempts.rowCount() == 1
    assert page._attempts.item(0, 4).text() == "Geçti"
    assert "Sınav denemesi: 1" in page._summary.text()
    page.close()
