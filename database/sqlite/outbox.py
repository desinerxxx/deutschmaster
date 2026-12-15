"""Eşitleme kuyruğu (outbox): yerel değişikliklerin sunucuya gönderilmek üzere kaydı.

Her yerel ilerleme değişikliği, veritabanı işlemiyle aynı transaction içinde bir kayıt
bırakır. Böylece uygulama bir değişiklikten sonra kapansa bile kayıt kaybolmaz.
Payload'lar doğal anahtarlar kullanır (ders: seviye+ünite+sıra; kelime: almanca+tür),
çünkü yerel ve sunucu kimlikleri farklı olabilir.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from database.models.tables import SyncOutbox

KIND_SETTINGS = "settings"
KIND_LESSON = "lesson_completion"
KIND_GRAMMAR = "grammar_completion"
KIND_SESSION = "study_session"
KIND_EXAM = "exam_result"
KIND_VOCAB = "vocabulary_progress"

# Sunucu paketindeki (sync_push) dizi anahtarları
PAYLOAD_KEYS: dict[str, str] = {
    KIND_LESSON: "lesson_completions",
    KIND_GRAMMAR: "grammar_completions",
    KIND_SESSION: "study_sessions",
    KIND_EXAM: "exam_results",
    KIND_VOCAB: "vocabulary_progress",
}


def iso(value: dt.datetime | dt.date | None) -> str | None:
    return value.isoformat() if value is not None else None


def enqueue(session: Session, kind: str, payload: dict[str, Any]) -> None:
    session.add(SyncOutbox(kind=kind, payload=json.dumps(payload, ensure_ascii=False)))


def enqueue_settings(session: Session, payload: dict[str, Any]) -> None:
    """Ayarlar LWW (son yazan kazanır) olduğundan kuyrukta yalnızca en son ayar tutulur."""
    session.execute(delete(SyncOutbox).where(SyncOutbox.kind == KIND_SETTINGS))
    enqueue(session, KIND_SETTINGS, payload)


def pending_items(session: Session) -> list[tuple[int, str, dict[str, Any]]]:
    rows = session.scalars(select(SyncOutbox).order_by(SyncOutbox.id)).all()
    return [(row.id, row.kind, json.loads(row.payload)) for row in rows]


def build_push_payload(items: list[tuple[int, str, dict[str, Any]]]) -> dict[str, Any]:
    """Kuyruk öğelerini sunucunun beklediği tek pakete dönüştürür."""
    payload: dict[str, Any] = {"settings": None}
    for key in PAYLOAD_KEYS.values():
        payload[key] = []
    for _id, kind, data in items:
        if kind == KIND_SETTINGS:
            payload["settings"] = data
        else:
            payload[PAYLOAD_KEYS[kind]].append(data)
    return payload


# ---- payload üreticileri (depo ve tam anlık görüntü aynı biçimi kullanır) ------
def settings_payload(level: str, goal: int, updated_at: dt.datetime) -> dict[str, Any]:
    return {"current_level": level, "daily_goal_minutes": goal, "updated_at": iso(updated_at)}


def lesson_payload(level: str, unit_id: str, order_number: int, completed_at: dt.datetime) -> dict[str, Any]:
    return {"level": level, "unit_id": unit_id, "order_number": order_number,
            "completed_at": iso(completed_at)}


def grammar_payload(level: str, order_number: int, completed_at: dt.datetime) -> dict[str, Any]:
    return {"level": level, "order_number": order_number, "completed_at": iso(completed_at)}


def session_payload(client_id: str, study_date: dt.date, minutes: int, activity: str,
                    created_at: dt.datetime) -> dict[str, Any]:
    return {"client_id": client_id, "study_date": iso(study_date), "minutes": minutes,
            "activity": activity, "created_at": iso(created_at)}


def exam_payload(client_id: str, level: str, exam_title: str, score: int, correct: int,
                 wrong: int, completed_at: dt.datetime) -> dict[str, Any]:
    return {"client_id": client_id, "level": level, "exam_title": exam_title, "score": score,
            "correct_answers": correct, "wrong_answers": wrong, "completed_at": iso(completed_at)}


def vocab_payload(german_word: str, word_type: str, repetition_level: int,
                  next_review_at: dt.datetime | None, last_reviewed_at: dt.datetime | None,
                  correct_count: int, wrong_count: int) -> dict[str, Any]:
    return {"german_word": german_word, "word_type": word_type,
            "repetition_level": repetition_level, "next_review_at": iso(next_review_at),
            "last_reviewed_at": iso(last_reviewed_at), "correct_count": correct_count,
            "wrong_count": wrong_count}
