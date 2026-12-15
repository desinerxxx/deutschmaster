"""Ayarlar sayfası: tema, günlük hedef, yedekleme/geri yükleme ve uygulama bilgisi."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.settings import THEME_DARK, THEME_LIGHT
from core.paths import get_user_data_dir
from core.version import read_version
from database.sqlite.repository import GOAL_MAX, GOAL_MIN
from ui.settings.app_update_card import AppUpdateCard
from ui.settings.content_update_card import ContentUpdateCard
from ui.theme import Palette
from ui.widgets import Card, make_label


class SettingsPage(QWidget):
    theme_changed = Signal(str)
    daily_goal_changed = Signal(int)
    backup_requested = Signal()
    restore_file_selected = Signal(str)

    def __init__(self, theme: str, daily_goal: int = 20, parent: QWidget | None = None,
                 content_updates=None, app_updates=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)
        layout.addWidget(make_label("Ayarlar", "PageTitle"))

        # Görünüm
        appearance = Card("Görünüm")
        self._dark = QRadioButton("Koyu tema")
        self._light = QRadioButton("Açık tema")
        self._group = QButtonGroup(self)
        self._group.addButton(self._dark)
        self._group.addButton(self._light)
        self._dark.toggled.connect(lambda checked: checked and self.theme_changed.emit(THEME_DARK))
        self._light.toggled.connect(lambda checked: checked and self.theme_changed.emit(THEME_LIGHT))
        appearance.add(self._dark)
        appearance.add(self._light)
        layout.addWidget(appearance)

        # Çalışma hedefi
        goal_card = Card("Çalışma hedefi")
        row = QHBoxLayout()
        row.addWidget(make_label("Günlük hedef (dakika)", "CardSub"))
        self._goal = QSpinBox()
        self._goal.setRange(GOAL_MIN, GOAL_MAX)
        self._goal.setSingleStep(5)
        self._goal.setValue(daily_goal)
        self._goal.valueChanged.connect(self.daily_goal_changed.emit)
        row.addStretch(1)
        row.addWidget(self._goal)
        goal_card.add(row)
        layout.addWidget(goal_card)

        # Yedekleme
        backup_card = Card("Veri yedekleme")
        buttons = QHBoxLayout()
        self._backup_btn = QPushButton("Yedek oluştur")
        self._backup_btn.setObjectName("Primary")
        self._backup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._backup_btn.clicked.connect(self.backup_requested.emit)
        self._restore_btn = QPushButton("Yedekten geri yükle…")
        self._restore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._restore_btn.clicked.connect(self._choose_restore_file)
        buttons.addWidget(self._backup_btn)
        buttons.addWidget(self._restore_btn)
        buttons.addStretch(1)
        backup_card.add(buttons)
        self._status = make_label("", "CardSub")
        backup_card.add(self._status)
        backup_card.add(make_label(
            "Geri yükleme, bir sonraki açılışta uygulanır. Mevcut veriler önce ayrı bir "
            "güvenlik yedeğine alınır.",
            "CardSub",
        ))
        layout.addWidget(backup_card)
        layout.addWidget(ContentUpdateCard(content_updates))
        layout.addWidget(AppUpdateCard(app_updates))

        # Uygulama bilgisi
        about = Card("Uygulama bilgisi")
        about.add(make_label(f"Sürüm: {read_version()}", "CardSub"))
        about.add(make_label(f"Veri klasörü: {get_user_data_dir()}", "CardSub"))
        layout.addWidget(about)

        layout.addStretch(1)
        self.set_theme(theme)

    # ---- tema ----------------------------------------------------------
    def set_theme(self, theme: str) -> None:
        """Seçimi günceller; sinyal yaymaz (döngüye girmemek için)."""
        self._dark.blockSignals(True)
        self._light.blockSignals(True)
        self._dark.setChecked(theme != THEME_LIGHT)
        self._light.setChecked(theme == THEME_LIGHT)
        self._dark.blockSignals(False)
        self._light.blockSignals(False)

    def apply_palette(self, palette: Palette) -> None:
        self.set_theme(palette.name)

    # ---- hedef ---------------------------------------------------------
    def set_daily_goal(self, minutes: int) -> None:
        self._goal.blockSignals(True)
        self._goal.setValue(minutes)
        self._goal.blockSignals(False)

    # ---- yedekleme -----------------------------------------------------
    def set_status(self, text: str) -> None:
        self._status.setText(text)

    def _choose_restore_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Yedek dosyasını seçin", "", "DeutschMaster yedeği (*.db);;Tüm dosyalar (*)"
        )
        if path:
            self.restore_file_selected.emit(str(Path(path)))
