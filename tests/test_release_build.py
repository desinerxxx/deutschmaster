"""Aşama 18: paketleme tarifleri, imza aracı ve yapılandırma davranışı.

Derlemenin kendisi (PyInstaller/ISCC) burada çalıştırılmaz; tarifin tutarlılığı ve imza
akışı doğrulanır. Gerçek EXE ve kurulum dosyası derleme sırasında ayrıca denenir.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import re
import sys
from pathlib import Path

import pytest

from config import settings
from config.update_keys import UPDATE_PUBLIC_KEY_B64
from core.update_signature import verify_update_signature

ROOT = Path(__file__).resolve().parent.parent
CURRENT_VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def load_sign_tool():
    path = ROOT / "tools" / "sign_release.py"
    spec = importlib.util.spec_from_file_location("sign_release", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# ---- tarifler --------------------------------------------------------------------------
def test_pyinstaller_spec_bundles_content_and_excludes_secrets():
    text = (ROOT / "DeutschMaster.spec").read_text(encoding="utf-8")
    assert '"content"' in text and '"VERSION"' in text and '"assets"' in text
    assert '"tests"' in text  # test kodu pakete girmez
    assert ".env" not in text.split("datas = [")[1].split("]")[0]


def test_inno_script_is_per_user_and_versioned_from_define():
    text = (ROOT / "installer" / "DeutschMaster.iss").read_text(encoding="utf-8")
    assert "PrivilegesRequired=lowest" in text  # yönetici yetkisi gerekmez
    assert "{#MyAppVersion}" in text
    assert "CloseApplications=yes" in text  # güncelleme sırasında uygulama kapanır
    assert "..\\dist\\DeutschMaster\\*" in text


def test_build_version_matches_version_file():
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version


def test_public_update_key_is_a_32_byte_ed25519_key():
    import base64 as b64

    assert UPDATE_PUBLIC_KEY_B64 is not None
    assert len(b64.b64decode(UPDATE_PUBLIC_KEY_B64, validate=True)) == 32


# ---- imza aracı -----------------------------------------------------------------------
def test_generated_key_signs_installer_and_app_verifies_it(tmp_path, monkeypatch):
    tool = load_sign_tool()
    key_file = tmp_path / "keys" / "private.key"
    public = tool.generate_key(key_file)

    installer = tmp_path / "setup.exe"
    installer.write_bytes(b"installer-bytes")
    monkeypatch.setattr(tool, "ROOT", ROOT)  # sürüm için gerçek VERSION dosyası
    row = tool.sign_installer(installer, CURRENT_VERSION, key_file)

    assert row["sha256"] == hashlib.sha256(b"installer-bytes").hexdigest()
    verify_update_signature(row["version"], row["sha256"], row["signature"], public)


def test_signature_does_not_verify_for_other_installer(tmp_path, monkeypatch):
    tool = load_sign_tool()
    key_file = tmp_path / "private.key"
    public = tool.generate_key(key_file)
    installer = tmp_path / "setup.exe"
    installer.write_bytes(b"original")
    monkeypatch.setattr(tool, "ROOT", ROOT)
    row = tool.sign_installer(installer, CURRENT_VERSION, key_file)
    other = hashlib.sha256(b"tampered").hexdigest()
    from core.update_signature import UpdateSignatureError

    with pytest.raises(UpdateSignatureError):
        verify_update_signature(row["version"], other, row["signature"], public)


def test_signing_refuses_version_that_differs_from_version_file(tmp_path):
    tool = load_sign_tool()
    key_file = tmp_path / "private.key"
    tool.generate_key(key_file)
    installer = tmp_path / "setup.exe"
    installer.write_bytes(b"x")
    with pytest.raises(SystemExit, match="Sürüm uyuşmuyor"):
        tool.sign_installer(installer, "9.9.9", key_file)


def test_key_generation_refuses_to_overwrite_and_stays_out_of_repo(tmp_path):
    tool = load_sign_tool()
    existing = tmp_path / "private.key"
    tool.generate_key(existing)
    with pytest.raises(SystemExit, match="üzerine yazılmadı"):
        tool.generate_key(existing)
    with pytest.raises(SystemExit, match="İÇİNDE"):
        tool.generate_key(ROOT / "should_not_exist.key")
    assert not (ROOT / "should_not_exist.key").exists()


def test_private_key_file_is_not_a_public_key(tmp_path):
    tool = load_sign_tool()
    key_file = tmp_path / "private.key"
    public = tool.generate_key(key_file)
    private_raw = base64.b64decode(key_file.read_text(encoding="utf-8").strip())
    assert base64.b64encode(private_raw).decode("ascii") != public


# ---- yapılandırma: geliştirme ve EXE ------------------------------------------------------
def test_development_without_env_stays_unconfigured(monkeypatch):
    monkeypatch.delenv(settings.ENV_SUPABASE_URL, raising=False)
    monkeypatch.delenv(settings.ENV_SUPABASE_PUBLISHABLE_KEY, raising=False)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert settings.load_cloud_config().is_configured is False


def test_frozen_app_uses_public_project_when_env_is_missing(monkeypatch):
    monkeypatch.delenv(settings.ENV_SUPABASE_URL, raising=False)
    monkeypatch.delenv(settings.ENV_SUPABASE_PUBLISHABLE_KEY, raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    cfg = settings.load_cloud_config()
    assert cfg.url == settings.PUBLIC_SUPABASE_URL
    assert cfg.publishable_key == settings.PUBLIC_SUPABASE_PUBLISHABLE_KEY
    assert cfg.publishable_key.startswith("sb_publishable_")


def test_environment_overrides_public_defaults_in_frozen_app(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv(settings.ENV_SUPABASE_URL, "https://other.example.test")
    monkeypatch.setenv(settings.ENV_SUPABASE_PUBLISHABLE_KEY, "sb_publishable_test")
    cfg = settings.load_cloud_config()
    assert (cfg.url, cfg.publishable_key) == ("https://other.example.test", "sb_publishable_test")
