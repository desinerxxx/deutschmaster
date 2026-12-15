"""Güncellemeler sayfası: uygulama (EXE) ve içerik güncellemeleri tek yerde."""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from core.version import read_version
from ui.settings.app_update_card import AppUpdateCard
from ui.settings.content_update_card import ContentUpdateCard
from ui.widgets import make_label


class UpdatesPage(QWidget):
    def __init__(self, content_updates=None, app_updates=None, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)
        layout.addWidget(make_label("Güncellemeler", "PageTitle"))
        layout.addWidget(make_label(f"Kurulu uygulama sürümü: {read_version()}", "CardSub"))
        layout.addWidget(AppUpdateCard(app_updates))
        layout.addWidget(ContentUpdateCard(content_updates))
        layout.addStretch(1)
