"""Aşama 13 testleri: yönetici hizmeti (sahte HTTP) ve yönetici penceresi.

Sunucu tarafı yetki (RLS, rol koruması) tests/test_admin_panel_sql.py içinde gerçek PostgreSQL
üzerinde test edilir. Burada yalnızca istemci tarafının doğru istekleri gönderdiği ve sunucu
yanıtlarını doğru yorumladığı kontrol edilir.
"""

from __future__ import annotations

import json
import os

import httpx
import pytest

from config.settings import CloudConfig
from core.admin_service import AdminError, AdminService
from core.supabase_client import SupabaseClient, SupabaseError

URL = "https://example.test"
KEY = "sb_publishable_test"
ME = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"


class FakeAccount:
    def __init__(self, signed_in: bool = True) -> None:
        self.is_signed_in = signed_in
        self.user_id = ME if signed_in else None

    def access_token(self) -> str:
        return "tok-admin"


def make_service(handler, signed_in: bool = True) -> AdminService:
    client = SupabaseClient(CloudConfig(url=URL, publishable_key=KEY),
                            transport=httpx.MockTransport(handler))
    return AdminService(client, FakeAccount(signed_in))


# ---- rol kontrolü ------------------------------------------------------------------
def test_role_is_read_from_profile_with_user_token():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers["authorization"]
        seen["id"] = request.url.params["id"]
        return httpx.Response(200, json=[{"role": "admin"}])

    service = make_service(handler)
    assert service.is_admin() is True
    assert seen["path"] == "/rest/v1/profiles"
    assert seen["auth"] == "Bearer tok-admin"
    assert seen["id"] == f"eq.{ME}"


def test_missing_profile_counts_as_regular_user():
    service = make_service(lambda r: httpx.Response(200, json=[]))
    assert service.my_role() == "user"
    assert service.is_admin() is False


def test_role_check_failure_means_not_admin():
    service = make_service(lambda r: httpx.Response(500, json={"message": "boom"}))
    assert service.is_admin() is False


def test_operations_require_signed_in_account():
    def handler(request):
        raise AssertionError("oturum yokken ağ çağrısı yapılmamalı")

    service = make_service(handler, signed_in=False)
    with pytest.raises(AdminError, match="giriş"):
        service.list_announcements()


# ---- duyurular -----------------------------------------------------------------------
def test_create_announcement_posts_expected_body():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(201)

    make_service(handler).create_announcement("  Bakım  ", " Pazar günü. ", True)
    assert seen["method"] == "POST" and seen["path"] == "/rest/v1/announcements"
    assert seen["body"] == {"title": "Bakım", "message": "Pazar günü.", "is_active": True}


def test_announcement_length_is_checked_before_any_request():
    def handler(request):
        raise AssertionError("geçersiz girdide istek gönderilmemeli")

    service = make_service(handler)
    with pytest.raises(AdminError, match="Başlık"):
        service.create_announcement("", "x", False)
    with pytest.raises(AdminError, match="Mesaj"):
        service.create_announcement("ok", "x" * 4001, False)


def test_server_rejection_is_shown_to_admin_as_error():
    def handler(request):
        return httpx.Response(403, json={"message": "new row violates row-level security policy"})

    with pytest.raises(SupabaseError):
        make_service(handler).create_announcement("t", "m", False)


def test_toggle_announcement_reports_silent_rls_denial():
    # RLS yetkisiz güncellemeyi hata vermeden 0 satır olarak döndürür.
    def handler(request):
        assert request.headers.get("prefer") == "return=representation"
        return httpx.Response(200, json=[])

    with pytest.raises(AdminError, match="yetkiniz yok"):
        make_service(handler).set_announcement_active(7, True)


def test_toggle_announcement_success_sends_patch_filter():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["id"] = request.url.params["id"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=[{"id": 7, "is_active": True}])

    make_service(handler).set_announcement_active(7, True)
    assert seen == {"method": "PATCH", "id": "eq.7", "body": {"is_active": True}}


