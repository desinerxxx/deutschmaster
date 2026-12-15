"""Aşama 6 arayüz testleri: ders ve gramer ekranlarının akışı (offscreen Qt)."""

from __future__ import annotations

import os

import pytest

from config.settings import RESOURCE_ROOT
from database.sqlite.content_importer import import_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository

A1_DIR = RESOURCE_ROOT / "content" / "A1"
A2_DIR = RESOURCE_ROOT / "content" / "A2"
B1_DIR = RESOURCE_ROOT / "content" / "B1"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


@pytest.fixture
def env(tmp_path, qapp):
    engine = create_db_engine(tmp_path / "ui.db")
    initialize_schema(engine)
    factory = make_session_factory(engine)
    import_package(factory, A1_DIR)
    import_package(factory, A2_DIR)
    import_package(factory, B1_DIR)
    yield {"content": ContentRepository(factory), "progress": ProgressRepository(factory)}
    engine.dispose()


def answer_all(view, correct: bool) -> bool:
    """Tüm soruları doğru ya da yanlış işaretleyip kontrol eder. Sonuç: tümü doğru mu."""
    exercises = view.exercises
    for index, item in enumerate(view.data.exercises):
        option = item["answer"] if correct else (item["answer"] + 1) % len(item["options"])
        exercises.select(index, option)
    return exercises.check()


def test_lessons_page_shows_all_units_and_lessons(env, qapp):
    from ui.learning.lessons_page import create_lessons_page
    from PySide6.QtWidgets import QPushButton

    page = create_lessons_page("A1", env["content"], env["progress"])
    buttons = page._list_scroll.widget().findChildren(QPushButton)
    assert len(buttons) == 12
    assert "0 / 12" in page._source.summary()
    page.close()


def test_lesson_completion_requires_all_answers_correct(env, qapp):
    from ui.learning.lessons_page import create_lessons_page

    page = create_lessons_page("A1", env["content"], env["progress"])
    first = env["content"].list_lessons("A1")[0]
    page.open_item(first.id)
    view = page.detail_view

    assert not view._complete.isEnabled()
    assert answer_all(view, correct=False) is False
    assert not view._complete.isEnabled()

    assert answer_all(view, correct=True) is True
    assert view._complete.isEnabled()
    view._complete.click()

    assert env["content"].get_lesson(first.id).completed is True
    assert view._complete.text() == "Tamamlandı ✓"
    assert not view._complete.isEnabled()
    page.close()


def test_changing_an_answer_after_success_requires_a_new_check(env, qapp):
    from ui.learning.lessons_page import create_lessons_page

    page = create_lessons_page("A1", env["content"], env["progress"])
    page.open_item(env["content"].list_lessons("A1")[0].id)
    view = page.detail_view
    answer_all(view, correct=True)
    assert view._complete.isEnabled()

    view.exercises.select(0, (view.data.exercises[0]["answer"] + 1) % 2)
    assert not view._complete.isEnabled()
    page.close()


def test_grammar_page_completes_topic_after_correct_answers(env, qapp):
    from ui.learning.grammar_page import create_grammar_page

    page = create_grammar_page(["A1", "A2"], env["content"], env["progress"])
    topic = env["content"].list_grammar("A1")[0]
    page.open_item(topic.id)
    view = page.detail_view
    assert answer_all(view, correct=True) is True
    view._complete.click()

    assert env["content"].get_grammar(topic.id).completed is True
    assert env["content"].grammar_progress("A1").done == 1
    page.close()


def test_next_button_opens_following_lesson(env, qapp):
    from ui.learning.lessons_page import create_lessons_page

    items = env["content"].list_lessons("A1")
    page = create_lessons_page("A1", env["content"], env["progress"])
    page.open_item(items[0].id)
    page.detail_view._next.click()
    assert page.detail_view.data.item_id == items[1].id
    page.detail_view._prev.click()
    assert page.detail_view.data.item_id == items[0].id
    page.close()


def test_learn_page_shows_a1_and_a2_and_navigates(env, qapp):
    from PySide6.QtWidgets import QPushButton

    from ui.learning.learn_page import LearnPage

    page = LearnPage(env["content"])
    requested: list[str] = []
    page.navigate_requested.connect(requested.append)
    buttons = page._scroll.widget().findChildren(QPushButton)
    by_text = {}
    for button in buttons:
        by_text.setdefault(button.text(), button)
    assert {"A1 derslerine git", "A2 derslerine git", "B1 derslerine git"} <= set(by_text)
    by_text["B1 derslerine git"].click()
    by_text["A2 derslerine git"].click()
    by_text["A1 derslerine git"].click()
    assert requested == ["b1", "a2", "a1"]


def test_b1_lessons_page_opens_first_lesson(env, qapp):
    from ui.learning.lessons_page import create_lessons_page

    page = create_lessons_page("B1", env["content"], env["progress"])
    first = env["content"].list_lessons("B1")[0]
    page.open_item(first.id)
    assert page.detail_view.data.title.startswith("Bewerbung")
    page.close()
    page.close()


def test_grammar_host_switches_level_and_lists_its_topics(env, qapp):
    from ui.learning.grammar_page import GrammarHostPage

    page = GrammarHostPage(("A1", "A2"), env["content"], env["progress"])
    assert page.level == "A1"
    page._combo.setCurrentText("A2")
    assert page.level == "A2"
    detail_titles = [t.title for t in env["content"].list_grammar("A2")]
    assert detail_titles[0] == "Perfekt mit haben"
    assert page._source.summary().startswith("0 / 8")
    page.close()


def test_a2_lessons_page_opens_first_lesson(env, qapp):
    from ui.learning.lessons_page import create_lessons_page

    page = create_lessons_page("A2", env["content"], env["progress"])
    first = env["content"].list_lessons("A2")[0]
    page.open_item(first.id)
    assert page.detail_view.data.title.startswith("Was hast du gestern")
    page.close()
