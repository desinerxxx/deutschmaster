"""Sol menü tanımları. Sıra ve etiketler şartnamedeki sıraya uyar.

stage: None ise bölüm bu aşamada tamamlanmıştır; sayı ise bölümün
işlevinin geleceği geliştirme aşamasıdır.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    glyph: str
    stage: int | None


NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem("home", "Ana Sayfa", "⌂", None),
    NavItem("learn", "Almanca Öğren", "▤", None),
    NavItem("a1", "A1 Seviyesi", "A1", None),
    NavItem("a2", "A2 Seviyesi", "A2", None),
    NavItem("b1", "B1 Seviyesi", "B1", None),
    NavItem("grammar", "Gramer Merkezi", "¶", None),
    NavItem("vocabulary", "Kelime Öğren", "✎", None),
    NavItem("flashcard", "Flashcard", "▭", None),
    NavItem("listening", "Dinleme", "♪", None),
    NavItem("speaking", "Konuşma", "●", None),
    NavItem("reading", "Okuma", "▯", None),
    NavItem("writing", "Yazma", "✐", None),
    NavItem("translation", "Çeviri", "⇄", None),
    NavItem("exams", "Sınavlar", "★", None),
    NavItem("review", "Günlük Tekrar", "↻", None),
    NavItem("statistics", "İstatistikler", "▦", None),
    NavItem("achievements", "Başarılar", "♛", None),
    NavItem("profile", "Profil", "◉", None),
    NavItem("settings", "Ayarlar", "⚙", None),
    NavItem("updates", "Güncellemeler", "⟳", None),
)


def find_index(key: str) -> int:
    """Menü anahtarının satır numarasını döner; yoksa KeyError."""
    for index, item in enumerate(NAV_ITEMS):
        if item.key == key:
            return index
    raise KeyError(key)
