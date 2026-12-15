"""İçerik güncellemesi: sunucudaki sürümleri denetler, paketi indirir, doğrular ve içe aktarır.

Güvenlik kuralları (sırayla uygulanır; herhangi biri başarısızsa hiçbir şey yazılmaz):
  1. Paket adresi https olmalı.
  2. İndirilen bayt dizisinin SHA-256'sı sunucudaki değerle eşleşmeli.
  3. Zip yalnızca bilinen dosya adlarını içerebilir; yol bileşeni, dizin, tekrar ve aşırı
     boyut reddedilir (zip slip ve zip bombası korunması).
  4. Paketteki CONTENT_VERSION sunucu bildirimiyle aynı olmalı.
  5. İçerik doğrulayıcısından geçmeli (içe aktarıcı tek işlemde yazar; hata olursa geri alır).
Yalnızca bu adımların hepsi geçtikten sonra indirilen klasör yerini alır.

Not: SHA-256 bilgisi aynı sunucudan gelir. Bu, depolama dosyasının değiştirilmediğini
doğrular; sunucunun kendisi ele geçirilirse korunmaz. Uygulama güncellemeleri için dijital
imza Aşama 16'da eklenecek.
"""

from __future__ import annotations

import hashlib
import io
import shutil
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx
from sqlalchemy.orm import Session, sessionmaker

from config.settings import LEVELS
from core.content_paths import (
    VERSION_FILE,
    current_version,
    downloaded_dir,
    parse_semver,
    read_version,
)
from core.paths import get_content_cache_dir
from database.sqlite.content_importer import ContentError, ImportResult, import_package, load_package

ALLOWED_FILES = frozenset({
    "lessons.json", "grammar.json", "vocabulary.json", "exams.json", "practice.json", VERSION_FILE,
})
REQUIRED_FILES = frozenset({"lessons.json", "grammar.json", VERSION_FILE})
MAX_ARCHIVE_BYTES = 10 * 1024 * 1024
MAX_MEMBER_BYTES = 2 * 1024 * 1024
DOWNLOAD_TIMEOUT_SECONDS = 30.0
STAGING_DIR = ".staging"


class ContentUpdateError(Exception):
    """Güncelleme yapılamadı. Mesaj kullanıcıya gösterilebilir."""


@dataclass(frozen=True)
class UpdateInfo:
    level: str
    version: tuple[int, int, int]
    version_text: str
    notes: str
    url: str
    sha256: str
    current: tuple[int, int, int] | None


class _Api(Protocol):
    def table(self, method: str, table: str, *, token: str | None = None,
              params: dict[str, str] | None = None, body: Any = None,
              return_representation: bool = False) -> Any: ...


def verify_sha256(data: bytes, expected: str) -> None:
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected.lower():
        raise ContentUpdateError("İndirilen paket bütünlük denetimini geçemedi (SHA-256 eşleşmedi).")


