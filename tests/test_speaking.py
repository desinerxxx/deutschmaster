"""Aşama 10 testleri: diyalog verisi, konuşma servisi (sahte motor) ve dinleme/konuşma ekranı."""

from __future__ import annotations

import datetime as dt
import os

import pytest
from PySide6.QtCore import QLocale

from config.settings import RESOURCE_ROOT
from core.speech import GERMAN_HELP, SpeechService
from database.sqlite.content_importer import import_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository

CONTENT = RESOURCE_ROOT / "content"


class FakeVoice:
    def __init__(self, locale_name: str) -> None:
        self._locale = QLocale(locale_name)

    def locale(self) -> QLocale:
        return self._locale


class FakeEngine:
    def __init__(self, voices: list[FakeVoice]) -> None:
        self._voices = voices
        self.chosen = None
        self.spoken: list[str] = []
        self.stopped = 0

    def availableVoices(self) -> list[FakeVoice]:  # noqa: N802 (Qt adı)
        return list(self._voices)

    def setVoice(self, voice: FakeVoice) -> None:  # noqa: N802
        self.chosen = voice

    def say(self, text: str) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        self.stopped += 1


GERMAN_ENGINE = lambda: FakeEngine([FakeVoice("tr_TR"), FakeVoice("de_DE")])  # noqa: E731
NO_GERMAN_ENGINE = lambda: FakeEngine([FakeVoice("tr_TR")])  # noqa: E731


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


@pytest.fixture
def content(tmp_path):
    engine = create_db_engine(tmp_path / "speak.db")
    initialize_schema(engine)
    factory = make_session_factory(engine)
    for level in ("A1", "A2", "B1"):
        import_package(factory, CONTENT / level)
    yield ContentRepository(factory), ProgressRepository(factory)
    engine.dispose()


# ---- diyalog verisi -------------------------------------------------------------
@pytest.mark.parametrize("level, count", [("A1", 12), ("A2", 12), ("B1", 11)])
def test_every_level_has_its_dialogues(content, level, count):
    repo, _progress = content
    dialogues = repo.dialogues(level)
    assert len(dialogues) == count
    assert all(len(d.lines) >= 2 for d in dialogues)
    assert all(line.de and line.tr for d in dialogues for line in d.lines)


def test_dialogue_keys_are_unique(content):
    repo, _progress = content
    keys = [d.key for level in ("A1", "A2", "B1") for d in repo.dialogues(level)]
    assert len(keys) == len(set(keys)) == 35


# ---- konuşma servisi ---------------------------------------------------------------
def test_service_is_available_with_a_german_voice():
    engine = GERMAN_ENGINE()
    service = SpeechService(engine_factory=lambda: engine)
    assert service.available
    assert service.unavailable_reason == ""
    assert engine.chosen.locale().name() == "de_DE"
    assert service.say("Guten Morgen")
    assert engine.spoken == ["Guten Morgen"]


def test_service_reports_missing_german_voice_without_speaking():
    engine = NO_GERMAN_ENGINE()
    service = SpeechService(engine_factory=lambda: engine)
    assert not service.available
    assert service.unavailable_reason == GERMAN_HELP
    assert "Almanca" in service.unavailable_reason
    assert service.say("Hallo") is False
    assert engine.spoken == []


def test_service_reports_engine_start_failure():
    def broken():
        raise RuntimeError("motor yok")

    service = SpeechService(engine_factory=broken)
    assert not service.available
    assert "motor yok" in service.unavailable_reason


def test_empty_text_is_not_spoken():
    engine = GERMAN_ENGINE()
    service = SpeechService(engine_factory=lambda: engine)
    assert service.say("   ") is False
    assert engine.spoken == []


def test_stop_is_forwarded_to_engine():
    engine = GERMAN_ENGINE()
    service = SpeechService(engine_factory=lambda: engine)
    service.stop()
    assert engine.stopped == 1


# ---- ekran -------------------------------------------------------------------------
def test_page_walks_lines_and_speaks_them(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage

    repo, _progress = content
    engine = GERMAN_ENGINE()
    page = ListenSpeakPage(repo, SpeechService(engine_factory=lambda: engine), mode="speaking")
    dialogue = page.current_dialogue
    assert dialogue is not None

    page.listen_line()
    assert engine.spoken == [dialogue.lines[0].de]

    page.next_line()
    assert page.line_index == 1
    page.listen_line()
    assert engine.spoken[-1] == dialogue.lines[1].de

    for _ in range(len(dialogue.lines) + 3):
        page.next_line()
    assert page.line_index == len(dialogue.lines) - 1  # sonda dur

    page.previous_line()
    page.previous_line()
    page.previous_line()
    page.previous_line()
    assert page.line_index == 0  # başta dur
    page.close()


def test_listen_dialogue_speaks_all_lines_in_one_go(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage

    repo, _progress = content
    engine = GERMAN_ENGINE()
    page = ListenSpeakPage(repo, SpeechService(engine_factory=lambda: engine))
    dialogue = page.current_dialogue
    page.listen_dialogue()
    assert len(engine.spoken) == 1
    for line in dialogue.lines:
        assert line.de in engine.spoken[0]
    page.close()


def test_translation_toggles_and_resets_on_next_line(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage

    repo, _progress = content
    page = ListenSpeakPage(repo, SpeechService(engine_factory=GERMAN_ENGINE))
    assert page._translation.text() == ""
    page.toggle_translation()
    assert page._translation.text() == page.current_dialogue.lines[0].tr
    page.next_line()
    assert page._translation.text() == ""
    page.close()


def test_page_without_german_voice_disables_speech_buttons(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage

    repo, _progress = content
    page = ListenSpeakPage(repo, SpeechService(engine_factory=NO_GERMAN_ENGINE))
    assert "Almanca ses bulunamadı" in page._speech_status.text()
    assert not page._listen_btn.isEnabled()
    assert not page._all_btn.isEnabled()
    page.close()


def test_level_switch_loads_that_levels_dialogues(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage

    repo, _progress = content
    page = ListenSpeakPage(repo, SpeechService(engine_factory=GERMAN_ENGINE))
    page._level.setCurrentText("B1")
    assert page.current_dialogue.level == "B1"
    assert page._dialogue.count() == 11
    page.close()


def test_mode_changes_the_title(qapp, content):
    from ui.speaking.listen_speak_page import ListenSpeakPage
    from PySide6.QtWidgets import QLabel

    repo, _progress = content
    listening = ListenSpeakPage(repo, SpeechService(engine_factory=GERMAN_ENGINE), mode="listening")
    speaking = ListenSpeakPage(repo, SpeechService(engine_factory=GERMAN_ENGINE), mode="speaking")
    titles_l = [w.text() for w in listening.findChildren(QLabel)]
    titles_s = [w.text() for w in speaking.findChildren(QLabel)]
    assert "Dinleme" in titles_l
    assert "Konuşma" in titles_s
    listening.close()
    speaking.close()
