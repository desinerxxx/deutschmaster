"""Aşama 6 içerik testleri: paket doğrulama, içe aktarma, depo okumaları ve tamamlama."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from config.settings import RESOURCE_ROOT
from database.models.tables import GrammarTopic, Lesson, UserLessonProgress
from database.sqlite.content_importer import ContentError, import_package, load_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository

A1_DIR = RESOURCE_ROOT / "content" / "A1"
A2_DIR = RESOURCE_ROOT / "content" / "A2"
B1_DIR = RESOURCE_ROOT / "content" / "B1"


@pytest.fixture
def factory(tmp_path):
    engine = create_db_engine(tmp_path / "content.db")
    initialize_schema(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def loaded(factory):
    import_package(factory, A1_DIR)
    return factory


# ---- minimal paket üreticisi ---------------------------------------------------
def exercise(answer: int = 0) -> dict:
    return {"question": "Soru?", "options": ["a", "b"], "answer": answer, "explanation": "Açıklama."}


def lesson(order: int = 1, unit: str = "t-u1", **overrides) -> dict:
    base = {
        "unit_id": unit, "unit_order": 1, "unit_title": "Test ünitesi", "order_number": order,
        "title": f"Ders {order}", "description": "",
        "sections": [{"type": "text", "heading": "Başlık", "body": "Metin."}],
        "exercises": [exercise()],
    }
    base.update(overrides)
    return base


def topic(order: int = 1, **overrides) -> dict:
    base = {
        "order_number": order, "title": f"Konu {order}", "explanation": "Açıklama.",
        "examples": [{"de": "Ich bin.", "tr": "Benim."}],
        "common_mistakes": ["Bir hata."],
        "exercises": [exercise()],
    }
    base.update(overrides)
    return base


def write_package(directory: Path, lessons=None, topics=None, level: str = "A1") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "lessons.json").write_text(json.dumps(
        {"level": level, "package_version": 1,
         "lessons": [lesson(1)] if lessons is None else lessons},
        ensure_ascii=False), encoding="utf-8")
    (directory / "grammar.json").write_text(json.dumps(
        {"level": level, "package_version": 1,
         "topics": [topic(1)] if topics is None else topics},
        ensure_ascii=False), encoding="utf-8")
    return directory


def count(factory, model) -> int:
    with factory() as session:
        return len(session.scalars(select(model)).all())


# ---- paket doğrulama ------------------------------------------------------------
def test_real_a1_package_is_valid():
    package = load_package(A1_DIR)
    assert package.level == "A1"
    assert len(package.lessons) == 12
    assert len(package.topics) == 8
    assert {u["unit_id"] for u in package.lessons} == {"a1-u1", "a1-u2", "a1-u3", "a1-u4"}


def test_real_a2_package_is_valid():
    package = load_package(A2_DIR)
    assert package.level == "A2"
    assert len(package.lessons) == 12
    assert len(package.topics) == 8
    assert {u["unit_id"] for u in package.lessons} == {"a2-u1", "a2-u2", "a2-u3", "a2-u4"}


def test_real_b1_package_is_valid():
    package = load_package(B1_DIR)
    assert package.level == "B1"
    assert len(package.lessons) == 12
    assert len(package.topics) == 8
    assert {u["unit_id"] for u in package.lessons} == {"b1-u1", "b1-u2", "b1-u3", "b1-u4"}


def test_levels_with_content_lists_imported_levels_in_order(factory):
    import_package(factory, B1_DIR)
    import_package(factory, A2_DIR)
    import_package(factory, A1_DIR)
    assert ContentRepository(factory).levels_with_content() == ("A1", "A2", "B1")


def test_a2_lessons_are_listed_and_grammar_is_separate_per_level(factory):
    import_package(factory, A1_DIR)
    import_package(factory, A2_DIR)
    content = ContentRepository(factory)
    a2 = content.list_lessons("A2")
    assert len(a2) == 12 and a2[0].unit_id == "a2-u1"
    assert len(content.list_grammar("A2")) == 8
    assert len(content.list_grammar("A1")) == 8
    assert content.lesson_progress("B1").total == 0


def test_import_real_package_and_repeat_without_duplicates(factory):
    first = import_package(factory, A1_DIR)
    second = import_package(factory, A1_DIR)
    assert (first.lessons, first.grammar_topics) == (12, 8)
    assert (second.lessons, second.grammar_topics) == (12, 8)
    assert count(factory, Lesson) == 12
    assert count(factory, GrammarTopic) == 8


def test_invalid_answer_index_writes_nothing(factory, tmp_path):
    bad = lesson(2, exercises=[exercise(answer=5)])
    directory = write_package(tmp_path / "A1", lessons=[lesson(1), bad])
    with pytest.raises(ContentError, match="answer"):
        import_package(factory, directory)
    assert count(factory, Lesson) == 0 and count(factory, GrammarTopic) == 0


def test_unknown_section_type_is_rejected(tmp_path):
    bad = lesson(1, sections=[{"type": "video", "body": "x"}])
    with pytest.raises(ContentError, match="type"):
        load_package(write_package(tmp_path / "A1", lessons=[bad]))


def test_table_row_width_must_match_headers(tmp_path):
    bad = lesson(1, sections=[{"type": "table", "headers": ["A", "B"], "rows": [["tek"]]}])
    with pytest.raises(ContentError, match="hücre"):
        load_package(write_package(tmp_path / "A1", lessons=[bad]))


def test_duplicate_lesson_position_is_rejected(tmp_path):
    with pytest.raises(ContentError, match="Aynı"):
        load_package(write_package(tmp_path / "A1", lessons=[lesson(1), lesson(1)]))


def test_unknown_level_is_rejected(tmp_path):
    with pytest.raises(ContentError, match="bilinmeyen seviye"):
        load_package(write_package(tmp_path / "Z9", level="Z9"))


def test_broken_json_is_reported_with_file_name(tmp_path):
    directory = write_package(tmp_path / "A1")
    (directory / "grammar.json").write_text("{bozuk", encoding="utf-8")
    with pytest.raises(ContentError, match="grammar.json"):
        load_package(directory)


def test_reimport_updates_existing_lesson_in_place(factory, tmp_path):
    directory = write_package(tmp_path / "A1", lessons=[lesson(1, title="Eski")])
    import_package(factory, directory)
    write_package(directory, lessons=[lesson(1, title="Yeni başlık")])
    import_package(factory, directory)
    assert count(factory, Lesson) == 1
    with factory() as session:
        assert session.scalar(select(Lesson.title)) == "Yeni başlık"


# ---- depo okumaları ------------------------------------------------------------
def test_lessons_are_listed_in_unit_and_lesson_order(loaded):
    items = ContentRepository(loaded).list_lessons("A1")
    assert len(items) == 12
    assert [i.unit_order for i in items] == sorted(i.unit_order for i in items)
    first_unit = [i for i in items if i.unit_id == "a1-u1"]
    assert [i.order_number for i in first_unit] == [1, 2, 3]


def test_completing_a_lesson_updates_listing_and_progress(loaded):
    content = ContentRepository(loaded)
    progress = ProgressRepository(loaded)
    first = content.list_lessons("A1")[0]
    assert progress.complete_lesson(first.id) is True
    assert progress.complete_lesson(first.id) is False  # tekrar sayılmaz

    refreshed = content.list_lessons("A1")
    assert refreshed[0].completed is True
    summary = content.lesson_progress("A1")
    assert (summary.done, summary.total, summary.percent) == (1, 12, 8)


def test_lesson_detail_has_neighbours_and_exercises(loaded):
    content = ContentRepository(loaded)
    items = content.list_lessons("A1")
    first = content.get_lesson(items[0].id)
    last = content.get_lesson(items[-1].id)
    assert first.previous_id is None and first.next_id == items[1].id
    assert last.previous_id == items[-2].id and last.next_id is None
    assert len(first.exercises) == 3
    assert first.sections and first.sections[0]["type"] in ("text", "table", "dialogue", "tip")


def test_unpublished_lessons_are_hidden_and_not_openable(loaded):
    content = ContentRepository(loaded)
    hidden = content.list_lessons("A1")[0]
    with loaded.begin() as session:
        session.get(Lesson, hidden.id).is_published = False
    assert len(content.list_lessons("A1")) == 11
    with pytest.raises(KeyError):
        content.get_lesson(hidden.id)


def test_grammar_listing_detail_and_completion(loaded):
    content = ContentRepository(loaded)
    progress = ProgressRepository(loaded)
    topics = content.list_grammar("A1")
    assert len(topics) == 8
    assert [t.order_number for t in topics] == list(range(1, 9))

    progress.complete_grammar(topics[0].id)
    detail = content.get_grammar(topics[1].id)
    assert detail.previous_id == topics[0].id
    assert detail.examples and detail.common_mistakes
    assert content.grammar_progress("A1").done == 1


def test_missing_ids_raise_key_error(loaded):
    content = ContentRepository(loaded)
    with pytest.raises(KeyError):
        content.get_lesson(999_999)
    with pytest.raises(KeyError):
        content.get_grammar(999_999)


def test_completion_rows_are_stored_per_lesson(loaded):
    content = ContentRepository(loaded)
    ProgressRepository(loaded).complete_lesson(content.list_lessons("A1")[2].id)
    with loaded() as session:
        assert len(session.scalars(select(UserLessonProgress)).all()) == 1
