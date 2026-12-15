"""İçerik paketlerini (JSON) doğrulayıp yerel veritabanına aktarır.

Paket yapısı: content/<SEVİYE>/lessons.json ve content/<SEVİYE>/grammar.json.

Güvenlik kuralları:
  * Önce tüm paket doğrulanır; tek bir hata varsa veritabanına hiçbir şey yazılmaz.
  * Aktarım idempotenttir: aynı paket tekrar aktarılırsa kayıtlar güncellenir, çoğalmaz.
  * Kullanıcının ilerlemesi (tamamlamalar) içerik güncellemesinden etkilenmez; ilerleme
    lesson/grammar kimliğine değil doğal anahtara (seviye+ünite+sıra) bağlıdır.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from config.settings import LEVELS
from database.models.base import utcnow
from database.models.tables import Exam, GrammarTopic, Lesson, Vocabulary

LESSONS_FILE = "lessons.json"
GRAMMAR_FILE = "grammar.json"
VOCABULARY_FILE = "vocabulary.json"
EXAMS_FILE = "exams.json"
SECTION_TYPES = ("text", "table", "dialogue", "tip")
WORD_TYPES = ("Nomen", "Verb", "Adjektiv", "Adverb", "Ausdruck")
ARTICLES = ("der", "die", "das")
UNIT_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")


class ContentError(Exception):
    """İçerik paketi geçersiz. Mesaj Türkçedir ve dosya ile alan bilgisini içerir."""


@dataclass(frozen=True)
class ImportResult:
    level: str
    lessons: int
    grammar_topics: int
    words: int = 0


@dataclass(frozen=True)
class LoadedPackage:
    level: str
    version: int
    lessons: tuple[dict[str, Any], ...]
    topics: tuple[dict[str, Any], ...]
    words: tuple[dict[str, Any], ...] = ()
    exams: tuple[dict[str, Any], ...] = ()


# ---- doğrulama yardımcıları --------------------------------------------------
def _text(obj: dict, key: str, where: str, *, allow_empty: bool = False) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ContentError(f"{where}: '{key}' boş olmayan bir metin olmalı.")
    return value


def _number(obj: dict, key: str, where: str, minimum: int = 1) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ContentError(f"{where}: '{key}' en az {minimum} olan bir tam sayı olmalı.")
    return value


def _items(obj: dict, key: str, where: str, *, non_empty: bool = True) -> list:
    value = obj.get(key)
    if not isinstance(value, list) or (non_empty and not value):
        raise ContentError(f"{where}: '{key}' {'boş olmayan ' if non_empty else ''}bir liste olmalı.")
    return value


def _validate_exercise(item: Any, where: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ContentError(f"{where}: alıştırma bir nesne olmalı.")
    options = _items(item, "options", where)
    if not 2 <= len(options) <= 4:
        raise ContentError(f"{where}: 'options' 2 ila 4 seçenek içermeli.")
    for option in options:
        if not isinstance(option, str) or not option.strip():
            raise ContentError(f"{where}: her seçenek boş olmayan bir metin olmalı.")
    answer = item.get("answer")
    if isinstance(answer, bool) or not isinstance(answer, int) or not 0 <= answer < len(options):
        raise ContentError(f"{where}: 'answer' geçerli bir seçenek dizini olmalı (0 ile {len(options) - 1} arası).")
    return {
        "question": _text(item, "question", where),
        "options": options,
        "answer": answer,
        "explanation": _text(item, "explanation", where),
    }


def _validate_sections(sections: list, where: str) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for index, section in enumerate(sections):
        here = f"{where}, bölüm {index + 1}"
        if not isinstance(section, dict):
            raise ContentError(f"{here}: bölüm bir nesne olmalı.")
        kind = section.get("type")
        if kind not in SECTION_TYPES:
            raise ContentError(f"{here}: 'type' şunlardan biri olmalı: {', '.join(SECTION_TYPES)}.")
        if kind in ("text", "tip"):
            body = _text(section, "body", here)
            result.append({"type": kind, "heading": section.get("heading", ""), "body": body})
        elif kind == "table":
            headers = _items(section, "headers", here)
            if len(headers) < 2 or not all(isinstance(h, str) and h for h in headers):
                raise ContentError(f"{here}: tablo en az 2 başlık içermeli.")
            rows = _items(section, "rows", here)
            for row in rows:
                if not isinstance(row, list) or len(row) != len(headers):
                    raise ContentError(f"{here}: her satır başlık sayısı kadar hücre içermeli.")
            result.append({"type": kind, "heading": section.get("heading", ""),
                           "headers": headers, "rows": rows})
        else:  # dialogue
            lines = _items(section, "lines", here)
            checked = []
            for line in lines:
                if not isinstance(line, dict):
                    raise ContentError(f"{here}: diyalog satırı bir nesne olmalı.")
                checked.append({"speaker": _text(line, "speaker", here),
                                "de": _text(line, "de", here),
                                "tr": _text(line, "tr", here)})
            result.append({"type": kind, "heading": section.get("heading", ""), "lines": checked})
    return result


def _validate_lesson(item: Any, where: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ContentError(f"{where}: ders bir nesne olmalı.")
    unit_id = _text(item, "unit_id", where)
    if not UNIT_ID_PATTERN.match(unit_id):
        raise ContentError(f"{where}: 'unit_id' küçük harf, rakam ve tire içermeli ({unit_id!r}).")
    here = f"{where} ({unit_id})"
    sections = _validate_sections(_items(item, "sections", here), here)
    exercises = [_validate_exercise(e, f"{here}, alıştırma {i + 1}")
                 for i, e in enumerate(_items(item, "exercises", here))]
    return {
        "unit_id": unit_id,
        "unit_order": _number(item, "unit_order", here),
        "unit_title": _text(item, "unit_title", here),
        "order_number": _number(item, "order_number", here),
        "title": _text(item, "title", here),
        "description": _text(item, "description", here, allow_empty=True),
        "sections": sections,
        "exercises": exercises,
    }


def _validate_topic(item: Any, where: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ContentError(f"{where}: gramer konusu bir nesne olmalı.")
    order = _number(item, "order_number", where)
    here = f"{where} (sıra {order})"
    examples = []
    for i, example in enumerate(_items(item, "examples", here)):
        if not isinstance(example, dict):
            raise ContentError(f"{here}: örnek bir nesne olmalı.")
        examples.append({"de": _text(example, "de", f"{here}, örnek {i + 1}"),
                         "tr": _text(example, "tr", f"{here}, örnek {i + 1}")})
    mistakes = [m for m in _items(item, "common_mistakes", here, non_empty=False)]
    if not all(isinstance(m, str) and m.strip() for m in mistakes):
        raise ContentError(f"{here}: 'common_mistakes' boş olmayan metinlerden oluşmalı.")
    exercises = [_validate_exercise(e, f"{here}, alıştırma {i + 1}")
                 for i, e in enumerate(_items(item, "exercises", here))]
    return {
        "order_number": order,
        "title": _text(item, "title", here),
        "explanation": _text(item, "explanation", here),
        "examples": examples,
        "common_mistakes": mistakes,
        "exercises": exercises,
    }


def _validate_word(item: Any, where: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ContentError(f"{where}: kelime bir nesne olmalı.")
    german = _text(item, "german_word", where)
    here = f"{where} ({german})"
    word_type = _text(item, "word_type", here)
    if word_type not in WORD_TYPES:
        raise ContentError(f"{here}: 'word_type' şunlardan biri olmalı: {', '.join(WORD_TYPES)}.")
    article = item.get("article")
    if word_type == "Nomen":
        if article not in ARTICLES:
            raise ContentError(f"{here}: isim için 'article' der, die veya das olmalı.")
    elif article is not None:
        raise ContentError(f"{here}: yalnızca isimlerin 'article' alanı dolu olmalı.")
    plural = item.get("plural")
    if plural is not None and (not isinstance(plural, str) or not plural.strip()):
        raise ContentError(f"{here}: 'plural' boş metin ya da null olmalı.")
    return {
        "german_word": german,
        "article": article,
        "plural": plural,
        "word_type": word_type,
        "turkish_meaning": _text(item, "turkish_meaning", here),
        "example_sentence": _text(item, "example_sentence", here),
        "example_translation": _text(item, "example_translation", here),
        "category": _text(item, "category", here),
    }


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ContentError(f"İçerik dosyası bulunamadı: {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContentError(f"{path.name} okunamadı veya geçerli JSON değil: {exc}") from exc
    if not isinstance(data, dict):
        raise ContentError(f"{path.name}: kök öğe bir nesne olmalı.")
    return data


def load_package(level_dir: Path) -> LoadedPackage:
    """Seviye klasörünü okur ve doğrular. Hata varsa ContentError fırlatır; veritabanına dokunmaz."""
    lessons_data = _read_json(level_dir / LESSONS_FILE)
    grammar_data = _read_json(level_dir / GRAMMAR_FILE)

    level = _text(lessons_data, "level", LESSONS_FILE)
    if level not in LEVELS:
        raise ContentError(f"{LESSONS_FILE}: bilinmeyen seviye {level!r}.")
    if _text(grammar_data, "level", GRAMMAR_FILE) != level:
        raise ContentError("lessons.json ve grammar.json farklı seviyeye ait.")
    version = _number(lessons_data, "package_version", LESSONS_FILE)

    lessons = tuple(_validate_lesson(item, f"{LESSONS_FILE}, ders {i + 1}")
                    for i, item in enumerate(_items(lessons_data, "lessons", LESSONS_FILE)))
    topics = tuple(_validate_topic(item, f"{GRAMMAR_FILE}, konu {i + 1}")
                   for i, item in enumerate(_items(grammar_data, "topics", GRAMMAR_FILE)))

    words: tuple[dict[str, Any], ...] = ()
    if (level_dir / VOCABULARY_FILE).is_file():
        vocabulary_data = _read_json(level_dir / VOCABULARY_FILE)
        if _text(vocabulary_data, "level", VOCABULARY_FILE) != level:
            raise ContentError("vocabulary.json, lessons.json ile farklı seviyeye ait.")
        words = tuple(_validate_word(item, f"{VOCABULARY_FILE}, kelime {i + 1}")
                      for i, item in enumerate(_items(vocabulary_data, "words", VOCABULARY_FILE)))
        _ensure_unique([(w["german_word"], w["word_type"]) for w in words], "kelime")

    exams: tuple[dict[str, Any], ...] = ()
    if (level_dir / EXAMS_FILE).is_file():
        exams_data = _read_json(level_dir / EXAMS_FILE)
        if _text(exams_data, "level", EXAMS_FILE) != level:
            raise ContentError("exams.json, lessons.json ile farklı seviyeye ait.")
        exams = tuple(_validate_exam(item, f"{EXAMS_FILE}, sınav {i + 1}")
                      for i, item in enumerate(_items(exams_data, "exams", EXAMS_FILE)))
        _ensure_unique([e["title"] for e in exams], "sınav")

    _ensure_unique(
        [(l["unit_id"], l["order_number"]) for l in lessons], "ders konumu (ünite + sıra)")
    _ensure_unique([t["order_number"] for t in topics], "gramer konusu sırası")
    return LoadedPackage(level=level, version=version, lessons=lessons, topics=topics,
                         words=words, exams=exams)


def _validate_exam(item: Any, where: str) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ContentError(f"{where}: sınav bir nesne olmalı.")
    passing = item.get("passing_score")
    if not isinstance(passing, int) or not 0 <= passing <= 100:
        raise ContentError(f"{where}: 'passing_score' 0 ile 100 arasında bir tam sayı olmalı.")
    questions = []
    for i, q in enumerate(_items(item, "questions", where)):
        qwhere = f"{where}, soru {i + 1}"
        if not isinstance(q, dict):
            raise ContentError(f"{qwhere}: soru bir nesne olmalı.")
        options = _items(q, "options", qwhere)
        if len(options) < 2 or not all(isinstance(o, str) and o.strip() for o in options):
            raise ContentError(f"{qwhere}: en az 2 boş olmayan seçenek gerekli.")
        answer = q.get("answer")
        if not isinstance(answer, int) or not 0 <= answer < len(options):
            raise ContentError(f"{qwhere}: 'answer' geçerli bir seçenek dizini olmalı.")
        questions.append({
            "question": _text(q, "question", qwhere),
            "options": [o.strip() for o in options],
            "answer": answer,
            "explanation": _text(q, "explanation", qwhere),
        })
    if len(questions) < 5:
        raise ContentError(f"{where}: en az 5 soru olmalı.")
    return {
        "title": _text(item, "title", where),
        "description": _text(item, "description", where),
        "passing_score": passing,
        "questions": questions,
    }


def _upsert_exam(session: Session, package: LoadedPackage, data: dict[str, Any]) -> None:
    row = session.scalar(select(Exam).where(Exam.level == package.level, Exam.title == data["title"]))
    if row is None:
        row = Exam(level=package.level, title=data["title"])
        session.add(row)
    row.description = data["description"]
    row.passing_score = data["passing_score"]
    row.questions = json.dumps(data["questions"], ensure_ascii=False)
    row.is_published = True


def _ensure_unique(keys: list, label: str) -> None:
    seen: set = set()
    for key in keys:
        if key in seen:
            raise ContentError(f"Aynı {label} birden fazla kez tanımlanmış: {key}")
        seen.add(key)


# ---- aktarım ----------------------------------------------------------------
def import_package(session_factory: sessionmaker[Session], level_dir: Path) -> ImportResult:
    """Paketi doğrular ve veritabanına yazar. Tek işlemde; hata olursa hiçbir şey yazılmaz."""
    package = load_package(level_dir)
    with session_factory.begin() as session:
        for data in package.lessons:
            _upsert_lesson(session, package, data)
        for data in package.topics:
            _upsert_topic(session, package, data)
        for data in package.words:
            _upsert_word(session, package, data)
        for data in package.exams:
            _upsert_exam(session, package, data)
    return ImportResult(level=package.level, lessons=len(package.lessons),
                        grammar_topics=len(package.topics), words=len(package.words))


def _upsert_word(session: Session, package: LoadedPackage, data: dict[str, Any]) -> None:
    row = session.scalar(select(Vocabulary).where(
        Vocabulary.german_word == data["german_word"],
        Vocabulary.word_type == data["word_type"],
    ))
    if row is None:
        row = Vocabulary(german_word=data["german_word"], word_type=data["word_type"])
        session.add(row)
    row.article = data["article"]
    row.plural = data["plural"]
    row.turkish_meaning = data["turkish_meaning"]
    row.example_sentence = data["example_sentence"]
    row.example_translation = data["example_translation"]
    row.category = data["category"]
    row.level = package.level


def _upsert_lesson(session: Session, package: LoadedPackage, data: dict[str, Any]) -> None:
    row = session.scalar(select(Lesson).where(
        Lesson.level == package.level,
        Lesson.unit_id == data["unit_id"],
        Lesson.order_number == data["order_number"],
    ))
    if row is None:
        row = Lesson(level=package.level, unit_id=data["unit_id"],
                     order_number=data["order_number"], created_at=utcnow())
        session.add(row)
    payload = {
        "unit_title": data["unit_title"],
        "unit_order": data["unit_order"],
        "sections": data["sections"],
        "exercises": data["exercises"],
    }
    row.title = data["title"]
    row.description = data["description"]
    row.content = json.dumps(payload, ensure_ascii=False)
    row.is_published = True
    row.version = package.version
    row.updated_at = utcnow()


def _upsert_topic(session: Session, package: LoadedPackage, data: dict[str, Any]) -> None:
    row = session.scalar(select(GrammarTopic).where(
        GrammarTopic.level == package.level,
        GrammarTopic.order_number == data["order_number"],
    ))
    if row is None:
        row = GrammarTopic(level=package.level, order_number=data["order_number"])
        session.add(row)
    row.title = data["title"]
    row.explanation = data["explanation"]
    row.examples = json.dumps(data["examples"], ensure_ascii=False)
    row.common_mistakes = json.dumps(data["common_mistakes"], ensure_ascii=False)
    row.exercises = json.dumps(data["exercises"], ensure_ascii=False)
    row.is_published = True
