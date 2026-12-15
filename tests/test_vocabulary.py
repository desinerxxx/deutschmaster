"""Aşama 9 testleri: kelime paketleri, durum geçişleri, tekrar sırası ve flashcard akışı."""

from __future__ import annotations

import copy
import datetime as dt
import json
import os

import pytest

from config.settings import RESOURCE_ROOT
from database.sqlite.content_importer import ContentError, import_package, load_package
from database.sqlite.content_repository import (
    STATUS_LEARNED,
    STATUS_LEARNING,
    STATUS_NEW,
    ContentRepository,
)
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository

A1_DIR = RESOURCE_ROOT / "content" / "A1"
A2_DIR = RESOURCE_ROOT / "content" / "A2"
B1_DIR = RESOURCE_ROOT / "content" / "B1"
NOW = dt.datetime(2026, 12, 15, 10, 0)


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


@pytest.fixture
def factory(tmp_path):
    engine = create_db_engine(tmp_path / "vocab.db")
    initialize_schema(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture
def stores(factory):
    for directory in (A1_DIR, A2_DIR, B1_DIR):
        import_package(factory, directory)
    return ContentRepository(factory), ProgressRepository(factory)


# ---- gerçek paketler -----------------------------------------------------------
@pytest.mark.parametrize("directory, level", [(A1_DIR, "A1"), (A2_DIR, "A2"), (B1_DIR, "B1")])
def test_real_vocabulary_packages_are_valid(directory, level):
    package = load_package(directory)
    assert package.level == level
    assert len(package.words) == 24
    assert all(w["turkish_meaning"] and w["example_sentence"] for w in package.words)


def test_nouns_have_articles_and_other_word_types_do_not():
    for directory in (A1_DIR, A2_DIR, B1_DIR):
        for word in load_package(directory).words:
            if word["word_type"] == "Nomen":
                assert word["article"] in ("der", "die", "das"), word["german_word"]
            else:
                assert word["article"] is None, word["german_word"]


def test_vocabulary_import_counts_and_is_idempotent(factory):
    first = import_package(factory, A1_DIR)
    second = import_package(factory, A1_DIR)
    assert first.words == 24
    assert second.words == 24
    repo = ContentRepository(factory)
    assert len(repo.words("A1")) == 24


# ---- doğrulama hataları --------------------------------------------------------
def _write_vocab(tmp_path, mutate):
    data = json.loads((A1_DIR / "vocabulary.json").read_text(encoding="utf-8"))
    mutate(data)
    # Diğer dosyalar için gerçek A1 paketini kopyala
    for name in ("lessons.json", "grammar.json"):
        (tmp_path / name).write_text((A1_DIR / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "vocabulary.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_noun_without_article_is_rejected(tmp_path):
    def mutate(data):
        data["words"][0]["article"] = None
    with pytest.raises(ContentError, match="article"):
        load_package(_write_vocab(tmp_path, mutate))


def test_verb_with_article_is_rejected(tmp_path):
    def mutate(data):
        verb = next(w for w in data["words"] if w["word_type"] == "Verb")
        verb["article"] = "der"
    with pytest.raises(ContentError, match="article"):
        load_package(_write_vocab(tmp_path, mutate))


def test_unknown_word_type_is_rejected(tmp_path):
    def mutate(data):
        data["words"][0]["word_type"] = "Zarf"
    with pytest.raises(ContentError, match="word_type"):
        load_package(_write_vocab(tmp_path, mutate))


def test_duplicate_word_is_rejected(tmp_path):
    def mutate(data):
        data["words"].append(copy.deepcopy(data["words"][0]))
    with pytest.raises(ContentError):
        load_package(_write_vocab(tmp_path, mutate))


def test_vocabulary_level_must_match_lessons(tmp_path):
    def mutate(data):
        data["level"] = "A2"
    with pytest.raises(ContentError, match="seviye"):
        load_package(_write_vocab(tmp_path, mutate))


# ---- durum ve tekrar ---------------------------------------------------------------
def test_new_words_start_as_new(stores):
    content, _progress = stores
    summary = content.word_summary("A1")
    assert summary[STATUS_NEW] == 24
    assert summary[STATUS_LEARNING] == 0
    assert summary[STATUS_LEARNED] == 0


def test_one_correct_answer_moves_word_to_learning(stores):
    content, progress = stores
    word = content.words("A1")[0]
    progress.record_vocabulary_answer(word.id, True, now=NOW)
    updated = next(w for w in content.words("A1") if w.id == word.id)
    assert updated.status == STATUS_LEARNING


def test_three_correct_answers_mark_word_learned(stores):
    content, progress = stores
    word_id = content.words("A1")[0].id
    for day in range(3):
        progress.record_vocabulary_answer(word_id, True, now=NOW + dt.timedelta(days=day * 10))
    word = next(w for w in content.words("A1") if w.id == word_id)
    assert word.status == STATUS_LEARNED


def test_wrong_answer_resets_and_makes_word_due_now(stores):
    content, progress = stores
    word_id = content.words("A1")[0].id
    progress.record_vocabulary_answer(word_id, True, now=NOW)
    progress.record_vocabulary_answer(word_id, False, now=NOW)
    assert any(w.id == word_id for w in content.due_words(NOW, "A1"))


def test_due_words_are_not_due_before_their_review_time(stores):
    content, progress = stores
    word_id = content.words("A1")[0].id
    progress.record_vocabulary_answer(word_id, True, now=NOW)  # ertesi gün
    assert not any(w.id == word_id for w in content.due_words(NOW, "A1"))
    tomorrow = NOW + dt.timedelta(days=1)
    assert any(w.id == word_id for w in content.due_words(tomorrow, "A1"))


def test_study_deck_puts_due_words_before_new_words(stores):
    content, progress = stores
    words = content.words("A1")
    due_id = words[5].id
    progress.record_vocabulary_answer(due_id, False, now=NOW - dt.timedelta(days=1))
    deck = content.study_deck(NOW, "A1", limit=20)
    assert deck[0].id == due_id
    assert all(w.status == STATUS_NEW for w in deck[1:])


def test_study_deck_respects_limit(stores):
    content, _progress = stores
    assert len(content.study_deck(NOW, "A1", limit=5)) == 5


def test_word_search_matches_german_or_turkish(stores):
    content, _progress = stores
    german = content.words("A1", search="vater")
    assert [w.german_word for w in german] == ["Vater"]
    turkish = content.words("A1", search="otobüs")
    assert [w.german_word for w in turkish] == ["Bus"]


def test_word_summary_totals_match_levels(stores):
    content, _progress = stores
    assert content.word_summary()["toplam"] == 72
    assert content.word_summary("B1")["toplam"] == 24


def test_display_includes_article_for_nouns_only(stores):
    content, _progress = stores
    by_word = {w.german_word: w for w in content.words("A1")}
    assert by_word["Vater"].display == "der Vater"
    assert by_word["gehen"].display == "gehen"


# ---- flashcard akışı -------------------------------------------------------------
def test_flashcard_widget_records_answers_and_finishes(qapp, stores):
    from ui.vocabulary.flashcard_widget import FlashcardWidget

    content, progress = stores
    recorded: list[tuple[int, bool]] = []
    finished: list[tuple[int, int]] = []

    def record(word_id: int, correct: bool) -> None:
        recorded.append((word_id, correct))
        progress.record_vocabulary_answer(word_id, correct, now=NOW)

    widget = FlashcardWidget(record)
    widget.finished.connect(lambda c, t: finished.append((c, t)))
    cards = content.study_deck(NOW, "A1", limit=2)
    widget.load(cards)

    assert widget.total == 2
    widget.answer(True)  # cevap açılmadan işaretlenemez
    assert recorded == []

    widget.reveal()
    widget.answer(True)
    widget.reveal()
    widget.answer(False)

    assert [c for _id, c in recorded] == [True, False]
    assert widget.is_finished
    assert finished == [(1, 2)]


def test_vocabulary_pages_build_and_filter(qapp, stores):
    from ui.vocabulary.flashcard_page import FlashcardPage
    from ui.vocabulary.review_page import ReviewPage
    from ui.vocabulary.vocabulary_page import VocabularyPage

    content, progress = stores
    page = VocabularyPage(content)
    assert page.row_count == 72
    page.set_level("A2")
    assert page.row_count == 24
    page.set_search("arzt")
    assert page.row_count == 1
    page.set_search("")
    page.set_level("Tümü")
    page.select_row(0)
    page.close()

    flash = FlashcardPage(content, progress, clock=lambda: NOW)
    assert flash.card.total == 20
    flash.set_level("B1")
    flash.start_set()
    assert flash.card.total == 20
    flash.close()

    review = ReviewPage(content, progress, clock=lambda: NOW)
    assert not review.card.isVisible()
    review.close()


def test_review_page_starts_only_when_words_are_due(qapp, stores):
    from ui.vocabulary.review_page import ReviewPage

    content, progress = stores
    word_id = content.words("A1")[0].id
    progress.record_vocabulary_answer(word_id, False, now=NOW)
    review = ReviewPage(content, progress, clock=lambda: NOW)
    review.start_review()
    assert review.card.total == 1
    review.card.reveal()
    review.card.answer(True)
    assert review.card.is_finished
    review.close()


def test_flashcard_empty_deck_shows_no_card(qapp, stores):
    from ui.vocabulary.flashcard_widget import FlashcardWidget

    widget = FlashcardWidget(lambda _id, _c: None)
    widget.load([])
    assert widget.current is None
    assert widget.total == 0
