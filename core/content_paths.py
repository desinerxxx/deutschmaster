"""Seviye içerik klasörünü çözer: indirilen güncelleme mi, paketlenmiş içerik mi?

Her paket CONTENT_VERSION dosyasında sürüm taşır (ör. 1.0.0). Kural şudur:
  * İndirilen sürüm (kullanıcı klasörü) paketlenmiş sürümden kesinlikle yeniyse onu kullan.
  * Aksi halde paketlenmiş içeriği kullan. Böylece yeni bir uygulama sürümü, eski bir
    indirilen güncellemeyi geçersiz kılar.
"""

from __future__ import annotations

from pathlib import Path

from config.settings import RESOURCE_ROOT
from core.paths import get_content_cache_dir

VERSION_FILE = "CONTENT_VERSION"
LESSONS_FILE = "lessons.json"


def parse_semver(text: str) -> tuple[int, int, int] | None:
    parts = text.strip().split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    major, minor, patch = (int(p) for p in parts)
    return major, minor, patch


def read_version(level_dir: Path) -> tuple[int, int, int] | None:
    path = level_dir / VERSION_FILE
    try:
        return parse_semver(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None


def bundled_dir(level: str) -> Path:
    return RESOURCE_ROOT / "content" / level


def downloaded_dir(level: str, root: Path | None = None) -> Path:
    return (root or get_content_cache_dir()) / level


def resolve_level_dir(level: str, root: Path | None = None) -> Path:
    """Yüklenecek seviye klasörü: indirilen güncelleme ya da paketlenmiş içerik."""
    bundled = bundled_dir(level)
    downloaded = downloaded_dir(level, root)
    if not (downloaded / LESSONS_FILE).is_file():
        return bundled
    downloaded_version = read_version(downloaded)
    bundled_version = read_version(bundled)
    if downloaded_version is None:
        return bundled
    if bundled_version is None or downloaded_version > bundled_version:
        return downloaded
    return bundled


def current_version(level: str, root: Path | None = None) -> tuple[int, int, int] | None:
    return read_version(resolve_level_dir(level, root))
