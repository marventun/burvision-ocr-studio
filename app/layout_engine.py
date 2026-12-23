"""Myanmar RT-DETR ONNX layout detector + semantic block kinds & reading-order sorting."""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .paths import RTDETR_ONNX_PATH

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LAYOUT_ONNX = RTDETR_ONNX_PATH

# Must match training data.yaml class order (0..8)
RTDETR_CLASSES: tuple[str, ...] = (
    "body",
    "heading",
    "header",
    "footer",
    "page_number",
    "watermark",
    "table",
    "figure",
    "caption",
)

BLOCK_KINDS: tuple[str, ...] = (
    "heading",
    "body",
    "header",
    "footer",
    "page_number",
    "watermark",
    "table",
    "figure",
    "caption",
)

DEFAULT_REMOVED_KINDS: frozenset[str] = frozenset({"header", "footer", "page_number", "watermark", "figure"})

_DECORATION_STRIP_RE = re.compile(r"^[\s\-–—_•*.,()\[\]{}/|\\~:«»]+|[\s\-–—_•*.,()\[\]{}/|\\~:«»]+$")
_PURE_DIGITS_RE = re.compile(r"^[\u1040-\u10490-9]+$")
_DIGITS_WITH_WA_RE = re.compile(r"^(?=.*[\u1040-\u10490-9])[\u1040-\u10490-9\u101d]{1,4}$")
_PAGE_PREFIX_RE = re.compile(
    r"^(?:စာမျက်နှာ|စာ|နှာ|page|pg\.?|p\.?)\s*[-:.]?\s*[\u1040-\u10490-9\u101d]{1,5}$",
    re.IGNORECASE,
)
_WATERMARK_RE = re.compile(
    r"(?:"
    r"https?://|www\s*\.|"
    r"\b[a-z0-9_-]+\s*\.\s*(?:com|org|net|mm|info|io|me|co|edu|gov)\b|"
    r"@[a-z0-9_.-]{3,}|"
    r"burmese\s*classic|mm\s*cyber|myanmar\s*cyber|shwe\s*eain\s*si|"
    r"save\s*the\s*library|on\s*air\s*mm|myanmar\s*book\s*shop|freemyanmar|"
    r"scanned\s*by|uploaded\s*by|digitized\s*by|"
    r"facebook\s*\.\s*com|t\s*\.\s*me/|wattpad|scribd"
    r")",
    re.IGNORECASE,
)


@dataclass
class LayoutBox:
    bbox: list[int]  # [x1, y1, x2, y2]
    kind: str
    score: float = 1.0


def _intersection_area(a: list[int], b: list[int]) -> int:
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    return max(0, ix2 - ix1) * max(0, iy2 - iy1)


def box_iou(a: list[int], b: list[int]) -> float:
    """Intersection over Union for two [x1, y1, x2, y2] boxes."""
    inter = _intersection_area(a, b)
    if inter <= 0:
        return 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / float(area_a + area_b - inter)


def box_iom(a: list[int], b: list[int]) -> float:
    """Intersection over Minimum area (containment ratio) for two [x1, y1, x2, y2] boxes."""
    inter = _intersection_area(a, b)
    if inter <= 0:
        return 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / float(min(area_a, area_b))


def _should_suppress_overlap(cand: LayoutBox, kept_box: LayoutBox) -> bool:
    """Return True if cand is a duplicate/nested overlap of kept_box."""
    # Watermarks legitimately cross over body/header/footer/figure blocks;
    # only deduplicate watermark against watermark.
    if (cand.kind == "watermark") != (kept_box.kind == "watermark"):
        return False

    iou = box_iou(cand.bbox, kept_box.bbox)
    if iou > 0.45:
        return True

    # Allow a caption to sit near/inside a figure or table unless IoU is very high
    kinds = {cand.kind, kept_box.kind}
    if "caption" in kinds and bool(kinds & {"figure", "table"}):
        return iou > 0.65

    return box_iom(cand.bbox, kept_box.bbox) > 0.60


