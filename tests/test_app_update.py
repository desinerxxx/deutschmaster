"""Aşama 16 testleri: uygulama güncellemesi imzası, denetim, indirme ve kurulum başlatma.

Gerçek bir anahtar kullanılmaz; her test kendi Ed25519 anahtar çiftini üretir.
"""

from __future__ import annotations

import base64
import hashlib

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import updater.update_service as us
from core.update_signature import UpdateSignatureError, build_message, verify_update_signature
from updater.update_service import AppUpdateError, AppUpdateService, UpdateOffer

URL = "https://example.test/releases/DeutschMaster-Setup.exe"
PAYLOAD = b"MZ-fake-installer-bytes-for-tests"


def keypair():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return private, base64.b64encode(public).decode("ascii")


def sign(private, version: str, sha256: str) -> str:
    return base64.b64encode(private.sign(build_message(version, sha256))).decode("ascii")


class FakeApi:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def table(self, method, table, *, token=None, params=None, body=None, return_representation=False):
        self.calls.append({"method": method, "table": table, "token": token})
        return list(self.rows)


def row(version, **extra):
    base = {"version": version, "minimum_version": "0.0.0", "release_notes": "",
            "download_url": URL, "sha256": "a" * 64, "signature": "x" * 40, "is_mandatory": False}
    base.update(extra)
    return base


# ---- imza ----------------------------------------------------------------------------
def test_valid_signature_is_accepted():
    private, public = keypair()
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    verify_update_signature("1.0.1", digest, sign(private, "1.0.1", digest), public)


def test_signature_is_bound_to_version():
    private, public = keypair()
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    signature = sign(private, "1.0.1", digest)
    with pytest.raises(UpdateSignatureError, match="doğrulanamadı"):
        verify_update_signature("9.9.9", digest, signature, public)


def test_tampered_hash_fails_signature():
    private, public = keypair()
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    signature = sign(private, "1.0.1", digest)
    with pytest.raises(UpdateSignatureError):
        verify_update_signature("1.0.1", "b" * 64, signature, public)


def test_signature_from_other_key_is_rejected():
    private, _ = keypair()
    _, other_public = keypair()
    digest = hashlib.sha256(PAYLOAD).hexdigest()
    with pytest.raises(UpdateSignatureError):
        verify_update_signature("1.0.1", digest, sign(private, "1.0.1", digest), other_public)


def test_missing_public_key_refuses_verification():
    with pytest.raises(UpdateSignatureError, match="yapılandırılmamış"):
        verify_update_signature("1.0.1", "a" * 64, "AAAA", None)


def test_malformed_key_or_signature_is_rejected():
    with pytest.raises(UpdateSignatureError, match="biçimi"):
        verify_update_signature("1.0.1", "a" * 64, "%%%", "AAAA")


def test_build_message_rejects_bad_hash():
    with pytest.raises(UpdateSignatureError):
        build_message("1.0.1", "not-a-hash")


# ---- denetim -------------------------------------------------------------------------
def test_newer_release_is_offered_and_older_ignored():
    api = FakeApi([row("0.15.0"), row("0.16.0", release_notes="Yeni"), row("0.14.0")])
    offer = AppUpdateService(api, public_key_b64=None).check("0.15.0")
    assert offer is not None and offer.version == "0.16.0" and offer.notes == "Yeni"
    assert api.calls[0]["token"] is None


def test_highest_version_wins_and_bad_versions_are_skipped():
    api = FakeApi([row("0.16.0"), row("0.17.0"), row("bozuk")])
    assert AppUpdateService(api, public_key_b64=None).check("0.15.0").version == "0.17.0"


def test_no_update_when_current_is_latest():
    api = FakeApi([row("0.15.0")])
    assert AppUpdateService(api, public_key_b64=None).check("0.15.0") is None


