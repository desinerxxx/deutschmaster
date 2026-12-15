"""Ayarlar'daki uygulama güncelleme kartı: hizmet yokken ve varken doğru durumu gösterir."""

from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_card_without_service_is_disabled(qapp):
    from ui.settings.app_update_card import UNAVAILABLE, AppUpdateCard

    card = AppUpdateCard(None)
    assert UNAVAILABLE in card._status.text()
    assert not card._check_btn.isEnabled()
    assert not card._install_btn.isEnabled()
    card.close()


def test_install_stays_disabled_until_an_offer_exists(qapp):
    from ui.settings.app_update_card import AppUpdateCard

    class Service:
        def check(self, current):
            return None

    card = AppUpdateCard(Service())
    assert card._check_btn.isEnabled()
    assert not card._install_btn.isEnabled()
    card.close()
