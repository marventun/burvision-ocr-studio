# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for BurVision OCR Studio (--onedir build).

Downloads both Hugging Face ONNX models on first launch into %LOCALAPPDATA%\\BurVisionOCRStudio\\models:
  - https://huggingface.co/htoomyattun/BurVision-SVTR-v0.1
  - https://huggingface.co/htoomyattun/BurVision-BookLayout-RTDETR-v0.1
"""
from PyInstaller.utils.hooks import collect_all

datas = [("static", "static"), ("assets", "assets")]
binaries = []
hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "multipart",
    "python_multipart",
    "onnxruntime",
    "webview",
    "app.main",
    "app.paths",
    "app.settings_store",
    "app.system_check",
    "app.setup_manager",
    "app.svtr_engine",
    "app.library_store",
    "app.project_store",
    "app.ocr_engine",
    "app.layout_engine",
    "app.exporter",
    "app.metadata_extractor",
    "app.pdf_utils",
    "app.postprocess",
    "app.tagger",
]

for pkg in ("onnxruntime", "paddleocr", "fitz", "webview"):
    try:
        pkg_datas, pkg_bins, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_bins
        hiddenimports += pkg_hidden
    except Exception:
        pass

a = Analysis(
    ["desktop.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "torch",
        "torchvision",
        "torchaudio",
        "scipy",
        "pandas",
        "sklearn",
        "tensorboard",
        "IPython",
        "notebook",
        "tkinter",
        "matplotlib",
        "pytest",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="BurVisionOCRStudio",
    icon="assets/icon.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="BurVisionOCRStudio",
)
