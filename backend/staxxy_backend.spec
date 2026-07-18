# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Staxxy backend sidecar.

Build (run from backend/):
  .venv/Scripts/pyinstaller staxxy_backend.spec --noconfirm \
      --distpath "%LOCALAPPDATA%/staxxy/pyi-dist" \
      --workpath "%LOCALAPPDATA%/staxxy/pyi-build"

onedir (not onefile) on purpose: ctranslate2/onnxruntime/numpy DLLs make a
onefile exe take several seconds to self-extract on every launch; onedir
boots near-instantly, which matters for a sidecar the shell waits on.
"""
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
# Packages with native DLLs / bundled model assets that static analysis misses.
for pkg in ("faster_whisper", "ctranslate2", "vosk", "onnxruntime"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

hiddenimports += [
    # uvicorn resolves these at runtime from string names
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    # keyring picks its backend dynamically
    "keyring.backends.Windows",
]

a = Analysis(
    ["staxxy_backend.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "PIL", "pytest", "setuptools"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="staxxy-backend",
    debug=False,
    strip=False,
    upx=False,
    console=True,  # Tauri spawns with CREATE_NO_WINDOW; standalone runs show logs
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="staxxy-backend",
)
