"""BurVision-SVTR-v0.1 ONNX Runtime recognizer (CTC greedy decode)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .paths import SVTR_CHARSET_PATH, SVTR_ONNX_PATH

logger = logging.getLogger(__name__)

INPUT_HEIGHT = 48
MAX_WIDTH = 960
NORM_SCALE = 127.5
NORM_OFFSET = -1.0
PAD_VALUE = 255
BLANK_ID = 0
SPECIAL_IDS = frozenset({0, 1, 2, 3})  # <blank>, <pad>, <bos>, <eos>


def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    x_max = np.max(x, axis=axis, keepdims=True)
    e = np.exp(x - x_max)
    return e / np.sum(e, axis=axis, keepdims=True)


class BurVisionSVTRRecognizer:
    """Drop-in ONNX recognizer matching PaddleOCR's ``predict(crops, batch_size)`` contract."""

    def __init__(
        self,
        onnx_path: Path | str | None = None,
        charset_path: Path | str | None = None,
        device_mode: str = "auto",
    ) -> None:
        self._onnx_path = Path(onnx_path or SVTR_ONNX_PATH)
        self._charset_path = Path(charset_path or SVTR_CHARSET_PATH)
        self._device_mode = device_mode.lower()
        self._session: Any = None
        self._input_name: str = ""
        self._charset: list[str] = []
        self._provider: str = "CPUExecutionProvider"

    def set_device_mode(self, mode: str) -> None:
        m = (mode or "auto").lower()
        if m != self._device_mode:
            self._device_mode = m
            self._session = None

    @property
    def available(self) -> bool:
        return (
            self._onnx_path.is_file()
            and self._onnx_path.stat().st_size > 1_000_000
            and self._charset_path.is_file()
        )

    @property
    def provider(self) -> str:
        return self._provider

    def _ensure_loaded(self) -> None:
        if self._session is not None:
            return
        if not self.available:
            raise FileNotFoundError(
                f"BurVision-SVTR-v0.1 model files not found at {self._onnx_path.parent}. "
                "Please run First-Time Setup to download them from Hugging Face."
            )
        import onnxruntime as ort

        self._charset = json.loads(self._charset_path.read_text(encoding="utf-8"))
        avail_providers = ort.get_available_providers()
        if self._device_mode == "cpu":
            providers = ["CPUExecutionProvider"]
        else:
            providers = []
            if "CUDAExecutionProvider" in avail_providers:
                providers.append("CUDAExecutionProvider")
            providers.append("CPUExecutionProvider")

        try:
            self._session = ort.InferenceSession(str(self._onnx_path), providers=providers)
        except Exception as exc:  # noqa: BLE001
            if providers != ["CPUExecutionProvider"]:
                logger.warning("SVTR CUDA init failed (%s); falling back to CPUExecutionProvider", exc)
                self._session = ort.InferenceSession(str(self._onnx_path), providers=["CPUExecutionProvider"])
            else:
                raise
        self._input_name = self._session.get_inputs()[0].name
        active = self._session.get_providers()
        self._provider = active[0] if active else "CPUExecutionProvider"
        logger.info("Loaded BurVision-SVTR-v0.1 ONNX (%s, mode=%s)", self._provider, self._device_mode)

    def _preprocess_crop(self, crop_bgr: np.ndarray) -> np.ndarray:
        is_color = crop_bgr.ndim == 3 and crop_bgr.shape[2] >= 3
        gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY) if is_color else crop_bgr
        h, w = gray.shape[:2]
        if h <= 0 or w <= 0:
            return np.full((INPUT_HEIGHT, 32), PAD_VALUE, dtype=np.uint8)

        border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
        bg_med = float(np.median(border))
        fg_hi = float(np.percentile(gray, 92))

        if bg_med < 185.0 and (fg_hi - bg_med) >= 32.0:
            # 1. White/light text on dark or colored background -> invert + stretch
            inv = 255 - gray
            lo, hi = float(np.percentile(inv, 2)), float(np.percentile(inv, 98))
            if hi > lo + 10.0:
                gray = np.clip((inv.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
            else:
                gray = inv
        elif is_color and bg_med >= 195.0:
            # 2. Bright/colored text on clean white background (yellow/cyan/pink/orange/blue/red)
            # Use darkest RGB channel only when background is neutral (skips yellowed aged scans)
            rgb3 = crop_bgr[:, :, :3]
            min_rgb = np.min(rgb3, axis=2)
            chroma = np.max(rgb3, axis=2) - min_rgb
            border_chroma = np.concatenate([chroma[0, :], chroma[-1, :], chroma[:, 0], chroma[:, -1]])
            if float(np.median(border_chroma)) <= 22.0 and float(np.percentile(chroma, 98)) >= 45.0:
                gray = min_rgb

        new_w = max(8, min(MAX_WIDTH, int(round(w * (INPUT_HEIGHT / float(h))))))
        interp = cv2.INTER_AREA if h > INPUT_HEIGHT else cv2.INTER_CUBIC
        resized = cv2.resize(gray, (new_w, INPUT_HEIGHT), interpolation=interp)
        return resized

    def _decode_row(self, logits_row: np.ndarray) -> tuple[str, float]:
        # Handle either [T, C] or [C, T] gracefully
        if logits_row.ndim != 2:
            return "", 0.0
        if logits_row.shape[1] != len(self._charset) and logits_row.shape[0] == len(self._charset):
            logits_row = logits_row.T

        probs = _softmax(logits_row.astype(np.float32), axis=-1)
        pred_ids = np.argmax(probs, axis=-1)
        pred_probs = np.max(probs, axis=-1)

        chars: list[str] = []
        confs: list[float] = []
        prev = -1
        for tid, conf in zip(pred_ids.tolist(), pred_probs.tolist()):
            if tid != prev and tid not in SPECIAL_IDS and 0 <= tid < len(self._charset):
                chars.append(self._charset[tid])
                confs.append(float(conf))
            prev = tid
        text = "".join(chars).strip()
        score = float(np.mean(confs)) if confs else 0.0
        return text, score

    def predict(self, crops: list[np.ndarray], batch_size: int = 16) -> list[dict[str, Any]]:
        if not crops:
            return []
        self._ensure_loaded()
        results: list[dict[str, Any]] = []

        step = max(1, int(batch_size or 16))
        for start in range(0, len(crops), step):
            chunk = crops[start : start + step]
            prepped = [self._preprocess_crop(c) for c in chunk]
            max_w = max(im.shape[1] for im in prepped)
            # Pad width to multiple of 4 for cleaner stride alignment
            max_w = max(32, ((max_w + 3) // 4) * 4)

            batch = np.full((len(prepped), 1, INPUT_HEIGHT, max_w), PAD_VALUE, dtype=np.float32)
            for idx, im in enumerate(prepped):
                batch[idx, 0, :, : im.shape[1]] = im.astype(np.float32)
            batch = (batch / NORM_SCALE) + NORM_OFFSET

            outputs = self._session.run(None, {self._input_name: batch})
            logits = np.asarray(outputs[0])
            for row in logits:
                txt, sc = self._decode_row(row)
                results.append({"rec_text": txt, "rec_score": sc})

        return results