# ---- kullanıcı rolleri -----------------------------------------------------------------
def test_admin_cannot_demote_self():
    def handler(request):
        raise AssertionError("kendi rolünü düşürme isteği gönderilmemeli")

    with pytest.raises(AdminError, match="Kendi yönetici"):
        make_service(handler).set_user_role(ME, "user")


def test_invalid_role_is_rejected_locally():
    def handler(request):
        raise AssertionError("geçersiz rol için istek gönderilmemeli")

    with pytest.raises(AdminError, match="Geçersiz rol"):
        make_service(handler).set_user_role(OTHER, "superuser")


def test_promote_other_user_patches_their_profile():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["id"] = request.url.params["id"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=[{"id": OTHER, "role": "admin"}])

    make_service(handler).set_user_role(OTHER, "admin")
    assert seen == {"id": f"eq.{OTHER}", "body": {"role": "admin"}}


def test_role_change_by_non_admin_is_reported_not_silent():
    def handler(request):
        return httpx.Response(200, json=[])

    with pytest.raises(AdminError, match="Rol değiştirilemedi"):
        make_service(handler).set_user_role(OTHER, "admin")


# ---- denetim günlüğü -------------------------------------------------------------------
def test_audit_log_is_read_newest_first():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["order"] = request.url.params["order"]
        return httpx.Response(200, json=[{"action": "UPDATE", "target_table": "profiles"}])

    rows = make_service(handler).audit_log(limit=20)
    assert seen["path"] == "/rest/v1/admin_audit_log"
    assert seen["order"] == "created_at.desc"
    assert rows[0]["target_table"] == "profiles"


# ---- pencere ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


class FakeAdminService:
    def __init__(self) -> None:
        self.created: list[tuple] = []
        self.failing = False

    def list_announcements(self):
        return [{"id": 1, "title": "Bakım", "is_active": False, "created_at": "2026-12-15T10:00:00"}]

    def list_users(self, limit=100):
        return [{"id": OTHER, "email": "ogrenci@example.test", "role": "user", "created_at": "2026-12-01T09:00:00"}]

    def audit_log(self, limit=100):
        return [{"action": "UPDATE", "target_table": "profiles", "target_id": OTHER,
                 "created_at": "2026-12-15T10:05:00"}]

    def create_announcement(self, title, message, active):
        if self.failing:
            raise AdminError("Sunucu reddetti")
        self.created.append((title, message, active))


@pytest.fixture
def synchronous_background(monkeypatch):
    import ui.admin.admin_dialog as dialog_module

    def run(fn, on_success, on_error):
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001
            on_error(str(exc))
        else:
            on_success(result)

    monkeypatch.setattr(dialog_module, "run_in_background", run)


def test_dialog_shows_announcements_users_and_audit(qapp, synchronous_background):
    from ui.admin.admin_dialog import AdminDialog

    dialog = AdminDialog(FakeAdminService())
    assert dialog._ann_table.rowCount() == 1
    assert dialog._ann_table.item(0, 1).text() == "Taslak"
    assert dialog._user_table.item(0, 0).text() == "ogrenci@example.test"
    assert dialog._audit_table.item(0, 2).text() == "profiles"
    dialog.close()


def test_dialog_clears_form_only_after_success(qapp, synchronous_background):
    from ui.admin.admin_dialog import AdminDialog

    service = FakeAdminService()
    dialog = AdminDialog(service)
    dialog._ann_title.setText("Yeni")
    dialog._ann_message.setPlainText("Metin")
    service.failing = True
    dialog._on_create_announcement()
    assert dialog._ann_title.text() == "Yeni"  # hata: metin korunur
    assert "Sunucu reddetti" in dialog._status.text()

    service.failing = False
    dialog._on_create_announcement()
    assert service.created == [("Yeni", "Metin", False)]  # yalnızca başarılı kayıt
    assert dialog._ann_title.text() == ""
    dialog.close()


def test_dialog_asks_for_selection_before_acting(qapp, synchronous_background):
    from ui.admin.admin_dialog import AdminDialog

    dialog = AdminDialog(FakeAdminService())
    dialog._on_toggle_announcement()
    assert "Önce bir duyuru seçin" in dialog._status.text()
    dialog.close()
