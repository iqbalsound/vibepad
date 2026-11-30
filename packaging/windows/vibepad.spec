# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None
ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
ICON_PATH = os.path.join(ROOT, "assets", "vibepad.ico")

bundled_assets = [
    (os.path.join(ROOT, "assets", "vibepad.svg"), "assets"),
]
for extra in ("vibepad.png", "vibepad.ico"):
    p = os.path.join(ROOT, "assets", extra)
    if os.path.exists(p):
        bundled_assets.append((p, "assets"))

a = Analysis(
    [os.path.join(ROOT, "vibepad.py")],
    pathex=[ROOT],
    binaries=[],
    datas=bundled_assets,
    hiddenimports=[
        "vibepad_core",
        "vibepad_core.app",
        "vibepad_core.themes",
        "vibepad_core.spellchecker",
        "vibepad_core.language_detector",
        "vibepad_core.command_highlighter",
        "vibepad_core.rtf_handler",
        "vibepad_core.rich_clipboard",
        "vibepad_core.reminder_manager",
        "vibepad_core.ui_widgets",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="VibePad-3.0.0-windows-x64",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON_PATH if os.path.exists(ICON_PATH) else None,
)
