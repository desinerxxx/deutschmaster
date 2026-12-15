"""Depo hijyeni: gizli anahtar sızıntısı, service_role kullanımı ve iş akışı güvenliği.

Bu testler GitHub'a bağlı olmadan çalışır; depo yerelde iken de koruma sağlar.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".pytest_cache", "__pycache__", "build", "dist", ".venv", "venv", "logs"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".json", ".sql", ".yml", ".yaml", ".toml", ".ini", ".iss", ".cfg", ".example", ""}

# Gerçek bir Supabase gizli anahtarının biçimi.
SECRET_KEY = re.compile(r"sb_secret_[A-Za-z0-9_\-]{8,}")
# Genel JWT biçimi (eyJ... . ... . ...): service_role anahtarları bu biçimdedir.
JWT = re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")
# Uygulama kodunda service_role kullanımı yasak (yalnızca sunucu tarafında olabilir).
SERVICE_ROLE = re.compile(r"service_role|SERVICE_ROLE", re.IGNORECASE)
APP_SOURCE_DIRS = ("config", "core", "database", "ui", "admin", "updater")


def _text_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {".gitignore", ".env.example"}:
            yield path


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def test_no_secret_keys_anywhere_in_repository():
    offenders = []
    for path in _text_files():
        text = _read(path)
        if SECRET_KEY.search(text) or JWT.search(text):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], f"Gizli anahtar benzeri değer bulundu: {offenders}"


def test_app_source_never_uses_service_role():
    offenders = []
    for folder in APP_SOURCE_DIRS:
        for path in (ROOT / folder).rglob("*.py"):
            if SERVICE_ROLE.search(_read(path)):
                offenders.append(str(path.relative_to(ROOT)))
    for name in ("main.py",):
        if SERVICE_ROLE.search(_read(ROOT / name)):
            offenders.append(name)
    assert offenders == [], f"Uygulama kodunda service_role geçiyor: {offenders}"


def test_gitignore_excludes_secrets_databases_and_builds():
    lines = {line.strip() for line in _read(ROOT / ".gitignore").splitlines()}
    for pattern in (".env", ".env.*", "*.db", "*.key", "*.pem", "*.exe", "dist/", "build/"):
        assert pattern in lines, f".gitignore içinde eksik: {pattern}"
    assert "!.env.example" in lines  # örnek dosya izlenir


def test_env_example_has_no_values():
    for line in _read(ROOT / ".env.example").splitlines():
        if line.startswith("DEUTSCHMASTER_"):
            key, _, value = line.partition("=")
            assert value.strip() == "", f"{key} örnek dosyada değer taşımamalı"


def _workflows():
    return sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def test_workflows_exist_and_are_valid_yaml():
    assert _workflows(), "En az bir iş akışı olmalı"
    for path in _workflows():
        document = yaml.safe_load(_read(path))
        assert isinstance(document, dict) and "jobs" in document, path.name


@pytest.mark.parametrize("path", _workflows(), ids=lambda p: p.name)
def test_workflow_has_read_only_permissions_and_no_secrets(path):
    document = yaml.safe_load(_read(path))
    # True anahtarı YAML'da "on" olarak okunur; burada kontrol edilmesi gerekmez.
    assert document.get("permissions") == {"contents": "read"}, \
        f"{path.name}: yalnızca contents: read izni verilmeli"
    text = _read(path)
    assert "secrets." not in text, f"{path.name}: sır kullanılmamalı"
    assert "pull_request_target" not in text, f"{path.name}: pull_request_target güvenli değil"


def test_release_workflow_triggers_only_on_version_tags():
    document = yaml.safe_load(_read(ROOT / ".github" / "workflows" / "release-check.yml"))
    triggers = document.get(True) or document.get("on")
    assert triggers == {"push": {"tags": ["v*"]}}


def test_dependabot_covers_pip_and_actions():
    document = yaml.safe_load(_read(ROOT / ".github" / "dependabot.yml"))
    ecosystems = {entry["package-ecosystem"] for entry in document["updates"]}
    assert ecosystems == {"pip", "github-actions"}