class MyanmarRTDETRLayout:
    """Thread-safe ONNX Runtime runner for fine-tuned Myanmar RT-DETR layout model."""

    def __init__(self, onnx_path: Path | str | None = None, device_mode: str = "auto") -> None:
        self._lock = threading.Lock()
        self._onnx_path = Path(onnx_path or DEFAULT_LAYOUT_ONNX).resolve()
        self._device_mode = (device_mode or "auto").lower()
        self._session: Any = None
        self._input_name: str = "images"

    def set_device_mode(self, mode: str) -> None:
        m = (mode or "auto").lower()
        with self._lock:
            if m != self._device_mode:
                self._device_mode = m
                self._session = None

    @property
    def available(self) -> bool:
        return self._onnx_path.is_file()

    def _ensure_session(self) -> Any:
        if self._session is not None:
            return self._session
        with self._lock:
            if self._session is not None:
                return self._session
            import onnxruntime as ort

            avail = ort.get_available_providers()
            if self._device_mode == "cpu":
                providers = ["CPUExecutionProvider"]
            else:
                providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if "CUDAExecutionProvider" in avail else ["CPUExecutionProvider"]
            try:
                self._session = ort.InferenceSession(str(self._onnx_path), providers=providers)
            except Exception as exc:  # noqa: BLE001
                if providers != ["CPUExecutionProvider"]:
                    logger.warning("RT-DETR CUDA init failed (%s); falling back to CPUExecutionProvider", exc)
                    self._session = ort.InferenceSession(str(self._onnx_path), providers=["CPUExecutionProvider"])
                else:
                    raise
            self._input_name = self._session.get_inputs()[0].name
            active = self._session.get_providers()
            logger.info("Loaded Myanmar RT-DETR layout model from %s (%s)", self._onnx_path, active[0] if active else providers[0])
            return self._session

    def predict(self, bgr: np.ndarray, *, conf_thresh: float = 0.45) -> list[LayoutBox]:
        if not self.available:
            return []
        sess = self._ensure_session()
        page_h, page_w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (800, 800), interpolation=cv2.INTER_LINEAR)
        inp = (resized.astype(np.float32) / 255.0).transpose(2, 0, 1)[None, ...]

        with self._lock:
            out = sess.run(None, {self._input_name: inp})[0][0]  # [300, 6]

        raw: list[LayoutBox] = []
        for row in out:
            score = float(row[4])
            if score < conf_thresh:
                continue
            cls_idx = int(round(float(row[5])))
            if not (0 <= cls_idx < len(RTDETR_CLASSES)):
                continue
            cx, cy, bw, bh = float(row[0]), float(row[1]), float(row[2]), float(row[3])
            x1 = max(0, min(page_w, int(round((cx - bw * 0.5) * page_w))))
            y1 = max(0, min(page_h, int(round((cy - bh * 0.5) * page_h))))
            x2 = max(0, min(page_w, int(round((cx + bw * 0.5) * page_w))))
            y2 = max(0, min(page_h, int(round((cy + bh * 0.5) * page_h))))
            if x2 - x1 < 4 or y2 - y1 < 4:
                continue
            raw.append(LayoutBox(bbox=[x1, y1, x2, y2], kind=RTDETR_CLASSES[cls_idx], score=score))

        # Deduplicate overlapping / nested predictions (keep highest score)
        raw.sort(key=lambda b: b.score, reverse=True)
        kept: list[LayoutBox] = []
        for cand in raw:
            if any(_should_suppress_overlap(cand, k) for k in kept):
                continue
            kept.append(cand)
        return kept


