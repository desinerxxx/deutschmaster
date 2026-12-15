"""Aşama 1 çekirdek testleri: sürüm, yollar, yapılandırma ve güvenlik kontrolleri."""

from __future__ import annotations

import re

import pytest

from config.settings import APP_NAME, RESOURCE_ROOT, load_cloud_config
from core import paths
from core.version import parse_version, read_version


def test_parse_version_plain_and_prefixed():
    assert parse_version("1.2.3") == (1, 2, 3)
    assert parse_version("v2.0.0") == (2, 0, 0)
    assert parse_version(" 1.1.0\n") == (1, 1, 0)


@pytest.mark.parametrize("bad", ["1.2", "a.b.c", "1.2.3.4", "", "1.-2.3"])
def test_parse_version_rejects_invalid(bad):
    with pytest.raises(ValueError):
        parse_version(bad)


def test_read_version_matches_semver_file():
    assert re.fullmatch(r"\d+\.\d+\.\d+", read_version())


def test_user_data_dir_is_under_localappdata(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    data_dir = paths.get_user_data_dir()
    assert data_dir == tmp_path / APP_NAME
    assert data_dir.is_dir()


def test_database_path_is_inside_user_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    db = paths.get_database_path()
    assert db.parent == tmp_path / APP_NAME
    assert db.name == "progress.db"


def test_cloud_config_not_configured_without_env(monkeypatch):
    monkeypatch.delenv("DEUTSCHMASTER_SUPABASE_URL", raising=False)
    monkeypatch.delenv("DEUTSCHMASTER_SUPABASE_PUBLISHABLE_KEY", raising=False)
    assert load_cloud_config().is_configured is False


def test_cloud_config_reads_env(monkeypatch):
    monkeypatch.setenv("DEUTSCHMASTER_SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("DEUTSCHMASTER_SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    cfg = load_cloud_config()
    assert cfg.is_configured is True
    assert cfg.url == "https://example.supabase.co"


def test_env_example_contains_no_service_role_key():
    text = (RESOURCE_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "service_role" not in text.lower()
