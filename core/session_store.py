"""Oturum bilgisinin güvenli saklanması.

Yalnızca yenileme (refresh) jetonu ve kullanıcı kimliği saklanır; erişim jetonu bellekte
tutulur. Gerçek kayıt Windows Kimlik Bilgisi Yöneticisi'ndedir (keyring). Dosyaya ya da
SQLite'a düz metin jeton yazılmaz.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Protocol

log = logging.getLogger("deutschmaster.session")

SERVICE_NAME = "DeutschMaster"
ACCOUNT_KEY = "account-session"


@dataclass(frozen=True)
class StoredSession:
    refresh_token: str
    user_id: str
    email: str


class SessionStore(Protocol):
    def save(self, record: StoredSession) -> None: ...
    def load(self) -> StoredSession | None: ...
    def clear(self) -> None: ...


class MemorySessionStore:
    """Testler ve kalıcılığın istenmediği durumlar için bellek içi depo."""

    def __init__(self) -> None:
        self._record: StoredSession | None = None

    def save(self, record: StoredSession) -> None:
        self._record = record

    def load(self) -> StoredSession | None:
        return self._record

    def clear(self) -> None:
        self._record = None


class KeyringSessionStore:
    """Windows Kimlik Bilgisi Yöneticisi üzerinden kalıcı depo."""

    def __init__(self, service: str = SERVICE_NAME, key: str = ACCOUNT_KEY) -> None:
        self._service = service
        self._key = key

    def save(self, record: StoredSession) -> None:
        import keyring

        keyring.set_password(self._service, self._key, json.dumps({
            "refresh_token": record.refresh_token,
            "user_id": record.user_id,
            "email": record.email,
        }))

    def load(self) -> StoredSession | None:
        import keyring
        from keyring.errors import KeyringError

        try:
            raw = keyring.get_password(self._service, self._key)
        except KeyringError as exc:
            log.warning("Oturum deposu okunamadı: %s", exc)
            return None
        if not raw:
            return None
        try:
            data = json.loads(raw)
            return StoredSession(
                refresh_token=str(data["refresh_token"]),
                user_id=str(data["user_id"]),
                email=str(data.get("email", "")),
            )
        except (ValueError, KeyError, TypeError):
            log.warning("Kayıtlı oturum bozuk; temizleniyor.")
            self.clear()
            return None

    def clear(self) -> None:
        import keyring
        from keyring.errors import KeyringError, PasswordDeleteError

        try:
            keyring.delete_password(self._service, self._key)
        except (PasswordDeleteError, KeyringError):
            return
