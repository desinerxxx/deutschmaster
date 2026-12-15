"""Hesap işlemleri: kayıt, giriş, çıkış, şifre sıfırlama ve oturum yenileme.

Erişim jetonu süresi dolmadan yenilenir. Yenileme başarısız olursa (jeton iptal
edilmiş) yerel oturum temizlenir ve kullanıcı yeniden giriş yapar. Ağ kesintisinde
kayıtlı oturum silinmez; uygulama misafir gibi çalışmaya devam eder.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable

from core.session_store import SessionStore, StoredSession
from core.supabase_client import AuthError, AuthSession, SupabaseClient, SupabaseError

REFRESH_MARGIN = dt.timedelta(seconds=60)
MIN_PASSWORD_LENGTH = 6
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class NotSignedInError(Exception):
    """Oturum gerektiren bir işlem, oturum yokken istendi."""


class InvalidInputError(ValueError):
    """Kullanıcının girdiği e-posta veya şifre geçersiz."""


def normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise InvalidInputError("Geçerli bir e-posta adresi girin.")
    return cleaned


def validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidInputError(f"Şifre en az {MIN_PASSWORD_LENGTH} karakter olmalı.")


class AccountService:
    def __init__(
        self,
        client: SupabaseClient,
        store: SessionStore,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._client = client
        self._store = store
        self._clock = clock or (lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
        self._session: AuthSession | None = None

    # ---- durum ----------------------------------------------------------
    @property
    def is_signed_in(self) -> bool:
        return self._session is not None or self._store.load() is not None

    @property
    def user_id(self) -> str | None:
        if self._session is not None:
            return self._session.user_id
        stored = self._store.load()
        return stored.user_id if stored else None

    @property
    def email(self) -> str | None:
        if self._session is not None:
            return self._session.email
        stored = self._store.load()
        return stored.email if stored else None

    # ---- işlemler --------------------------------------------------------
    def sign_up(self, email: str, password: str) -> str:
        email = normalize_email(email)
        validate_password(password)
        session = self._client.sign_up(email, password)
        if session is None:
            return "Kayıt alındı. E-posta adresinize gelen onay bağlantısını açtıktan sonra giriş yapın."
        self._adopt(session)
        return "Hesabınız oluşturuldu."

    def sign_in(self, email: str, password: str) -> None:
        email = normalize_email(email)
        if not password:
            raise InvalidInputError("Şifrenizi girin.")
        self._adopt(self._client.sign_in(email, password))

    def sign_out(self) -> None:
        token = self._session.access_token if self._session else None
        if token is not None:
            self._client.sign_out(token)
        self._session = None
        self._store.clear()

    def request_password_reset(self, email: str) -> str:
        email = normalize_email(email)
        self._client.request_password_reset(email)
        return "Şifre sıfırlama bağlantısı e-posta adresinize gönderildi (varsa)."

    def restore(self) -> bool:
        """Kayıtlı oturumu yeniden açar. Başarılıysa True döner."""
        stored = self._store.load()
        if stored is None:
            return False
        try:
            self._adopt(self._client.refresh(stored.refresh_token))
            return True
        except AuthError:
            self._session = None
            self._store.clear()
            return False
        except SupabaseError:
            # Ağ yok: kayıt korunur, bir sonraki denemede tekrar yenilenir.
            return False

    def access_token(self) -> str:
        """Geçerli bir erişim jetonu döner; gerekirse yeniler."""
        if self._session is None:
            restored = self.restore()
            if not restored or self._session is None:
                raise NotSignedInError("Bu işlem için giriş yapmalısınız.")
        if self._clock() >= self._session.expires_at - REFRESH_MARGIN:
            try:
                self._adopt(self._client.refresh(self._session.refresh_token))
            except AuthError as exc:
                self.sign_out()
                raise NotSignedInError("Oturumunuz sona erdi. Lütfen yeniden giriş yapın.") from exc
        assert self._session is not None
        return self._session.access_token

    # ---- iç -------------------------------------------------------------
    def _adopt(self, session: AuthSession) -> None:
        self._session = session
        self._store.save(StoredSession(
            refresh_token=session.refresh_token,
            user_id=session.user_id,
            email=session.email,
        ))
