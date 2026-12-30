# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all


project_dir = Path(SPECPATH).resolve()

# 收集 Qt Fluent Widgets、cdfuc 便携引擎和动态导入的 filetype 模块。
qfluent_datas, qfluent_binaries, qfluent_hiddenimports = collect_all("qfluentwidgets")
cdfuc_datas, cdfuc_binaries, cdfuc_hiddenimports = collect_all("cdfuc")
filetype_datas, filetype_binaries, filetype_hiddenimports = collect_all("filetype")

a = Analysis(
    [str(project_dir / "main.py")],
    pathex=[str(project_dir)],
    binaries=qfluent_binaries + cdfuc_binaries + filetype_binaries,
    datas=qfluent_datas + cdfuc_datas + filetype_datas,
    hiddenimports=qfluent_hiddenimports + cdfuc_hiddenimports + filetype_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Honbako",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

collection = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Honbako",
)
