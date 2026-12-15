"""Başarı (rozet) hesaplama. UI ve veritabanından bağımsızdır.

İstatistikler veritabanından toplanır (database/sqlite/achievement_stats.py); burada yalnızca
bu sayılardan hangi başarının kazanıldığı ve ilerleme oranı hesaplanır. Sahte başarı yoktur:
bir başarı yalnızca gerçek kayıtlara göre kazanılır.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AchievementStats:
    completed_lessons: int = 0
    completed_grammar: int = 0
    learned_words: int = 0
    exams_passed: int = 0
    streak_days: int = 0
    total_minutes: int = 0


@dataclass(frozen=True)
class Achievement:
    key: str
    title: str
    description: str
    current: int
    target: int

    @property
    def unlocked(self) -> bool:
        return self.current >= self.target

    @property
    def fraction(self) -> float:
        return min(1.0, self.current / self.target) if self.target else 1.0


# (anahtar, başlık, açıklama, istatistik alanı, hedef)
_DEFINITIONS: tuple[tuple[str, str, str, str, int], ...] = (
    ("first_lesson", "İlk adım", "İlk dersi tamamla", "completed_lessons", 1),
    ("ten_lessons", "Ders kurdu", "10 ders tamamla", "completed_lessons", 10),
    ("grammar_five", "Gramer avcısı", "5 gramer konusunu tamamla", "completed_grammar", 5),
    ("words_50", "Kelime birikimi", "50 kelimeyi öğren", "learned_words", 50),
    ("exam_pass", "Sınav başarısı", "Bir sınavı geçer notla tamamla", "exams_passed", 1),
    ("streak_7", "Düzenli çalışma", "7 gün üst üste çalış", "streak_days", 7),
    ("minutes_600", "600 dakika", "Toplam 600 dakika çalış", "total_minutes", 600),
)


def evaluate(stats: AchievementStats) -> tuple[Achievement, ...]:
    result = []
    for key, title, description, field_name, target in _DEFINITIONS:
        current = int(getattr(stats, field_name))
        result.append(Achievement(key=key, title=title, description=description,
                                  current=current, target=target))
    return tuple(result)


def unlocked_count(achievements: tuple[Achievement, ...]) -> int:
    return sum(1 for achievement in achievements if achievement.unlocked)
