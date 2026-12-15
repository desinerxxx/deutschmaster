"""Ana pencere: sol navigasyon, sayfa yığını, geçiş animasyonu ve tema yönetimi."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import APP_DISPLAY_NAME, DEFAULT_THEME, THEME_DARK, THEME_LIGHT
from core.dashboard_data import DashboardDataProvider, EmptyDashboardProvider
from collections.abc import Callable

from core.account_service import AccountService
from core.admin_service import AdminService
from core.content_updates import ContentUpdateService
from updater.update_service import AppUpdateService
from core.ui_preferences import save_theme
from core.version import read_version
from database.sqlite.backup import BackupError, create_backup, stage_restore
from database.sqlite.repository import ProgressRepository
from database.sqlite.sync_service import OwnerMismatchError, RemoteSync, SyncService
from ui.dashboard.dashboard_page import DashboardPage
from database.sqlite.content_repository import ContentRepository
from ui.background import run_in_background
from ui.learning.grammar_page import GrammarHostPage, create_grammar_page
from ui.learning.learn_page import LearnPage
from ui.learning.lessons_page import create_lessons_page
from ui.learning.two_pane_page import TwoPaneLearningPage
from core.speech import SpeechService
from ui.speaking.listen_speak_page import ListenSpeakPage
from ui.practice.practice_pages import ReadingPage, TranslationPage, WritingPage
from ui.exams.exam_page import ExamPage
from ui.statistics.statistics_page import StatisticsPage
from ui.vocabulary.flashcard_page import FlashcardPage
from ui.vocabulary.review_page import ReviewPage
from ui.vocabulary.vocabulary_page import VocabularyPage
from ui.navigation import NAV_ITEMS, NavItem, find_index
from ui.profile.profile_page import ProfilePage
from ui.achievements.achievements_page import AchievementsPage
from ui.pending_page import PendingPage
from ui.updates.mandatory_gate import check_mandatory_update, present_mandatory_update
from ui.updates.updates_page import UpdatesPage
from ui.settings.settings_page import SettingsPage
from ui.theme import Palette, build_stylesheet, get_palette
from ui.widgets import make_label

SIDEBAR_WIDTH = 232
FADE_MS = 220
log = logging.getLogger("deutschmaster.window")


class MainWindow(QMainWindow):
    def __init__(
        self,
        theme: str = DEFAULT_THEME,
        repository: ProgressRepository | None = None,
        parent: QWidget | None = None,
        account: AccountService | None = None,
        sync: SyncService | None = None,
        remote_factory: Callable[[], RemoteSync] | None = None,
        content: ContentRepository | None = None,
        admin: AdminService | None = None,
        content_updates: ContentUpdateService | None = None,
        app_updates: AppUpdateService | None = None,
    ):
        super().__init__(parent)
        self._admin = admin
        self._content_updates = content_updates
        self._app_updates = app_updates
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.resize(1280, 820)
        self.setMinimumSize(1024, 680)

        self._repository = repository
        self._content = content
        self._account = account
        self._sync = sync
        self._remote_factory = remote_factory
        self._provider: DashboardDataProvider = repository or EmptyDashboardProvider()
        self._palette: Palette = get_palette(theme)
        self._pages: dict[str, QWidget] = {}
        self._anim: QPropertyAnimation | None = None

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        self._stack = QStackedWidget()
        root.addWidget(self._stack, 1)
        for item in NAV_ITEMS:
            page = self._create_page(item)
            self._pages[item.key] = page
            self._stack.addWidget(page)

        self.setCentralWidget(central)
        self._nav.currentRowChanged.connect(self._on_row_changed)
        self.apply_theme(self._palette.name, persist=False)
        self._nav.setCurrentRow(0)

    # ---- kurulum -------------------------------------------------------
    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 22, 14, 16)
        layout.setSpacing(10)

        layout.addWidget(make_label(APP_DISPLAY_NAME, "AppTitle"))
        layout.addWidget(make_label("Almanca eğitim platformu", "Muted"))

        self._nav = QListWidget()
        self._nav.setObjectName("NavList")
        self._nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for item in NAV_ITEMS:
            self._nav.addItem(QListWidgetItem(f"{item.glyph}   {item.label}"))
        layout.addWidget(self._nav, 1)

        self._theme_btn = QPushButton()
        self._theme_btn.setObjectName("ThemeToggle")
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.clicked.connect(self._toggle_theme)
        layout.addWidget(self._theme_btn)

        layout.addWidget(make_label(f"Sürüm {read_version()}", "Muted"))
        return sidebar

    def _create_page(self, item: NavItem) -> QWidget:
        if item.key == "home":
            page = DashboardPage(self._provider)
            page.navigate_requested.connect(self.navigate)
        elif item.key in ("learn", "a1", "a2", "b1", "grammar") and self._content and self._repository:
            page = self._create_learning_page(item.key)
        elif item.key in ("vocabulary", "flashcard", "review") and self._content and self._repository:
            page = self._create_vocabulary_page(item.key)
        elif item.key in ("listening", "speaking") and self._content:
            page = ListenSpeakPage(self._content, SpeechService(), mode=item.key)
        elif item.key == "exams" and self._content and self._repository:
            page = ExamPage(self._content, self._repository)
        elif item.key == "statistics" and self._repository:
            page = StatisticsPage(self._repository)
        elif item.key == "reading" and self._content:
            page = ReadingPage()
        elif item.key == "writing" and self._content:
            page = WritingPage()
        elif item.key == "translation" and self._content:
            page = TranslationPage()
        elif item.key == "profile" and self._sync is not None:
            page = ProfilePage(self._account, self._sync, self._remote_factory, admin=self._admin)
        elif item.key == "achievements" and self._repository:
            page = AchievementsPage(self._repository)
        elif item.key == "updates":
            page = UpdatesPage(content_updates=self._content_updates, app_updates=self._app_updates)
        elif item.key == "settings":
            goal = self._repository.get_daily_goal() if self._repository else 20
            page = SettingsPage(self._palette.name, goal)
            page.theme_changed.connect(lambda name: self.apply_theme(name))
            page.daily_goal_changed.connect(self._on_goal_changed)
            page.backup_requested.connect(lambda: self._on_backup(page))
            page.restore_file_selected.connect(lambda path: self._on_restore(page, path))
        else:
            page = PendingPage(item)
            page.navigate_requested.connect(self.navigate)
        return page

    def start_update_gate(self) -> None:
        """Açılışta zorunlu uygulama güncellemesi varsa pencereyi kilitler (arka planda denetler)."""
        service = self._app_updates
        if service is None:
            return
        check_mandatory_update(
            service, read_version(),
            lambda offer: present_mandatory_update(self, service, offer),
        )

    def _create_vocabulary_page(self, key: str) -> QWidget:
        assert self._content is not None and self._repository is not None
        if key == "vocabulary":
            page = VocabularyPage(self._content)
            page.navigate_requested.connect(self.navigate)
            return page
        if key == "flashcard":
            return FlashcardPage(self._content, self._repository)
        return ReviewPage(self._content, self._repository)

    def _create_learning_page(self, key: str) -> QWidget:
        assert self._content is not None and self._repository is not None
        if key == "learn":
            page = LearnPage(self._content)
            page.navigate_requested.connect(self.navigate)
            return page
        levels_by_key = {"a1": "A1", "a2": "A2", "b1": "B1"}
        if key in levels_by_key:
            return create_lessons_page(levels_by_key[key], self._content, self._repository)
        levels = self._content.levels_with_content() or ("A1",)
        return create_grammar_page(levels, self._content, self._repository)

    # ---- gezinme -------------------------------------------------------
    def navigate(self, key: str) -> None:
        """Verilen menü anahtarındaki sayfaya geçer."""
        self._nav.setCurrentRow(find_index(key))

    def current_page_key(self) -> str:
        return NAV_ITEMS[self._nav.currentRow()].key

    def _on_row_changed(self, row: int) -> None:
        if row < 0:
            return
        page = self._pages[NAV_ITEMS[row].key]
        self._stack.setCurrentWidget(page)
        if isinstance(page, (DashboardPage, LearnPage, TwoPaneLearningPage, GrammarHostPage,
                             VocabularyPage, FlashcardPage, ReviewPage, ListenSpeakPage,
                             ExamPage, StatisticsPage, AchievementsPage)):
            page.refresh()
        self._fade_in(page)

    def _fade_in(self, widget: QWidget) -> None:
        if self._anim is not None:
            self._anim.stop()
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(FADE_MS)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._anim = anim

    # ---- tema ----------------------------------------------------------
    def apply_theme(self, name: str, persist: bool = True) -> None:
        palette = get_palette(name)
        self._palette = palette
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_stylesheet(palette))
        self._theme_btn.setText(
            "Açık temaya geç" if palette.name == THEME_DARK else "Koyu temaya geç"
        )
        for page in self._pages.values():
            apply = getattr(page, "apply_palette", None)
            if callable(apply):
                apply(palette)
        if persist:
            save_theme(palette.name)

    # ---- ayarlar işlemleri ---------------------------------------------
    def _on_goal_changed(self, minutes: int) -> None:
        if self._repository is not None:
            self._repository.set_daily_goal(minutes)

    def _on_backup(self, page: SettingsPage) -> None:
        try:
            path = create_backup()
        except BackupError as exc:
            page.set_status(f"Yedek oluşturulamadı: {exc}")
            return
        page.set_status(f"Yedek oluşturuldu: {path}")

    def _on_restore(self, page: SettingsPage, path: str) -> None:
        try:
            stage_restore(Path(path))
        except BackupError as exc:
            page.set_status(f"Geri yükleme hazırlanamadı: {exc}")
            return
        page.set_status("Geri yükleme hazır. Değişikliklerin uygulanması için uygulamayı yeniden başlatın.")

    # ---- arka plan eşitleme ---------------------------------------------
    def start_background_sync(self) -> None:
        """Kayıtlı bir oturum varsa açılışta sessizce eşitler. Hata olursa misafir gibi devam eder."""
        if self._account is None or self._sync is None or self._remote_factory is None:
            return
        account, sync, factory = self._account, self._sync, self._remote_factory

        def work() -> None:
            if not account.is_signed_in:
                return
            try:
                sync.sync(factory(), account.user_id)  # type: ignore[arg-type]
            except OwnerMismatchError:
                account.sign_out()
                raise

        def done(_result: object) -> None:
            self._refresh_profile()

        def failed(message: str) -> None:
            log.warning("Açılış eşitlemesi tamamlanamadı: %s", message)
            self._refresh_profile()

        run_in_background(work, done, failed)

    def _refresh_profile(self) -> None:
        page = self._pages.get("profile")
        if isinstance(page, ProfilePage):
            page.refresh()

    def _toggle_theme(self) -> None:
        self.apply_theme(THEME_LIGHT if self._palette.name == THEME_DARK else THEME_DARK)

    @property
    def theme_name(self) -> str:
        return self._palette.name
