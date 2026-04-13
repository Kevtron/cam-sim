# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Cam Simulator

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'matplotlib',
        'matplotlib.backends.backend_tkagg',
        'numpy',
        'scipy',
        'scipy.interpolate',
        'scipy.interpolate._cubic',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numexpr'],  # No longer used
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='CamSimulator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # No console window for GUI app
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
    upx=True,
    upx_exclude=[],
    name='CamSimulator',
)
