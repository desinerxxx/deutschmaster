"""İstatistikler: çalışma süresi, seviye bazlı ilerleme ve sınav geçmişi (salt okuma)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QAbstractItemView,
)

from database.sqlite.repository import ProgressRepository
from database.sqlite.statistics import Statistics, build_statistics
from ui.widgets import Card, make_label


class StatisticsPage(QWidget):
    def __init__(self, progress: ProgressRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._progress = progress

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label("İstatistikler", "PageTitle"))

        summary = Card("Özet")
        self._summary = make_label("", "CardValue", wrap=True)
        summary.add(self._summary)
        layout.addWidget(summary)

        self._levels = QTableWidget(0, 4)
        self._levels.setHorizontalHeaderLabels(["Seviye", "Dersler", "Gramer", "Öğrenilen kelime"])
        self._configure(self._levels)
        layout.addWidget(self._levels)

        self._attempts = QTableWidget(0, 5)
        self._attempts.setHorizontalHeaderLabels(["Tarih", "Seviye", "Sınav", "Puan", "Sonuç"])
        self._configure(self._attempts)
        layout.addWidget(self._attempts, 1)

        self._empty = QLabel("")
        layout.addWidget(self._empty)
        self.refresh()

    @staticmethod
    def _configure(table: QTableWidget) -> None:
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

    def refresh(self) -> None:
        stats = build_statistics(self._progress.session_factory)
        self._render_summary(stats)
        self._levels.setRowCount(len(stats.levels))
        for row, level in enumerate(stats.levels):
            cells = [
                level.level,
                f"{level.lessons_done} / {level.lessons_total}",
                f"{level.grammar_done} / {level.grammar_total}",
                f"{level.words_learned} / {level.words_total}",
            ]
            for column, text in enumerate(cells):
                self._levels.setItem(row, column, QTableWidgetItem(text))
        self._attempts.setRowCount(len(stats.attempts))
        for row, attempt in enumerate(stats.attempts):
            cells = [
                f"{attempt.completed_at:%d.%m.%Y %H:%M}",
                attempt.level,
                attempt.exam_title,
                str(attempt.score),
                "Geçti" if attempt.passed else "Kaldı",
            ]
            for column, text in enumerate(cells):
                self._attempts.setItem(row, column, QTableWidgetItem(text))
        self._empty.setText("Henüz sınav denemesi yok." if not stats.attempts else "")

    def _render_summary(self, stats: Statistics) -> None:
        average = stats.average_score
        best = stats.best_score
        avg_text = f"{average:.0f}" if average is not None else "—"
        best_text = str(best) if best is not None else "—"
        self._summary.setText(
            f"Toplam çalışma: {stats.total_minutes} dk · Son 7 gün: {stats.minutes_last_7_days} dk · "
            f"Çalışılan gün: {stats.study_days}\n"
            f"Sınav denemesi: {len(stats.attempts)} · Ortalama puan: {avg_text} · En yüksek: {best_text}"
        )
