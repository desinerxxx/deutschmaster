"""Güncelleme imzası için açık anahtar.

UPDATE_PUBLIC_KEY_B64: Ed25519 açık anahtarının base64 metni (32 bayt). Bu değer gizli
değildir ve depoya konabilir. Özel anahtar BURAYA KONMAZ.

None iken uygulama güncelleme kurmaz (imza doğrulanamaz). Anahtar üretilip buraya
yazıldığında otomatik güncelleme etkinleşir.
"""

UPDATE_PUBLIC_KEY_B64: str | None = None
