"""Ayarlar'da uygulama güncelleme kartı: denetle, indir ve doğrula, sonra kur.

Ağ ve dosya işlemleri arka planda çalışır. Kurulum başlatıldığında uygulama kapanır.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QWidget

from core.version import read_version
from ui.background import run_in_background
from ui.widgets import Card, make_label
from updater.update_service import AppUpdateService, UpdateOffer

UNAVAILABLE = "Uygulama güncellemesi kullanılamıyor: Supabase bağlantı bilgileri tanımlı değil."


class AppUpdateCard(Card):
    def __init__(self, service: AppUpdateService | None, parent: QWidget | None = None) -> None:
        super().__init__("Uygulama güncellemesi", parent)
        self._service = service
        self._offer: UpdateOffer | None = None
        self._busy = False

        self._status = make_label("", "CardSub", wrap=True)
        self.add(self._status)

        row = QHBoxLayout()
        self._check_btn = self._button("Güncellemeyi denetle", primary=False, slot=self._check)
        self._install_btn = self._button("İndir ve kur", primary=True, slot=self._install)
        self._install_btn.setEnabled(False)
        row.addWidget(self._check_btn)
        row.addWidget(self._install_btn)
        row.addStretch(1)
        self.add(row)

        if service is None:
            self._status.setText(UNAVAILABLE)
            self._check_btn.setEnabled(False)

    def _button(self, text: str, *, primary: bool, slot) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setObjectName("Primary")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._check_btn.setEnabled(not busy and self._service is not None)
        self._install_btn.setEnabled(not busy and self._offer is not None)

    def _run(self, work, on_done, on_error) -> None:
        if self._busy or self._service is None:
            return
        self._set_busy(True)
        self._status.setText("Lütfen bekleyin...")

        def success(result: object) -> None:
            self._set_busy(False)
            on_done(result)

        def failure(message: str) -> None:
            self._set_busy(False)
            self._status.setText(on_error(message))

        run_in_background(work, success, failure)

    def _check(self) -> None:
        service = self._service
        assert service is not None

        def done(offer: object) -> None:
            self._offer = offer  # type: ignore[assignment]
            if offer is None:
                self._status.setText(f"Uygulama güncel (sürüm {read_version()}).")
            else:
                note = f"\n{offer.notes}" if offer.notes else ""  # type: ignore[union-attr]
                prefix = "Zorunlu güncelleme" if offer.mandatory else "Yeni sürüm"  # type: ignore[union-attr]
                self._status.setText(
                    f"{prefix}: {offer.version} (şu an {read_version()}).{note}")  # type: ignore[union-attr]
            self._set_busy(False)

        self._run(lambda: service.check(read_version()), done, lambda m: f"Denetlenemedi: {m}")

    def _install(self) -> None:
        service = self._service
        offer = self._offer
        if service is None or offer is None:
            return

        def work():
            installer = service.download(offer)
            service.install(installer)
            return installer

        def done(_result: object) -> None:
            self._status.setText("Kurulum başlatıldı; uygulama kapanıyor.")
            app = QApplication.instance()
            if app is not None:
                app.quit()

        self._run(work, done, lambda m: f"Kurulamadı: {m}")
