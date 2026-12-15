"""Supabase REST istemcisi: kimlik doğrulama (GoTrue) ve RPC çağrıları.

supabase-py yerine httpx ile doğrudan REST kullanılır: bağımlılık sayısı azdır ve
httpx.MockTransport ile tüm istekler testte doğrulanabilir.

Bu istemci yalnızca publishable (istemci) anahtarı kullanır. Gizli anahtar yoktur.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

import httpx

from config.settings import CloudConfig

REQUEST_TIMEOUT_SECONDS = 15.0

AUTH_MESSAGES: dict[str, str] = {
    "invalid login credentials": "E-posta veya şifre hatalı.",
    "email not confirmed": "E-posta adresiniz henüz onaylanmamış. Gelen kutunuzdaki bağlantıyı açın.",
    "user already registered": "Bu e-posta ile zaten bir hesap var.",
    "password should be at least": "Şifre en az 6 karakter olmalı.",
    "rate limit": "Çok fazla deneme yapıldı. Lütfen biraz bekleyin.",
}


class SupabaseError(Exception):
    """Ağ ya da sunucu hatası. Mesaj kullanıcıya gösterilebilir."""


class AuthError(SupabaseError):
    """Kimlik doğrulama hatası (yanlış şifre, onaysız e-posta vb.)."""


class NotConfiguredError(SupabaseError):
    """Supabase bağlantı bilgileri ortamda tanımlı değil."""


@dataclass(frozen=True)
class AuthSession:
    access_token: str
    refresh_token: str
    expires_at: dt.datetime  # UTC, zaman dilimi bilgisi yok
    user_id: str
    email: str


def _utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def _error_message(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    raw = (
        data.get("msg")
        or data.get("error_description")
        or data.get("message")
        or data.get("error")
        or ""
    )
    lowered = str(raw).lower()
    for key, text in AUTH_MESSAGES.items():
        if key in lowered:
            return text
    return str(raw) or f"İstek başarısız oldu (HTTP {response.status_code})."


def _session_from(data: dict[str, Any]) -> AuthSession:
    user = data.get("user") or {}
    expires_in = int(data.get("expires_in", 3600))
    return AuthSession(
        access_token=data["access_token"],
        refresh_token=data["refresh_token"],
        expires_at=_utc_now() + dt.timedelta(seconds=expires_in),
        user_id=str(user["id"]),
        email=str(user.get("email", "")),
    )


class SupabaseClient:
    def __init__(self, config: CloudConfig, transport: httpx.BaseTransport | None = None):
        if not config.is_configured:
            raise NotConfiguredError("Supabase bağlantı bilgileri tanımlı değil.")
        self._key = config.publishable_key
        self._http = httpx.Client(
            base_url=config.url.rstrip("/"),
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,
        )

    # ---- düşük seviye -------------------------------------------------------
    def _send(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        token: str | None = None,
        params: dict[str, str] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers = {
            "apikey": self._key,
            "Authorization": f"Bearer {token or self._key}",
            "Content-Type": "application/json",
            **(extra_headers or {}),
        }
        try:
            return self._http.request(method, path, json=json, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise SupabaseError(
                "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edin."
            ) from exc

    @staticmethod
    def _parse(response: httpx.Response, *, auth: bool) -> Any:
        if response.status_code >= 400:
            message = _error_message(response)
            raise AuthError(message) if auth else SupabaseError(message)
        if not response.content:
            return {}
        return response.json()

    # ---- kimlik doğrulama ----------------------------------------------------
    def sign_up(self, email: str, password: str) -> AuthSession | None:
        """Hesap oluşturur. E-posta onayı açıksa oturum dönmez ve None döner."""
        data = self._parse(
            self._send("POST", "/auth/v1/signup", json={"email": email, "password": password}),
            auth=True,
        )
        return _session_from(data) if "access_token" in data else None

    def sign_in(self, email: str, password: str) -> AuthSession:
        data = self._parse(
            self._send(
                "POST", "/auth/v1/token", params={"grant_type": "password"},
                json={"email": email, "password": password},
            ),
            auth=True,
        )
        return _session_from(data)

    def refresh(self, refresh_token: str) -> AuthSession:
        data = self._parse(
            self._send(
                "POST", "/auth/v1/token", params={"grant_type": "refresh_token"},
                json={"refresh_token": refresh_token},
            ),
            auth=True,
        )
        return _session_from(data)

    def sign_out(self, access_token: str) -> None:
        """Sunucudaki oturumu kapatır. Ağ yoksa sessizce geçilir; yerel oturum yine silinir."""
        try:
            self._send("POST", "/auth/v1/logout", token=access_token)
        except SupabaseError:
            return

    def request_password_reset(self, email: str) -> None:
        self._parse(self._send("POST", "/auth/v1/recover", json={"email": email}), auth=True)

    # ---- RPC ----------------------------------------------------------------
    def rpc(self, name: str, body: dict[str, Any], access_token: str) -> Any:
        """Veritabanı fonksiyonunu kullanıcının oturumuyla çağırır (RLS uygulanır)."""
        return self._parse(
            self._send("POST", f"/rest/v1/rpc/{name}", json=body, token=access_token),
            auth=False,
        )

    def table(
        self,
        method: str,
        table: str,
        *,
        token: str | None = None,
        params: dict[str, str] | None = None,
        body: Any = None,
        return_representation: bool = False,
    ) -> Any:
        """PostgREST tablo isteği (GET/POST/PATCH). Kullanıcının oturumuyla gönderilir; RLS uygulanır.

        Yetkisiz bir PATCH/DELETE hata vermez, 0 satır etkiler; çağıran bunu kontrol etmelidir.
        """
        headers = {"Prefer": "return=representation"} if return_representation else None
        return self._parse(
            self._send(method, f"/rest/v1/{table}", json=body, token=token,
                       params=params, extra_headers=headers),
            auth=False,
        )

    def close(self) -> None:
        self._http.close()
