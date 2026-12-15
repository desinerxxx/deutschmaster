"""Uygulama genel sabitleri ve yapılandırma okuyucu.

Bu modül hiçbir gizli anahtar içermez. Supabase bağlantı bilgileri yalnızca
ortam değişkenlerinden okunur. Gizli (secret / service) anahtarlar bu uygulamaya
ASLA konmaz.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "DeutschMaster"
APP_DISPLAY_NAME = "DEUTSCH MASTER"

# Geliştirmede proje kökü; PyInstaller ile paketlenmişse geçici açılım klasörü.
if getattr(sys, "frozen", False):
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    RESOURCE_ROOT = Path(__file__).resolve().parent.parent

LEVELS: tuple[str, ...] = ("A1", "A2", "B1")

THEME_DARK = "dark"
THEME_LIGHT = "light"
THEMES: tuple[str, ...] = (THEME_DARK, THEME_LIGHT)
DEFAULT_THEME = THEME_DARK

ENV_SUPABASE_URL = "DEUTSCHMASTER_SUPABASE_URL"
ENV_SUPABASE_PUBLISHABLE_KEY = "DEUTSCHMASTER_SUPABASE_PUBLISHABLE_KEY"


@dataclass(frozen=True)
class CloudConfig:
    """Supabase bağlantı bilgileri. Yalnızca publishable (istemci) anahtarı taşır."""

    url: str | None
    publishable_key: str | None

    @property
    def is_configured(self) -> bool:
        return bool(self.url and self.publishable_key)


def load_cloud_config() -> CloudConfig:
    """Ortam değişkenlerinden Supabase yapılandırmasını okur. Eksikse None döner."""
    return CloudConfig(
        url=os.environ.get(ENV_SUPABASE_URL) or None,
        publishable_key=os.environ.get(ENV_SUPABASE_PUBLISHABLE_KEY) or None,
    )