def test_mandatory_by_flag_or_by_minimum_version():
    api = FakeApi([row("0.16.0", is_mandatory=True)])
    assert AppUpdateService(api, public_key_b64=None).check("0.15.0").mandatory is True
    api = FakeApi([row("0.16.0", minimum_version="0.15.5")])
    assert AppUpdateService(api, public_key_b64=None).check("0.15.0").mandatory is True
    api = FakeApi([row("0.16.0", minimum_version="0.15.0")])
    assert AppUpdateService(api, public_key_b64=None).check("0.15.0").mandatory is False


# ---- indirme -------------------------------------------------------------------------
def make_offer(private, *, payload: bytes = PAYLOAD, url: str = URL, version: str = "0.16.0",
               sha: str | None = None, signature: str | None = None) -> UpdateOffer:
    digest = sha or hashlib.sha256(payload).hexdigest()
    return UpdateOffer(version=version, notes="", url=url, sha256=digest,
                       signature=signature or sign(private, version, digest), mandatory=False)


def make_service(tmp_path, public, payload: bytes = PAYLOAD, status: int = 200, launcher=None):
    http = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(status, content=payload)))
    return AppUpdateService(FakeApi([]), public_key_b64=public, download_dir=tmp_path,
                            http=http, launcher=launcher)


def test_valid_download_is_saved_under_version_name(tmp_path):
    private, public = keypair()
    service = make_service(tmp_path, public)
    path = service.download(make_offer(private))
    assert path == tmp_path / "DeutschMaster-0.16.0-Setup.exe"
    assert path.read_bytes() == PAYLOAD
    assert not list(tmp_path.glob("*.part"))


def test_hash_mismatch_saves_nothing(tmp_path):
    private, public = keypair()
    service = make_service(tmp_path, public)
    with pytest.raises(AppUpdateError, match="bütünlük"):
        service.download(make_offer(private, sha="0" * 64, signature="AAAA"))
    assert not any(tmp_path.iterdir())


def test_bad_signature_saves_nothing(tmp_path):
    private, public = keypair()
    _, other_public = keypair()
    service = make_service(tmp_path, other_public)
    with pytest.raises(AppUpdateError, match="doğrulanamadı"):
        service.download(make_offer(private))
    assert not any(tmp_path.iterdir())


def test_missing_public_key_blocks_download_entirely(tmp_path):
    private, _ = keypair()
    service = make_service(tmp_path, None)
    with pytest.raises(AppUpdateError, match="yapılandırılmamış"):
        service.download(make_offer(private))
    assert not any(tmp_path.iterdir())


def test_non_https_url_is_refused_before_any_request(tmp_path):
    private, public = keypair()
    http = httpx.Client(transport=httpx.MockTransport(
        lambda r: pytest.fail("https olmayan adrese istek gönderilmemeli")))
    service = AppUpdateService(FakeApi([]), public_key_b64=public,
                               download_dir=tmp_path, http=http)
    with pytest.raises(AppUpdateError, match="https"):
        service.download(make_offer(private, url="http://example.test/a.exe"))


def test_server_error_is_reported(tmp_path):
    private, public = keypair()
    service = make_service(tmp_path, public, status=503)
    with pytest.raises(AppUpdateError, match="503"):
        service.download(make_offer(private))


def test_oversized_download_is_refused(tmp_path, monkeypatch):
    private, public = keypair()
    monkeypatch.setattr(us, "MAX_INSTALLER_BYTES", 10)
    service = make_service(tmp_path, public)
    with pytest.raises(AppUpdateError, match="büyük"):
        service.download(make_offer(private))
    assert not any(tmp_path.iterdir())


# ---- kurulum -------------------------------------------------------------------------
def test_install_starts_installer_silently(tmp_path):
    launched = []
    installer = tmp_path / "setup.exe"
    installer.write_bytes(PAYLOAD)
    service = make_service(tmp_path, None, launcher=launched.append)
    service.install(installer)
    assert launched == [[str(installer), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]]


def test_install_refuses_missing_file(tmp_path):
    service = make_service(tmp_path, None, launcher=lambda argv: pytest.fail("başlatılmamalı"))
    with pytest.raises(AppUpdateError, match="bulunamadı"):
        service.install(tmp_path / "yok.exe")
