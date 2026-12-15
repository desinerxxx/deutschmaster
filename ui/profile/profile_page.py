"""Profil ekranı: misafir/hesap durumu, giriş-kayıt, şifre sıfırlama, eşitleme."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from core.account_service import AccountService, NotSignedInError
from core.admin_service import AdminService
from core.supabase_client import SupabaseError
from database.sqlite.sync_service import OwnerMismatchError, RemoteSync, SyncService
from ui.admin.admin_dialog import AdminDialog
from ui.background import run_in_background
from ui.widgets import Card, make_label

RemoteFactory = Callable[[], RemoteSync]


class ProfilePage(QWidget):
    def __init__(
        self,
        account: AccountService | None,
        sync: SyncService,
        remote_factory: RemoteFactory | None,
        parent: QWidget | None = None,
        admin: AdminService | None = None,
    ) -> None:
        super().__init__(parent)
        self._account = account
        self._sync = sync
        self._remote_factory = remote_factory
        self._admin = admin
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)
        layout.addWidget(make_label("Profil", "PageTitle"))

        status = Card("Hesap durumu")
        self._status = make_label("", "CardValue")
        self._sync_info = make_label("", "CardSub")
        status.add(self._status)
        status.add(self._sync_info)
        layout.addWidget(status)

        # Giriş / kayıt formu (oturum yokken)
        self._form_card = Card("Giriş yap veya hesap oluştur")
        self._email = QLineEdit()
        self._email.setPlaceholderText("E-posta adresiniz")
        self._password = QLineEdit()
        self._password.setPlaceholderText("Şifre (en az 6 karakter)")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._form_card.add(self._email)
        self._form_card.add(self._password)
        form_row = QHBoxLayout()
        self._sign_in_btn = self._button("Giriş yap", primary=True, slot=self._on_sign_in)
        self._sign_up_btn = self._button("Kayıt ol", slot=self._on_sign_up)
        self._reset_btn = self._button("Şifremi unuttum", slot=self._on_reset)
        for btn in (self._sign_in_btn, self._sign_up_btn, self._reset_btn):
            form_row.addWidget(btn)
        form_row.addStretch(1)
        self._form_card.add(form_row)
        layout.addWidget(self._form_card)

        # Oturum açıkken (eşitleme)
        self._account_card = Card("Eşitleme")
        actions = QHBoxLayout()
        self._sync_btn = self._button("Şimdi eşitle", primary=True, slot=self._on_sync)
        self._sign_out_btn = self._button("Çıkış yap", slot=self._on_sign_out)
        actions.addWidget(self._sync_btn)
        actions.addWidget(self._sign_out_btn)
        actions.addStretch(1)
        self._account_card.add(actions)
        layout.addWidget(self._account_card)

        # Yönetici kartı: yalnızca sunucu yönetici rolünü doğrularsa görünür (arayüz kolaylığı;
        # yetki sunucudaki RLS ile sağlanır).
        self._admin_card = Card("Yönetici")
        self._admin_btn = self._button("Yönetici paneli", slot=self._open_admin, primary=True)
        self._admin_card.add(self._admin_btn)
        self._admin_card.hide()
        layout.addWidget(self._admin_card)

        self._message = make_label("", "CardSub")
        layout.addWidget(self._message)
        layout.addStretch(1)

        self.refresh()

    # ---- görünüm ------------------------------------------------------------
    def _button(self, text: str, *, slot: Callable[[], None], primary: bool = False) -> QPushButton:
        btn = QPushButton(text)
        if primary:
            btn.setObjectName("Primary")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(slot)
        return btn

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for btn in (self._sign_in_btn, self._sign_up_btn, self._reset_btn,
                    self._sync_btn, self._sign_out_btn):
            btn.setEnabled(not busy)

    def refresh(self) -> None:
        """Ekranı mevcut hesap ve eşitleme durumuna göre günceller."""
        if self._account is None:
            self._status.setText("Hesap özellikleri kullanılamıyor")
            self._sync_info.setText(
                "Supabase bağlantı bilgileri tanımlı değil. Uygulama misafir modunda çalışır; "
                "ilerlemeniz bu cihazda saklanır."
            )
            self._form_card.hide()
            self._account_card.hide()
            return

        signed_in = self._account.is_signed_in
        self._form_card.setVisible(not signed_in)
        self._account_card.setVisible(signed_in)
        self._admin_card.setVisible(False)
        if signed_in and self._admin is not None:
            run_in_background(self._admin.is_admin, self._set_admin_visible, lambda _e: None)
        self._status.setText(f"Giriş yapıldı: {self._account.email or ''}" if signed_in else "Misafir modu")

        last = self._sync.last_sync_at()
        last_text = last.replace("T", " ")[:16] if last else "henüz yok"
        self._sync_info.setText(
            f"Bekleyen değişiklik: {self._sync.pending_count()} · Son eşitleme: {last_text}"
        )

    def _set_admin_visible(self, is_admin: object) -> None:
        self._admin_card.setVisible(bool(is_admin) and self._account is not None and self._account.is_signed_in)

    def _open_admin(self) -> None:
        if self._admin is None:
            return
        dialog = AdminDialog(self._admin, self)
        dialog.exec()

    # ---- arka plan işlemi -----------------------------------------------------
    def _run(self, work: Callable[[], str]) -> None:
        """work çalışır; dönen metin kullanıcıya gösterilir. Yalnızca bir işlem aynı anda."""
        if self._busy:
            return
        self._set_busy(True)
        self._message.setText("Lütfen bekleyin...")

        def success(text: object) -> None:
            self._set_busy(False)
            self._message.setText(str(text))
            self.refresh()

        def failure(message: str) -> None:
            self._set_busy(False)
            self._message.setText(message)
            self.refresh()

        run_in_background(work, success, failure)

    def _sync_now(self, user_id: str | None) -> str:
        """Hesabı yerel veriye bağlar ve eşitler. Gösterilecek özeti döner."""
        if user_id is None or self._remote_factory is None:
            raise NotSignedInError("Bu işlem için giriş yapmalısınız.")
        try:
            result = self._sync.sync(self._remote_factory(), user_id)
        except OwnerMismatchError:
            raise  # üst katman oturumu kapatır
        except SupabaseError as exc:
            raise SupabaseError(f"Eşitleme yapılamadı: {exc} Değişiklikler sıraya alındı.") from exc
        summary = f"Eşitleme tamamlandı: {result.pushed} gönderildi, {result.pulled} alındı."
        if result.skipped_content:
            summary += f" {result.skipped_content} içerik bu sürümde yerelde yok."
        return summary

    # ---- eylemler ---------------------------------------------------------
    def _on_sign_in(self) -> None:
        if self._account is None:
            return
        account = self._account
        email, password = self._email.text(), self._password.text()
        self._password.clear()

        def work() -> str:
            account.sign_in(email, password)
            try:
                return "Giriş yapıldı. " + self._sync_now(account.user_id)
            except OwnerMismatchError:
                account.sign_out()
                raise OwnerMismatchError(
                    "Bu cihazdaki yerel ilerleme başka bir hesaba ait. Giriş iptal edildi."
                ) from None

        self._run(work)

    def _on_sign_up(self) -> None:
        if self._account is None:
            return
        account = self._account
        email, password = self._email.text(), self._password.text()
        self._password.clear()
        self._run(lambda: account.sign_up(email, password))

    def _on_reset(self) -> None:
        if self._account is None:
            return
        account = self._account
        email = self._email.text()
        self._run(lambda: account.request_password_reset(email))

    def _on_sign_out(self) -> None:
        if self._account is None:
            return
        account = self._account

        def work() -> str:
            account.sign_out()
            return "Çıkış yapıldı. İlerlemeniz bu cihazda saklanmaya devam eder."

        self._run(work)

    def _on_sync(self) -> None:
        if self._account is None:
            return
        account = self._account
        self._run(lambda: self._sync_now(account.user_id))
