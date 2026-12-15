"""Aşama 5 testleri: Supabase istemcisi, hesap servisi, eşitleme kuyruğu ve birleştirme kuralları.

Ağ istekleri httpx.MockTransport ile taklit edilir; canlı Supabase gerekmez. Sunucu tarafı
RPC fonksiyonları tests/test_supabase_migrations.py içinde gerçek PostgreSQL'de test edilir.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3

import httpx
import pytest

from config.settings import CloudConfig
from core.account_service import AccountService, InvalidInputError, NotSignedInError
from core.session_store import MemorySessionStore, StoredSession
from core.supabase_client import AuthError, NotConfiguredError, SupabaseClient, SupabaseError
from core.sync_remote import SupabaseSyncRemote
from database.models.tables import (
    Exam,
    GrammarTopic,
    Lesson,
    SchemaMeta,
    StudySession,
    UserLessonProgress,
    UserProgress,
    UserVocabularyProgress,
    Vocabulary,
)
from database.sqlite import outbox
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository
from database.sqlite.sync_service import OwnerMismatchError, SyncService, parse_timestamp

URL = "https://example.test"
KEY = "sb_publishable_test_key"
USER = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
NOW = dt.datetime(2026, 12, 15, 12, 0, 0)


# ---- yardımcılar ------------------------------------------------------------
def make_client(handler) -> SupabaseClient:
    return SupabaseClient(CloudConfig(url=URL, publishable_key=KEY),
                          transport=httpx.MockTransport(handler))


def session_json(user_id: str = USER, email: str = "ogrenci@example.test") -> dict:
    return {
        "access_token": "access-1",
        "refresh_token": "refresh-1",
        "expires_in": 3600,
        "user": {"id": user_id, "email": email},
    }


@pytest.fixture
def local(tmp_path, monkeypatch):
    """Geçici yerel veritabanı, depo ve eşitleme servisi."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    engine = create_db_engine(tmp_path / "progress.db")
    initialize_schema(engine)
    factory = make_session_factory(engine)
    yield {
        "engine": engine,
        "factory": factory,
        "repo": ProgressRepository(factory),
        "sync": SyncService(factory),
    }
    engine.dispose()


def seed_content(factory) -> dict[str, int]:
    with factory.begin() as session:
        lesson = Lesson(level="A1", unit_id="u1", title="Selamlaşma", order_number=1, is_published=True)
        lesson2 = Lesson(level="A1", unit_id="u1", title="Tanışma", order_number=2, is_published=True)
        topic = GrammarTopic(level="A1", title="sein", order_number=1)
        exam = Exam(level="A1", title="A1 Mini Sınav", passing_score=60)
        word = Vocabulary(german_word="Haus", turkish_meaning="ev", word_type="Nomen",
                          article="das", level="A1")
        session.add_all([lesson, lesson2, topic, exam, word])
        session.flush()
        return {"lesson": lesson.id, "lesson2": lesson2.id, "topic": topic.id,
                "exam": exam.id, "word": word.id}


class FakeRemote:
    def __init__(self, pull_data: dict | None = None, fail_push: bool = False):
        self.pull_data = pull_data or {}
        self.fail_push = fail_push
        self.pushed: list[dict] = []

    def push(self, payload: dict) -> dict:
        if self.fail_push:
            raise SupabaseError("Sunucuya ulaşılamadı.")
        self.pushed.append(payload)
        return {}

    def pull(self) -> dict:
        return self.pull_data


# ---- Supabase istemcisi ------------------------------------------------------
def test_client_requires_configuration():
    with pytest.raises(NotConfiguredError):
        SupabaseClient(CloudConfig(url=None, publishable_key=None))


def test_sign_in_posts_password_grant_with_publishable_key():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["apikey"] = request.headers["apikey"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=session_json())

    session = make_client(handler).sign_in("ogrenci@example.test", "gizli123")
    assert seen["url"] == f"{URL}/auth/v1/token?grant_type=password"
    assert seen["apikey"] == KEY
    assert seen["body"] == {"email": "ogrenci@example.test", "password": "gizli123"}
    assert session.user_id == USER and session.access_token == "access-1"


def test_wrong_password_gives_turkish_message():
    def handler(request):
        return httpx.Response(400, json={"error": "invalid_grant",
                                         "error_description": "Invalid login credentials"})

    with pytest.raises(AuthError, match="E-posta veya şifre hatalı"):
        make_client(handler).sign_in("a@b.test", "yanlis")


