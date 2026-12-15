"""Sürüm imzalama aracı (yalnızca geliştirici makinesinde çalışır).

Kullanım:
  python tools/sign_release.py generate-key <özel-anahtar-dosyası>
      Yeni bir Ed25519 anahtar çifti üretir. Özel anahtar dosyasını depo DIŞINDA saklayın.
      Açık anahtarı (base64) yazdırır; onu config/update_keys.py içine koyun.

  python tools/sign_release.py sign <kurulum.exe> <sürüm> <özel-anahtar-dosyası>
      Kurulum dosyasının SHA-256 değerini hesaplar, "<sürüm>|<sha256>" mesajını imzalar
      ve app_versions tablosuna eklenecek satırı JSON olarak yazdırır.

Özel anahtar dosyası tek satır base64 metin içerir (32 bayt ham anahtar). Asla depoya
eklenmez; .gitignore'da *.key ve *.pem kuralları da korur.
"""

from __future__ import annotations

import base64
import hashlib
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # betik tools/ içinden çalıştırılınca proje paketleri görünsün
    sys.path.insert(0, str(ROOT))

from core.update_signature import build_message  # noqa: E402


def _raw_public(private: Ed25519PrivateKey) -> bytes:
    return private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def generate_key(key_path: Path) -> str:
    if key_path.exists():
        raise SystemExit(f"Anahtar dosyası zaten var, üzerine yazılmadı: {key_path}")
    if ROOT in key_path.resolve().parents:
        raise SystemExit("Özel anahtar proje klasörünün İÇİNDE olamaz.")
    private = Ed25519PrivateKey.generate()
    raw = private.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(base64.b64encode(raw).decode("ascii") + "\n", encoding="utf-8")
    return base64.b64encode(_raw_public(private)).decode("ascii")


def load_private(key_path: Path) -> Ed25519PrivateKey:
    raw = base64.b64decode(key_path.read_text(encoding="utf-8").strip(), validate=True)
    return Ed25519PrivateKey.from_private_bytes(raw)


def sign_installer(installer: Path, version: str, key_path: Path) -> dict:
    project_version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if version != project_version:
        raise SystemExit(f"Sürüm uyuşmuyor: istenen {version}, VERSION dosyası {project_version}.")
    if not installer.is_file():
        raise SystemExit(f"Kurulum dosyası bulunamadı: {installer}")
    digest = hashlib.sha256(installer.read_bytes()).hexdigest()
    signature = base64.b64encode(load_private(key_path).sign(build_message(version, digest))).decode("ascii")
    return {"version": version, "sha256": digest, "signature": signature}


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "generate-key":
        print(generate_key(Path(argv[2])))
        return 0
    if len(argv) == 5 and argv[1] == "sign":
        row = sign_installer(Path(argv[2]), argv[3], Path(argv[4]))
        print(json.dumps(row, indent=2, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
