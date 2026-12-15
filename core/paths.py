"""Kullanıcıya özel veri klasörleri.

Veriler kurulum klasörüne değil, Windows kullanıcı veri klasörüne yazılır:
%LOCALAPPDATA%\\DeutschMaster  (normal kullanıcı yetkisiyle yazılabilir)
"""

from __future__ import annotations

import os
from pathlib import Path

from config.settings import APP_NAME


def get_user_data_dir(create: bool = True) -> Path:
    """Kullanıcı veri klasörünü döndürür; create=True ise yoksa oluşturur."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    path = root / APP_NAME
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def _sub(name: str) -> Path:
    path = get_user_data_dir() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_database_path() -> Path:
    """Yerel SQLite ilerleme veritabanı dosyası (Aşama 3)."""
    return get_user_data_dir() / "progress.db"


def get_backups_dir() -> Path:
    return _sub("backups")


def get_logs_dir() -> Path:
    return _sub("logs")


def get_content_cache_dir() -> Path:
    """Supabase'den indirilen ders paketleri önbelleği."""
    return _sub("content_cache")


def get_audio_cache_dir() -> Path:
    """Çevrimdışı kullanım için indirilen ses dosyaları."""
    return _sub("audio_cache")
