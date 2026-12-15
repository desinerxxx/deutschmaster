"""Aşama 13 SQL testleri: rol değişikliği denetimi ve yönetici işlemlerinin sunucu tarafı kontrolü.

Gerçek PostgreSQL üzerinde çalışır (test_supabase_migrations ile aynı altyapı).
"""

from __future__ import annotations

import pytest

from tests.test_supabase_migrations import (  # noqa: F401 (fixture'lar bu içe aktarımla gelir)
    act_as,
    conn,
    make_admin,
    new_user,
    pg_uri,
    scalar,
)


def test_role_change_is_written_to_audit_log(conn):
    target = new_user(conn, "promote-target@example.test")
    make_admin(conn, target)
    rows = conn.execute(
        "select action, target_table, target_id, details from public.admin_audit_log "
        "where target_table = 'profiles' and target_id = %s",
        (target,),
    ).fetchall()
    assert len(rows) == 1
    action, table, _target_id, details = rows[0]
    assert (action, table) == ("UPDATE", "profiles")
    assert details == {"old_role": "user", "new_role": "admin"}


def test_non_role_profile_edit_is_not_audited(conn):
    uid = new_user(conn, "rename@example.test")
    act_as(conn, "authenticated", uid)
    conn.execute("update public.profiles set username = 'ogrenci_1' where id = %s", (uid,))
    count = scalar(conn, "select count(*) from public.admin_audit_log where target_table = 'profiles' "
                         "and target_id = %s", (uid,))
    assert count == 0


def test_regular_user_cannot_change_roles_so_nothing_is_logged(conn):
    victim = new_user(conn, "victim@example.test")
    attacker = new_user(conn, "attacker@example.test")
    act_as(conn, "authenticated", attacker)
    # RLS başka kullanıcının satırını görmez: güncelleme sessizce 0 satır etkiler.
    cur = conn.execute("update public.profiles set role = 'admin' where id = %s", (victim,))
    assert cur.rowcount == 0
    act_as(conn)
    assert scalar(conn, "select role from public.profiles where id = %s", (victim,)) == "user"
    count = scalar(conn, "select count(*) from public.admin_audit_log where target_id = %s", (victim,))
    assert count == 0


def test_admin_announcement_write_is_audited_with_admin_id(conn):
    admin = new_user(conn, "announce-admin@example.test")
    make_admin(conn, admin)
    act_as(conn, "authenticated", admin)
    announcement_id = conn.execute(
        "insert into public.announcements (title, message, is_active) "
        "values ('Bakım', 'Pazar günü bakım yapılacak.', false) returning id"
    ).fetchone()[0]
    conn.execute("update public.announcements set is_active = true where id = %s", (announcement_id,))
    actions = conn.execute(
        "select action, admin_id::text from public.admin_audit_log "
        "where target_table = 'announcements' and target_id = %s order by id",
        (str(announcement_id),),
    ).fetchall()
    assert [a[0] for a in actions] == ["INSERT", "UPDATE"]
    assert all(a[1] == admin for a in actions)


def test_regular_user_cannot_create_announcement(conn):
    uid = new_user(conn, "plain-user@example.test")
    act_as(conn, "authenticated", uid)
    with pytest.raises(Exception):
        conn.execute(
            "insert into public.announcements (title, message, is_active) values ('x', 'y', true)"
        )
    conn.rollback()


def test_regular_user_cannot_read_audit_log(conn):
    make_admin(conn, new_user(conn, "log-admin@example.test"))
    uid = new_user(conn, "log-reader@example.test")
    act_as(conn, "authenticated", uid)
    rows = conn.execute("select count(*) from public.admin_audit_log").fetchone()[0]
    assert rows == 0


def test_admin_can_read_user_profiles_for_management(conn):
    admin = new_user(conn, "list-admin@example.test")
    make_admin(conn, admin)
    member = new_user(conn, "member@example.test")
    act_as(conn, "authenticated", admin)
    emails = {r[0] for r in conn.execute("select email from public.profiles").fetchall()}
    assert {"list-admin@example.test", "member@example.test"} <= emails
    act_as(conn, "authenticated", member)
    visible = {r[0] for r in conn.execute("select email from public.profiles").fetchall()}
    assert visible == {"member@example.test"}
