"""Zorunlu güncelleme kapısı: hangi durumda kilit uygulanır, hangisinde uygulama açık kalır."""

from __future__ import annotations

import os

import pytest

from ui.updates.mandatory_gate import check_mandatory_update
from updater.update_service import UpdateOffer


def offer(mandatory: bool) -> UpdateOffer:
    return UpdateOffer(version="0.19.0", notes="Kritik düzeltme", url="https://example.test/a.exe",
                       sha256="a" * 64, signature="x" * 40, mandatory=mandatory)


class Service:
    def __init__(self, result=None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.calls: list[str] = []

    def check(self, current: str):
        self.calls.append(current)
        if self.error is not None:
            raise self.error
        return self.result


def sync_runner(fn, on_success, on_error):
    try:
        result = fn()
    except Exception as exc:  # noqa: BLE001 - arka plan görevinin hatası burada hata yoluna döner
        on_error(str(exc))
    else:
        on_success(result)


def test_mandatory_release_blocks_via_callback():
    seen: list[UpdateOffer] = []
    service = Service(result=offer(mandatory=True))
    check_mandatory_update(service, "0.18.0", seen.append, runner=sync_runner)
    assert service.calls == ["0.18.0"]
    assert [o.version for o in seen] == ["0.19.0"]


def test_optional_release_does_not_block():
    seen: list[UpdateOffer] = []
    check_mandatory_update(Service(result=offer(mandatory=False)), "0.18.0", seen.append,
                           runner=sync_runner)
    assert seen == []


def test_no_release_does_not_block():
    seen: list[UpdateOffer] = []
    check_mandatory_update(Service(result=None), "0.18.0", seen.append, runner=sync_runner)
    assert seen == []


def test_network_failure_keeps_app_open_offline():
    seen: list[UpdateOffer] = []
    service = Service(error=RuntimeError("ağ yok"))
    check_mandatory_update(service, "0.18.0", seen.append, runner=sync_runner)  # istisna dışarı çıkmaz
    assert seen == []


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_presenting_locks_window_and_offers_two_choices(qapp, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

    from ui.updates.mandatory_gate import present_mandatory_update

    quit_calls: list[bool] = []
    monkeypatch.setattr(QApplication, "quit", lambda self=None: quit_calls.append(True))
    window = QWidget()
    box = present_mandatory_update(window, Service(), offer(mandatory=True))
    try:
        assert window.isEnabled() is False
        texts = [button.text() for button in box.buttons()]
        assert "Şimdi güncelle" in texts and "Kapat" in texts
        assert box.isVisible() is True  # diyalog açık ve görünür
        assert isinstance(box, QMessageBox)
        box.close()
        assert quit_calls, "diyalog kapanınca uygulama kapanmalı"
    finally:
        window.close()
