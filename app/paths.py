"""Central filesystem path resolver for source runs and PyInstaller desktop builds."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "BurVisionOCRStudio"


def get_app_root() -> Path:
    """Return read-only application root (contains static/)."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_data_root() -> Path:
    """Return writable persistent user data directory.

    - Frozen Windows exe: %LOCALAPPDATA%\\BurVisionOCRStudio (persists across updates)
    - Source run: desktop_app/data (overrideable via BURVISION_OCR_DATA_DIR)
    """
    override = os.environ.get("BURVISION_OCR_DATA_DIR", "").strip()
    if override:
        root = Path(override)
    elif getattr(sys, "frozen", False):
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
        root = Path(base) / APP_NAME
    else:
        root = get_app_root() / "data"
    root.mkdir(parents=True, exist_ok=True)
    return root


APP_ROOT = get_app_root()
DATA_ROOT = get_data_root()

STATIC_DIR = APP_ROOT / "static"

# Downloaded Hugging Face models (fetched on first-time setup)
DOWNLOADED_MODELS_DIR = DATA_ROOT / "models"

SVTR_MODEL_DIR = DOWNLOADED_MODELS_DIR / "burvision_svtr_v0_1"
SVTR_ONNX_PATH = SVTR_MODEL_DIR / "burvision_svtr_fp32.onnx"
SVTR_CHARSET_PATH = SVTR_MODEL_DIR / "charset.json"

RTDETR_MODEL_DIR = DOWNLOADED_MODELS_DIR / "myanmar_layout_rtdetr"
RTDETR_ONNX_PATH = RTDETR_MODEL_DIR / "best.onnx"

# Persistent user data directories
WORKSPACE_DIR = DATA_ROOT / "workspace"
WORKSPACE_BOOKS_DIR = WORKSPACE_DIR / "books"
WORKSPACE_ORDER_PATH = WORKSPACE_DIR / "order.json"

LIBRARY_DIR = DATA_ROOT / "library"
LIBRARY_COVERS_DIR = LIBRARY_DIR / "covers"
LIBRARY_TEXTS_DIR = LIBRARY_DIR / "texts"
LIBRARY_INDEX_PATH = LIBRARY_DIR / "index.json"

EXPORTS_DIR = DATA_ROOT / "exports"
SETUP_MARKER_PATH = DATA_ROOT / "setup_done.json"

for _d in (
    DOWNLOADED_MODELS_DIR,
    SVTR_MODEL_DIR,
    RTDETR_MODEL_DIR,
    WORKSPACE_BOOKS_DIR,
    LIBRARY_COVERS_DIR,
    LIBRARY_TEXTS_DIR,
    EXPORTS_DIR,
):
    _d.mkdir(parents=True, exist_ok=True)
