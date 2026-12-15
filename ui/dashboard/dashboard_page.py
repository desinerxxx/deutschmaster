"""Ana sayfa (dashboard). Şartnamedeki 12 bölümün tamamı bu sayfada yer alır."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.dashboard_data import (
    WEEKDAY_LABELS,
    DashboardDataProvider,
    DashboardSnapshot,
    EmptyDashboardProvider,
)
from ui.theme import DARK, Palette
from ui.widgets import Card, WeeklyBarChart, make_label

LEVEL_NAMES = {"A1": "Başlangıç", "A2": "Temel", "B1": "Orta seviye"}


def _progress_bar() -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(0)
    bar.setTextVisible(False)
    bar.setFixedHeight(10)
    return bar


class DashboardPage(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, provider: DashboardDataProvider | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self._provider: DashboardDataProvider = provider or EmptyDashboardProvider()
        self._level_key = "a1"
        self._build()
        self.refresh()

    # ---- kurulum -------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        layout.addWidget(make_label("Ana Sayfa", "PageTitle"))
        layout.addWidget(make_label("Öğrenmeye kaldığınız yerden devam edin.", "Muted"))

        grid = QGridLayout()
        grid.setSpacing(16)
        for column in range(4):
            grid.setColumnStretch(column, 1)
        layout.addLayout(grid)

        # Satır 0: devam et, günlük hedef, seri
        resume = Card("Öğrenmeye devam et")
        self._resume_title = make_label("", "CardValue", wrap=True)
        self._resume_sub = make_label("", "CardSub", wrap=True)
        self._resume_btn = QPushButton()
        self._resume_btn.setObjectName("Primary")
        self._resume_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._resume_btn.clicked.connect(lambda: self.navigate_requested.emit(self._level_key))
        resume.add(self._resume_title)
        resume.add(self._resume_sub)
        resume.add_stretch()
        resume.add(self._resume_btn)
        grid.addWidget(resume, 0, 0, 1, 2)

        goal = Card("Günlük çalışma hedefi")
        self._goal_value = make_label("", "CardValue")
        self._goal_bar = _progress_bar()
        goal.add(self._goal_value)
        goal.add(self._goal_bar)
        goal.add(make_label("Varsayılan hedef: 20 dakika", "CardSub", wrap=True))
        goal.add_stretch()
        grid.addWidget(goal, 0, 2)

        streak = Card("Günlük çalışma serisi")
        self._streak_value = make_label("", "CardValue")
        streak.add(self._streak_value)
        streak.add(make_label("Her gün en az bir ders tamamlayın", "CardSub", wrap=True))
        streak.add_stretch()
        grid.addWidget(streak, 0, 3)

        # Satır 1: seviye, yüzde, kelime, ders
        level = Card("Mevcut Almanca seviyesi")
        self._level_value = make_label("", "CardValue")
        self._level_sub = make_label("", "CardSub")
        level.add(self._level_value)
        level.add(self._level_sub)
        level.add_stretch()
        grid.addWidget(level, 1, 0)

        overall = Card("Genel öğrenme yüzdesi")
        self._overall_value = make_label("", "CardValue")
        self._overall_bar = _progress_bar()
        overall.add(self._overall_value)
        overall.add(self._overall_bar)
        overall.add_stretch()
        grid.addWidget(overall, 1, 1)

        words = Card("Toplam öğrenilen kelime")
        self._words_value = make_label("", "CardValue")
        words.add(self._words_value)
        words.add_stretch()
        grid.addWidget(words, 1, 2)

        lessons = Card("Tamamlanan dersler")
        self._lessons_value = make_label("", "CardValue")
        self._lessons_sub = make_label("", "CardSub", wrap=True)
        lessons.add(self._lessons_value)
        lessons.add(self._lessons_sub)
        lessons.add_stretch()
        grid.addWidget(lessons, 1, 3)

        # Satır 2: haftalık grafik, tekrar, bugünkü süre
        chart_card = Card("Haftalık ilerleme (dakika)")
        self._chart = WeeklyBarChart()
        chart_card.add(self._chart)
        grid.addWidget(chart_card, 2, 0, 1, 2)

        review = Card("Tekrar edilmesi gereken kelimeler")
        self._review_value = make_label("", "CardValue")
        review.add(self._review_value)
        review.add(make_label("Flashcard çalıştıkça burada görünür", "CardSub", wrap=True))
        review.add_stretch()
        grid.addWidget(review, 2, 2)

        today = Card("Günlük çalışma süresi")
        self._today_value = make_label("", "CardValue")
        today.add(self._today_value)
        today.add_stretch()
        grid.addWidget(today, 2, 3)

        # Satır 3: gramer ve sınavlar
        grammar = Card("Son öğrenilen gramer konuları")
        self._grammar_label = make_label("", "CardSub", wrap=True)
        grammar.add(self._grammar_label)
        grammar.add_stretch()
        grid.addWidget(grammar, 3, 0, 1, 2)

        exams = Card("Son sınav sonuçları")
        self._exam_label = make_label("", "CardSub", wrap=True)
        exams.add(self._exam_label)
        exams.add_stretch()
        grid.addWidget(exams, 3, 2, 1, 2)

        layout.addStretch(1)

    # ---- veri ----------------------------------------------------------
    def refresh(self) -> None:
        snap: DashboardSnapshot = self._provider.snapshot()
        level = snap.current_level
        self._level_key = level.lower()

        self._resume_title.setText(snap.resume_lesson_title or "Henüz başlanmış bir ders yok")
        self._resume_sub.setText(
            "Kaldığınız yerden devam edin."
            if snap.resume_lesson_title
            else "A1 ile başlayarak sıfırdan ilerleyebilirsiniz."
        )
        self._resume_btn.setText(f"{level} Seviyesi'ne git")

        goal = max(snap.daily_goal_minutes, 1)
        self._goal_value.setText(f"{snap.study_minutes_today} / {goal} dk")
        self._goal_bar.setValue(min(100, round(100 * snap.study_minutes_today / goal)))

        self._streak_value.setText(f"{snap.streak_days} gün")

        self._level_value.setText(level)
        self._level_sub.setText(LEVEL_NAMES.get(level, ""))

        self._overall_value.setText(f"%{snap.overall_percent}")
        self._overall_bar.setValue(max(0, min(100, snap.overall_percent)))

        self._words_value.setText(str(snap.learned_words))
        self._lessons_value.setText(f"{snap.completed_lessons} / {snap.total_lessons}")
        self._lessons_sub.setText(
            "Ders içerikleri Aşama 6'da eklenecek"
            if snap.total_lessons == 0
            else "Toplam ders sayısı içerik paketlerinden gelir"
        )

        self._chart.set_data(WEEKDAY_LABELS, snap.weekly_minutes)
        self._review_value.setText(str(snap.review_count))
        self._today_value.setText(f"{snap.study_minutes_today} dk")

        self._grammar_label.setText(
            "\n".join(f"• {topic}" for topic in snap.recent_grammar)
            or "Henüz gramer konusu tamamlanmadı."
        )
        self._exam_label.setText(
            "\n".join(f"• {exam.title}: %{exam.score}" for exam in snap.recent_exams)
            or "Henüz sınav çözülmedi."
        )

    def apply_palette(self, palette: Palette) -> None:
        self._chart.set_palette(palette)
