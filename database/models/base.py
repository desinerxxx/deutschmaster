"""SQLAlchemy taban sınıfı ve ortak yardımcılar."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Tüm tabloların ortak taban sınıfı."""


def new_client_id() -> str:
    """Sunucu ile eşitleme için istemci tarafında üretilen benzersiz kimlik."""
    return str(uuid.uuid4())


def utcnow() -> dt.datetime:
    """UTC zamanı, zaman dilimi bilgisi olmadan (SQLite ile uyumlu)."""
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
