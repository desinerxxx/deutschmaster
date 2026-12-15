"""Arayüz tercihlerinin (tema gibi) kullanıcı veri klasöründe saklanması.

Dosya: %LOCALAPPDATA%\\DeutschMaster\\preferences.json
Bozuk ya da eksik dosyada varsayılan değerler kullanılır; uygulama çökmez.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from config.settings import DEFAULT_THEME, THEMES
from core.paths import get_user_data_dir

PREFERENCES_FILE_NAME = "preferences.json"
log = logging.getLogger("deutschmaster.preferences")


def _preferences_path() -> Path:
    return get_user_data_dir() / PREFERENCES_FILE_NAME


def load_preferences() -> dict[str, Any]:
    """Tercih sözlüğünü okur. Dosya yoksa ya da bozuksa boş sözlük döner."""
    try:
        data = json.loads(_preferences_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("Tercih dosyası okunamadı, varsayılanlar kullanılacak: %s", exc)
        return {}
    return data if isinstance(data, dict) else {}


def load_theme() -> str:
    """Kayıtlı temayı döner; geçersizse varsayılan tema."""
    theme = load_preferences().get("theme")
    return theme if theme in THEMES else DEFAULT_THEME


def save_theme(theme: str) -> None:
    """Temayı kaydeder. Geçersiz tema adı ValueError fırlatır.

    Yazma önce geçici dosyaya yapılır, sonra yer değiştirilir; yarım kalan yazma
    mevcut tercih dosyasını bozmaz.
    """
    if theme not in THEMES:
        raise ValueError(f"Bilinmeyen tema: {theme!r}")
    prefs = load_preferences()
    prefs["theme"] = theme
    path = _preferences_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
