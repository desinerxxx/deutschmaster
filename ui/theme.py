"""Koyu ve açık tema renk paletleri ve QSS (stil sayfası) üretimi."""

from __future__ import annotations

from dataclasses import dataclass

from config.settings import DEFAULT_THEME, THEME_DARK, THEME_LIGHT


@dataclass(frozen=True)
class Palette:
    name: str
    window: str
    surface: str
    surface_alt: str
    border: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_text: str
    sidebar: str
    sidebar_active: str
    success: str
    warning: str
    chart_bar: str
    chart_track: str


DARK = Palette(
    name=THEME_DARK,
    window="#0F1420",
    surface="#171E2E",
    surface_alt="#1F2839",
    border="#2A3449",
    text="#E8ECF5",
    text_muted="#8D99B3",
    accent="#6C8BFF",
    accent_hover="#829BFF",
    accent_text="#FFFFFF",
    sidebar="#0B0F19",
    sidebar_active="#1E2A44",
    success="#3DD68C",
    warning="#F5B94A",
    chart_bar="#6C8BFF",
    chart_track="#243049",
)

LIGHT = Palette(
    name=THEME_LIGHT,
    window="#F4F6FB",
    surface="#FFFFFF",
    surface_alt="#EEF2FA",
    border="#DDE3EE",
    text="#1B2333",
    text_muted="#66718A",
    accent="#3D63F0",
    accent_hover="#2F52D9",
    accent_text="#FFFFFF",
    sidebar="#FFFFFF",
    sidebar_active="#E6ECFD",
    success="#1F9D63",
    warning="#C98A12",
    chart_bar="#3D63F0",
    chart_track="#E3E9F5",
)

PALETTES: dict[str, Palette] = {THEME_DARK: DARK, THEME_LIGHT: LIGHT}

FONT_FAMILY = '"Segoe UI Variable", "Segoe UI", sans-serif'


def get_palette(name: str) -> Palette:
    """Tema adından paleti döner; bilinmeyen ad için varsayılan palet."""
    return PALETTES.get(name, PALETTES[DEFAULT_THEME])


def build_stylesheet(p: Palette) -> str:
    """Verilen palet için uygulama genelinde kullanılacak QSS metnini üretir."""
    return f"""
QWidget {{
    background: {p.window};
    color: {p.text};
    font-family: {FONT_FAMILY};
    font-size: 10pt;
}}
QLabel {{ background: transparent; }}
QLabel#Muted {{ color: {p.text_muted}; }}
QLabel#AppTitle {{ font-size: 15pt; font-weight: 700; color: {p.accent}; padding: 4px 8px; }}
QLabel#PageTitle {{ font-size: 20pt; font-weight: 700; }}
QLabel#CardTitle {{ color: {p.text_muted}; font-size: 9pt; font-weight: 600; }}
QLabel#CardValue {{ font-size: 20pt; font-weight: 700; }}
QLabel#CardSub {{ color: {p.text_muted}; font-size: 9pt; }}

QFrame#Sidebar {{
    background: {p.sidebar};
    border-right: 1px solid {p.border};
}}
QListWidget#NavList {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#NavList::item {{
    padding: 7px 12px;
    margin: 2px 6px;
    border-radius: 8px;
    color: {p.text_muted};
}}
QListWidget#NavList::item:hover {{
    background: {p.surface_alt};
    color: {p.text};
}}
QListWidget#NavList::item:selected {{
    background: {p.sidebar_active};
    color: {p.text};
    font-weight: 600;
}}

QFrame#Card {{
    background: {p.surface};
    border: 1px solid {p.border};
    border-radius: 14px;
}}

QPushButton {{
    background: {p.surface_alt};
    border: 1px solid {p.border};
    border-radius: 9px;
    padding: 8px 14px;
}}
QPushButton:hover {{ border-color: {p.accent}; }}
QPushButton#Primary {{
    background: {p.accent};
    color: {p.accent_text};
    border: none;
    font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {p.accent_hover}; }}
QPushButton#ThemeToggle {{ color: {p.text_muted}; }}

QProgressBar {{
    background: {p.chart_track};
    border: none;
    border-radius: 5px;
}}
QProgressBar::chunk {{
    background: {p.accent};
    border-radius: 5px;
}}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

QRadioButton {{ background: transparent; spacing: 8px; padding: 4px 0; }}
"""
