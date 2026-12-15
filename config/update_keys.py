"""Güncelleme imzası için açık anahtar.

UPDATE_PUBLIC_KEY_B64: Ed25519 açık anahtarının base64 metni (32 bayt). Bu değer gizli
değildir ve depoya konabilir. Özel anahtar BURAYA KONMAZ.

Bu anahtar tools/sign_release.py generate-key ile üretilen anahtar çiftinin açık kısmıdır.
Özel anahtar geliştiricinin makinesinde, kullanıcı klasöründeki .deutschmaster klasöründe kalır.
"""

UPDATE_PUBLIC_KEY_B64: str | None = "BKC3nXk/R0xnK+Qr3ukhPL5eQcup4SqQNS5q1FapWTc="
