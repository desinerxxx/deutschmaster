"""Aşama 11 testleri: alıştırma paketi, yazma/çeviri denetimi ve okuma/yazma/çeviri ekranları."""

from __future__ import annotations

import json
import os

import pytest

from config.settings import RESOURCE_ROOT
from core.practice import (
    PracticeError,
    TranslationItem,
    WritingTask,
    check_translation,
    check_writing,
    load_practice,
)

CONTENT = RESOURCE_ROOT / "content"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


# ---- gerçek paketler -----------------------------------------------------------
@pytest.mark.parametrize("level, readings, writings, translations", [
    ("A1", 2, 3, 6), ("A2", 2, 3, 6), ("B1", 2, 3, 6),
])
def test_real_practice_packages_load(level, readings, writings, translations):
    data = load_practice(level)
    assert (len(data.reading), len(data.writing), len(data.translation)) == (readings, writings, translations)


def test_every_question_has_a_valid_answer_index():
    for level in ("A1", "A2", "B1"):
        for text in load_practice(level).reading:
            for question in text.questions:
                assert 0 <= question.answer < len(question.options)


# ---- çeviri denetimi -------------------------------------------------------------
ITEM = TranslationItem(id="x", turkish="Ben öğrenciyim.", accepted=("Ich bin Student.", "Ich bin Studentin."))


@pytest.mark.parametrize("answer", ["Ich bin Student.", "ich bin student", "  Ich bin Studentin  ", "Ich bin Student!"])
def test_translation_accepts_case_and_punctuation_variants(answer):
    assert check_translation(ITEM, answer)


@pytest.mark.parametrize("answer", ["", "   ", "Ich bin Lehrer.", "Du bist Student."])
def test_translation_rejects_wrong_or_empty(answer):
    assert not check_translation(ITEM, answer)


# ---- yazma denetimi --------------------------------------------------------------
TASK = WritingTask(id="y", prompt="p", min_words=3, max_words=6, required=("habe", "Wien"), sample="Ich habe Wien gesehen.")


def test_writing_counts_words_and_checks_length():
    short = check_writing(TASK, "Ich habe")
    assert short.word_count == 2 and not short.length_ok
    long = check_writing(TASK, "eins zwei drei vier fünf sechs sieben")
    assert not long.length_ok
    fine = check_writing(TASK, "Ich habe Wien gesehen")
    assert fine.length_ok and fine.passed


def test_writing_requires_whole_phrase_not_substring():
    # 'habe' 'gehabe' içinde geçmemeli
    result = check_writing(TASK, "Das ist ein Gehabe in Wien")
    assert "habe" in result.missing
    assert "Wien" not in result.missing


def test_writing_reports_missing_phrases():
    result = check_writing(TASK, "eins zwei drei vier")
    assert result.missing == ("habe", "Wien")
    assert not result.passed


# ---- paket doğrulama hataları -----------------------------------------------------
def _write_package(tmp_path, level, mutate):
    level_dir = tmp_path / level
    level_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads((CONTENT / level / "practice.json").read_text(encoding="utf-8"))
    mutate(data)
    (level_dir / "practice.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_missing_file_is_a_practice_error(tmp_path):
    with pytest.raises(PracticeError, match="bulunamadı"):
        load_practice("A1", content_root=tmp_path)


def test_wrong_level_in_file_is_rejected(tmp_path):
    root = _write_package(tmp_path, "A1", lambda d: d.update(level="A2"))
    with pytest.raises(PracticeError, match="seviye"):
        load_practice("A1", content_root=root)


def test_answer_index_out_of_range_is_rejected(tmp_path):
    def mutate(d):
        d["reading"][0]["questions"][0]["answer"] = 9
    root = _write_package(tmp_path, "A1", mutate)
    with pytest.raises(PracticeError, match="answer"):
        load_practice("A1", content_root=root)


def test_min_words_above_max_is_rejected(tmp_path):
    def mutate(d):
        d["writing"][0]["min_words"], d["writing"][0]["max_words"] = 50, 10
    root = _write_package(tmp_path, "A1", mutate)
    with pytest.raises(PracticeError, match="min_words"):
        load_practice("A1", content_root=root)


def test_sample_that_fails_its_own_rules_is_rejected(tmp_path):
    def mutate(d):
        d["writing"][0]["sample"] = "Hallo."
    root = _write_package(tmp_path, "A1", mutate)
    with pytest.raises(PracticeError, match="örnek"):
        load_practice("A1", content_root=root)


def test_empty_accepted_list_is_rejected(tmp_path):
    def mutate(d):
        d["translation"][0]["accepted"] = []
    root = _write_package(tmp_path, "A1", mutate)
    with pytest.raises(PracticeError, match="accepted"):
        load_practice("A1", content_root=root)


def test_duplicate_ids_are_rejected(tmp_path):
    def mutate(d):
        d["translation"][1]["id"] = d["translation"][0]["id"]
    root = _write_package(tmp_path, "A1", mutate)
    with pytest.raises(PracticeError, match="benzersiz"):
        load_practice("A1", content_root=root)


# ---- ekranlar -----------------------------------------------------------------------
def test_reading_page_scores_correct_choices(qapp):
    from ui.practice.practice_pages import ReadingPage

    page = ReadingPage()
    assert page.question_count == 3
    for group, question in page._groups:
        group.button(question.answer).setChecked(True)
    assert page.check_answers() == 3
    assert "3 / 3 doğru" in page._result.text()
    page.close()


def test_reading_page_explains_wrong_and_unanswered(qapp):
    from ui.practice.practice_pages import ReadingPage

    page = ReadingPage()
    group, question = page._groups[0]
    group.button((question.answer + 1) % len(question.options)).setChecked(True)
    assert page.check_answers() == 0
    assert "Yanlış" in page._result.text()
    assert question.explanation in page._result.text()
    assert "Cevaplanmadı" in page._result.text()
    page.close()


def test_writing_page_checks_length_and_phrases(qapp):
    from ui.practice.practice_pages import WritingPage

    page = WritingPage()
    page._editor.setPlainText("Ich habe")
    result = page.check_text()
    assert result is not None and not result.passed
    assert "Uzunluk hedefin dışında" in page._result.text()
    page.close()


def test_writing_sample_passes_the_check(qapp):
    from ui.practice.practice_pages import WritingPage

    page = WritingPage()
    task = page._current_task()
    assert check_writing(task, task.sample).passed
    page.show_sample()
    assert task.sample in page._result.text()
    page.close()


def test_translation_page_scores_and_advances(qapp):
    from ui.practice.practice_pages import TranslationPage

    page = TranslationPage()
    item = page._current()
    page._answer.setText(item.accepted[0])
    assert page.check() is True
    assert page.score == (1, 1)
    page.next_item()
    page._answer.setText("falsch")
    assert page.check() is False
    assert page.score == (1, 2)
    assert "Kabul edilen" in page._result.text()
    page.close()


def test_pages_show_error_for_broken_package(qapp, monkeypatch):
    import ui.practice.practice_pages as pages

    def broken(level):
        raise PracticeError("test hatası")

    monkeypatch.setattr(pages, "load_practice", broken)
    page = pages.ReadingPage()
    assert "yüklenemedi" in page._error.text()
    assert page.question_count == 0
    page.close()
