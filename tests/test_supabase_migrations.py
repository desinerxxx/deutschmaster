"""Aşama 4 testleri: Supabase migration'ları ve RLS politikaları.

Migration dosyaları gerçek bir PostgreSQL sunucusunda (pgserver ile yerel, gömülü)
sıfırdan uygulanır. Yetki kontrolleri, kimlik doğrulanmış kullanıcının JWT claim'leri
taklit edilerek ve SET ROLE ile yapılır; yani RLS gerçekten devreye girer.

Gerekli paketler: pgserver, psycopg (requirements-dev.txt). Yoksa testler atlanır.
"""

from __future__ import annotations

import datetime as dt
import uuid
from pathlib import Path

import pytest

pgserver = pytest.importorskip("pgserver")
psycopg = pytest.importorskip("psycopg")
from psycopg import errors  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = ROOT / "supabase" / "migrations"
STUB = ROOT / "tests" / "fixtures" / "supabase_auth_stub.sql"

EXPECTED_TABLES = {
    "profiles", "user_progress", "lessons", "grammar_topics", "vocabulary", "exams",
    "user_lesson_progress", "user_grammar_progress", "user_exam_results",
    "user_vocabulary_progress", "study_sessions", "app_versions", "content_versions",
    "announcements", "admin_audit_log",
}


# ---- ortam ----------------------------------------------------------------
def _running_as_windows_admin() -> bool:
    import os

    if os.name != "nt":
        return False
    import ctypes

    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return False


def _init_cluster(data_dir: Path) -> None:
    """Kümeyi C yerel ayarıyla oluşturur.

    pgserver varsayılan initdb çağrısında Windows'ta sonrası başlatma adımında
    0xC0000409 ile çökebiliyor; --locale=C bu sorunu önlüyor.
    """
    import subprocess

    initdb = Path(pgserver.__file__).parent / "pginstall" / "bin" / "initdb.exe"
    if not initdb.exists():  # Windows dışı platformlarda
        initdb = Path(pgserver.__file__).parent / "pginstall" / "bin" / "initdb"
    subprocess.run(
        [str(initdb), "-D", str(data_dir), "--auth=trust", "--auth-local=trust",
         "--encoding=UTF8", "--locale=C", "-U", "postgres"],
        check=True, capture_output=True,
    )


@pytest.fixture(scope="module")
def pg_uri(tmp_path_factory):
    if _running_as_windows_admin():
        # PostgreSQL, Windows'ta yönetici hesabıyla başlatılmaz (initdb reddeder).
        # GitHub Actions Windows çalıştırıcısı yönetici hesabıyla çalışır; bu testler
        # yerelde (yönetici olmayan oturum) çalıştırılmalı.
        pytest.skip("Gömülü PostgreSQL yönetici hesabında başlatılamaz (yerelde çalıştırın)")
    data_dir = tmp_path_factory.mktemp("pgdata") / "cluster"
    _init_cluster(data_dir)
    server = pgserver.get_server(data_dir, cleanup_mode="stop")
    uri = server.get_uri()
    with psycopg.connect(uri, autocommit=True) as conn:
        conn.execute(STUB.read_text(encoding="utf-8"))
        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"))
    yield uri
    server.cleanup()


@pytest.fixture
def conn(pg_uri):
    """Her test kendi işlemi içinde çalışır ve sonunda geri alınır."""
    connection = psycopg.connect(pg_uri)
    yield connection
    connection.rollback()
    connection.close()


def act_as(conn, role: str | None = None, uid: str = "", claim_role: str = "") -> None:
    """Bağlantıyı belirli bir rol ve JWT claim'leriyle çalıştırır. role=None süperkullanıcıdır."""
    with conn.cursor() as cur:
        cur.execute("reset role")
        cur.execute(
            "select set_config('request.jwt.claim.sub', %s, false), "
            "set_config('request.jwt.claim.role', %s, false)",
            (uid, claim_role),
        )
        if role is not None:
            if role not in {"anon", "authenticated"}:
                raise ValueError(role)
            cur.execute(f"set role {role}")


def scalar(conn, sql: str, params: tuple = ()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()[0]


def new_user(conn, email: str) -> str:
    uid = str(uuid.uuid4())
    act_as(conn)
    with conn.cursor() as cur:
        cur.execute("insert into auth.users (id, email) values (%s, %s)", (uid, email))
    return uid


def make_admin(conn, uid: str) -> None:
    # Rol değişikliği yalnızca servis rolüyle (sunucu tarafı) yapılabilir.
    act_as(conn, claim_role="service_role")
    with conn.cursor() as cur:
        cur.execute("update public.profiles set role = 'admin' where id = %s", (uid,))
    act_as(conn)


def add_lesson(conn, title: str, published: bool, order: int, unit: str = "a1_u1") -> int:
    act_as(conn)
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.lessons (level, unit_id, title, order_number, is_published) "
            "values ('A1', %s, %s, %s, %s) returning id",
            (unit, title, order, published),
        )
        return cur.fetchone()[0]


