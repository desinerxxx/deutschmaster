"""Uygulama sürüm okuma ve karşılaştırma yardımcıları."""

from __future__ import annotations

from config.settings import RESOURCE_ROOT

VERSION_FILE_NAME = "VERSION"
DEFAULT_VERSION = "0.0.0"


def read_version() -> str:
    """Proje kökündeki VERSION dosyasını okur. Okunamazsa DEFAULT_VERSION döner."""
    try:
        text = (RESOURCE_ROOT / VERSION_FILE_NAME).read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_VERSION
    return text.strip() or DEFAULT_VERSION


def parse_version(text: str) -> tuple[int, int, int]:
    """'1.2.3' ya da 'v1.2.3' metnini (1, 2, 3) demetine çevirir.

    Geçersiz biçimde ValueError fırlatır. Güncelleyici sürüm karşılaştırmasında kullanılır.
    """
    parts = text.strip().removeprefix("v").split(".")
    if len(parts) != 3 or not all(p.isdigit() and p.isascii() for p in parts):
        raise ValueError(f"Geçersiz sürüm metni: {text!r}")
    major, minor, patch = (int(p) for p in parts)
    return major, minor, patch
