# -*- mode: python ; coding: utf-8 -*-
# Bauen:  .venv\Scripts\pyinstaller XRechnung-PDF.spec --noconfirm --workpath build\work
# Ergebnis: dist\XRechnung-PDF.exe (Fensteranwendung, keine Konsole, kein Python nötig)

a = Analysis(
    ['xrechnung_pdf_app.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/xrechnung-pdf.ico', 'assets'), ('LICENSE', '.'), ('THIRD-PARTY-LICENSES.txt', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # pymupdf/pytest nur für Tests; PIL NICHT ausschließen (ReportLab braucht es)
    excludes=['pymupdf', 'fitz', 'pytest', '_pytest', 'numpy', 'pymupdf4llm', 'pymupdf_layout'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='XRechnung-PDF',
    icon='assets/xrechnung-pdf.ico',
    version='version_info.txt',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