def test_sign_up_without_session_means_confirmation_pending():
    def handler(request):
        return httpx.Response(200, json={"id": USER, "email": "a@b.test"})

    assert make_client(handler).sign_up("a@b.test", "gizli123") is None


def test_network_failure_is_reported_in_turkish():
    def handler(request):
        raise httpx.ConnectError("boom")

    with pytest.raises(SupabaseError, match="Sunucuya ulaşılamadı"):
        make_client(handler).sign_in("a@b.test", "gizli123")


def test_rpc_sends_bearer_token_and_returns_json():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json={"settings": None})

    data = make_client(handler).rpc("sync_pull", {}, "tok-9")
    assert seen["path"] == "/rest/v1/rpc/sync_pull"
    assert seen["auth"] == "Bearer tok-9"
    assert data == {"settings": None}


def test_sign_out_ignores_network_errors():
    def handler(request):
        raise httpx.ConnectError("yok")

    make_client(handler).sign_out("tok")  # hata fırlatmamalı


# ---- hesap servisi -------------------------------------------------------------
def signed_in_account(handler, clock=None):
    store = MemorySessionStore()
    account = AccountService(make_client(handler), store, clock=clock)
    return account, store


def test_sign_in_stores_only_refresh_token_and_identity():
    account, store = signed_in_account(lambda r: httpx.Response(200, json=session_json()))
    account.sign_in("ogrenci@example.test", "gizli123")
    assert account.is_signed_in and account.user_id == USER
    stored = store.load()
    assert stored == StoredSession(refresh_token="refresh-1", user_id=USER, email="ogrenci@example.test")


def test_sign_out_clears_session():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, json=session_json())

    account, store = signed_in_account(handler)
    account.sign_in("ogrenci@example.test", "gizli123")
    account.sign_out()
    assert not account.is_signed_in
    assert store.load() is None
    assert "/auth/v1/logout" in calls


def test_invalid_email_and_short_password_are_rejected_before_network():
    def handler(request):
        raise AssertionError("ağ çağrısı yapılmamalı")

    account, _ = signed_in_account(handler)
    with pytest.raises(InvalidInputError):
        account.sign_up("eposta-degil", "gizli123")
    with pytest.raises(InvalidInputError):
        account.sign_up("a@b.test", "123")


def test_restore_refreshes_stored_session():
    def handler(request):
        assert request.url.params["grant_type"] == "refresh_token"
        return httpx.Response(200, json=session_json())

    store = MemorySessionStore()
    store.save(StoredSession(refresh_token="old", user_id=USER, email="a@b.test"))
    account = AccountService(make_client(handler), store)
    assert account.restore() is True
    assert account.access_token() == "access-1"


def test_restore_with_revoked_token_clears_store():
    store = MemorySessionStore()
    store.save(StoredSession(refresh_token="revoked", user_id=USER, email="a@b.test"))
    account = AccountService(make_client(lambda r: httpx.Response(
        400, json={"error_description": "Invalid Refresh Token"})), store)
    assert account.restore() is False
    assert store.load() is None


def test_restore_offline_keeps_stored_session():
    def handler(request):
        raise httpx.ConnectError("yok")

    store = MemorySessionStore()
    store.save(StoredSession(refresh_token="keep", user_id=USER, email="a@b.test"))
    account = AccountService(make_client(handler), store)
    assert account.restore() is False
    assert store.load() is not None


def test_access_token_refreshes_when_expiring():
    refreshes = {"n": 0}

    def handler(request):
        if request.url.params.get("grant_type") == "refresh_token":
            refreshes["n"] += 1
            return httpx.Response(200, json={**session_json(), "access_token": f"access-{refreshes['n']+1}"})
        return httpx.Response(200, json=session_json())

    # Oturum süresi gerçek saatle damgalanır (sign_in), bu yüzden saat de gerçek saate göre kurulur.
    base = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    clock = {"now": base}
    account, _ = signed_in_account(handler, clock=lambda: clock["now"])
    account.sign_in("ogrenci@example.test", "gizli123")
    assert account.access_token() == "access-1"
    clock["now"] = base + dt.timedelta(hours=2)  # süre doldu
    assert account.access_token() == "access-2"
    assert refreshes["n"] == 1


def test_access_token_without_session_raises():
    account, _ = signed_in_account(lambda r: httpx.Response(500))
    with pytest.raises(NotSignedInError):
        account.access_token()


