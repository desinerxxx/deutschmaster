"""Aşama 2 testleri: tema, navigasyon, tercihler ve ana pencere.

Qt, ekran olmadan (offscreen) çalışacak şekilde ayarlanır; CI'da da çalışır.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

from config.settings import THEME_DARK, THEME_LIGHT  # noqa: E402
from core import ui_preferences  # noqa: E402
from core.dashboard_data import EmptyDashboardProvider  # noqa: E402
from ui.navigation import NAV_ITEMS, find_index  # noqa: E402
from ui.pending_page import PendingPage  # noqa: E402
from ui.theme import DARK, LIGHT, build_stylesheet, get_palette  # noqa: E402
from ui.widgets import WeeklyBarChart  # noqa: E402

EXPECTED_LABELS = [
    "Ana Sayfa", "Almanca Öğren", "A1 Seviyesi", "A2 Seviyesi", "B1 Seviyesi",
    "Gramer Merkezi", "Kelime Öğren", "Flashcard", "Dinleme", "Konuşma",
    "Okuma", "Yazma", "Çeviri", "Sınavlar", "Günlük Tekrar", "İstatistikler",
    "Başarılar", "Profil", "Ayarlar", "Güncellemeler",
]


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def isolated_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    return tmp_path


# ---- navigasyon ----------------------------------------------------------
def test_navigation_matches_specification_order():
    assert [item.label for item in NAV_ITEMS] == EXPECTED_LABELS


def test_navigation_keys_are_unique():
    keys = [item.key for item in NAV_ITEMS]
    assert len(keys) == len(set(keys))


def test_find_index_raises_for_unknown_key():
    with pytest.raises(KeyError):
        find_index("olmayan")


# ---- tema ----------------------------------------------------------------
def test_palettes_differ_and_are_named():
    assert DARK.window != LIGHT.window
    assert DARK.name == THEME_DARK and LIGHT.name == THEME_LIGHT


def test_get_palette_falls_back_to_default():
    assert get_palette("bilinmeyen").name == THEME_DARK


def test_stylesheet_contains_palette_colors():
    qss = build_stylesheet(LIGHT)
    assert LIGHT.window in qss and LIGHT.accent in qss
    assert DARK.window not in qss


# ---- tercihler -----------------------------------------------------------
def test_theme_preference_roundtrip(isolated_data_dir):
    ui_preferences.save_theme(THEME_LIGHT)
    assert ui_preferences.load_theme() == THEME_LIGHT
    ui_preferences.save_theme(THEME_DARK)
    assert ui_preferences.load_theme() == THEME_DARK


def test_missing_or_corrupt_preferences_use_default(isolated_data_dir):
    assert ui_preferences.load_theme() == THEME_DARK
    path = ui_preferences._preferences_path()
    path.write_text("{bozuk json", encoding="utf-8")
    assert ui_preferences.load_theme() == THEME_DARK


def test_save_theme_rejects_unknown_value(isolated_data_dir):
    with pytest.raises(ValueError):
        ui_preferences.save_theme("mor")


def test_save_theme_keeps_other_preferences(isolated_data_dir):
    path = ui_preferences._preferences_path()
    path.write_text('{"other": 1}', encoding="utf-8")
    ui_preferences.save_theme(THEME_LIGHT)
    assert ui_preferences.load_preferences() == {"other": 1, "theme": THEME_LIGHT}


# ---- veri sağlayıcı ------------------------------------------------------
def test_empty_provider_reports_zero_not_fake_data():
    snap = EmptyDashboardProvider().snapshot()
    assert snap.learned_words == 0
    assert snap.completed_lessons == 0
    assert snap.streak_days == 0
    assert snap.recent_exams == ()
    assert snap.weekly_minutes == (0, 0, 0, 0, 0, 0, 0)


def test_weekly_chart_rejects_mismatched_lengths(qapp):
    chart = WeeklyBarChart()
    with pytest.raises(ValueError):
        chart.set_data(["Pzt", "Sal"], [1])


# ---- ana pencere ---------------------------------------------------------
def test_main_window_navigation_and_theme(qapp, isolated_data_dir):
    from ui.main_window import MainWindow

    window = MainWindow()
    try:
        assert window.current_page_key() == "home"
        window.navigate("exams")
        assert window.current_page_key() == "exams"

        window.apply_theme(THEME_LIGHT)
        assert window.theme_name == THEME_LIGHT
        assert ui_preferences.load_theme() == THEME_LIGHT
        assert qapp.styleSheet() == build_stylesheet(LIGHT)
    finally:
        window.close()


def test_every_menu_item_opens_without_error(qapp, isolated_data_dir):
    from ui.main_window import MainWindow

    window = MainWindow()
    try:
        for item in NAV_ITEMS:
            window.navigate(item.key)
            assert window.current_page_key() == item.key
    finally:
        window.close()


def test_no_section_is_left_as_placeholder(qapp, isolated_data_dir, tmp_path):
    # Tüm menü bölümleri tamamlandı: veri bağlıyken yer tutucu (PendingPage) kalmamalı.
    from config.settings import RESOURCE_ROOT
    from database.sqlite.content_importer import import_package
    from database.sqlite.content_repository import ContentRepository
    from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
    from database.sqlite.repository import ProgressRepository
    from database.sqlite.sync_service import SyncService
    from ui.main_window import MainWindow

    engine = create_db_engine(tmp_path / "wired.db")
    initialize_schema(engine)
    factory = make_session_factory(engine)
    for level in ("A1", "A2", "B1"):
        import_package(factory, RESOURCE_ROOT / "content" / level)
    window = MainWindow(repository=ProgressRepository(factory), content=ContentRepository(factory),
                        sync=SyncService(factory))
    try:
        assert all(item.stage is None for item in NAV_ITEMS)
        for item in NAV_ITEMS:
            window.navigate(item.key)
            assert not isinstance(window._pages[item.key], PendingPage), item.key
    finally:
        window.close()
        engine.dispose()


def test_settings_page_follows_theme_without_loop(qapp, isolated_data_dir):
    from ui.main_window import MainWindow

    window = MainWindow()
    try:
        window.navigate("settings")
        window.apply_theme(THEME_LIGHT, persist=False)
        settings = window._pages["settings"]
        assert settings._light.isChecked()
        assert not settings._dark.isChecked()
        assert window.theme_name == THEME_LIGHT
    finally:
        window.close()
