"""Seviye içerik paketini (zip) üretir ve SHA-256 değerini yazdırır.

Kullanım:
  python tools/build_content_package.py <A1|A2|B1> <sürüm> <çıktı-klasörü>

Paket yalnızca güncelleyicinin kabul ettiği dosyaları içerir (lessons, grammar, vocabulary,
exams, practice ve CONTENT_VERSION). Zip, content/<seviye>/ klasöründen ve verilen sürümden
üretilir; sürüm CONTENT_VERSION dosyasına yazılır.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_FILES = ("lessons.json", "grammar.json", "vocabulary.json", "exams.json", "practice.json")
LEVELS = ("A1", "A2", "B1")
SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def build(level: str, version: str, out_dir: Path) -> dict:
    if level not in LEVELS:
        raise SystemExit(f"Bilinmeyen seviye: {level}")
    if not SEMVER.match(version):
        raise SystemExit(f"Sürüm X.Y.Z biçiminde olmalı: {version}")
    source = ROOT / "content" / level
    files = [name for name in PACKAGE_FILES if (source / name).is_file()]
    if "lessons.json" not in files or "grammar.json" not in files:
        raise SystemExit(f"{level} için lessons.json ve grammar.json zorunlu.")

    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{level}-{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(source / name, arcname=name)
        archive.writestr("CONTENT_VERSION", version + "\n")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    return {"package_kind": level, "content_version": version, "file": str(target),
            "sha256": digest, "bytes": target.stat().st_size}


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    print(json.dumps(build(argv[1], argv[2], Path(argv[3])), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
