"""Uygulama güncellemesi imza doğrulaması (Ed25519).

İmzalanan mesaj: "<sürüm>|<sha256>". Böylece imza hem sürüme hem de dosya özetine bağlanır;
bir paketin sürümü ya da içeriği değiştirilirse doğrulama başarısız olur.

Özel anahtar yalnızca geliştiricinin makinesinde (ya da CI sırrında) bulunur; uygulamaya ve
depoya girmez. Uygulamada yalnızca açık anahtar bulunur (config/update_keys.py).
"""

from __future__ import annotations

import base64
import binascii
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

SHA256_PATTERN = re.compile(r"^[a-f0-9]{64}$")
ED25519_PUBLIC_KEY_LENGTH = 32


class UpdateSignatureError(Exception):
    """İmza doğrulanamadı ya da anahtar yapılandırılmamış."""


def build_message(version: str, sha256: str) -> bytes:
    if not SHA256_PATTERN.match(sha256):
        raise UpdateSignatureError("Geçersiz SHA-256 değeri.")
    return f"{version}|{sha256}".encode("utf-8")


def verify_update_signature(version: str, sha256: str, signature_b64: str,
                            public_key_b64: str | None) -> None:
    """İmza geçerli değilse UpdateSignatureError fırlatır; geçerliyse hiçbir şey döndürmez."""
    if not public_key_b64:
        raise UpdateSignatureError(
            "Güncelleme imza anahtarı yapılandırılmamış; güncelleme kurulmadı.")
    try:
        public_key = base64.b64decode(public_key_b64, validate=True)
        signature = base64.b64decode(signature_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UpdateSignatureError("Anahtar ya da imza biçimi geçersiz.") from exc
    if len(public_key) != ED25519_PUBLIC_KEY_LENGTH:
        raise UpdateSignatureError("Açık anahtar uzunluğu geçersiz.")
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, build_message(version, sha256))
    except InvalidSignature as exc:
        raise UpdateSignatureError("Güncelleme imzası doğrulanamadı.") from exc
