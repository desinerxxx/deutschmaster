"""Yönetici işlemleri: duyurular, kullanıcı rolleri ve denetim günlüğü.

Güvenlik sınırı sunucudadır. Bu sınıf yalnızca istekleri oturum belirteciyle gönderir; hangi
satırların okunup yazılabileceğine Supabase RLS karar verir (bkz. supabase/migrations). Burada
yapılan 'yönetici misin?' kontrolü yalnızca arayüzü düzenler, yetki vermez.
"""

from __future__ import annotations

from typing import Any, Protocol

from core.supabase_client import SupabaseError

TITLE_LIMIT = 200
MESSAGE_LIMIT = 4000
VALID_ROLES = ("user", "admin")


class AdminError(SupabaseError):
    """Yönetici işlemi başarısız ya da yetkisiz. Mesaj kullanıcıya gösterilebilir."""


class _Session(Protocol):
    is_signed_in: bool
    user_id: str | None

    def access_token(self) -> str: ...


class _Api(Protocol):
    def table(self, method: str, table: str, *, token: str, params: dict[str, str] | None = None,
              body: Any = None, return_representation: bool = False) -> Any: ...


class AdminService:
    def __init__(self, api: _Api, account: _Session) -> None:
        self._api = api
        self._account = account

    # ---- oturum ---------------------------------------------------------------
    def _session(self) -> tuple[str, str]:
        if not self._account.is_signed_in or not self._account.user_id:
            raise AdminError("Yönetici işlemleri için giriş yapmalısınız.")
        return self._account.access_token(), self._account.user_id

    def my_role(self) -> str:
        """Sunucudaki rolünüz. Profil satırı okunamazsa 'user' döner."""
        token, uid = self._session()
        rows = self._api.table("GET", "profiles", token=token,
                               params={"select": "role", "id": f"eq.{uid}"})
        return rows[0]["role"] if rows else "user"

    def is_admin(self) -> bool:
        try:
            return self.my_role() == "admin"
        except SupabaseError:
            return False

    # ---- duyurular ------------------------------------------------------------
    def list_announcements(self) -> list[dict[str, Any]]:
        token, _ = self._session()
        return self._api.table("GET", "announcements", token=token,
                               params={"select": "id,title,message,is_active,created_at",
                                       "order": "created_at.desc"})

    def create_announcement(self, title: str, message: str, active: bool) -> None:
        title, message = title.strip(), message.strip()
        if not 1 <= len(title) <= TITLE_LIMIT:
            raise AdminError(f"Başlık 1 ile {TITLE_LIMIT} karakter arasında olmalı.")
        if not 1 <= len(message) <= MESSAGE_LIMIT:
            raise AdminError(f"Mesaj 1 ile {MESSAGE_LIMIT} karakter arasında olmalı.")
        token, _ = self._session()
        self._api.table("POST", "announcements", token=token, body={
            "title": title, "message": message, "is_active": active,
        })

    def set_announcement_active(self, announcement_id: int, active: bool) -> None:
        token, _ = self._session()
        rows = self._api.table("PATCH", "announcements", token=token,
                               params={"id": f"eq.{announcement_id}"},
                               body={"is_active": active}, return_representation=True)
        _ensure_changed(rows, "Duyuru güncellenemedi: yetkiniz yok ya da duyuru bulunamadı.")

    # ---- kullanıcılar ---------------------------------------------------------
    def list_users(self, limit: int = 100) -> list[dict[str, Any]]:
        token, _ = self._session()
        return self._api.table("GET", "profiles", token=token,
                               params={"select": "id,email,role,created_at",
                                       "order": "created_at.desc", "limit": str(limit)})

    def set_user_role(self, user_id: str, role: str) -> None:
        if role not in VALID_ROLES:
            raise AdminError(f"Geçersiz rol: {role}")
        token, me = self._session()
        if user_id == me and role != "admin":
            raise AdminError("Kendi yönetici yetkinizi kaldıramazsınız.")
        rows = self._api.table("PATCH", "profiles", token=token,
                               params={"id": f"eq.{user_id}"},
                               body={"role": role}, return_representation=True)
        _ensure_changed(rows, "Rol değiştirilemedi: yetkiniz yok ya da kullanıcı bulunamadı.")

    # ---- denetim günlüğü ------------------------------------------------------
    def audit_log(self, limit: int = 100) -> list[dict[str, Any]]:
        token, _ = self._session()
        return self._api.table("GET", "admin_audit_log", token=token,
                               params={"select": "action,target_table,target_id,details,created_at",
                                       "order": "created_at.desc", "limit": str(limit)})


def _ensure_changed(rows: Any, message: str) -> None:
    """RLS yetkisiz güncellemeyi hata yerine 0 satır olarak döndürür; bunu hataya çeviririz."""
    if not rows:
        raise AdminError(message)
