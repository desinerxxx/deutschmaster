"""Aşama 17: bileşenler arası uçtan uca akışlar.

Her akış, gerçek servis katmanlarını birlikte çalıştırır; yalnızca ağ (MockTransport) ve
kurulum başlatıcısı (launcher) taklit edilir. Gerçek sunucu, gerçek kurulum ya da gerçek
imza anahtarı kullanılmaz.
"""

from __future__ import annotations

import base64
import hashlib
import io
import os
import zipfile

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import func, select

from config.settings import RESOURCE_ROOT
from core.content_paths import VERSION_FILE, current_version, resolve_level_dir
from core.content_updates import ContentUpdateService
from core.update_signature import build_message
from database.models.tables import Lesson
from database.sqlite.content_importer import import_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from updater.update_service import AppUpdateError, AppUpdateService

BUNDLED_A1 = RESOURCE_ROOT / "content" / "A1"
PACKAGE_FILES = ["lessons.json", "grammar.json", "vocabulary.json", "exams.json"]
CONTENT_URL = "https://example.test/content/A1-1.1.0.zip"
APP_URL = "https://example.test/releases/DeutschMaster-0.17.0-Setup.exe"
INSTALLER_BYTES = b"MZ-e2e-installer-payload"


class FakeAccount:
    is_signed_in = True

    def access_token(self) -> str:
        return "tok-user"


class FakeApi:
    """PostgREST tablo istemcisi taklidi: tablo adına göre satır döndürür."""

    def __init__(self, tables: dict[str, list[dict]]) -> None:
        self.tables = tables
        self.calls: list[tuple[str, str]] = []

    def table(self, method, table, *, token=None, params=None, body=None, return_representation=False):
        self.calls.append((method, table))
        return list(self.tables.get(table, []))


def make_content_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in PACKAGE_FILES:
            archive.writestr(name, (BUNDLED_A1 / name).read_bytes())
        archive.writestr(VERSION_FILE, "1.1.0\n")
    return buffer.getvalue()


@pytest.fixture
def factory(tmp_path):
    engine = create_db_engine(tmp_path / "e2e.db")
    initialize_schema(engine)
    yield make_session_factory(engine)
    engine.dispose()


# ---- içerik: denetim → indirme → kurulum → yükleme ----------------------------------
def test_content_update_end_to_end(tmp_path, factory):
    package = make_content_zip()
    api = FakeApi({"content_versions": [{
        "package_kind": "A1", "content_version": "1.1.0", "release_notes": "Yeni ünite",
        "package_url": CONTENT_URL, "sha256": hashlib.sha256(package).hexdigest(),
    }]})
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=package)))
    service = ContentUpdateService(api, FakeAccount(), factory, root=tmp_path, http=http)

    # 1) Denetim: paketlenmiş 1.0.0'dan yeni 1.1.0 önerilir
    updates = service.check(["A1"])
    assert [u.version_text for u in updates] == ["1.1.0"]
    assert current_version("A1", tmp_path) == (1, 0, 0)

    # 2) Kurulum: doğrulanır, veritabanına yazılır, indirilen klasör yerine geçer
    result = service.install(updates[0])
    assert result.lessons == 12
    assert resolve_level_dir("A1", tmp_path) == tmp_path / "A1"
    staging = tmp_path / ".staging"
    assert not staging.exists() or not any(staging.iterdir())  # geçici alan temizlendi

    # 3) Yüklenen içerik okunabilir
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Lesson)) == 12
    assert len(ContentRepository(factory).list_lessons("A1")) == 12

    # 4) Aynı sürüm tekrar önerilmez
    assert service.check(["A1"]) == []


def test_content_check_requires_signed_in_user(tmp_path, factory):
    class SignedOut(FakeAccount):
        is_signed_in = False

    api = FakeApi({})
    service = ContentUpdateService(api, SignedOut(), factory, root=tmp_path)
    with pytest.raises(Exception, match="giriş"):
        service.check(["A1"])
    assert api.calls == []


# ---- uygulama: imzalı sürüm → indirme → doğrulama → kurulum ---------------------------
def keypair():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return private, base64.b64encode(public).decode("ascii")


def signed_release(private, version: str, payload: bytes) -> dict:
    digest = hashlib.sha256(payload).hexdigest()
    signature = base64.b64encode(private.sign(build_message(version, digest))).decode("ascii")
    return {"version": version, "minimum_version": "0.0.0", "release_notes": "Düzeltmeler",
            "download_url": APP_URL, "sha256": digest, "signature": signature, "is_mandatory": False}


def test_app_update_end_to_end_installs_only_verified_release(tmp_path):
    private, public = keypair()
    api = FakeApi({"app_versions": [signed_release(private, "0.17.0", INSTALLER_BYTES)]})
    launched: list[list[str]] = []
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=INSTALLER_BYTES)))
    service = AppUpdateService(api, public_key_b64=public, download_dir=tmp_path,
                               http=http, launcher=launched.append)

    offer = service.check("0.16.0")
    assert offer is not None and offer.version == "0.17.0" and not offer.mandatory

    installer = service.download(offer)
    assert installer.read_bytes() == INSTALLER_BYTES

    service.install(installer)
    assert launched == [[str(installer), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]]

    # Güncel sürümde ikinci denetim boş döner (düşürme ya da tekrar yok)
    assert service.check("0.17.0") is None


def test_app_update_with_wrong_key_never_reaches_disk(tmp_path):
    private, _ = keypair()
    _, other_public = keypair()
    api = FakeApi({"app_versions": [signed_release(private, "0.17.0", INSTALLER_BYTES)]})
    http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=INSTALLER_BYTES)))
    service = AppUpdateService(api, public_key_b64=other_public, download_dir=tmp_path,
                               http=http, launcher=lambda argv: pytest.fail("kurulmamalı"))
    offer = service.check("0.16.0")
    with pytest.raises(AppUpdateError):
        service.install(service.download(offer))
    assert not any(tmp_path.iterdir())


# ---- pencere: yeni servisler Ayarlar'a bağlanır --------------------------------------
@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_main_window_wires_update_services_into_settings(qapp, tmp_path, monkeypatch, factory):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from ui.main_window import MainWindow
    from ui.settings.app_update_card import AppUpdateCard
    from ui.settings.content_update_card import ContentUpdateCard

    private, public = keypair()
    api = FakeApi({})
    content = ContentUpdateService(api, FakeAccount(), factory, root=tmp_path)
    app_updates = AppUpdateService(api, public_key_b64=public, download_dir=tmp_path)
    window = MainWindow(content_updates=content, app_updates=app_updates)
    try:
        window.navigate("settings")
        page = window._pages["settings"]
        assert page.findChildren(AppUpdateCard) and page.findChildren(ContentUpdateCard)
        # Servis bağlıyken düğmeler etkin
        card = page.findChildren(AppUpdateCard)[0]
        assert card._check_btn.isEnabled()
    finally:
        window.close()


def test_main_window_without_services_shows_unavailable_cards(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from ui.main_window import MainWindow
    from ui.settings.app_update_card import AppUpdateCard

    window = MainWindow()
    try:
        window.navigate("settings")
        card = window._pages["settings"].findChildren(AppUpdateCard)[0]
        assert not card._check_btn.isEnabled()
    finally:
        window.close()
