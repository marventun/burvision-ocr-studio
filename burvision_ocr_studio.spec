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
    "pandas",
    "pyclipper",
    "shapely",
    "pypdfium2",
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

# Prevent PyInstaller from bundling any torch files (which conflict with NVIDIA cuDNN/CUDA
# and leave a broken `_internal/torch/` namespace package), and explicitly include the real
# NVIDIA CUDA 13 + cuDNN 9 runtime DLLs needed by paddlepaddle-gpu and onnxruntime-gpu.
import glob as _glob
import os as _os
import sysconfig as _sysconfig

a.datas = [
    item for item in a.datas
    if not any(
        item[0].replace("\\", "/").startswith(prefix)
        for prefix in ("torch/", "torch-", "torchvision", "torchaudio")
    )
]
# Include non-excluded .dist-info metadata so paddlex.utils.deps (importlib.metadata)
# sees opencv-contrib-python, pypdfium2, pyclipper, shapely, pillow, pandas, etc.
_sp_dir = _sysconfig.get_paths()["purelib"]
_seen_data_dests = {item[0].replace("\\", "/").lower() for item in a.datas}
_skip_dist_prefixes = (
    "torch", "nvidia", "scipy", "scikit", "matplotlib",
    "tensorboard", "ipython", "jupyter", "pytest",
    "pip", "setuptools", "wheel", "pyinstaller",
)
for _entry in _os.listdir(_sp_dir):
    if not _entry.endswith(".dist-info"):
        continue
    if _entry.lower().startswith(_skip_dist_prefixes):
        continue
    _dist_src = _os.path.join(_sp_dir, _entry)
    if not _os.path.isdir(_dist_src):
        continue
    for _root, _, _files in _os.walk(_dist_src):
        for _fn in _files:
            _full = _os.path.join(_root, _fn)
            _rel = _os.path.relpath(_full, _sp_dir)
            _key = _rel.replace("\\", "/").lower()
            if _key not in _seen_data_dests:
                _seen_data_dests.add(_key)
                a.datas.append((_rel, _full, "DATA"))
_clean_binaries = []
_seen_bin_dests = set()
for _dest, _src, _kind in a.binaries:
    _norm = _dest.replace("\\", "/")
    _src_norm = _src.replace("\\", "/").lower()
    if _norm.startswith(("torch/", "torchvision/", "torchaudio/")) or "/torch/lib/" in _src_norm:
        continue
    if _norm.lower() not in _seen_bin_dests:
        _seen_bin_dests.add(_norm.lower())
        _clean_binaries.append((_dest, _src, _kind))

_nvidia_root = _os.path.join(_sysconfig.get_paths()["purelib"], "nvidia")
_skip_cuda_dlls = {
    "cufft64_12.dll",
    "cufftw64_12.dll",
    "cusolver64_12.dll",
    "cusolvermg64_12.dll",
    "cusparse64_12.dll",
    "nvblas64_13.dll",
}
for _sub in ("cudnn/bin", "cu13/bin/x86_64"):
    _src_dir = _os.path.join(_nvidia_root, *_sub.split("/"))
    if _os.path.isdir(_src_dir):
        for _dll in _glob.glob(_os.path.join(_src_dir, "*.dll")):
            if _os.path.basename(_dll).lower() in _skip_cuda_dlls:
                continue
            _dest = _os.path.join("nvidia", *_sub.split("/"), _os.path.basename(_dll))
            _norm = _dest.replace("\\", "/").lower()
            if _norm not in _seen_bin_dests:
                _seen_bin_dests.add(_norm)
                _clean_binaries.append((_dest, _dll, "BINARY"))

_paddle_libs_dir = _os.path.join(_sysconfig.get_paths()["purelib"], "paddle", "libs")
if _os.path.isdir(_paddle_libs_dir):
    for _dll in _glob.glob(_os.path.join(_paddle_libs_dir, "*.dll")):
        _dest = _os.path.join("paddle", "libs", _os.path.basename(_dll))
        _norm = _dest.replace("\\", "/").lower()
        if _norm not in _seen_bin_dests:
            _seen_bin_dests.add(_norm)
            _clean_binaries.append((_dest, _dll, "BINARY"))

a.binaries = _clean_binaries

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
