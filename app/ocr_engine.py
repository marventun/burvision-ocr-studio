"""Block-level OCR engine powered by BurVision RT-DETR + BurVision-SVTR-v0.1."""
from __future__ import annotations

import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


def _register_nvidia_dlls() -> bool:
    """Expose pip-installed or bundled CUDA/cuDNN DLLs (paddlepaddle-gpu / onnxruntime-gpu) on Windows.

    Returns True if NVIDIA GPU libraries were found and registered.
    """
    if os.name != "nt":
        return False
    import sys
    import sysconfig

    dll_dirs: list[Path] = []
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        dll_dirs.extend([meipass, meipass / "nvidia" / "cu13" / "bin" / "x86_64", meipass / "nvidia" / "cudnn" / "bin"])
    else:
        nvidia_root = Path(sysconfig.get_paths()["purelib"]) / "nvidia"
        dll_dirs.extend([nvidia_root / "cu13" / "bin" / "x86_64", nvidia_root / "cudnn" / "bin"])

    found = [d for d in dll_dirs if d.is_dir()]
    for d in found:
        try:
            os.add_dll_directory(str(d))
        except OSError:
            pass
    if found:
        os.environ["PATH"] = os.pathsep.join(str(d) for d in found) + os.pathsep + os.environ.get("PATH", "")
    return bool(found)


import sys as _sys

_has_nvidia_dlls = _register_nvidia_dlls()
if getattr(_sys, "frozen", False) or _has_nvidia_dlls:
    # Frozen .exe (torch excluded) or GPU mode: block torch so paddlex/modelscope
    # never tries to import a partial namespace package or conflicting cuDNN DLLs.
    for _mod in ("torch", "torchvision", "torchaudio"):
        _sys.modules.setdefault(_mod, None)  # type: ignore[arg-type]
else:
    # Dev CPU-only fallback: load torch before paddle on Windows to avoid shm.dll error.
    try:
        import torch  # noqa: F401
    except ImportError:
        pass

import cv2
import numpy as np
import yaml
from PIL import Image

from .layout_engine import LayoutBox, MyanmarRTDETRLayout, box_iom, box_iou, sort_boxes_by_columns
from .pdf_utils import detect_spread_split_x
from .postprocess import clean_myanmar_ocr
from .tagger import (
    RawLineObservation,
    TaggedLine,
    _build_bands,
    _detect_table_grid_lines,
    reconstruct_table_markdown,
    sort_polys_multicolumn,
    tag_subpage_lines,
)

from .paths import SVTR_MODEL_DIR
from .svtr_engine import BurVisionSVTRRecognizer

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_DIR = SVTR_MODEL_DIR

_TAG_TO_KIND: dict[str, str] = {
    "book_title": "heading",
    "heading_1": "heading",
    "heading_2": "heading",
    "heading_3": "heading",
    "author": "body",
    "header": "header",
    "footer": "footer",
    "page_number": "page_number",
    "watermark": "watermark",
    "table": "table",
    "figure": "figure",
    "caption": "caption",
    "body": "body",
}


def resolve_paddle_device() -> str:
    """Return ``gpu:0`` if CUDA-enabled PaddlePaddle sees a GPU, else ``cpu``."""
    try:
        import paddle

        if paddle.device.is_compiled_with_cuda() and paddle.device.cuda.device_count() > 0:
            return "gpu:0"
    except Exception:  # noqa: BLE001
        pass
    return "cpu"