def refine_block_kind(
    kind: str,
    text: str,
    bbox: list[int],
    page_w: int,
    page_h: int,
) -> str:
    """Refine layout kind using Burmese book heuristics (used for text_layer fallback)."""
    stripped = text.strip()
    if not stripped:
        return kind

    if _WATERMARK_RE.search(stripped) and len(stripped) <= 65:
        return "watermark"

    x1, y1, x2, y2 = bbox
    cy_ratio = ((y1 + y2) * 0.5) / float(max(page_h, 1))
    in_top_margin = cy_ratio <= 0.11
    in_bottom_margin = cy_ratio >= 0.89

    cleaned_num = _DECORATION_STRIP_RE.sub("", stripped)
    if (in_top_margin or in_bottom_margin) and (
        _PURE_DIGITS_RE.match(cleaned_num)
        or _DIGITS_WITH_WA_RE.match(cleaned_num)
        or _PAGE_PREFIX_RE.match(cleaned_num)
    ):
        return "page_number"

    if kind == "body":
        if in_top_margin and len(stripped) <= 65 and "\n" not in stripped:
            return "header"
        if in_bottom_margin and len(stripped) <= 65 and "\n" not in stripped:
            return "footer"

    return kind


def sort_boxes_by_columns(boxes: list[dict[str, Any]], page_w: int, columns: str = "auto") -> list[dict[str, Any]]:
    """Sort layout blocks in true multi-column XY-cut reading order."""
    if len(boxes) <= 1:
        return boxes

    if columns == "1":
        return sorted(boxes, key=lambda b: (round(b["bbox"][1] / 12.0), b["bbox"][0]))

    def _cx(b: dict[str, Any]) -> float:
        return (b["bbox"][0] + b["bbox"][2]) * 0.5

    def _bw(b: dict[str, Any]) -> float:
        return max(1.0, float(b["bbox"][2] - b["bbox"][0]))

    if columns in ("2", "3"):
        n_cols = int(columns)
        col_w = page_w / float(n_cols)
        full_width: list[dict[str, Any]] = []
        cols: list[list[dict[str, Any]]] = [[] for _ in range(n_cols)]
        for b in boxes:
            if _bw(b) >= page_w * 0.62:
                full_width.append(b)
            else:
                idx = min(n_cols - 1, max(0, int(_cx(b) / col_w)))
                cols[idx].append(b)
        col_sorted = []
        for c in cols:
            col_sorted.extend(sorted(c, key=lambda b: b["bbox"][1]))
        if not full_width:
            return col_sorted
        full_width.sort(key=lambda b: b["bbox"][1])
        min_col_y = min((c["bbox"][1] for c in col_sorted), default=10**9)
        top_full = [b for b in full_width if b["bbox"][1] < min_col_y]
        bot_full = [b for b in full_width if b not in top_full]
        return top_full + col_sorted + bot_full

    # Auto XY-cut: if left & right non-wide blocks overlap vertically, read top-wide -> left -> right -> bot-wide
    narrow = [b for b in boxes if _bw(b) < page_w * 0.55 and b.get("kind") not in ("header", "footer", "page_number", "watermark")]
    if len(narrow) >= 4:
        left = [b for b in narrow if _cx(b) < page_w * 0.48]
        right = [b for b in narrow if _cx(b) >= page_w * 0.52]
        if len(left) >= 2 and len(right) >= 2:
            l_top, l_bot = min(b["bbox"][1] for b in left), max(b["bbox"][3] for b in left)
            r_top, r_bot = min(b["bbox"][1] for b in right), max(b["bbox"][3] for b in right)
            if min(l_bot, r_bot) > max(l_top, r_top):
                others = sorted([b for b in boxes if b not in left and b not in right], key=lambda b: (round(b["bbox"][1] / 12.0), b["bbox"][0]))
                col_top = min(l_top, r_top)
                col_bot = max(l_bot, r_bot)
                top_others = [b for b in others if b["bbox"][3] <= col_top + 20]
                bot_others = [b for b in others if b not in top_others and b["bbox"][1] >= col_bot - 20]
                mid_others = [b for b in others if b not in top_others and b not in bot_others]
                return (
                    top_others
                    + sorted(left, key=lambda b: b["bbox"][1])
                    + sorted(right, key=lambda b: b["bbox"][1])
                    + mid_others
                    + bot_others
                )

    return sorted(boxes, key=lambda b: (round(b["bbox"][1] / 14.0), b["bbox"][0]))