def test_remote_adapter_calls_sync_push_with_parameter_name_p():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/rpc/sync_push":
            seen["body"] = json.loads(request.content)
            seen["auth"] = request.headers["authorization"]
            return httpx.Response(200, json={"lesson_completions": 0})
        return httpx.Response(404)

    from core.supabase_client import AuthSession

    client = make_client(handler)
    store = MemorySessionStore()
    account = AccountService(client, store)
    # Oturumu doğrudan kur: süresi henüz dolmamış olsun ki yenileme istenmesin.
    account._session = AuthSession(
        "access-x", "r",
        dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=1),
        USER, "a@b.test")
    remote = SupabaseSyncRemote(client, account)
    remote.push({"settings": None, "lesson_completions": []})
    assert seen["body"] == {"p": {"settings": None, "lesson_completions": []}}
    assert seen["auth"] == "Bearer access-x"


# ---- yerel kuyruk ---------------------------------------------------------------
def test_repository_actions_enqueue_changes(local):
    ids = seed_content(local["factory"])
    repo, sync = local["repo"], local["sync"]
    repo.complete_lesson(ids["lesson"])
    repo.record_study(15, day=dt.date(2026, 12, 15))
    repo.complete_grammar(ids["topic"])
    repo.record_exam_result(ids["exam"], 4, 1)
    repo.record_vocabulary_answer(ids["word"], True, now=NOW)
    assert sync.pending_count() == 5


def test_settings_queue_keeps_only_latest_value(local):
    repo, sync = local["repo"], local["sync"]
    repo.set_level("A2")
    repo.set_daily_goal(40)
    repo.set_daily_goal(60)
    assert sync.pending_count() == 1
    with local["factory"]() as session:
        items = outbox.pending_items(session)
    assert items[0][1] == outbox.KIND_SETTINGS
    assert items[0][2]["daily_goal_minutes"] == 60 and items[0][2]["current_level"] == "A2"


def test_first_claim_snapshots_existing_local_data_once(local):
    ids = seed_content(local["factory"])
    repo, sync = local["repo"], local["sync"]
    repo.complete_lesson(ids["lesson"])  # kuyrukta 1 kayıt
    assert sync.claim(USER) is True
    # Anlık görüntü aynı dersi bir kez daha eklemez: kuyrukta tek kayıt kalır
    assert sync.pending_count() == 1
    assert sync.owner_id() == USER


def test_second_account_on_same_device_is_refused(local):
    sync = local["sync"]
    sync.claim(USER)
    assert sync.claim(USER) is False  # aynı kullanıcı: sorun yok
    with pytest.raises(OwnerMismatchError):
        sync.claim(OTHER)


def test_sync_pushes_then_clears_outbox_and_records_time(local):
    ids = seed_content(local["factory"])
    local["repo"].complete_lesson(ids["lesson"])
    remote = FakeRemote()
    result = local["sync"].sync(remote, USER)
    assert result.pushed == 1
    assert local["sync"].pending_count() == 0
    assert remote.pushed[0]["lesson_completions"][0]["unit_id"] == "u1"
    assert local["sync"].last_sync_at() is not None


def test_failed_push_keeps_changes_for_retry(local):
    ids = seed_content(local["factory"])
    local["repo"].complete_lesson(ids["lesson"])
    with pytest.raises(SupabaseError):
        local["sync"].sync(FakeRemote(fail_push=True), USER)
    assert local["sync"].pending_count() == 1


def test_pull_applies_remote_lesson_and_counts_missing_content(local):
    seed_content(local["factory"])
    remote = FakeRemote(pull_data={
        "lesson_completions": [
            {"level": "A1", "unit_id": "u1", "order_number": 2, "completed_at": "2026-12-14T09:00:00+00:00"},
            {"level": "B1", "unit_id": "x", "order_number": 9, "completed_at": "2026-12-14T09:00:00+00:00"},
        ],
    })
    result = local["sync"].sync(remote, USER)
    assert result.skipped_content == 1
    with local["factory"]() as session:
        assert session.query(UserLessonProgress).count() == 1


