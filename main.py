"""DEUTSCH MASTER giriş noktası.

Kullanım:
    python main.py              Uygulamayı açar.
    python main.py --smoke-test Veritabanını ve pencereyi kurup kapatır (çıkış kodu 0 = başarılı).

Supabase bağlantısı ortam değişkenlerinden okunur (bkz. .env.example). Tanımlı değilse
uygulama tamamen misafir modunda, yerel veriyle çalışır.
"""

from __future__ import annotations

import logging
import sys

from config.settings import APP_DISPLAY_NAME, LEVELS, RESOURCE_ROOT, load_cloud_config
from core.account_service import AccountService
from core.admin_service import AdminService
from core.content_paths import resolve_level_dir
from core.content_updates import ContentUpdateService
from updater.update_service import AppUpdateService
from core.logging_setup import configure_logging
from core.paths import get_database_path, get_user_data_dir
from core.session_store import KeyringSessionStore
from core.supabase_client import SupabaseClient
from core.sync_remote import SupabaseSyncRemote
from core.ui_preferences import load_theme
from core.version import read_version
from database.sqlite.backup import apply_pending_restore
from database.sqlite.content_importer import LESSONS_FILE, ContentError, import_package
from database.sqlite.content_repository import ContentRepository
from database.sqlite.engine import create_db_engine, initialize_schema, make_session_factory
from database.sqlite.repository import ProgressRepository
from database.sqlite.sync_service import SyncService

SMOKE_FLAG = "--smoke-test"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    configure_logging()
    log = logging.getLogger("deutschmaster.main")
    version = read_version()
    log.info("%s v%s başlatılıyor. Veri klasörü: %s", APP_DISPLAY_NAME, version, get_user_data_dir())

    # Bekleyen geri yükleme, veritabanı açılmadan önce uygulanır.
    apply_pending_restore()

    engine = create_db_engine(get_database_path())
    initialize_schema(engine)
    session_factory = make_session_factory(engine)
    repository = ProgressRepository(session_factory)
    content = ContentRepository(session_factory)
    sync = SyncService(session_factory)

    # İçerik paketleri: geçersiz bir paket uygulamayı durdurmaz; hata günlüğe yazılır.
    for level in LEVELS:
        level_dir = resolve_level_dir(level)  # indirilen güncelleme ya da paketlenmiş içerik
        if not (level_dir / LESSONS_FILE).is_file():
            continue
        try:
            imported = import_package(session_factory, level_dir)
            log.info("İçerik yüklendi: %s (%d ders, %d gramer)",
                     imported.level, imported.lessons, imported.grammar_topics)
        except ContentError as exc:
            log.error("İçerik paketi yüklenemedi (%s): %s", level, exc)

    cloud = load_cloud_config()
    client = SupabaseClient(cloud) if cloud.is_configured else None
    account = AccountService(client, KeyringSessionStore()) if client is not None else None
    remote_factory = (
        (lambda: SupabaseSyncRemote(client, account))  # type: ignore[arg-type]
        if client is not None and account is not None
        else None
    )
    if client is None:
        log.info("Supabase yapılandırılmadı; uygulama misafir modunda çalışıyor.")

    # PySide6, yalnızca arayüz gerektiğinde içe aktarılır.
    from PySide6.QtWidgets import QApplication

    from ui.main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setStyle("Fusion")

    admin = AdminService(client, account) if client is not None and account is not None else None
    app_updates = AppUpdateService(client) if client is not None else None
    content_updates = (ContentUpdateService(client, account, session_factory)
                       if client is not None and account is not None else None)
    window = MainWindow(
        theme=load_theme(),
        repository=repository,
        account=account,
        sync=sync,
        remote_factory=remote_factory,
        content=content,
        admin=admin,
        content_updates=content_updates,
        app_updates=app_updates,
    )
    try:
        if SMOKE_FLAG in args:
            window.show()
            app.processEvents()
            window.close()
            log.info("Duman testi başarılı.")
            return 0

        window.show()
        window.start_background_sync()
        window.start_update_gate()
        log.info("Pencere gösterildi (tema: %s)", window.theme_name)
        return app.exec()
    finally:
        if client is not None:
            client.close()
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