# ---- şema ----------------------------------------------------------------
def test_all_expected_tables_exist(conn):
    act_as(conn)
    rows = conn.execute(
        "select table_name from information_schema.tables where table_schema = 'public'"
    ).fetchall()
    assert EXPECTED_TABLES <= {r[0] for r in rows}


def test_every_public_table_has_rls_enabled(conn):
    act_as(conn)
    rows = conn.execute(
        "select relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
        "where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity"
    ).fetchall()
    assert rows == [], f"RLS kapalı tablolar: {rows}"


def test_new_auth_user_gets_profile_and_progress(conn):
    uid = new_user(conn, "yeni@example.test")
    act_as(conn)
    assert scalar(conn, "select role from public.profiles where id = %s", (uid,)) == "user"
    assert scalar(conn, "select current_level from public.user_progress where user_id = %s", (uid,)) == "A1"


# ---- kısıtlar ------------------------------------------------------------
def test_daily_goal_out_of_range_is_rejected(conn):
    uid = new_user(conn, "goal@example.test")
    act_as(conn)
    with pytest.raises(errors.CheckViolation):
        conn.execute("update public.user_progress set daily_goal_minutes = 2 where user_id = %s", (uid,))


def test_app_version_requires_sha256_hex(conn):
    act_as(conn)
    with pytest.raises(errors.CheckViolation):
        conn.execute(
            "insert into public.app_versions (version, minimum_version, download_url, sha256, signature) "
            "values ('1.0.0', '1.0.0', 'https://example.test/a.exe', 'XYZ', 'sig-sig-sig-sig-sig-sig')"
        )


def test_app_version_requires_https_download(conn):
    act_as(conn)
    with pytest.raises(errors.CheckViolation):
        conn.execute(
            "insert into public.app_versions (version, minimum_version, download_url, sha256, signature) "
            "values ('1.0.1', '1.0.0', 'http://example.test/a.exe', %s, 'sig-sig-sig-sig-sig-sig')",
            ("a" * 64,),
        )


def test_vocabulary_word_type_and_article_are_checked(conn):
    act_as(conn)
    with pytest.raises(errors.CheckViolation):
        conn.execute(
            "insert into public.vocabulary (german_word, turkish_meaning, word_type, level, article) "
            "values ('Haus', 'ev', 'Nomen', 'A1', 'den')"
        )


def test_user_vocabulary_progress_is_unique_per_user_and_word(conn):
    uid = new_user(conn, "uvp@example.test")
    act_as(conn)
    word_id = conn.execute(
        "insert into public.vocabulary (german_word, turkish_meaning, word_type, level, article) "
        "values ('Tisch', 'masa', 'Nomen', 'A1', 'der') returning id"
    ).fetchone()[0]
    conn.execute(
        "insert into public.user_vocabulary_progress (user_id, vocabulary_id) values (%s, %s)",
        (uid, word_id),
    )
    with pytest.raises(errors.UniqueViolation):
        conn.execute(
            "insert into public.user_vocabulary_progress (user_id, vocabulary_id) values (%s, %s)",
            (uid, word_id),
        )


def test_exam_result_needs_existing_exam(conn):
    uid = new_user(conn, "fk@example.test")
    act_as(conn)
    with pytest.raises(errors.ForeignKeyViolation):
        conn.execute(
            "insert into public.user_exam_results (user_id, exam_id, score, correct_answers, wrong_answers) "
            "values (%s, 999999, 50, 5, 5)",
            (uid,),
        )


# ---- rol yükseltme ---------------------------------------------------------
def test_user_cannot_promote_self_to_admin(conn):
    uid = new_user(conn, "escalate@example.test")
    act_as(conn, "authenticated", uid)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("update public.profiles set role = 'admin' where id = %s", (uid,))


def test_service_role_can_promote_user(conn):
    uid = new_user(conn, "promote@example.test")
    make_admin(conn, uid)
    act_as(conn)
    assert scalar(conn, "select role from public.profiles where id = %s", (uid,)) == "admin"