def test_settings_last_writer_wins(local):
    repo, sync = local["repo"], local["sync"]
    repo.set_daily_goal(45)  # yerel settings_updated_at = şimdi (gerçek saat)
    # Sunucu daha eski bir ayar taşıyor: yerel korunmalı
    old = {"settings": {"current_level": "B1", "daily_goal_minutes": 90,
                        "updated_at": "2020-01-01T00:00:00+00:00"}}
    sync.sync(FakeRemote(pull_data=old), USER)
    assert repo.get_daily_goal() == 45 and repo.get_level() == "A1"
    # Sunucu daha yeni bir ayar taşıyor: uygulanmalı
    new = {"settings": {"current_level": "B1", "daily_goal_minutes": 90,
                        "updated_at": "2099-01-01T00:00:00+00:00"}}
    sync.sync(FakeRemote(pull_data=new), USER)
    assert repo.get_daily_goal() == 90 and repo.get_level() == "B1"


def test_vocabulary_keeps_newer_local_review(local):
    ids = seed_content(local["factory"])
    repo = local["repo"]
    repo.record_vocabulary_answer(ids["word"], True, now=dt.datetime(2026, 12, 15, 10, 0))
    older_remote = {"vocabulary_progress": [{
        "german_word": "Haus", "word_type": "Nomen", "repetition_level": 5,
        "next_review_at": None, "last_reviewed_at": "2026-12-01T10:00:00+00:00",
        "correct_count": 9, "wrong_count": 0}]}
    local["sync"].sync(FakeRemote(pull_data=older_remote), USER)
    with local["factory"]() as session:
        row = session.query(UserVocabularyProgress).one()
    assert row.repetition_level == 1  # yerel (daha yeni) korundu

    newer_remote = {"vocabulary_progress": [{
        "german_word": "Haus", "word_type": "Nomen", "repetition_level": 4,
        "next_review_at": None, "last_reviewed_at": "2026-12-20T10:00:00+00:00",
        "correct_count": 7, "wrong_count": 1}]}
    local["sync"].sync(FakeRemote(pull_data=newer_remote), USER)
    with local["factory"]() as session:
        row = session.query(UserVocabularyProgress).one()
    assert row.repetition_level == 4 and row.correct_count == 7


def test_study_sessions_are_not_duplicated_by_client_id(local):
    repo = local["repo"]
    repo.record_study(12, day=dt.date(2026, 12, 15))
    with local["factory"]() as session:
        existing = session.query(StudySession).one()
        client_id, day = existing.client_id, existing.study_date
    remote = FakeRemote(pull_data={"study_sessions": [{
        "client_id": client_id, "study_date": day.isoformat(), "minutes": 12,
        "activity": "lesson", "created_at": "2026-12-15T10:00:00+00:00"}]})
    local["sync"].sync(remote, USER)
    with local["factory"]() as session:
        assert session.query(StudySession).count() == 1


def test_parse_timestamp_handles_infinity_and_offsets():
    assert parse_timestamp("-infinity") is None
    assert parse_timestamp(None) is None
    assert parse_timestamp("2026-12-15T12:00:00+03:00") == dt.datetime(2026, 12, 15, 9, 0, 0)


# ---- şema yükseltmesi -------------------------------------------------------------
def test_version_one_database_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    raw = sqlite3.connect(path)
    raw.executescript("""
        create table user_progress (id integer primary key, current_level varchar(2) not null,
            daily_goal_minutes integer not null, updated_at datetime not null);
        insert into user_progress values (1, 'B1', 30, '2026-01-01 00:00:00');
        create table study_sessions (id integer primary key, study_date date not null,
            minutes integer not null, activity varchar(32) not null, created_at datetime not null);
        insert into study_sessions values (1, '2026-12-14', 10, 'lesson', '2026-12-14 10:00:00');
    """)
    raw.commit()
    raw.close()

    engine = create_db_engine(path)
    initialize_schema(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        assert session.get(UserProgress, 1).current_level == "B1"
        row = session.query(StudySession).one()
        assert row.client_id and len(row.client_id) == 36
        assert session.get(SchemaMeta, "schema_version").value == "2"
    engine.dispose()
    check = sqlite3.connect(path)
    cols = {r[1] for r in check.execute("pragma table_info(user_progress)")}
    check.close()
    assert "settings_updated_at" in cols


# ---- profil ekranı (arayüz) -----------------------------------------------------
@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_profile_page_without_cloud_config_is_guest_only(qapp, local):
    from ui.profile.profile_page import ProfilePage

    page = ProfilePage(None, local["sync"], None)
    assert page._form_card.isHidden() and page._account_card.isHidden()
    assert "misafir" in page._sync_info.text().lower()
    page.close()
