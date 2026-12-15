"""Başarılar sayfası: gerçek kayıtlara göre kazanılan ve devam eden başarılar."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from core.achievements import evaluate, unlocked_count
from database.sqlite.achievement_stats import collect_achievement_stats
from database.sqlite.repository import ProgressRepository
from ui.widgets import Card, make_label


class AchievementsPage(QWidget):
    def __init__(self, repository: ProgressRepository, parent: QWidget | None = None):
        super().__init__(parent)
        self._repository = repository

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 28)
        outer.setSpacing(18)
        outer.addWidget(make_label("Başarılar", "PageTitle"))

        self._summary = make_label("", "CardSub", wrap=True)
        outer.addWidget(self._summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        self._list = QVBoxLayout(container)
        self._list.setContentsMargins(0, 0, 8, 0)
        self._list.setSpacing(14)
        self._list.addStretch(1)
        scroll.setWidget(container)
        outer.addWidget(scroll, 1)

    def refresh(self) -> None:
        streak = self._repository.snapshot().streak_days
        stats = collect_achievement_stats(self._repository.session_factory, streak)
        achievements = evaluate(stats)

        # Önceki kartları temizle (son öğe stretch)
        while self._list.count() > 1:
            item = self._list.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        self._summary.setText(
            f"{unlocked_count(achievements)} / {len(achievements)} başarı kazanıldı.")
        for achievement in achievements:
            card = Card(achievement.title)
            card.add(make_label(achievement.description, "CardSub", wrap=True))
            bar = QProgressBar()
            bar.setRange(0, achievement.target)
            bar.setValue(min(achievement.current, achievement.target))
            bar.setTextVisible(False)
            card.add(bar)
            status = "Kazanıldı" if achievement.unlocked else (
                f"{achievement.current} / {achievement.target}")
            card.add(make_label(status, "CardValue"))
            self._list.insertWidget(self._list.count() - 1, card)
