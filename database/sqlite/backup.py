"""Yerel veritabanı yedekleme, doğrulama ve geri yükleme.

Yedekler SQLite'ın çevrimiçi yedek API'siyle alınır; uygulama açıkken bile tutarlı bir
kopya üretir. Geri yükleme doğrudan yapılmaz: önce bekleyen dosya olarak hazırlanır,
bir sonraki açılışta veritabanı bağlantısı kurulmadan önce uygulanır. Açık bir dosyanın
üzerine Windows'ta yazılamadığı için bu sıra zorunludur.
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from core.paths import get_backups_dir, get_database_path, get_user_data_dir
from database.sqlite.engine import required_table_names

BACKUP_PREFIX = "progress"
PENDING_RESTORE_NAME = "pending_restore.db"
log = logging.getLogger("deutschmaster.backup")


class BackupError(Exception):
    """Yedek oluşturulamadı, doğrulanamadı veya geri yüklenemedi."""


def _readonly_uri(path: Path) -> str:
    return f"file:{path.as_posix()}?mode=ro"


def _copy_database(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(_readonly_uri(src), uri=True)) as source, closing(
        sqlite3.connect(dst)
    ) as target:
        source.backup(target)


def validate_backup(path: Path) -> None:
    """Dosyanın sağlam bir SQLite veritabanı olduğunu ve gerekli tabloları içerdiğini doğrular."""
    if not path.is_file():
        raise BackupError("Yedek dosyası bulunamadı.")
    try:
        with closing(sqlite3.connect(_readonly_uri(path), uri=True)) as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
    except sqlite3.DatabaseError as exc:
        raise BackupError(f"Dosya geçerli bir SQLite veritabanı değil: {exc}") from exc

    if integrity is None or integrity[0] != "ok":
        raise BackupError("Yedek bütünlük denetiminden geçemedi.")
    missing = required_table_names() - tables
    if missing:
        raise BackupError("Yedekte eksik tablolar var: " + ", ".join(sorted(missing)))


def create_backup(db_path: Path | None = None, backup_dir: Path | None = None) -> Path:
    """Veritabanının zaman damgalı bir kopyasını alır, doğrular ve yolunu döner."""
    db_path = db_path or get_database_path()
    if not db_path.exists():
        raise BackupError("Yedeklenecek veritabanı henüz oluşturulmadı.")
    backup_dir = backup_dir or get_backups_dir()
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest = backup_dir / f"{BACKUP_PREFIX}_{stamp}.db"
    counter = 1
    while dest.exists():  # aynı mikrosaniyede alınan yedekler birbirinin üstüne yazmasın
        dest = backup_dir / f"{BACKUP_PREFIX}_{stamp}_{counter}.db"
        counter += 1
    _copy_database(db_path, dest)
    validate_backup(dest)
    log.info("Yedek oluşturuldu: %s", dest)
    return dest


def list_backups(backup_dir: Path | None = None) -> list[Path]:
    """Yedekleri en yeniden eskiye sıralı döner."""
    backup_dir = backup_dir or get_backups_dir()
    return sorted(backup_dir.glob(f"{BACKUP_PREFIX}_*.db"), reverse=True)


def stage_restore(backup_path: Path) -> Path:
    """Seçilen yedeği doğrular ve bir sonraki açılışta uygulanmak üzere bekletir."""
    validate_backup(backup_path)
    pending = get_user_data_dir() / PENDING_RESTORE_NAME
    _copy_database(backup_path, pending)
    validate_backup(pending)
    log.info("Geri yükleme hazırlandı: %s", backup_path)
    return pending


def has_pending_restore() -> bool:
    return (get_user_data_dir() / PENDING_RESTORE_NAME).exists()


def apply_pending_restore(db_path: Path | None = None, backup_dir: Path | None = None) -> Path | None:
    """Bekleyen geri yüklemeyi uygular. Veritabanı açılmadan önce çağrılmalıdır.

    Uygulamadan önce mevcut veritabanının bir güvenlik yedeği alınır; bu yedeğin yolu
    döner. Bekleyen geri yükleme yoksa None döner.
    """
    pending = get_user_data_dir() / PENDING_RESTORE_NAME
    if not pending.exists():
        return None
    db_path = db_path or get_database_path()
    try:
        validate_backup(pending)
    except BackupError:
        pending.unlink(missing_ok=True)
        raise

    safety_copy = create_backup(db_path, backup_dir) if db_path.exists() else None

    temp = db_path.with_name(db_path.name + ".restore_tmp")
    _copy_database(pending, temp)
    for suffix in ("-wal", "-shm"):
        db_path.with_name(db_path.name + suffix).unlink(missing_ok=True)
    os.replace(temp, db_path)
    pending.unlink(missing_ok=True)
    log.info("Geri yükleme uygulandı. Güvenlik yedeği: %s", safety_copy)
    return safety_copy
