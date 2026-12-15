"""Henüz geliştirilmemiş bölümler için açık durum sayfası.

Bu sayfa sahte içerik göstermez; bölümün hangi aşamada etkinleşeceğini söyler.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ui.navigation import NavItem
from ui.widgets import Card, make_label


class PendingPage(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, item: NavItem, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        layout.addWidget(make_label(item.label, "PageTitle"))

        card = Card("Durum")
        stage = item.stage if item.stage is not None else 0
        card.add(
            make_label(
                f"Bu bölüm Aşama {stage}'de etkinleşecek.",
                "CardValue",
                wrap=True,
            )
        )
        card.add(
            make_label(
                "Bu bölüm henüz gerçek bir işleve sahip değil. Eğitim içeriği ve "
                "veri bağlantısı tamamlanana kadar sahte içerik gösterilmez.",
                "CardSub",
                wrap=True,
            )
        )
        card.add_stretch()
        layout.addWidget(card)

        back = QPushButton("Ana Sayfa'ya dön")
        back.setObjectName("Primary")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.setFixedWidth(200)
        back.clicked.connect(lambda: self.navigate_requested.emit("home"))
        layout.addWidget(back, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
