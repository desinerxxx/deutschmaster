"""Zorunlu güncelleme kapısı: açılışta zorunlu bir sürüm varsa pencereyi kilitler.

Kurallar:
  * Denetim ağ hatasıyla başarısız olursa uygulama açılır (çevrimdışı kullanım korunur).
  * Yalnızca zorunlu (is_mandatory ya da minimum_version) sürümde kilit uygulanır.
  * Kilitte iki seçenek var: "Şimdi güncelle" (doğrula, indir, kur) ya da "Kapat".
  * Pencereyi kapatmak da uygulamayı kapatır.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from ui.background import run_in_background
from updater.update_service import UpdateOffer

Runner = Callable[[Callable[[], Any], Callable[[Any], None], Callable[[str], None]], None]


def check_mandatory_update(service: Any, current_version: str,
                           on_mandatory: Callable[[UpdateOffer], None],
                           runner: Runner = run_in_background) -> None:
    """Arka planda denetler; yalnızca zorunlu bir sürüm bulunursa on_mandatory çağrılır."""

    def done(offer: object) -> None:
        if isinstance(offer, UpdateOffer) and offer.mandatory:
            on_mandatory(offer)

    def failed(_message: str) -> None:
        # Denetlenemedi: uygulama çevrimdışı açılmaya devam eder.
        return None

    runner(lambda: service.check(current_version), done, failed)


def present_mandatory_update(window: QWidget, service: Any, offer: UpdateOffer) -> QMessageBox:
    """Pencereyi kilitler ve zorunlu güncelleme diyaloğunu açar."""
    box = QMessageBox(window)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle("Zorunlu güncelleme")
    box.setText(f"Devam etmek için DEUTSCH MASTER {offer.version} sürümüne güncellemeniz gerekiyor.")
    if offer.notes:
        box.setInformativeText(offer.notes)
    # ActionRole: tıklayınca diyalog kapanmaz (indirme sürerken uygulama kapanmamalı).
    update_button = box.addButton("Şimdi güncelle", QMessageBox.ButtonRole.ActionRole)
    quit_button = box.addButton("Kapat", QMessageBox.ButtonRole.RejectRole)
    box.setEscapeButton(quit_button)
    window.setEnabled(False)

    def quit_app() -> None:
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def install() -> None:
        box.setEnabled(False)

        def work():
            installer = service.download(offer)
            service.install(installer)
            return installer

        def done(_result: object) -> None:
            quit_app()

        def failed(message: str) -> None:
            box.setEnabled(True)
            box.setInformativeText(f"Güncelleme yapılamadı: {message}")

        run_in_background(work, done, failed)

    def clicked(button) -> None:
        if button is update_button:
            install()
        else:
            quit_app()

    box.buttonClicked.connect(clicked)
    box.finished.connect(lambda _result: quit_app())
    box.setWindowModality(Qt.WindowModality.ApplicationModal)
    box.open()
    update_button.setDefault(True)
    return box
