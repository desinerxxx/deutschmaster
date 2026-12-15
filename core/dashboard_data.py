"""Dashboard veri modeli ve veri sağlayıcı arayüzü.

Bu modül UI'dan bağımsızdır; veritabanı katmanı da arayüzü bilmeden bu modeli doldurur.
EmptyDashboardProvider yalnızca veritabanı açılamadığında yedek olarak kullanılır.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

WEEKDAY_LABELS: tuple[str, ...] = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")


@dataclass(frozen=True)
class ExamResultView:
    title: str
    score: int


@dataclass(frozen=True)
class DashboardSnapshot:
    current_level: str = "A1"
    overall_percent: int = 0
    learned_words: int = 0
    completed_lessons: int = 0
    total_lessons: int = 0
    study_minutes_today: int = 0
    daily_goal_minutes: int = 20
    streak_days: int = 0
    review_count: int = 0
    resume_lesson_title: str | None = None
    recent_grammar: tuple[str, ...] = ()
    recent_exams: tuple[ExamResultView, ...] = ()
    weekly_minutes: tuple[int, ...] = (0, 0, 0, 0, 0, 0, 0)


class DashboardDataProvider(Protocol):
    def snapshot(self) -> DashboardSnapshot: ...


class EmptyDashboardProvider:
    """Kayıt yokken kullanılan başlangıç değerleri. Sahte veri içermez."""

    def snapshot(self) -> DashboardSnapshot:
        return DashboardSnapshot()
