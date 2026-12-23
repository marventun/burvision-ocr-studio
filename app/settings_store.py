"""Persistent desktop settings (device preference: auto | gpu | cpu)."""
from __future__ import annotations

import json
import logging
import threading
from typing import Any

from .paths import DATA_ROOT

logger = logging.getLogger(__name__)

SETTINGS_PATH = DATA_ROOT / "settings.json"
VALID_DEVICES = ("auto", "gpu", "cpu")
VALID_DET_MODELS = ("PP-OCRv5_mobile_det", "PP-OCRv4_mobile_det", "opencv_projection")

DET_MODEL_OPTIONS: list[dict[str, Any]] = [
    {
        "id": "PP-OCRv5_mobile_det",
        "name": "PP-OCRv5 Mobile Det",
        "badge": "Best / Recommended",
        "description": "Most accurate on skewed, noisy, and multi-column Burmese book scans (uses PaddleOCR DBNet).",
    },
    {
        "id": "PP-OCRv4_mobile_det",
        "name": "PP-OCRv4 Mobile Det",
        "badge": "Alternative",
        "description": "Older, slightly lighter DBNet detector via PaddleOCR. Good fallback if v5 struggles on a page.",
    },
    {
        "id": "opencv_projection",
        "name": "OpenCV Line Projection",
        "badge": "Fastest / Zero Model",
        "description": "Pure OpenCV horizontal projection — no model download, instant on CPU. Best on clean, straight pages; weaker on skewed/noisy scans.",
    },
]


class SettingsStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "device_mode": "auto",
            "det_model": "PP-OCRv5_mobile_det",
        }
        self._load()

    def _load(self) -> None:
        if not SETTINGS_PATH.exists():
            return
        try:
            raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                dm = str(raw.get("device_mode", "auto")).lower()
                if dm in VALID_DEVICES:
                    self._data["device_mode"] = dm
                det = str(raw.get("det_model", "PP-OCRv5_mobile_det"))
                if det in VALID_DET_MODELS:
                    self._data["det_model"] = det
        except Exception:  # noqa: BLE001
            logger.exception("Failed loading settings from %s", SETTINGS_PATH)

    def _save(self) -> None:
        tmp = SETTINGS_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(SETTINGS_PATH)

    def get(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data)

    @property
    def device_mode(self) -> str:
        with self._lock:
            return str(self._data.get("device_mode", "auto"))

    @property
    def det_model(self) -> str:
        with self._lock:
            return str(self._data.get("det_model", "PP-OCRv5_mobile_det"))

    def update(
        self,
        *,
        device_mode: str | None = None,
        det_model: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if device_mode is not None:
                dm = device_mode.strip().lower()
                if dm not in VALID_DEVICES:
                    raise ValueError(f"Invalid device_mode: {device_mode}")
                self._data["device_mode"] = dm
            if det_model is not None:
                det = det_model.strip()
                if det not in VALID_DET_MODELS:
                    raise ValueError(f"Invalid det_model: {det_model}")
                self._data["det_model"] = det
            self._save()
            return dict(self._data)