def safe_extract(data: bytes, dest: Path) -> None:
    """Zip'i yalnızca izin verilen düz dosyalar olarak dest içine açar."""
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ContentUpdateError("İçerik paketi çok büyük.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ContentUpdateError("İçerik paketi bozuk (zip açılamadı).") from exc
    seen: set[str] = set()
    dest.mkdir(parents=True, exist_ok=True)
    with archive:
        for info in archive.infolist():
            name = info.filename
            if info.is_dir():
                raise ContentUpdateError("Paket dizin içeremez.")
            if "/" in name or "\\" in name or name in ("", ".", ".."):
                raise ContentUpdateError(f"Paketteki dosya yolu geçersiz: {name}")
            if name not in ALLOWED_FILES:
                raise ContentUpdateError(f"Pakette beklenmeyen dosya var: {name}")
            if name in seen:
                raise ContentUpdateError(f"Pakette aynı dosya birden fazla kez var: {name}")
            if info.file_size > MAX_MEMBER_BYTES:
                raise ContentUpdateError(f"Paketteki dosya çok büyük: {name}")
            payload = archive.read(info)
            if len(payload) > MAX_MEMBER_BYTES:
                raise ContentUpdateError(f"Paketteki dosya çok büyük: {name}")
            (dest / name).write_bytes(payload)
            seen.add(name)
    missing = REQUIRED_FILES - seen
    if missing:
        raise ContentUpdateError(f"Pakette zorunlu dosyalar eksik: {', '.join(sorted(missing))}")


class ContentUpdateService:
    """İçerik sürümlerini denetler ve yükler. content_versions yalnızca oturum açmış
    kullanıcılara okunabilir (anonim rol iptal), bu yüzden denetim oturum belirteciyle yapılır."""

    def __init__(self, api: _Api, account: Any, session_factory: sessionmaker[Session],
                 root: Path | None = None, http: httpx.Client | None = None) -> None:
        self._api = api
        self._account = account
        self._factory = session_factory
        self._root = root
        self._http = http or httpx.Client(timeout=DOWNLOAD_TIMEOUT_SECONDS)

    # ---- denetim ----------------------------------------------------------------
    def check(self, levels: Iterable[str] = LEVELS) -> list[UpdateInfo]:
        """Sunucudaki en yeni sürümü her seviye için okur; yalnızca daha yeniler döner."""
        if not self._account.is_signed_in:
            raise ContentUpdateError("İçerik güncellemelerini denetlemek için giriş yapın.")
        token = self._account.access_token()
        updates: list[UpdateInfo] = []
        for level in levels:
            rows = self._api.table(
                "GET", "content_versions", token=token,
                params={
                    "select": "package_kind,content_version,release_notes,package_url,sha256",
                    "package_kind": f"eq.{level}",
                },
            )
            candidates = []
            for row in rows:
                version = parse_semver(str(row.get("content_version", "")))
                if version is not None:
                    candidates.append((version, row))
            if not candidates:
                continue
            version, row = max(candidates, key=lambda c: c[0])
            current = current_version(level, self._root)
            if current is None or version > current:
                updates.append(UpdateInfo(
                    level=level,
                    version=version,
                    version_text=str(row["content_version"]),
                    notes=str(row.get("release_notes", "")),
                    url=str(row["package_url"]),
                    sha256=str(row["sha256"]).lower(),
                    current=current,
                ))
        return updates

    # ---- kurulum -----------------------------------------------------------------
    def install(self, info: UpdateInfo) -> ImportResult:
        if not info.url.startswith("https://"):
            raise ContentUpdateError("Paket adresi https olmalı.")
        current = current_version(info.level, self._root)
        if current is not None and info.version <= current:
            raise ContentUpdateError("Bu sürüm zaten yüklü.")

        data = self._download(info.url)
        verify_sha256(data, info.sha256)

        root = self._root or get_content_cache_dir()
        staging = root / STAGING_DIR / f"{info.level}-{info.version_text}"
        if staging.exists():
            shutil.rmtree(staging)
        try:
            safe_extract(data, staging)
            if read_version(staging) != info.version:
                raise ContentUpdateError("Paketin sürümü sunucu bildirimiyle eşleşmiyor.")
            try:
                load_package(staging)
                result = import_package(self._factory, staging)
            except ContentError as exc:
                raise ContentUpdateError(f"İçerik doğrulanamadı: {exc}") from exc
            target = downloaded_dir(info.level, root)
            if target.exists():
                shutil.rmtree(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(staging), str(target))
            return result
        finally:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)

    def _download(self, url: str) -> bytes:
        try:
            response = self._http.get(url)
        except httpx.HTTPError as exc:
            raise ContentUpdateError("İçerik paketi indirilemedi. İnternet bağlantınızı kontrol edin.") from exc
        if response.status_code >= 400:
            raise ContentUpdateError(f"İçerik paketi indirilemedi (HTTP {response.status_code}).")
        if len(response.content) > MAX_ARCHIVE_BYTES:
            raise ContentUpdateError("İçerik paketi çok büyük.")
        return response.content

    def close(self) -> None:
        self._http.close()
