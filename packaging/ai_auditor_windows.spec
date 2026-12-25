# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

project_root = Path(SPECPATH).parent
backend_dir = project_root / "python_backend"

datas = [
    (str(backend_dir / "static"), "static"),
    (str(backend_dir / "templates"), "templates"),
    (str(backend_dir / "fonts"), "fonts"),
    (str(project_root / "version.json"), "."),
    (str(project_root / "legal"), "legal"),
]

issuer_public_key = project_root / "licensing" / "issuer_public_key.pem"
if issuer_public_key.is_file():
    datas.append((str(issuer_public_key), "licensing"))

hiddenimports = [
    "fastapi",
    "uvicorn",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "python_multipart",
    "docx",
    "pdfplumber",
    "pypdfium2",
    "openpyxl",
    "reportlab",
    "requests",
    "auditor.parser",
    "auditor.parser_worker",
    "auditor.data_protection",
    "auditor.analyzer",
    "auditor.gost_checker",
    "auditor.diff_checker",
    "auditor.report_generator",
    "auditor.templates_manager",
    "auditor.fixed_doc_generator",
    "auditor.deliverables_generator",
    "auditor.traceability_matrix",
    "auditor.test_generator",
    "auditor.risk_analyzer",
    "auditor.licensing",
    "cryptography.hazmat.primitives.asymmetric.ed25519",
]

# Native window (pywebview): collect package data/binaries and make sure
# the Windows GUI backends are importable from the frozen exe. The
# packages come from requirements.lock on the build machine; if
# collecting fails, desktop_app falls back to the browser at runtime.
from PyInstaller.utils.hooks import collect_all

extra_binaries = []
for _pkg in ("webview", "pythonnet"):
    try:
        _pkg_datas, _pkg_binaries, _pkg_hidden = collect_all(_pkg)
    except Exception:
        continue
    datas += _pkg_datas
    extra_binaries += _pkg_binaries
    hiddenimports += _pkg_hidden

hiddenimports += [
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
]

a = Analysis(
    [str(backend_dir / "desktop_app.py")],
    pathex=[str(backend_dir)],
    binaries=extra_binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    a.binaries,
    a.datas,
    [],
    name="AI Auditor",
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
    icon=str(project_root / "windows" / "runner" / "resources" / "app_icon.ico"),
)
