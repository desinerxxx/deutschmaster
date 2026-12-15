"""Ayarlar'da içerik güncelleme kartı: denetle, sonra yükle. Ağ işlemleri arka planda çalışır."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from core.content_updates import ContentUpdateService, UpdateInfo
from ui.background import run_in_background
from ui.widgets import Card, make_label

UNAVAILABLE = "İçerik güncellemesi kullanılamıyor: Supabase bağlantı bilgileri tanımlı değil."


def _format(version: tuple[int, int, int]) -> str:
    return ".".join(str(part) for part in version)


class ContentUpdateCard(Card):
    def __init__(self, service: ContentUpdateService | None, parent: QWidget | None = None) -> None:
        super().__init__("İçerik güncellemesi", parent)
        self._service = service
        self._pending: list[UpdateInfo] = []
        self._busy = False

        self._status = make_label("", "CardSub", wrap=True)
        self.add(self._status)

        row = QHBoxLayout()
        self._check_btn = self._button("Güncellemeleri denetle", primary=False, slot=self._check)
        self._install_btn = self._button("Güncellemeleri yükle", primary=True, slot=self._install)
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
        self._install_btn.setEnabled(not busy and bool(self._pending))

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

        def done(updates: object) -> None:
            self._pending = list(updates)  # type: ignore[arg-type]
            if not self._pending:
                self._status.setText("İçerikleriniz güncel.")
            else:
                lines = [
                    f"{u.level}: {_format(u.current) if u.current else 'yok'} → {u.version_text}"
                    + (f" ({u.notes})" if u.notes else "")
                    for u in self._pending
                ]
                self._status.setText("Yeni içerik var:\n" + "\n".join(lines))
            self._install_btn.setEnabled(bool(self._pending))

        self._run(service.check, done, lambda m: f"Denetlenemedi: {m}")

    def _install(self) -> None:
        service = self._service
        pending = list(self._pending)
        if service is None or not pending:
            return

        def work() -> list[str]:
            messages = []
            for info in pending:
                service.install(info)
                messages.append(f"{info.level} {info.version_text} yüklendi.")
            return messages

        def done(messages: object) -> None:
            self._pending = []
            self._status.setText(" ".join(messages))  # type: ignore[arg-type]
            self._install_btn.setEnabled(False)

        self._run(work, done, lambda m: f"Yüklenemedi: {m}. Denetimi yeniden çalıştırın.")
