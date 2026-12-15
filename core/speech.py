"""Almanca konuşma (metinden sese). Bilgisayarda Almanca ses yoksa açık bir durum döner.

Ses motoru Windows'ta WinRT veya SAPI üzerinden gelir. Almanca ses paketi kurulu değilse
`available` False olur ve `unavailable_reason` kullanıcıya nasıl ekleyeceğini anlatır.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

GERMAN_HELP = (
    "Bu bilgisayarda Almanca ses bulunamadı. Windows Ayarlar > Saat ve dil > Konuşma "
    "bölümünden 'Almanca' konuşma dilini (ör. Deutsch) ekleyin, ardından uygulamayı yeniden açın."
)
ENGINE_PREFERENCE = ("winrt", "sapi")


def _default_engine_factory() -> Any:
    from PySide6.QtTextToSpeech import QTextToSpeech

    engines = list(QTextToSpeech.availableEngines())
    chosen = next((name for name in ENGINE_PREFERENCE if name in engines), None)
    if chosen is None:
        raise RuntimeError("Bu bilgisayarda konuşma motoru bulunamadı.")
    return QTextToSpeech(chosen)


class SpeechService:
    def __init__(self, engine_factory: Callable[[], Any] | None = None) -> None:
        self._engine: Any | None = None
        self._reason = ""
        try:
            engine = (engine_factory or _default_engine_factory)()
        except Exception as exc:  # motor yok ya da başlatılamadı
            self._reason = f"Konuşma motoru başlatılamadı: {exc}"
            return
        german = [v for v in engine.availableVoices() if _is_german(v)]
        if not german:
            self._reason = GERMAN_HELP
            return
        engine.setVoice(german[0])
        self._engine = engine

    @property
    def available(self) -> bool:
        return self._engine is not None

    @property
    def unavailable_reason(self) -> str:
        return self._reason

    def say(self, text: str) -> bool:
        """Metni okur. Ses yoksa False döner ve hiçbir şey yapmaz."""
        if self._engine is None or not text.strip():
            return False
        self._engine.say(text)
        return True

    def stop(self) -> None:
        if self._engine is not None:
            self._engine.stop()


def _is_german(voice: Any) -> bool:
    locale = voice.locale()
    return locale.name().lower().startswith("de")
