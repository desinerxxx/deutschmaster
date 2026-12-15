"""Aşama 5 sunucu testleri: sync_push / sync_pull fonksiyonları gerçek PostgreSQL üzerinde.

Yardımcılar ve PostgreSQL sunucusu tests/test_supabase_migrations.py'den yeniden kullanılır.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid

import pytest
from psycopg import errors

from tests.test_supabase_migrations import (  # noqa: F401 (fixture'lar bu içe aktarımla gelir)
    act_as,
    add_lesson,
    conn,
    new_user,
    pg_uri,
    scalar,
)


def push(conn, payload: dict) -> dict:
    with conn.cursor() as cur:
        cur.execute("select public.sync_push(%s::jsonb)", (json.dumps(payload),))
        return cur.fetchone()[0]


def pull(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("select public.sync_pull()")
        return cur.fetchone()[0]


def empty_payload(**overrides) -> dict:
    payload = {"settings": None, "lesson_completions": [], "grammar_completions": [],
               "study_sessions": [], "exam_results": [], "vocabulary_progress": []}
    payload.update(overrides)
    return payload


def session_item(day: dt.date, minutes: int, client_id: str | None = None) -> dict:
    return {"client_id": client_id or str(uuid.uuid4()), "study_date": day.isoformat(),
            "minutes": minutes, "activity": "lesson",
            "created_at": f"{day.isoformat()}T10:00:00+00:00"}


def test_settings_last_writer_wins_on_server(conn):
    uid = new_user(conn, "srv-settings@example.test")
    act_as(conn, "authenticated", uid)
    push(conn, empty_payload(settings={"current_level": "B1", "daily_goal_minutes": 40,
                                       "updated_at": "2030-01-01T00:00:00+00:00"}))
    push(conn, empty_payload(settings={"current_level": "A2", "daily_goal_minutes": 10,
                                       "updated_at": "2020-01-01T00:00:00+00:00"}))
    act_as(conn)
    row = conn.execute("select current_level, daily_goal_minutes from public.user_progress "
                       "where user_id = %s", (uid,)).fetchone()
    assert row == ("B1", 40)  # daha eski ayar üzerine yazamaz


def test_completions_and_sessions_are_idempotent(conn):
    add_lesson(conn, "Sunucu dersi", True, 1, unit="srv_u1")
    uid = new_user(conn, "srv-idem@example.test")
    today = conn.execute("select current_date").fetchone()[0]
    lesson = {"level": "A1", "unit_id": "srv_u1", "order_number": 1,
              "completed_at": "2026-12-01T10:00:00+00:00"}
    session = session_item(today, 25)

    act_as(conn, "authenticated", uid)
    first = push(conn, empty_payload(lesson_completions=[lesson], study_sessions=[session]))
    second = push(conn, empty_payload(lesson_completions=[lesson], study_sessions=[session]))
    assert first["lesson_completions"] == 1 and second["lesson_completions"] == 0
    assert second["study_sessions"] == 0

    act_as(conn)
    assert scalar(conn, "select count(*) from public.user_lesson_progress where user_id = %s", (uid,)) == 1
    assert scalar(conn, "select count(*) from public.study_sessions where user_id = %s", (uid,)) == 1
    assert scalar(conn, "select completed_lessons from public.user_progress where user_id = %s", (uid,)) == 1
    assert scalar(conn, "select total_study_time from public.user_progress where user_id = %s", (uid,)) == 25


def test_vocabulary_keeps_newest_review_per_word(conn):
    act_as(conn)
    word_id = conn.execute(
        "insert into public.vocabulary (german_word, turkish_meaning, word_type, level, article) "
        "values ('Baum', 'ağaç', 'Nomen', 'A1', 'der') returning id").fetchone()[0]
    uid = new_user(conn, "srv-vocab@example.test")

    def word(level: int, when: str) -> dict:
        return {"german_word": "Baum", "word_type": "Nomen", "repetition_level": level,
                "next_review_at": None, "last_reviewed_at": when,
                "correct_count": level, "wrong_count": 0}

    act_as(conn, "authenticated", uid)
    push(conn, empty_payload(vocabulary_progress=[
        word(1, "2026-01-01T00:00:00+00:00"),
        word(3, "2026-02-01T00:00:00+00:00"),  # aynı gönderimde en yeni olan kazanır
    ]))
    push(conn, empty_payload(vocabulary_progress=[word(0, "2025-06-01T00:00:00+00:00")]))  # eski: yok sayılır

    act_as(conn)
    level = scalar(conn, "select repetition_level from public.user_vocabulary_progress "
                         "where user_id = %s and vocabulary_id = %s", (uid, word_id))
    assert level == 3


def test_pull_returns_only_the_callers_data(conn):
    alice = new_user(conn, "pull-alice@example.test")
    bob = new_user(conn, "pull-bob@example.test")
    today = conn.execute("select current_date").fetchone()[0]

    act_as(conn, "authenticated", alice)
    push(conn, empty_payload(study_sessions=[session_item(today, 30)]))

    act_as(conn, "authenticated", bob)
    assert pull(conn)["study_sessions"] == []

    act_as(conn, "authenticated", alice)
    data = pull(conn)
    assert len(data["study_sessions"]) == 1
    assert data["study_sessions"][0]["minutes"] == 30


def test_sync_requires_authentication(conn):
    act_as(conn)  # kimliksiz: auth.uid() boş
    with pytest.raises(errors.InsufficientPrivilege):
        push(conn, empty_payload())
    conn.rollback()  # hatalı işlemden sonra işlemi temizle
    act_as(conn)
    with pytest.raises(errors.InsufficientPrivilege):
        pull(conn)


def test_streak_counts_consecutive_days_ending_today_or_yesterday(conn):
    uid = new_user(conn, "srv-streak@example.test")
    today = conn.execute("select current_date").fetchone()[0]
    days = [today, today - dt.timedelta(days=1), today - dt.timedelta(days=2),
            today - dt.timedelta(days=5)]  # 5 gün önceki kopuk: sayılmaz
    act_as(conn, "authenticated", uid)
    push(conn, empty_payload(study_sessions=[session_item(d, 10) for d in days]))

    act_as(conn)
    assert scalar(conn, "select daily_streak from public.user_progress where user_id = %s", (uid,)) == 3


def test_exam_result_syncs_by_exam_title(conn):
    act_as(conn)
    exam_id = conn.execute(
        "insert into public.exams (level, title, passing_score, is_published) "
        "values ('A1', 'Sunucu sınavı', 60, true) returning id").fetchone()[0]
    uid = new_user(conn, "srv-exam@example.test")
    result = {"client_id": str(uuid.uuid4()), "level": "A1", "exam_title": "Sunucu sınavı",
              "score": 80, "correct_answers": 8, "wrong_answers": 2,
              "completed_at": "2026-12-02T10:00:00+00:00"}

    act_as(conn, "authenticated", uid)
    push(conn, empty_payload(exam_results=[result]))
    push(conn, empty_payload(exam_results=[result]))  # tekrar gönderim: çoğalmaz
    assert len(pull(conn)["exam_results"]) == 1

    act_as(conn)
    assert scalar(conn, "select count(*) from public.user_exam_results where user_id = %s and exam_id = %s",
                  (uid, exam_id)) == 1
