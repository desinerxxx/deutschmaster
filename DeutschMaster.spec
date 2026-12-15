# -*- mode: python ; coding: utf-8 -*-
# DEUTSCH MASTER · PyInstaller derleme tarifi (onedir: klasör dağıtımı).
#
# Derleme:  python -m PyInstaller --noconfirm DeutschMaster.spec
# Çıktı:    dist\DeutschMaster\DeutschMaster.exe
#
# Pakete dahil edilenler: kod, içerik paketleri (content/), VERSION, varlıklar (assets/).
# Pakete ASLA dahil edilmeyenler: .env, tests/, supabase/, geliştirme dosyaları, gizli anahtarlar.

from pathlib import Path

block_cipher = None
ROOT = Path(SPECPATH)

datas = [
    (str(ROOT / "content"), "content"),
    (str(ROOT / "VERSION"), "."),
    (str(ROOT / "assets"), "assets"),
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests", "pytest", "pgserver", "psycopg"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DeutschMaster",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="DeutschMaster",
)