def _crop_poly(bgr: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Perspective-crop a 4-point polygon into a horizontal strip for recognition."""
    pts = np.array(poly, dtype=np.float32).reshape(-1, 2)
    if len(pts) != 4:
        x, y, w, h = cv2.boundingRect(pts.astype(np.int32))
        return bgr[max(0, y) : y + max(1, h), max(0, x) : x + max(1, w)]

    w = int(max(np.linalg.norm(pts[0] - pts[1]), np.linalg.norm(pts[2] - pts[3])))
    h = int(max(np.linalg.norm(pts[0] - pts[3]), np.linalg.norm(pts[1] - pts[2])))
    w = max(w, 8)
    h = max(h, 8)
    dst = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32)
    mat = cv2.getPerspectiveTransform(pts, dst)
    cropped = cv2.warpPerspective(
        bgr, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )
    if h >= w * 1.5:
        cropped = np.rot90(cropped)
    return cropped


def _boxes_overlap(a: list[int], b: list[int]) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _normalize_inverted_block(crop_bgr: np.ndarray) -> np.ndarray:
    """Invert white-on-dark callout/quote boxes to black-on-white for accurate line det + OCR."""
    if crop_bgr is None or crop_bgr.size == 0:
        return crop_bgr
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY) if crop_bgr.ndim == 3 else crop_bgr
    h, w = gray.shape[:2]
    if h < 12 or w < 12:
        return crop_bgr
    border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
    bg_med = float(np.median(border))
    fg_hi = float(np.percentile(gray, 93))
    if bg_med < 185.0 and (fg_hi - bg_med) >= 32.0:
        inv = 255 - gray
        lo, hi = float(np.percentile(inv, 2)), float(np.percentile(inv, 98))
        if hi > lo + 10.0:
            inv = np.clip((inv.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
        return cv2.cvtColor(inv, cv2.COLOR_GRAY2BGR)
    return crop_bgr


def _suppress_colored_watermark(crop_bgr: np.ndarray) -> np.ndarray:
    """Erase bright colored watermarks (e.g. yellow/cyan/red stamps) while keeping dark neutral text."""
    if crop_bgr is None or crop_bgr.size == 0:
        return crop_bgr
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1]
    max_ch = np.max(crop_bgr, axis=2)
    mask = sat >= 40
    if not np.any(mask):
        return crop_bgr
    out = crop_bgr.copy()
    # Replace saturated watermark pixels with max(B,G,R) so bright yellow/cyan/pink becomes white,
    # while dark ink underneath (dark in all 3 channels) stays dark.
    cleaned_gray = np.where(max_ch >= 165, 255, max_ch).astype(np.uint8)
    for ch in range(3):
        out[:, :, ch] = np.where(mask, cleaned_gray, out[:, :, ch])
    return out


def _detect_lines_opencv(bgr: np.ndarray) -> list[np.ndarray]:
    """Pure OpenCV horizontal projection line detector returning 4-point polygons."""
    if bgr.size == 0:
        return []
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
    bin_inv = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 15
    )
    # Remove tiny speckle noise
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    clean = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, kernel)

    row_sums = (clean > 0).sum(axis=1)
    thresh = max(3, int(w * 0.006))
    active = row_sums >= thresh

    polys: list[np.ndarray] = []
    in_band = False
    y_start = 0
    min_h = 8
    pad_y = 3
    for y in range(h):
        if active[y] and not in_band:
            in_band = True
            y_start = y
        elif not active[y] and in_band:
            in_band = False
            if y - y_start >= min_h:
                band = clean[y_start:y, :]
                col_sums = (band > 0).sum(axis=0)
                xs = np.where(col_sums > 0)[0]
                if xs.size > 0:
                    x1 = max(0, int(xs[0]) - 4)
                    x2 = min(w, int(xs[-1]) + 4)
                    y1 = max(0, y_start - pad_y)
                    y2 = min(h, y + pad_y)
                    if x2 - x1 >= 10:
                        polys.append(np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32))
    if in_band and h - y_start >= min_h:
        band = clean[y_start:h, :]
        xs = np.where((band > 0).sum(axis=0) > 0)[0]
        if xs.size > 0:
            x1 = max(0, int(xs[0]) - 4)
            x2 = min(w, int(xs[-1]) + 4)
            y1 = max(0, y_start - pad_y)
            y2 = h
            if x2 - x1 >= 10:
                polys.append(np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32))
    return polys


def _poly_bbox(poly: np.ndarray) -> list[int]:
    pts = np.array(poly, dtype=np.float32).reshape(-1, 2)
    return [
        int(np.floor(pts[:, 0].min())),
        int(np.floor(pts[:, 1].min())),
        int(np.ceil(pts[:, 0].max())),
        int(np.ceil(pts[:, 1].max())),
    ]


def _format_table_lines(
    lines: list[dict[str, Any]],
    *,
    table_bgr: np.ndarray | None = None,
    table_offset: tuple[float, float] = (0.0, 0.0),
) -> str:
    """Group table cell lines into aligned columns & valid Markdown pipe table."""
    if not lines:
        return ""
    heights = [max(8, l["bbox"][3] - l["bbox"][1]) for l in lines]
    med_h = float(np.median(heights)) if heights else 20.0

    cell_feats: list[dict[str, Any]] = []
    for ln in lines:
        txt = clean_myanmar_ocr(ln["text"]).text
        txt = re.sub(r"\.{2,}", "", txt).strip()
        if not txt or re.fullmatch(r"[\s.\-–—_•·…]+", txt):
            continue
        x1, y1, x2, y2 = ln["bbox"]
        cell_feats.append(
            {
                "x1": float(x1),
                "x2": float(x2),
                "cx": (x1 + x2) * 0.5,
                "cy": (y1 + y2) * 0.5,
                "text": txt,
            }
        )

    _, md_table = reconstruct_table_markdown(
        cell_feats,
        med_h,
        table_bgr=table_bgr,
        table_offset=table_offset,
    )
    return md_table


class BookOCREngine:
    """Thread-safe engine running BurVision RT-DETR Layout + TextDetection + BurVision-SVTR-v0.1."""

    def __init__(
        self,
        model_dir: Path | str | None = None,
        device_mode: str = "auto",
        det_model: str = "PP-OCRv5_mobile_det",
    ) -> None:
        self._lock = threading.Lock()
        self._model_dir = Path(model_dir or DEFAULT_MODEL_DIR).resolve()
        self._device_mode = (device_mode or "auto").lower()
        self._det_model_name = det_model or "PP-OCRv5_mobile_det"
        self._auto_device = resolve_paddle_device()
        self._device = self._effective_device(self._device_mode)
        self._rec_predictor: BurVisionSVTRRecognizer | None = None
        self._det_predictor: Any = None
        self._rtdetr = MyanmarRTDETRLayout(device_mode=self._device_mode)
        self._last_page_timings: dict[str, float] = {}

    @property
    def last_page_timings(self) -> dict[str, float]:
        return dict(self._last_page_timings)

    @property
    def det_model(self) -> str:
        return self._det_model_name

    def set_det_model(self, det_model: str) -> str:
        name = (det_model or "PP-OCRv5_mobile_det").strip()
        with self._lock:
            if name != self._det_model_name:
                self._det_model_name = name
                self._det_predictor = None
        return self._det_model_name

    def unload_model(self, model_key: str) -> None:
        """Release cached runtime sessions when a model is deleted from disk."""
        with self._lock:
            if model_key == "burvision_svtr":
                self._rec_predictor = None
            elif model_key == "rtdetr_layout":
                self._rtdetr._session = None
            elif model_key == "ppocr_v5_det":
                self._det_predictor = None

    def _effective_device(self, mode: str) -> str:
        m = (mode or "auto").lower()
        if m == "cpu":
            return "cpu"
        if m == "gpu":
            return self._auto_device if self._auto_device.startswith("gpu") else "gpu:0"
        return self._auto_device

    @property
    def device_mode(self) -> str:
        return self._device_mode

    def set_device_mode(self, mode: str) -> str:
        m = (mode or "auto").lower()
        if m not in ("auto", "gpu", "cpu"):
            raise ValueError(f"Unsupported device mode: {mode}")
        with self._lock:
            self._device_mode = m
            next_dev = self._effective_device(m)
            if next_dev != self._device:
                self._device = next_dev
                self._det_predictor = None  # reload detector on new device
            if self._rec_predictor is not None:
                self._rec_predictor.set_device_mode(m)
            self._rtdetr.set_device_mode(m)
        return self._device

    @property
    def model_name(self) -> str:
        return "BurVision-SVTR-v0.1"

    @property
    def layout_engine_name(self) -> str:
        return "BurVision-RTDETR-v0.1" if self._rtdetr.available else "BurVision-Tagger"

    @property
    def device(self) -> str:
        if self._device_mode == "cpu":
            return "cpu"
        if self._rec_predictor is not None and "CUDA" in self._rec_predictor.provider:
            return "gpu:0"
        return self._device

    def _detect_polys(self, bgr: np.ndarray) -> list[np.ndarray]:
        if self._det_model_name == "opencv_projection":
            return _detect_lines_opencv(bgr)
        det = self._ensure_det(self._det_model_name)
        det_res = list(det.predict(bgr, batch_size=1))
        return list(det_res[0]["dt_polys"]) if det_res and "dt_polys" in det_res[0] else []

    def _ensure_det(self, det_model_name: str | None = None) -> Any:
        target = det_model_name or self._det_model_name
        if self._det_predictor is None:
            from paddleocr import TextDetection

            try:
                self._det_predictor = TextDetection(
                    model_name=target,
                    device=self._device,
                    enable_mkldnn=False,
                    cpu_threads=4,
                )
            except Exception as exc:  # noqa: BLE001
                if self._device.startswith("gpu"):
                    logger.warning("PP-OCRv5_mobile_det GPU init failed (%s); falling back to CPU", exc)
                    self._device = "cpu"
                    self._det_predictor = TextDetection(
                        model_name=target,
                        device="cpu",
                        enable_mkldnn=False,
                        cpu_threads=4,
                    )
                else:
                    raise
        return self._det_predictor

    def _ensure_rec(self) -> BurVisionSVTRRecognizer:
        if self._rec_predictor is None:
            self._rec_predictor = BurVisionSVTRRecognizer(device_mode=self._device_mode)
        return self._rec_predictor

    def process_page_image(
        self,
        img: Image.Image,
        *,
        page_number: int = 1,
        columns: str = "auto",
        batch_size: int = 16,
    ) -> list[dict[str, Any]]:
        """Run spread split (if 2-page scan) -> BurVision RT-DETR layout -> BurVision-SVTR-v0.1 OCR."""
        timings = {"layout_rtdetr": 0.0, "line_det_ppocrv5": 0.0, "rec_svtr": 0.0}
        full_w, full_h = img.size
        split_x = detect_spread_split_x(img) if columns == "auto" else None
        if split_x is not None:
            left = self._process_single_subpage(
                img.crop((0, 0, split_x, full_h)),
                page_number=page_number,
                columns="auto",
                batch_size=batch_size,
                offset_x=0,
                full_w=full_w,
                full_h=full_h,
                timings=timings,
            )
            right = self._process_single_subpage(
                img.crop((split_x, 0, full_w, full_h)),
                page_number=page_number,
                columns="auto",
                batch_size=batch_size,
                offset_x=split_x,
                full_w=full_w,
                full_h=full_h,
                timings=timings,
            )
            combined = left + right
            for idx, blk in enumerate(combined, start=1):
                blk["index"] = idx
            self._last_page_timings = {k: round(v, 3) for k, v in timings.items()}
            return combined

        res = self._process_single_subpage(
            img,
            page_number=page_number,
            columns=columns,
            batch_size=batch_size,
            offset_x=0,
            full_w=full_w,
            full_h=full_h,
            timings=timings,
        )
        self._last_page_timings = {k: round(v, 3) for k, v in timings.items()}
        return res

    def _process_single_subpage(
        self,
        img: Image.Image,
        *,
        page_number: int = 1,
        columns: str = "auto",
        batch_size: int = 16,
        offset_x: int = 0,
        full_w: int | None = None,
        full_h: int | None = None,
        timings: dict[str, float] | None = None,
    ) -> list[dict[str, Any]]:
        rgb = np.array(img.convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        sub_h, sub_w = bgr.shape[:2]

        t_lay = time.perf_counter()
        layout_boxes: list[LayoutBox] = self._rtdetr.predict(bgr, conf_thresh=0.45)
        if timings is not None:
            timings["layout_rtdetr"] += time.perf_counter() - t_lay
        if layout_boxes:
            return self._ocr_within_layout_boxes(
                bgr,
                layout_boxes,
                sub_w=sub_w,
                sub_h=sub_h,
                columns=columns,
                batch_size=batch_size,
                offset_x=offset_x,
                timings=timings,
            )

        # Fallback to BurVision tagger if RT-DETR model file is absent
        with self._lock:
            rec = self._ensure_rec()
            t_det = time.perf_counter()
            raw_polys = self._detect_polys(bgr)
            if timings is not None:
                timings["line_det_ppocrv5"] += time.perf_counter() - t_det
            observations: list[RawLineObservation] = []
            if raw_polys:
                ordered_polys = sort_polys_multicolumn(raw_polys)
                crops = [_crop_poly(bgr, p) for p in ordered_polys]
                for i in range(0, len(crops), batch_size):
                    batch_crops = crops[i : i + batch_size]
                    batch_polys = ordered_polys[i : i + batch_size]
                    t_rec = time.perf_counter()
                    preds = list(rec.predict(batch_crops, batch_size=len(batch_crops)))
                    if timings is not None:
                        timings["rec_svtr"] += time.perf_counter() - t_rec
                    for poly, crop_img, pr in zip(batch_polys, batch_crops, preds):
                        txt = str(pr.get("rec_text", "")).strip()
                        sc = float(pr.get("rec_score", 0.0))
                        if txt:
                            observations.append(RawLineObservation(poly=poly, crop_bgr=crop_img, text=txt, score=sc))

        tagged: list[TaggedLine] = tag_subpage_lines(
            bgr,
            observations,
            page_number=page_number,
            offset_x=offset_x,
            full_w=full_w or sub_w,
            full_h=full_h or sub_h,
            detect_figures=True,
        )
        result: list[dict[str, Any]] = []
        for i, tl in enumerate(tagged, start=1):
            kind = _TAG_TO_KIND.get(tl.tag, "body")
            if tl.tag == "figure":
                txt = "[Figure]"
                warns: list[str] = []
            elif kind in ("table", "watermark", "page_number"):
                txt = tl.text if kind == "table" else clean_myanmar_ocr(tl.text).text
                warns = []
            else:
                cres = clean_myanmar_ocr(tl.text)
                txt = cres.text
                warns = cres.warnings
            result.append(
                {
                    "index": i,
                    "bbox": [tl.bbox[0] + offset_x, tl.bbox[1], tl.bbox[2] + offset_x, tl.bbox[3]],
                    "kind": kind,
                    "text": txt,
                    "score": round(float(tl.score), 4),
                    "warnings": warns,
                }
            )
        return result

    def _ocr_within_layout_boxes(
        self,
        bgr: np.ndarray,
        layout_boxes: list[LayoutBox],
        *,
        sub_w: int,
        sub_h: int,
        columns: str,
        batch_size: int,
        offset_x: int,
        timings: dict[str, float] | None = None,
    ) -> list[dict[str, Any]]:
        """Run PP-OCRv5_mobile_det + BurVision-SVTR-v0.1 inside RT-DETR predicted layout blocks."""
        # Sort layout blocks in reading order first
        box_dicts = [{"bbox": lb.bbox, "kind": lb.kind, "score": lb.score} for lb in layout_boxes]
        ordered_boxes = sort_boxes_by_columns(box_dicts, sub_w, columns=columns)

        # Crop each non-figure/non-watermark block and detect lines inside it for clean isolation
        # (prevents cross-column line merging completely!)
        all_crops: list[np.ndarray] = []
        crop_meta: list[tuple[int, list[int]]] = []  # (block_idx, line_bbox_in_subpage)
        accepted_line_bboxes: list[list[int]] = []

        def _is_duplicate_line(gbbox: list[int]) -> bool:
            return any(
                box_iou(gbbox, prev) > 0.50 or box_iom(gbbox, prev) > 0.65
                for prev in accepted_line_bboxes
            )

        watermark_bboxes = [b["bbox"] for b in ordered_boxes if b["kind"] == "watermark"]

        with self._lock:
            rec = self._ensure_rec()

            for b_idx, blk in enumerate(ordered_boxes):
                if blk["kind"] in ("figure", "watermark"):
                    continue
                x1, y1, x2, y2 = blk["bbox"]
                pad_x = 6 if blk["kind"] in ("body", "heading") else 0
                px1 = max(0, x1 - pad_x)
                px2 = min(sub_w, x2 + pad_x)
                crop_bgr = bgr[y1:y2, px1:px2]
                if crop_bgr.size == 0:
                    continue
                if watermark_bboxes and any(_boxes_overlap([px1, y1, px2, y2], wb) for wb in watermark_bboxes):
                    crop_bgr = _suppress_colored_watermark(crop_bgr)
                crop_bgr = _normalize_inverted_block(crop_bgr)
                bh, bw = crop_bgr.shape[:2]

                # Single short line (page_number, header, footer, short heading) -> direct rec
                if blk["kind"] == "page_number" or (bh <= 52 and bw / float(max(bh, 1)) >= 1.5):
                    gbbox = [px1, y1, px2, y2]
                    if not _is_duplicate_line(gbbox):
                        accepted_line_bboxes.append(gbbox)
                        all_crops.append(crop_bgr)
                        crop_meta.append((b_idx, gbbox))
                    continue

                # For ruled tables with vertical dividers, run text detection per column strip
                # so narrow adjacent columns (e.g. "ဒရူ | ထလု | ထရုံ") never merge into one box.
                if blk["kind"] == "table" and bw >= 80 and bh >= 40:
                    _, v_lines = _detect_table_grid_lines(crop_bgr, med_h=20.0)
                    col_bands = _build_bands(v_lines, float(bw), min_band=max(18.0, bw * 0.04))
                    if len(col_bands) >= 2:
                        found_any = False
                        for cx1_f, cx2_f in col_bands:
                            sx1 = max(0, int(round(cx1_f)) + 2)
                            sx2 = min(bw, int(round(cx2_f)) - 2)
                            if sx2 - sx1 < 10:
                                continue
                            col_crop = crop_bgr[:, sx1:sx2]
                            t_det = time.perf_counter()
                            col_polys = self._detect_polys(col_crop)
                            if timings is not None:
                                timings["line_det_ppocrv5"] += time.perf_counter() - t_det
                            if not col_polys:
                                continue
                            found_any = True
                            col_entries = []
                            for p in col_polys:
                                lx1, ly1, lx2, ly2 = _poly_bbox(p)
                                col_entries.append((p, [px1 + sx1 + lx1, y1 + ly1, px1 + sx1 + lx2, y1 + ly2]))
                            col_entries.sort(key=lambda item: (round(item[1][1] / 10.0), item[1][0]))
                            for p, gbbox in col_entries:
                                if _is_duplicate_line(gbbox):
                                    continue
                                accepted_line_bboxes.append(gbbox)
                                all_crops.append(_crop_poly(col_crop, p))
                                crop_meta.append((b_idx, gbbox))
                        if found_any:
                            continue

                t_det = time.perf_counter()
                raw_polys = self._detect_polys(crop_bgr)
                if timings is not None:
                    timings["line_det_ppocrv5"] += time.perf_counter() - t_det
                if not raw_polys:
                    gbbox = [px1, y1, px2, y2]
                    if not _is_duplicate_line(gbbox):
                        accepted_line_bboxes.append(gbbox)
                        all_crops.append(crop_bgr)
                        crop_meta.append((b_idx, gbbox))
                    continue

                # Sort lines inside this single block top-to-bottom, left-to-right
                line_entries = []
                for p in raw_polys:
                    lx1, ly1, lx2, ly2 = _poly_bbox(p)
                    line_entries.append((p, [px1 + lx1, y1 + ly1, px1 + lx2, y1 + ly2]))
                line_entries.sort(key=lambda item: (round(item[1][1] / 10.0), item[1][0]))
                for p, gbbox in line_entries:
                    if _is_duplicate_line(gbbox):
                        continue
                    accepted_line_bboxes.append(gbbox)
                    all_crops.append(_crop_poly(crop_bgr, p))
                    crop_meta.append((b_idx, gbbox))

            # Batch recognize all line crops with BurVision-SVTR-v0.1
            lines_by_block: dict[int, list[dict[str, Any]]] = {i: [] for i in range(len(ordered_boxes))}
            for i in range(0, len(all_crops), batch_size):
                batch_crops = all_crops[i : i + batch_size]
                batch_meta = crop_meta[i : i + batch_size]
                t_rec = time.perf_counter()
                preds = list(rec.predict(batch_crops, batch_size=len(batch_crops)))
                if timings is not None:
                    timings["rec_svtr"] += time.perf_counter() - t_rec
                for (b_idx, gbbox), pr in zip(batch_meta, preds):
                    txt = str(pr.get("rec_text", "")).strip()
                    sc = float(pr.get("rec_score", 0.0))
                    if txt:
                        lines_by_block[b_idx].append({"bbox": gbbox, "text": txt, "score": sc})

        final_blocks: list[dict[str, Any]] = []
        for idx, blk in enumerate(ordered_boxes):
            kind = blk["kind"]
            bx1, by1, bx2, by2 = blk["bbox"]
            lines = lines_by_block.get(idx, [])
            warns: list[str] = []
            if kind == "figure":
                text = "[Figure]"
                score = blk["score"]
            elif kind == "watermark":
                text = "[Watermark]"
                score = blk["score"]
            elif kind == "table":
                table_crop = bgr[by1:by2, bx1:bx2]
                text = _format_table_lines(lines, table_bgr=table_crop, table_offset=(bx1, by1))
                score = float(np.mean([l["score"] for l in lines])) if lines else blk["score"]
            else:
                joined = " ".join(l["text"] for l in lines).strip()
                if joined:
                    cres = clean_myanmar_ocr(joined)
                    text = cres.text
                    warns = [] if kind == "page_number" else cres.warnings
                else:
                    text = ""
                score = float(np.mean([l["score"] for l in lines])) if lines else blk["score"]

            if kind not in ("figure", "watermark") and not text:
                continue

            final_blocks.append(
                {
                    "index": len(final_blocks) + 1,
                    "bbox": [bx1 + offset_x, by1, bx2 + offset_x, by2],
                    "kind": kind,
                    "text": text,
                    "score": round(float(score), 4),
                    "warnings": warns,
                }
            )
        return final_blocks
