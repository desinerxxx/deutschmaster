"""Ağ ve veritabanı işlemlerini arayüz iş parçacığı dışında çalıştırma yardımcısı.

Sonuç sinyalleri kuyruklu bağlantıyla ana iş parçacığına iletilir; arayüz öğelerine
yalnızca ana iş parçacığında dokunulur.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, Qt, Signal

_active: set[QThread] = set()


class _Worker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:  # noqa: D102 (Qt geçersiz kılma)
        try:
            result = self._fn()
        except Exception as exc:  # noqa: BLE001 - kullanıcıya gösterilecek mesaj
            self.failed.emit(str(exc) or exc.__class__.__name__)
        else:
            self.succeeded.emit(result)


def run_in_background(
    fn: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_error: Callable[[str], None],
) -> QThread:
    """fn'i ayrı bir iş parçacığında çalıştırır; sonucu ana iş parçacığında iletir."""
    worker = _Worker(fn)
    _active.add(worker)
    worker.succeeded.connect(on_success, Qt.ConnectionType.QueuedConnection)
    worker.failed.connect(on_error, Qt.ConnectionType.QueuedConnection)
    worker.finished.connect(lambda: _active.discard(worker))
    worker.start()
    return worker
