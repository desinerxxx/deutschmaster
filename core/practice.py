"""Okuma, yazma ve çeviri alıştırmaları: paketi okur, doğrular ve yazma/çeviri cevaplarını denetler.

Denetim deterministiktir (dış servis yok): yazmada kelime sayısı, zorunlu kalıplar; çeviride
kabul edilen cevapla karşılaştırma. Dilbilgisi değerlendirmesi yapılmaz.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from config.settings import LEVELS
from core.content_paths import resolve_level_dir

PRACTICE_FILE = "practice.json"


class PracticeError(ValueError):
    """Alıştırma paketi geçersiz ya da okunamıyor."""


@dataclass(frozen=True)
class Question:
    question: str
    options: tuple[str, ...]
    answer: int
    explanation: str


@dataclass(frozen=True)
class ReadingText:
    id: str
    title: str
    text: str
    questions: tuple[Question, ...]


@dataclass(frozen=True)
class WritingTask:
    id: str
    prompt: str
    min_words: int
    max_words: int
    required: tuple[str, ...]
    sample: str


@dataclass(frozen=True)
class TranslationItem:
    id: str
    turkish: str
    accepted: tuple[str, ...]


@dataclass(frozen=True)
class PracticeSet:
    level: str
    reading: tuple[ReadingText, ...]
    writing: tuple[WritingTask, ...]
    translation: tuple[TranslationItem, ...]


@dataclass(frozen=True)
class WritingResult:
    word_count: int
    length_ok: bool
    missing: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return self.length_ok and not self.missing


# ---- denetim -----------------------------------------------------------------
def normalize(text: str) -> str:
    """Büyük/küçük harf ve noktalama farkını yok sayar."""
    text = re.sub(r"[^\w\s]", " ", text.casefold())
    return " ".join(text.split())


def check_translation(item: TranslationItem, answer: str) -> bool:
    given = normalize(answer)
    return bool(given) and given in {normalize(a) for a in item.accepted}


def check_writing(task: WritingTask, text: str) -> WritingResult:
    words = text.split()
    count = len(words)
    padded = f" {normalize(text)} "
    missing = tuple(p for p in task.required if f" {normalize(p)} " not in padded)
    return WritingResult(
        word_count=count,
        length_ok=task.min_words <= count <= task.max_words,
        missing=missing,
    )


# ---- yükleme -----------------------------------------------------------------
def load_practice(level: str, content_root: Path | None = None) -> PracticeSet:
    if level not in LEVELS:
        raise PracticeError(f"Bilinmeyen seviye: {level}")
    level_dir = (content_root / level) if content_root is not None else resolve_level_dir(level)
    path = level_dir / PRACTICE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PracticeError(f"{level}: {PRACTICE_FILE} bulunamadı.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise PracticeError(f"{level}: {PRACTICE_FILE} okunamadı: {exc}") from exc
    if not isinstance(data, dict) or data.get("level") != level:
        raise PracticeError(f"{level}: paket seviyesi dosya adıyla eşleşmiyor.")

    reading = tuple(_reading(item, level) for item in _items(data, "reading", level))
    writing = tuple(_writing(item, level) for item in _items(data, "writing", level))
    translation = tuple(_translation(item, level) for item in _items(data, "translation", level))
    for name, ids in (("okuma", [r.id for r in reading]),
                      ("yazma", [w.id for w in writing]),
                      ("çeviri", [t.id for t in translation])):
        if len(ids) != len(set(ids)):
            raise PracticeError(f"{level}: {name} kimlikleri benzersiz olmalı.")
    for task in writing:
        if not check_writing(task, task.sample).passed:
            raise PracticeError(f"{level}: {task.id} örnek cevabı kendi kurallarını geçmiyor.")
    return PracticeSet(level=level, reading=reading, writing=writing, translation=translation)


def _items(data: dict, key: str, level: str) -> list:
    value = data.get(key)
    if not isinstance(value, list) or not value:
        raise PracticeError(f"{level}: '{key}' boş olmayan bir liste olmalı.")
    return value


def _text(item: dict, key: str, where: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PracticeError(f"{where}: '{key}' boş olmayan metin olmalı.")
    return value.strip()


def _strings(item: dict, key: str, where: str, minimum: int = 1) -> tuple[str, ...]:
    value = item.get(key)
    if not isinstance(value, list) or len(value) < minimum or not all(
            isinstance(v, str) and v.strip() for v in value):
        raise PracticeError(f"{where}: '{key}' en az {minimum} boş olmayan metin içermeli.")
    return tuple(v.strip() for v in value)


def _reading(item: dict, level: str) -> ReadingText:
    where = f"{level} okuma"
    if not isinstance(item, dict):
        raise PracticeError(f"{where}: nesne olmalı.")
    questions_raw = item.get("questions")
    if not isinstance(questions_raw, list) or not questions_raw:
        raise PracticeError(f"{where}: 'questions' boş olmayan liste olmalı.")
    questions = []
    for q in questions_raw:
        if not isinstance(q, dict):
            raise PracticeError(f"{where}: soru nesne olmalı.")
        options = _strings(q, "options", where, minimum=2)
        answer = q.get("answer")
        if not isinstance(answer, int) or not 0 <= answer < len(options):
            raise PracticeError(f"{where}: 'answer' geçerli bir seçenek dizini olmalı.")
        questions.append(Question(
            question=_text(q, "question", where),
            options=options,
            answer=answer,
            explanation=_text(q, "explanation", where),
        ))
    return ReadingText(
        id=_text(item, "id", where),
        title=_text(item, "title", where),
        text=_text(item, "text", where),
        questions=tuple(questions),
    )


def _writing(item: dict, level: str) -> WritingTask:
    where = f"{level} yazma"
    if not isinstance(item, dict):
        raise PracticeError(f"{where}: nesne olmalı.")
    minimum, maximum = item.get("min_words"), item.get("max_words")
    if not all(isinstance(v, int) for v in (minimum, maximum)) or not 1 <= minimum <= maximum:
        raise PracticeError(f"{where}: 'min_words' ve 'max_words' 1 ≤ min ≤ max olmalı.")
    return WritingTask(
        id=_text(item, "id", where),
        prompt=_text(item, "prompt", where),
        min_words=minimum,
        max_words=maximum,
        required=_strings(item, "required", where, minimum=1),
        sample=_text(item, "sample", where),
    )


def _translation(item: dict, level: str) -> TranslationItem:
    where = f"{level} çeviri"
    if not isinstance(item, dict):
        raise PracticeError(f"{where}: nesne olmalı.")
    return TranslationItem(
        id=_text(item, "id", where),
        turkish=_text(item, "turkish", where),
        accepted=_strings(item, "accepted", where, minimum=1),
    )
