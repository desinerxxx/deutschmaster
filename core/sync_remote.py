"""Eşitleme için sunucu adaptörü: sync_push / sync_pull RPC çağrıları.

Erişim jetonu AccountService'ten alınır; süresi dolmuşsa otomatik yenilenir.
"""

from __future__ import annotations

from typing import Any

from core.account_service import AccountService
from core.supabase_client import SupabaseClient


class SupabaseSyncRemote:
    def __init__(self, client: SupabaseClient, account: AccountService) -> None:
        self._client = client
        self._account = account

    def push(self, payload: dict[str, Any]) -> Any:
        return self._client.rpc("sync_push", {"p": payload}, self._account.access_token())

    def pull(self) -> dict[str, Any]:
        data = self._client.rpc("sync_pull", {}, self._account.access_token())
        return data if isinstance(data, dict) else {}
