"""Yönetici paneli: duyurular, kullanıcı rolleri ve denetim günlüğü.

Pencere yalnızca sunucunun yönetici olarak doğruladığı hesaplar için açılır. Ancak asıl yetki
sınırı sunucudadır: yetkisiz bir hesap bu ekranı açsa bile sunucu okuma sonucunu boş döner ve
yazma işlemlerini reddeder.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.admin_service import AdminService
from ui.background import run_in_background
from ui.widgets import make_label


@dataclass
class AdminData:
    announcements: list[dict[str, Any]] = field(default_factory=list)
    users: list[dict[str, Any]] = field(default_factory=list)
    audit: list[dict[str, Any]] = field(default_factory=list)


class AdminDialog(QDialog):
    def __init__(self, service: AdminService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._service = service
        self._busy = False
        self._data = AdminData()
        self.setWindowTitle("Yönetici paneli")
        self.resize(900, 620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        layout.addWidget(make_label("Yönetici paneli", "PageTitle"))
        self._status = make_label("", "CardSub", wrap=True)
        layout.addWidget(self._status)

        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_announcements(), "Duyurular")
        self._tabs.addTab(self._build_users(), "Kullanıcılar")
        self._tabs.addTab(self._build_audit(), "Denetim günlüğü")
        layout.addWidget(self._tabs, 1)

        self._reload()

    # ---- sekmeler -----------------------------------------------------------------
    def _table(self, headers: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return table

    def _button(self, text: str, slot: Callable[[], None], primary: bool = False) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setObjectName("Primary")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    def _build_announcements(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self._ann_table = self._table(["Başlık", "Durum", "Oluşturulma"])
        layout.addWidget(self._ann_table, 1)

        self._ann_title = QLineEdit()
        self._ann_title.setPlaceholderText("Başlık (en fazla 200 karakter)")
        self._ann_message = QPlainTextEdit()
        self._ann_message.setPlaceholderText("Duyuru metni")
        self._ann_message.setMaximumHeight(90)
        self._ann_active = QCheckBox("Hemen yayımla")
        layout.addWidget(self._ann_title)
        layout.addWidget(self._ann_message)

        row = QHBoxLayout()
        row.addWidget(self._ann_active)
        row.addStretch(1)
        row.addWidget(self._button("Duyuru ekle", self._on_create_announcement, primary=True))
        row.addWidget(self._button("Seçileni yayınla / kapat", self._on_toggle_announcement))
        layout.addLayout(row)
        return page

    def _build_users(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self._user_table = self._table(["E-posta", "Rol", "Kayıt tarihi"])
        layout.addWidget(self._user_table, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self._button("Yönetici yap", lambda: self._on_set_role("admin"), primary=True))
        row.addWidget(self._button("Kullanıcı yap", lambda: self._on_set_role("user")))
        layout.addLayout(row)
        return page

    def _build_audit(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self._audit_table = self._table(["Tarih", "İşlem", "Tablo", "Hedef"])
        layout.addWidget(self._audit_table, 1)
        return page

    # ---- veri ---------------------------------------------------------------------
    def show_data(self, data: AdminData) -> None:
        """Verilen veriyi tablolara yazar. Arka plan yüklemesinin sonucu buraya gelir."""
        self._data = data
        self._fill(self._ann_table, [
            [a.get("title", ""), "Yayında" if a.get("is_active") else "Taslak",
             _date(a.get("created_at"))] for a in data.announcements])
        self._fill(self._user_table, [
            [u.get("email", ""), "Yönetici" if u.get("role") == "admin" else "Kullanıcı",
             _date(u.get("created_at"))] for u in data.users])
        self._fill(self._audit_table, [
            [_date(e.get("created_at")), e.get("action", ""), e.get("target_table", ""),
             e.get("target_id", "")] for e in data.audit])

    @staticmethod
    def _fill(table: QTableWidget, rows: list[list[str]]) -> None:
        table.setRowCount(len(rows))
        for r, cells in enumerate(rows):
            for c, text in enumerate(cells):
                table.setItem(r, c, QTableWidgetItem(str(text)))

    def _selected_row(self, table: QTableWidget) -> int | None:
        rows = table.selectionModel().selectedRows() if table.selectionModel() else []
        return rows[0].row() if rows else None

    # ---- arka plan ------------------------------------------------------------------
    def _run(self, work: Callable[[], Any], on_done: Callable[[Any], None], message: str) -> None:
        if self._busy:
            return
        self._busy = True
        self._status.setText("Lütfen bekleyin...")

        def success(result: object) -> None:
            self._busy = False
            on_done(result)

        def failure(error: str) -> None:
            self._busy = False
            self._status.setText(error or message)

        run_in_background(work, success, failure)

    def _reload(self) -> None:
        def work() -> AdminData:
            return AdminData(
                announcements=self._service.list_announcements(),
                users=self._service.list_users(),
                audit=self._service.audit_log(),
            )

        def done(data: object) -> None:
            self.show_data(data)  # type: ignore[arg-type]
            self._status.setText("Veriler güncellendi.")

        self._run(work, done, "Veriler yüklenemedi.")

    def _action(self, work: Callable[[], None], success_text: str,
                on_success: Callable[[], None] | None = None) -> None:
        def done(_result: object) -> None:
            if on_success is not None:
                on_success()
            self._status.setText(success_text)
            self._reload()

        self._run(work, done, "İşlem tamamlanamadı.")

    # ---- eylemler -----------------------------------------------------------------
    def _on_create_announcement(self) -> None:
        title = self._ann_title.text()
        message = self._ann_message.toPlainText()
        active = self._ann_active.isChecked()

        def clear_form() -> None:
            self._ann_title.clear()
            self._ann_message.clear()

        # Form yalnızca kayıt başarılı olduğunda temizlenir; hata olursa metin kaybolmaz.
        self._action(lambda: self._service.create_announcement(title, message, active),
                     "Duyuru eklendi.", on_success=clear_form)

    def _on_toggle_announcement(self) -> None:
        row = self._selected_row(self._ann_table)
        if row is None or row >= len(self._data.announcements):
            self._status.setText("Önce bir duyuru seçin.")
            return
        item = self._data.announcements[row]
        new_state = not bool(item.get("is_active"))
        self._action(lambda: self._service.set_announcement_active(int(item["id"]), new_state),
                     "Duyuru durumu güncellendi.")

    def _on_set_role(self, role: str) -> None:
        row = self._selected_row(self._user_table)
        if row is None or row >= len(self._data.users):
            self._status.setText("Önce bir kullanıcı seçin.")
            return
        user_id = str(self._data.users[row]["id"])
        self._action(lambda: self._service.set_user_role(user_id, role),
                     "Rol güncellendi. Değişiklik denetim günlüğüne yazıldı.")


def _date(value: Any) -> str:
    return str(value or "").replace("T", " ")[:16]
