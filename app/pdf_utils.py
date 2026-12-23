"""PDF rendering and two-page spread splitting."""
from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Iterator

import numpy as np
import pymupdf as fitz
from PIL import Image


@dataclass
class RenderedPage:
    page_number: int  # 1-indexed
    image: Image.Image
    width: int
    height: int


def get_pdf_page_count(pdf_bytes: bytes) -> int:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return len(doc)


def render_pdf_page(pdf_bytes: bytes, page_number: int = 1, dpi: int = 200) -> RenderedPage:
    """Render a 1-indexed PDF page to a PIL RGB Image."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        total = len(doc)
        if total == 0:
            raise ValueError("PDF has no pages.")
        idx = max(0, min(page_number - 1, total - 1))
        page = doc[idx]
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        return RenderedPage(
            page_number=idx + 1,
            image=img,
            width=img.width,
            height=img.height,
        )


def iter_pdf_pages(
    pdf_bytes: bytes,
    start_page: int = 1,
    end_page: int | None = None,
    dpi: int = 200,
) -> Iterator[tuple[int, int, Image.Image]]:
    """Yield ``(page_num, total_pages, pil_img)`` across the 1-indexed page range."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        total = len(doc)
        if total == 0:
            return
        s_idx = max(0, min(start_page - 1, total - 1))
        e_idx = total - 1 if end_page is None else max(s_idx, min(end_page - 1, total - 1))
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        for idx in range(s_idx, e_idx + 1):
            pix = doc[idx].get_pixmap(matrix=mat, alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
            yield idx + 1, total, img


def detect_spread_split_x(
    img: Image.Image,
    *,
    min_aspect: float = 1.15,
    search_range: tuple[float, float] = (0.38, 0.62),
) -> int | None:
    """Return the vertical gutter x-coordinate if ``img`` is a two-page spread, else ``None``."""
    w, h = img.size
    if h <= 0 or (w / float(h)) < min_aspect:
        return None

    work_w = min(w, 400)
    scale = work_w / float(w)
    work_h = max(24, int(round(h * scale)))
    gray = img.convert("L").resize((work_w, work_h), Image.BILINEAR)
    pixels = gray.load()

    y_start = int(work_h * 0.10)
    y_end = max(y_start + 1, int(work_h * 0.90))

    col_energy: list[float] = []
    span_y = float(y_end - y_start)
    for x in range(work_w):
        total = 0
        prev = pixels[x, y_start]
        for y in range(y_start + 1, y_end):
            cur = pixels[x, y]
            total += abs(cur - prev)
            prev = cur
        col_energy.append(total / span_y)

    smoothed = [
        sum(col_energy[max(0, x - 2) : min(work_w, x + 3)])
        / float(min(work_w, x + 3) - max(0, x - 2))
        for x in range(work_w)
    ]

    x_lo = max(1, int(work_w * search_range[0]))
    x_hi = min(work_w - 1, int(work_w * search_range[1]))
    if x_lo >= x_hi:
        return None

    best_x = min(range(x_lo, x_hi), key=lambda x: smoothed[x])
    gutter_energy = smoothed[best_x]

    left_band = sorted(smoothed[int(work_w * 0.12) : int(work_w * 0.35)])
    right_band = sorted(smoothed[int(work_w * 0.65) : int(work_w * 0.88)])
    if not left_band or not right_band:
        return None

    left_energy = left_band[int(len(left_band) * 0.75)]
    right_energy = right_band[int(len(right_band) * 0.75)]
    min_side = min(left_energy, right_energy)
    if min_side < 2.0:
        return None

    if gutter_energy <= min_side * 0.30:
        return int(round(best_x / scale))
    return None


def detect_column_gutter_x(
    img: Image.Image,
    *,
    search_range: tuple[float, float] = (0.43, 0.57),
) -> tuple[int, int] | None:
    """Detect ``(split_x, y_col_top)`` for a 2-column page, preserving any full-width title above."""
    w, h = img.size
    if w <= 100 or h <= 100:
        return None
    work_w = min(w, 500)
    scale = work_w / float(w)
    work_h = max(40, int(round(h * scale)))
    gray = np.array(img.convert("L").resize((work_w, work_h), Image.BILINEAR))

    y0, y1 = int(work_h * 0.10), int(work_h * 0.90)
    body = gray[y0:y1, :]
    dark = (body < 210).astype(np.float32)

    left_row_ink = dark[:, int(work_w * 0.10) : int(work_w * 0.42)].mean(axis=1)
    right_row_ink = dark[:, int(work_w * 0.58) : int(work_w * 0.90)].mean(axis=1)
    # Require balanced ink on both halves (prevents splitting TOC pages with tiny right-side page numbers)
    two_sided_rows = (
        (left_row_ink > 0.02)
        & (right_row_ink > 0.02)
        & (left_row_ink <= right_row_ink * 2.6)
        & (right_row_ink <= left_row_ink * 2.6)
    )
    n_two_sided = int(two_sided_rows.sum())
    if n_two_sided < max(12, int((y1 - y0) * 0.16)):
        return None

    x_lo = max(1, int(work_w * search_range[0]))
    x_hi = min(work_w - 1, int(work_w * search_range[1]))
    if x_lo >= x_hi:
        return None

    two_sided_dark = dark[two_sided_rows, :]
    best_x = None
    best_clean_frac = 0.0
    # Require a wide (~2.6% page width = 13px at work_w=500) gutter so normal word spaces never trigger
    half_w = max(5, int(round(work_w * 0.013)))
    for x in range(x_lo, x_hi):
        strip = two_sided_dark[:, max(0, x - half_w) : min(work_w, x + half_w + 1)]
        clean_frac = float((strip.mean(axis=1) < 0.005).mean())
        if clean_frac > best_clean_frac:
            best_clean_frac = clean_frac
            best_x = x

    if best_x is None:
        return None

    # Check for a contiguous 2-column vertical run (>= 24% of page height) where >= 88% of rows
    # have a clean wide gutter AND both sides have balanced text.
    full_strip = (gray[:, max(0, best_x - half_w) : min(work_w, best_x + half_w + 1)] < 210).mean(axis=1)
    full_left = (gray[:, int(work_w * 0.10) : int(work_w * 0.42)] < 210).mean(axis=1)
    full_right = (gray[:, int(work_w * 0.58) : int(work_w * 0.90)] < 210).mean(axis=1)
    is_col_row = (
        (full_strip < 0.005)
        & (full_left > 0.015)
        & (full_right > 0.015)
        & (full_left <= full_right * 2.8)
        & (full_right <= full_left * 2.8)
    )
    # Also allow inter-line whitespace rows inside a 2-column region (where strip is still white)
    is_gutter_white = full_strip < 0.005

    win = max(15, int(round(work_h * 0.24)))
    found_run = False
    for ry in range(int(work_h * 0.08), max(int(work_h * 0.09), work_h - win)):
        if is_gutter_white[ry : ry + win].mean() >= 0.90 and is_col_row[ry : ry + win].sum() >= max(8, int(win * 0.22)):
            found_run = True
            break
    if not found_run:
        return None

    # First row where the 2-column gutter starts (so full-width titles above stay unsplit)
    y_col_top_work = 0
    for ry in range(int(work_h * 0.08), int(work_h * 0.85)):
        if is_col_row[ry : min(work_h, ry + 12)].sum() >= 6 and is_gutter_white[ry : min(work_h, ry + 16)].mean() >= 0.85:
            y_col_top_work = max(0, ry - 4)
            break

    split_x = int(round(best_x / scale))
    y_col_top = int(round(y_col_top_work / scale))
    if y_col_top > int(h * 0.14):
        above_center_ink = float(full_strip[int(work_h * 0.06) : y_col_top_work].mean()) if y_col_top_work > int(work_h * 0.06) else 0.0
        if above_center_ink < 0.01:
            y_col_top = 0
    else:
        y_col_top = 0

    return (split_x, y_col_top)
