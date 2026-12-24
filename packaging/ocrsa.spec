# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 6 multi-EXE spec for OCRSA Windows release bundle.

Builds one shared folder containing:
  - OCRSA.exe      (Desktop PySide6 app, no console window)
  - OCRSA-Web.exe  (Local Web Studio launcher, no console window)
  - ocrsa-cli.exe  (CLI & MCP stdio server, console enabled)
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
ICON = str(ROOT / "packaging" / "OCRSA.ico")

datas = [
    (str(ROOT / "ocrsa" / "web"), "ocrsa/web"),
    (str(ROOT / "ocrsa" / "ui" / "icons"), "ocrsa/ui/icons"),
]
datas += collect_data_files("pypdfium2_raw")
datas += collect_data_files("pypdfium2")
datas += collect_data_files("docx")

hiddenimports = (
    collect_submodules("ocrsa.engines")
    + [
        "PySide6.QtSvg",
        "PySide6.QtSvgWidgets",
        "pypdfium2",
        "pypdfium2_raw",
        "fitz",
        "pymupdf",
        "bs4",
        "docx",
        "openpyxl",
        "rapidfuzz",
        "fontTools",
        "huggingface_hub",
        "numpy",
    ]
)

excludes = [
    "tkinter",
    "matplotlib",
    "scipy",
    "torch",
    "torchvision",
    "torchaudio",
    "IPython",
    "pytest",
    "ruff",
    "pyarrow",
    "pandas",
]

a_gui = Analysis(
    [str(ROOT / "packaging" / "entrypoints" / "gui_main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz_gui = PYZ(a_gui.pure)
exe_gui = EXE(
    pyz_gui,
    a_gui.scripts,
    [],
    exclude_binaries=True,
    name="OCRSA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=ICON,
)

a_web = Analysis(
    [str(ROOT / "packaging" / "entrypoints" / "web_main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz_web = PYZ(a_web.pure)
exe_web = EXE(
    pyz_web,
    a_web.scripts,
    [],
    exclude_binaries=True,
    name="OCRSA-Web",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=ICON,
)

a_cli = Analysis(
    [str(ROOT / "packaging" / "entrypoints" / "cli_main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz_cli = PYZ(a_cli.pure)
exe_cli = EXE(
    pyz_cli,
    a_cli.scripts,
    [],
    exclude_binaries=True,
    name="ocrsa-cli",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    icon=ICON,
)

coll = COLLECT(
    exe_gui,
    a_gui.binaries,
    a_gui.datas,
    exe_web,
    a_web.binaries,
    a_web.datas,
    exe_cli,
    a_cli.binaries,
    a_cli.datas,
    strip=False,
    upx=False,
    name="OCRSA",
)
