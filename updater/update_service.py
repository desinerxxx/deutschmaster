"""Uygulama (EXE) güncellemesi: sunucu sürümünü denetler, kurulum dosyasını indirir, doğrular.

Sıra ve güvenlik kuralları:
  1. Denetim: app_versions tablosundan mevcut sürümden daha yeni en iyi kayıt seçilir.
     Sürüm düşürme (downgrade) asla önerilmez.
  2. İndirme: adres https olmalı; boyut sınırı aşılırsa durulur.
  3. Bütünlük: indirilen baytların SHA-256'sı sunucudaki değerle eşleşmeli.
  4. İmza: "<sürüm>|<sha256>" mesajı, açık anahtarla Ed25519 imzası ile doğrulanmalı.
     Açık anahtar yoksa güncelleme kurulmaz.
  5. Yalnızca 1–4 geçtiyse dosya kullanıcı klasörüne yazılır ve kurulum başlatılabilir.
Herhangi bir adım başarısızsa dosya yazılmaz.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from config.update_keys import UPDATE_PUBLIC_KEY_B64
from core.paths import get_user_data_dir
from core.update_signature import UpdateSignatureError, verify_update_signature
from core.version import parse_version

MAX_INSTALLER_BYTES = 300 * 1024 * 1024
DOWNLOAD_TIMEOUT_SECONDS = 60.0
INSTALLER_SILENT_ARGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
SHA256_LENGTH = 64


class AppUpdateError(Exception):
    """Güncelleme yapılamadı. Mesaj kullanıcıya gösterilebilir."""


@dataclass(frozen=True)
class UpdateOffer:
    version: str
    notes: str
    url: str
    sha256: str
    signature: str
    mandatory: bool


def _is_https(url: str) -> bool:
    return urlsplit(url).scheme == "https" and bool(urlsplit(url).netloc)


class AppUpdateService:
    def __init__(self, api: Any, *, public_key_b64: str | None = UPDATE_PUBLIC_KEY_B64,
                 download_dir: Path | None = None, http: httpx.Client | None = None,
                 launcher: Callable[[list[str]], None] | None = None) -> None:
        self._api = api
        self._public_key = public_key_b64
        self._download_dir = download_dir or (get_user_data_dir() / "updates")
        self._http = http or httpx.Client(timeout=DOWNLOAD_TIMEOUT_SECONDS, follow_redirects=False)
        self._launcher = launcher or _start_process

    # ---- denetim --------------------------------------------------------------------
    def check(self, current_version: str) -> UpdateOffer | None:
        """Mevcut sürümden daha yeni en iyi kaydı döndürür; yoksa None."""
        current = parse_version(current_version)
        rows = self._api.table(
            "GET", "app_versions", token=None,
            params={
                "select": "version,minimum_version,release_notes,download_url,sha256,signature,is_mandatory",
            },
        )
        best: tuple[tuple[int, int, int], dict] | None = None
        for row in rows:
            try:
                version = parse_version(str(row.get("version", "")))
            except ValueError:
                continue
            if version > current and (best is None or version > best[0]):
                best = (version, row)
        if best is None:
            return None
        version, row = best
        minimum = _safe_version(row.get("minimum_version"))
        mandatory = bool(row.get("is_mandatory")) or (minimum is not None and current < minimum)
        return UpdateOffer(
            version=str(row["version"]).strip().removeprefix("v"),
            notes=str(row.get("release_notes", "")),
            url=str(row.get("download_url", "")),
            sha256=str(row.get("sha256", "")).lower(),
            signature=str(row.get("signature", "")),
            mandatory=mandatory,
        )

    # ---- indirme ve doğrulama ---------------------------------------------------------
    def download(self, offer: UpdateOffer) -> Path:
        if not _is_https(offer.url):
            raise AppUpdateError("Kurulum adresi https olmalı.")
        if len(offer.sha256) != SHA256_LENGTH:
            raise AppUpdateError("Sunucudaki SHA-256 değeri geçersiz.")
        if self._public_key is None:
            raise AppUpdateError("Güncelleme imza anahtarı yapılandırılmamış; güncelleme kurulmadı.")

        data = self._fetch(offer.url)
        actual = hashlib.sha256(data).hexdigest()
        if actual != offer.sha256:
            raise AppUpdateError("İndirilen kurulum dosyası bütünlük denetimini geçemedi.")
        try:
            verify_update_signature(offer.version, offer.sha256, offer.signature, self._public_key)
        except UpdateSignatureError as exc:
            raise AppUpdateError(str(exc)) from exc

        self._download_dir.mkdir(parents=True, exist_ok=True)
        target = self._download_dir / f"DeutschMaster-{offer.version}-Setup.exe"
        _write_atomic(target, data)
        return target

    def _fetch(self, url: str) -> bytes:
        try:
            with self._http.stream("GET", url) as response:
                if response.status_code >= 400:
                    raise AppUpdateError(f"Kurulum dosyası indirilemedi (HTTP {response.status_code}).")
                chunks: list[bytes] = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > MAX_INSTALLER_BYTES:
                        raise AppUpdateError("Kurulum dosyası beklenenden büyük.")
                    chunks.append(chunk)
                return b"".join(chunks)
        except httpx.HTTPError as exc:
            raise AppUpdateError("Kurulum dosyası indirilemedi. İnternet bağlantınızı kontrol edin.") from exc

    # ---- kurulum ---------------------------------------------------------------------
    def install(self, installer: Path) -> None:
        """Doğrulanmış kurulum dosyasını sessiz modda başlatır. Çağıran uygulamayı kapatmalıdır."""
        if not installer.is_file():
            raise AppUpdateError("Kurulum dosyası bulunamadı.")
        self._launcher([str(installer), *INSTALLER_SILENT_ARGS])

    def close(self) -> None:
        self._http.close()


def _safe_version(text: Any) -> tuple[int, int, int] | None:
    try:
        return parse_version(str(text))
    except ValueError:
        return None


def _write_atomic(target: Path, data: bytes) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), suffix=".part")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, target)
    except OSError as exc:
        Path(tmp_name).unlink(missing_ok=True)
        raise AppUpdateError("Kurulum dosyası kaydedilemedi.") from exc


def _start_process(argv: list[str]) -> None:
    subprocess.Popen(argv, close_fds=True)  # noqa: S603 - argv doğrulanmış dosya yolu