# ---- kullanıcı verisi izolasyonu -----------------------------------------------
def test_user_sees_and_changes_only_own_progress(conn):
    alice = new_user(conn, "alice@example.test")
    bob = new_user(conn, "bob@example.test")

    act_as(conn, "authenticated", alice)
    rows = conn.execute("select user_id from public.user_progress").fetchall()
    assert [str(r[0]) for r in rows] == [alice]

    cur = conn.execute("update public.user_progress set learned_words = 5 where user_id = %s", (bob,))
    assert cur.rowcount == 0  # Bob'un satırına dokunamaz

    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(
            "insert into public.study_sessions (user_id, study_date, minutes, activity) "
            "values (%s, current_date, 10, 'lesson')",
            (bob,),
        )


def test_user_study_sessions_are_private(conn):
    alice = new_user(conn, "s-alice@example.test")
    bob = new_user(conn, "s-bob@example.test")
    act_as(conn, "authenticated", alice)
    conn.execute(
        "insert into public.study_sessions (user_id, study_date, minutes, activity) "
        "values (%s, current_date, 15, 'lesson')",
        (alice,),
    )
    act_as(conn, "authenticated", bob)
    assert conn.execute("select count(*) from public.study_sessions").fetchone()[0] == 0


def test_anonymous_cannot_read_user_data(conn):
    new_user(conn, "anon-target@example.test")
    act_as(conn, "anon")
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute("select count(*) from public.user_progress")


# ---- içerik okuma ve yazma -------------------------------------------------
def test_anonymous_reads_only_published_lessons(conn):
    add_lesson(conn, "Yayımlanmış ders", True, 1, unit="pub_u")
    add_lesson(conn, "Taslak ders", False, 2, unit="draft_u")
    act_as(conn, "anon")
    titles = {r[0] for r in conn.execute("select title from public.lessons").fetchall()}
    assert "Yayımlanmış ders" in titles
    assert "Taslak ders" not in titles


def test_regular_user_cannot_write_content(conn):
    uid = new_user(conn, "writer@example.test")
    act_as(conn, "authenticated", uid)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(
            "insert into public.lessons (level, unit_id, title, order_number, is_published) "
            "values ('A1', 'hack_u', 'Sahte', 99, true)"
        )


def test_admin_writes_content_and_action_is_audited(conn):
    admin = new_user(conn, "admin@example.test")
    make_admin(conn, admin)
    act_as(conn, "authenticated", admin)
    lesson_id = conn.execute(
        "insert into public.lessons (level, unit_id, title, order_number, is_published) "
        "values ('A1', 'admin_u', 'Yönetici dersi', 1, true) returning id"
    ).fetchone()[0]

    act_as(conn)
    audit = conn.execute(
        "select action, admin_id::text, target_table, target_id from public.admin_audit_log "
        "where target_table = 'lessons' and target_id = %s",
        (str(lesson_id),),
    ).fetchall()
    assert audit == [("INSERT", admin, "lessons", str(lesson_id))]


def test_admin_can_read_all_user_progress_but_regular_user_cannot_write_audit(conn):
    alice = new_user(conn, "view-alice@example.test")
    admin = new_user(conn, "view-admin@example.test")
    make_admin(conn, admin)

    act_as(conn, "authenticated", admin)
    seen = {str(r[0]) for r in conn.execute("select user_id from public.user_progress").fetchall()}
    assert alice in seen and admin in seen

    act_as(conn, "authenticated", alice)
    with pytest.raises(errors.InsufficientPrivilege):
        conn.execute(
            "insert into public.admin_audit_log (action, target_table, target_id) "
            "values ('INSERT', 'lessons', '1')"
        )


def test_future_app_release_is_hidden_until_published(conn):
    act_as(conn)
    future = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    conn.execute(
        "insert into public.app_versions (version, minimum_version, download_url, sha256, signature, published_at) "
        "values ('9.9.9', '9.0.0', 'https://example.test/x.exe', %s, 'sig-sig-sig-sig-sig-sig', %s)",
        ("b" * 64, future),
    )
    act_as(conn, "anon")
    visible = {r[0] for r in conn.execute("select version from public.app_versions").fetchall()}
    assert "9.9.9" not in visible

    act_as(conn)
    conn.execute(
        "insert into public.app_versions (version, minimum_version, download_url, sha256, signature) "
        "values ('9.9.8', '9.0.0', 'https://example.test/y.exe', %s, 'sig-sig-sig-sig-sig-sig')",
        ("c" * 64,),
    )
    act_as(conn, "anon")
    visible = {r[0] for r in conn.execute("select version from public.app_versions").fetchall()}
    assert "9.9.8" in visible
