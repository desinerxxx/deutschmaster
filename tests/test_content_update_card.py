"""Ayarlar'daki içerik güncelleme kartı: hizmet yokken ve varken doğru durumu gösterir."""

from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    yield QApplication.instance() or QApplication([])


def test_card_without_service_explains_and_disables_actions(qapp):
    from ui.settings.content_update_card import UNAVAILABLE, ContentUpdateCard

    card = ContentUpdateCard(None)
    assert UNAVAILABLE in card._status.text()
    assert not card._check_btn.isEnabled()
    assert not card._install_btn.isEnabled()
    card.close()


def test_install_stays_disabled_until_updates_are_found(qapp):
    from ui.settings.content_update_card import ContentUpdateCard

    class Service:
        def check(self, levels=None):
            return []

    card = ContentUpdateCard(Service())
    assert card._check_btn.isEnabled()
    assert not card._install_btn.isEnabled()
    card.close()
