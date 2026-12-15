"""Aşama 14 testleri: içerik sürümleri, paket doğrulama, güvenli açma ve kurulum."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile

import httpx
import pytest
from sqlalchemy import func, select

from config.settings import RESOURCE_ROOT
from core.content_paths import VERSION_FILE, parse_semver, resolve_level_dir
from core.content_updates import (
    ContentUpdateError,
    ContentUpdateService,
    UpdateInfo,
    safe_extract,
    verify_sha256,
)
from database.models.tables import Lesson
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory

BUNDLED_A1 = RESOURCE_ROOT / "content" / "A1"
PACKAGE_FILES = ["lessons.json", "grammar.json", "vocabulary.json", "exams.json"]
URL = "https://example.test/packages/A1-1.1.0.zip"


# ---- yardımcılar ----------------------------------------------------------------------
def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def bundled_payload(version: str = "1.1.0") -> dict[str, bytes]:
    files = {name: (BUNDLED_A1 / name).read_bytes() for name in PACKAGE_FILES}
    files[VERSION_FILE] = (version + "\n").encode("utf-8")
    return files


class FakeAccount:
    def __init__(self, signed_in: bool = True) -> None:
        self.is_signed_in = signed_in
        self.tokens_requested = 0

    def access_token(self) -> str:
        self.tokens_requested += 1
        return "tok-user"


class FakeApi:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.calls: list[dict] = []

    def table(self, method, table, *, token=None, params=None, body=None, return_representation=False):
        self.calls.append({"method": method, "table": table, "token": token, "params": params})
        return list(self.rows)


@pytest.fixture
def factory(tmp_path):
    engine = create_db_engine(tmp_path / "content.db")
    initialize_schema(engine)
    yield make_session_factory(engine)
    engine.dispose()


def lesson_count(factory) -> int:
    with factory() as session:
        return session.scalar(select(func.count()).select_from(Lesson))


# ---- sürüm çözümü ----------------------------------------------------------------------
def test_parse_semver_accepts_only_three_numeric_parts():
    assert parse_semver("1.2.3\n") == (1, 2, 3)
    assert parse_semver("1.2") is None
    assert parse_semver("1.x.0") is None
    assert parse_semver("") is None


def test_bundled_content_has_version_files_for_all_levels():
    for level in ("A1", "A2", "B1"):
        assert parse_semver((RESOURCE_ROOT / "content" / level / VERSION_FILE).read_text("utf-8")) == (1, 0, 0)


def test_no_download_uses_bundled_content(tmp_path):
    assert resolve_level_dir("A1", tmp_path) == BUNDLED_A1


def test_newer_download_wins_over_bundled(tmp_path):
    target = tmp_path / "A1"
    target.mkdir()
    (target / VERSION_FILE).write_text("1.1.0", encoding="utf-8")
    (target / "lessons.json").write_text("{}", encoding="utf-8")
    assert resolve_level_dir("A1", tmp_path) == target


def test_older_or_equal_download_is_ignored(tmp_path):
    target = tmp_path / "A1"
    target.mkdir()
    (target / "lessons.json").write_text("{}", encoding="utf-8")
    for version in ("0.9.0", "1.0.0"):
        (target / VERSION_FILE).write_text(version, encoding="utf-8")
        assert resolve_level_dir("A1", tmp_path) == BUNDLED_A1


def test_download_without_lessons_is_ignored(tmp_path):
    target = tmp_path / "A1"
    target.mkdir()
    (target / VERSION_FILE).write_text("2.0.0", encoding="utf-8")
    assert resolve_level_dir("A1", tmp_path) == BUNDLED_A1


# ---- bütünlük ve güvenli açma ---------------------------------------------------------
def test_sha256_mismatch_is_rejected():
    data = b"paket"
    verify_sha256(data, hashlib.sha256(data).hexdigest())
    with pytest.raises(ContentUpdateError, match="SHA-256"):
        verify_sha256(data, "0" * 64)


def test_valid_package_extracts_allowed_files(tmp_path):
    safe_extract(make_zip(bundled_payload()), tmp_path / "out")
    assert (tmp_path / "out" / VERSION_FILE).read_text(encoding="utf-8").strip() == "1.1.0"
    assert (tmp_path / "out" / "lessons.json").is_file()


@pytest.mark.parametrize("name", ["../evil.json", "sub/lessons.json", "..\\evil.json"])
def test_path_traversal_members_are_rejected(tmp_path, name):
    files = bundled_payload()
    files[name] = b"{}"
    with pytest.raises(ContentUpdateError, match="geçersiz|beklenmeyen"):
        safe_extract(make_zip(files), tmp_path / "out")
    assert not (tmp_path / "evil.json").exists()


def test_unexpected_file_name_is_rejected(tmp_path):
    files = bundled_payload()
    files["run.py"] = b"print(1)"
    with pytest.raises(ContentUpdateError, match="beklenmeyen"):
        safe_extract(make_zip(files), tmp_path / "out")


def test_missing_required_file_is_rejected(tmp_path):
    files = bundled_payload()
    del files["grammar.json"]
    with pytest.raises(ContentUpdateError, match="eksik"):
        safe_extract(make_zip(files), tmp_path / "out")


def test_broken_archive_is_rejected(tmp_path):
    with pytest.raises(ContentUpdateError, match="bozuk"):
        safe_extract(b"bu bir zip degil", tmp_path / "out")


# ---- denetim ---------------------------------------------------------------------------
def test_check_requires_sign_in_and_makes_no_request(tmp_path, factory):
    api = FakeApi([])
    service = ContentUpdateService(api, FakeAccount(signed_in=False), factory, root=tmp_path)
    with pytest.raises(ContentUpdateError, match="giriş"):
        service.check(["A1"])
    assert api.calls == []


def test_check_sends_user_token_and_reports_only_newer(tmp_path, factory):
    api = FakeApi([
        {"package_kind": "A1", "content_version": "1.0.0", "release_notes": "",
         "package_url": URL, "sha256": "a" * 64},
        {"package_kind": "A1", "content_version": "1.2.0", "release_notes": "Yeni dersler",
         "package_url": URL, "sha256": "b" * 64},
        {"package_kind": "A1", "content_version": "bozuk", "release_notes": "",
         "package_url": URL, "sha256": "c" * 64},
    ])
    account = FakeAccount()
    updates = ContentUpdateService(api, account, factory, root=tmp_path).check(["A1"])
    assert api.calls[0]["token"] == "tok-user"
    assert api.calls[0]["params"]["package_kind"] == "eq.A1"
    assert len(updates) == 1 and updates[0].version_text == "1.2.0"
    assert updates[0].notes == "Yeni dersler"


def test_check_is_empty_when_already_current(tmp_path, factory):
    api = FakeApi([{"package_kind": "A1", "content_version": "1.0.0", "release_notes": "",
                    "package_url": URL, "sha256": "a" * 64}])
    assert ContentUpdateService(api, FakeAccount(), factory, root=tmp_path).check(["A1"]) == []


# ---- kurulum ---------------------------------------------------------------------------
def make_service(factory, root, handler, api=None) -> ContentUpdateService:
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return ContentUpdateService(api or FakeApi([]), FakeAccount(), factory, root=root, http=http)


def update_info(data: bytes, *, url: str = URL, sha: str | None = None) -> UpdateInfo:
    return UpdateInfo(level="A1", version=(1, 1, 0), version_text="1.1.0", notes="",
                      url=url, sha256=sha or hashlib.sha256(data).hexdigest(), current=(1, 0, 0))


def test_valid_package_is_imported_and_replaces_current(tmp_path, factory):
    data = make_zip(bundled_payload())
    service = make_service(factory, tmp_path, lambda r: httpx.Response(200, content=data))
    result = service.install(update_info(data))
    assert result.lessons == 12
    assert lesson_count(factory) == 12
    installed = tmp_path / "A1"
    assert resolve_level_dir("A1", tmp_path) == installed
    assert not (tmp_path / ".staging").exists() or not any((tmp_path / ".staging").iterdir())


def test_hash_mismatch_writes_nothing(tmp_path, factory):
    data = make_zip(bundled_payload())
    service = make_service(factory, tmp_path, lambda r: httpx.Response(200, content=data))
    with pytest.raises(ContentUpdateError, match="SHA-256"):
        service.install(update_info(data, sha="0" * 64))
    assert lesson_count(factory) == 0
    assert not (tmp_path / "A1").exists()


def test_non_https_url_is_refused_before_download(tmp_path, factory):
    def handler(request):
        raise AssertionError("https olmayan adrese istek gönderilmemeli")

    service = make_service(factory, tmp_path, handler)
    with pytest.raises(ContentUpdateError, match="https"):
        service.install(update_info(b"x", url="http://example.test/a.zip"))


def test_invalid_content_is_rejected_and_database_untouched(tmp_path, factory):
    files = bundled_payload()
    broken = json.loads(files["lessons.json"].decode("utf-8"))
    broken["lessons"][0]["title"] = ""  # zorunlu alan boş
    files["lessons.json"] = json.dumps(broken, ensure_ascii=False).encode("utf-8")
    data = make_zip(files)
    service = make_service(factory, tmp_path, lambda r: httpx.Response(200, content=data))
    with pytest.raises(ContentUpdateError, match="doğrulanamadı"):
        service.install(update_info(data))
    assert lesson_count(factory) == 0
    assert not (tmp_path / "A1").exists()


def test_version_in_package_must_match_announced_version(tmp_path, factory):
    data = make_zip(bundled_payload(version="1.0.5"))
    service = make_service(factory, tmp_path, lambda r: httpx.Response(200, content=data))
    with pytest.raises(ContentUpdateError, match="sürümü"):
        service.install(update_info(data))
    assert lesson_count(factory) == 0


def test_http_error_from_server_is_reported(tmp_path, factory):
    service = make_service(factory, tmp_path, lambda r: httpx.Response(503))
    with pytest.raises(ContentUpdateError, match="503"):
        service.install(update_info(b"x"))
