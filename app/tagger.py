"""Semantic layout, multi-column XY-cut reading order, figure detector, and book metadata tagger.

Supported book tags (12):
  - ``book_title``  : Main book title (on cover/title page or inferred across book)
  - ``author``      : Author / translator name (cover/title page, explicit prefix, or end signature)
  - ``heading_1``   : Major chapter / part / frontmatter title (H1)
  - ``heading_2``   : Section / story / subtitle heading (H2)
  - ``heading_3``   : Subheading / numbered subsection (H3)
  - ``header``      : Running header in top margin
  - ``footer``      : Running footer, catchword/signature mark, or footnote in bottom margin
  - ``page_number`` : Myanmar (၀-၉) or ASCII (0-9) page numbers
  - ``figure``      : Illustrations, photos, drawings, charts detected visually on the page
  - ``caption``     : Figure / illustration / table caption
  - ``watermark``   : Website URLs/domains, dark/colored stamps, tilted overlays, side-margin stamps
  - ``body``        : Main reading paragraphs
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any

import cv2
import numpy as np

ALL_TAGS: tuple[str, ...] = (
    "book_title",
    "author",
    "heading_1",
    "heading_2",
    "heading_3",
    "header",
    "page_number",
    "footer",
    "table",
    "figure",
    "caption",
    "watermark",
    "body",
)

NOISE_TAGS: frozenset[str] = frozenset({"watermark", "header", "footer", "page_number"})

_MYANMAR_LETTER_RE = re.compile(r"[\u1000-\u103f\u1050-\u109f]")
_ASCII_ALPHA_RE = re.compile(r"[A-Za-z]")

# URLs, domains, and common Myanmar scanned-book watermark brands
_WATERMARK_TEXT_RE = re.compile(
    r"(?:"
    r"https?://|www\s*\.|"
    r"\b[a-z0-9_-]+\s*\.\s*(?:com|org|net|mm|info|io|me|co|edu|gov)\b|"
    r"(?:^|\s)\.\s*(?:com|org|net|mm)\b|"
    r"@[a-z0-9_.-]{3,}|"
    r"burmese\s*classic|"
    r"mm\s*cyber|myanmar\s*cyber|"
    r"shwe\s*eain\s*si|"
    r"save\s*the\s*library|"
    r"on\s*air\s*mm|"
    r"myanmar\s*book\s*shop|freemyanmar|"
    r"scanned\s*by|uploaded\s*by|digitized\s*by|"
    r"facebook\s*\.\s*com|t\s*\.\s*me\s*/|wattpad|scribd"
    r")",
    re.IGNORECASE,
)

# Page numbers: Myanmar digits (၀-၉), ASCII digits (0-9), optional wrappers or page prefix
_DECORATION_STRIP_RE = re.compile(r"^[\s\-–—_•*.,()\[\]{}/|\\~:«»]+|[\s\-–—_•*.,()\[\]{}/|\\~:«»]+$")
_PURE_DIGITS_RE = re.compile(r"^[\u1040-\u10490-9]+$")
_DIGITS_WITH_WA_ZERO_RE = re.compile(r"^(?=.*[\u1040-\u10490-9])[\u1040-\u10490-9\u101d]{1,4}$")
_EXPLICIT_PAGE_PREFIX_RE = re.compile(
    r"^(?:စာမျက်နှာ|စာ|နှာ|page|pg\.?|p\.?)\s*[-:.]?\s*[\u1040-\u10490-9\u101d]{1,5}$",
    re.IGNORECASE,
)

# Explicit H1 chapter / part / frontmatter headings
_EXPLICIT_H1_RE = re.compile(
    r"^(?:"
    r"အခန်း\s*[\(（\[]?\s*[\u1040-\u10490-9က-အ]+\s*[\)）\]]?(?:\s*[-–—:]\s*.{1,35})?|"
    r"အပိုင်း\s*[\(（\[]?\s*[\u1040-\u10490-9က-အ]+\s*[\)）\]]?(?:\s*[-–—:]\s*.{1,35})?|"
    r"အမှာစာ|စကားချီး|နိဒါန်း|မာတိကာ|နိဂုံး|ကျမ်းကိုးစာရင်း|ကျမ်းကိုး|"
    r"(?:ပထမ|ဒုတိယ|တတိယ|စတုတ္ထ|ပဉ္စမ)\s*(?:ပိုင်း|တွဲ|ခန်း)"
    r")$"
)

# Explicit H3 numbered / lettered subheadings (e.g. "၁။ အခြေခံသဘော", "(က) ...", "၁.၂ ...")
_EXPLICIT_H3_RE = re.compile(
    r"^(?:"
    r"[\(（\[]\s*[\u1040-\u10490-9က-အa-zA-Z]{1,3}\s*[\)）\]]\s+.{2,44}|"
    r"[\u1040-\u10490-9]{1,2}(?:\.[\u1040-\u10490-9]{1,2})+\s+.{2,44}|"
    r"[\u1040-\u10490-9]{1,2}\s*[။.)]\s+.{2,38}"
    r")$"
)

# Explicit Author / Translator patterns
_EXPLICIT_AUTHOR_PREFIX_RE = re.compile(
    r"^(?:ရေးသူ|စာရေးသူ|ပြုစုသူ|ဘာသာပြန်သူ|ဘာသာပြန်|မူရင်းစာရေးသူ|မူရင်းရေးသူ|စီစဉ်သူ|တည်းဖြတ်သူ)\s*[-–—:။]\s*(.{2,40})$"
)
_EXPLICIT_AUTHOR_SUFFIX_RE = re.compile(
    r"^(.{2,32}?)\s*(?:ရေးသားသည်|ရေးသည်|ဘာသာပြန်သည်|ဘာသာပြန်ဆိုသည်|ပြုစုသည်|\(ဘာသာပြန်\))$"
)

# Genre / edition / publisher terms on cover & title pages (not author names)
_COVER_NON_AUTHOR_RE = re.compile(
    r"(?:"
    r"ဝတ္ထုတို|ဝတ္ထုရှည်|လုံးချင်းဝတ္ထု|ဝတ္ထုများ|ဆောင်းပါး|ကဗျာများ|အက်ဆေး|မှတ်တမ်း|"
    r"အကြိမ်|ပုံနှိပ်|ထုတ်ဝေ|စာပေတိုက်|စာအုပ်တိုက်|စာပေ|ဖြန့်ချိ|မူပိုင်|တန်ဖိုး|ကျပ်|"
    r"edition|press|publishing|copyright|\b(?:19|20)\d{2}\b"
    r")",
    re.IGNORECASE,
)

# Explicit figure / table caption starter
_CAPTION_PREFIX_RE = re.compile(
    r"^(?:ပုံ|ဓာတ်ပုံ|ဇယား|ပုံစံ|fig\.?|figure|photo|plate|table)\s*[\(（\[]?\s*[\u1040-\u10490-9a-zA-Z-]{0,6}",
    re.IGNORECASE,
)

# Bottom printer signature / catchword (e.g. "၂-မအိမ်ကံ")
_BOTTOM_SIGNATURE_RE = re.compile(r"^[\u1040-\u10490-9]{1,3}\s*[-–—.]\s*.{2,28}$")


@dataclass
class RawLineObservation:
    poly: np.ndarray
    crop_bgr: np.ndarray
    text: str
    score: float


@dataclass
class TaggedLine:
    text: str
    tag: str
    score: float
    bbox: list[int]          # [x1, y1, x2, y2] in subpage pixels
    norm_bbox: list[float]   # [nx1, ny1, nx2, ny2] in 0..1 on full original page
    reading_order: int = 1
    column: int = 1
    reason: str = ""
    badge_group: int | None = None
    rows: list[list[str]] | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d["badge_group"] is None:
            d.pop("badge_group", None)
        if d["rows"] is None:
            d.pop("rows", None)
        return d


def _normalize_key(text: str) -> str:
    return re.sub(r"[\s\u1040-\u10490-9\-–—_.,()\[\]]+", "", text.lower())


def _clean_author_value(text: str) -> str:
    s = text.strip()
    m = _EXPLICIT_AUTHOR_PREFIX_RE.match(s)
    if m:
        return m.group(1).strip()
    m2 = _EXPLICIT_AUTHOR_SUFFIX_RE.match(s)
    if m2:
        return m2.group(1).strip()
    return s


# ---------------------------------------------------------------------------
# Multi-Column Recursive XY-Cut Reading Order
# ---------------------------------------------------------------------------

def _boxes_from_polys(polys: list[np.ndarray]) -> list[tuple[int, int, int, int]]:
    out: list[tuple[int, int, int, int]] = []
    for p in polys:
        pts = np.asarray(p, dtype=np.float32).reshape(-1, 2)
        x1, y1 = pts.min(axis=0)
        x2, y2 = pts.max(axis=0)
        out.append((int(round(float(x1))), int(round(float(y1))), int(round(float(x2))), int(round(float(y2)))))
    return out


def _sort_single_column_indices(
    indices: list[int],
    bboxes: list[tuple[int, int, int, int]],
    med_h: float,
) -> list[int]:
    """Sort boxes within a single column top-to-bottom, grouping same-baseline fragments left-to-right."""
    if len(indices) <= 1:
        return list(indices)
    row_thresh = max(6.0, med_h * 0.52)
    by_cy = sorted(indices, key=lambda i: 0.5 * (bboxes[i][1] + bboxes[i][3]))
    rows: list[list[int]] = []
    for idx in by_cy:
        cy = 0.5 * (bboxes[idx][1] + bboxes[idx][3])
        if not rows:
            rows.append([idx])
            continue
        ref_cy = 0.5 * (bboxes[rows[-1][0]][1] + bboxes[rows[-1][0]][3])
        if abs(cy - ref_cy) <= row_thresh:
            rows[-1].append(idx)
        else:
            rows.append([idx])
    ordered: list[int] = []
    for r in rows:
        r.sort(key=lambda i: bboxes[i][0])
        ordered.extend(r)
    return ordered


def _xy_cut_recursive(
    indices: list[int],
    bboxes: list[tuple[int, int, int, int]],
    med_h: float,
    depth: int = 0,
) -> list[tuple[int, int]]:
    """Return ``[(box_index, column_1based), ...]`` in multi-column XY-cut reading order."""
    if len(indices) <= 1 or depth > 12:
        return [(i, 1) for i in indices]

    # 1. Horizontal Y-cut: split across full-width horizontal whitespace gaps
    sorted_y = sorted(indices, key=lambda i: bboxes[i][1])
    y_groups: list[list[int]] = [[sorted_y[0]]]
    running_max_y2 = bboxes[sorted_y[0]][3]
    min_y_gap = max(2.0, med_h * 0.12)

    for idx in sorted_y[1:]:
        y1, y2 = bboxes[idx][1], bboxes[idx][3]
        if y1 >= running_max_y2 + min_y_gap:
            y_groups.append([idx])
            running_max_y2 = y2
        else:
            y_groups[-1].append(idx)
            running_max_y2 = max(running_max_y2, y2)

    if len(y_groups) > 1:
        result: list[tuple[int, int]] = []
        for grp in y_groups:
            result.extend(_xy_cut_recursive(grp, bboxes, med_h, depth + 1))
        return result

    # 2. Vertical X-cut: detect multi-column gutters within this horizontal band
    band_x1 = min(bboxes[i][0] for i in indices)
    band_x2 = max(bboxes[i][2] for i in indices)
    band_w = band_x2 - band_x1
    min_gutter_w = max(6, int(round(med_h * 0.30)))

    if band_w >= max(160, int(med_h * 6.0)) and len(indices) >= 2:
        def _find_gutter_runs(occ_arr: np.ndarray, max_occ: int, margin_frac: float) -> list[tuple[int, int]]:
            margin = int(band_w * margin_frac)
            runs: list[tuple[int, int]] = []
            cur_start: int | None = None
            for x in range(margin, max(margin, band_w - margin)):
                if occ_arr[x] <= max_occ:
                    if cur_start is None:
                        cur_start = x
                else:
                    if cur_start is not None:
                        if (x - cur_start) >= min_gutter_w:
                            runs.append((cur_start, x))
                        cur_start = None
            if cur_start is not None and (band_w - margin - cur_start) >= min_gutter_w:
                runs.append((cur_start, band_w - margin))
            return runs

        # Pass A: Strict zero-occupancy gutter across all boxes
        occ = np.zeros(band_w + 1, dtype=np.int32)
        for i in indices:
            lx1 = max(0, bboxes[i][0] - band_x1)
            lx2 = min(band_w, bboxes[i][2] - band_x1)
            if lx2 > lx1:
                occ[lx1:lx2] += 1

        zero_runs = _find_gutter_runs(occ, max_occ=0, margin_frac=0.14)
        split_xs = [band_x1 + int(0.5 * (a + b)) for a, b in zero_runs]

        # Pass B: If a spanning title/footer or 1-2 noisy boxes bridge a narrow gutter,
        # look for a deep near-zero valley among column-width boxes.
        spanning_top: list[int] = []
        spanning_bot: list[int] = []
        active_indices = indices
        if not split_xs and len(indices) >= 6 and band_w >= max(200, int(med_h * 8.0)):
            col_sized = [
                i for i in indices
                if (bboxes[i][2] - bboxes[i][0]) <= 0.60 * band_w
                and (bboxes[i][3] - bboxes[i][1]) <= 1.8 * med_h
            ]
            if len(col_sized) >= 6:
                occ_col = np.zeros(band_w + 1, dtype=np.int32)
                for i in col_sized:
                    lx1 = max(0, bboxes[i][0] - band_x1)
                    lx2 = min(band_w, bboxes[i][2] - band_x1)
                    if lx2 > lx1:
                        occ_col[lx1:lx2] += 1
                max_allow = max(2, int(0.10 * len(col_sized)))
                valley_runs = _find_gutter_runs(occ_col, max_occ=max_allow, margin_frac=0.20)
                if valley_runs:
                    # Pick the cleanest valley (lowest mean occupancy, then widest, then closest to center)
                    best_run = min(
                        valley_runs,
                        key=lambda r: (
                            float(np.mean(occ_col[r[0] : r[1]])),
                            -(r[1] - r[0]),
                            abs(0.5 * (r[0] + r[1]) - 0.5 * band_w),
                        ),
                    )
                    cand_x = band_x1 + int(0.5 * (best_run[0] + best_run[1]))
                    left_cnt = sum(1 for i in col_sized if bboxes[i][2] <= cand_x + 4)
                    right_cnt = sum(1 for i in col_sized if bboxes[i][0] >= cand_x - 4)
                    if left_cnt >= 3 and right_cnt >= 3:
                        split_xs = [cand_x]
                        # Separate wide spanning boxes (titles above / merged lines below) from columns
                        non_span: list[int] = []
                        col_ys = [0.5 * (bboxes[i][1] + bboxes[i][3]) for i in col_sized if bboxes[i][2] <= cand_x + 4 or bboxes[i][0] >= cand_x - 4]
                        mid_col_y = float(np.median(col_ys)) if col_ys else 0.0
                        for i in indices:
                            bw = bboxes[i][2] - bboxes[i][0]
                            left_ext = cand_x - bboxes[i][0]
                            right_ext = bboxes[i][2] - cand_x
                            crosses_both = left_ext >= 0.15 * band_w and right_ext >= 0.15 * band_w
                            if crosses_both and bw > 0.28 * band_w:
                                cy = 0.5 * (bboxes[i][1] + bboxes[i][3])
                                if cy <= mid_col_y:
                                    spanning_top.append(i)
                                else:
                                    spanning_bot.append(i)
                            else:
                                non_span.append(i)
                        active_indices = non_span

        if split_xs:
            col_buckets: list[list[int]] = [[] for _ in range(len(split_xs) + 1)]
            for i in active_indices:
                cx = 0.5 * (bboxes[i][0] + bboxes[i][2])
                col_idx = 0
                while col_idx < len(split_xs) and cx > split_xs[col_idx]:
                    col_idx += 1
                col_buckets[col_idx].append(i)

            non_empty = [b for b in col_buckets if b]
            if len(non_empty) >= 2:
                col_out: list[tuple[int, int]] = []
                if spanning_top:
                    for idx in _sort_single_column_indices(spanning_top, bboxes, med_h):
                        col_out.append((idx, 1))
                for col_num, bucket in enumerate(non_empty, 1):
                    sub = _xy_cut_recursive(bucket, bboxes, med_h, depth + 1)
                    col_out.extend((item_idx, col_num) for item_idx, _ in sub)
                if spanning_bot:
                    for idx in _sort_single_column_indices(spanning_bot, bboxes, med_h):
                        col_out.append((idx, 1))
                return col_out

    # 3. Base single-column block
    ordered_single = _sort_single_column_indices(indices, bboxes, med_h)
    return [(i, 1) for i in ordered_single]


def sort_polys_multicolumn(polys: list[np.ndarray]) -> list[np.ndarray]:
    """Sort raw text polygons in multi-column XY-cut reading order."""
    if len(polys) <= 1:
        return list(polys)
    bboxes = _boxes_from_polys(polys)
    heights = [max(1, b[3] - b[1]) for b in bboxes]
    med_h = float(np.median(heights)) if heights else 24.0
    ordered_pairs = _xy_cut_recursive(list(range(len(polys))), bboxes, med_h)
    return [polys[idx] for idx, _ in ordered_pairs]


# ---------------------------------------------------------------------------
# Ruled & Borderless Table Detection + 2D Cell Grid Reconstruction
# ---------------------------------------------------------------------------

def detect_ruled_table_regions(page_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Detect bordered/grid tables via horizontal & vertical morphological line intersections."""
    ph, pw = page_bgr.shape[:2]
    if ph < 120 or pw < 120:
        return []

    max_side = 1000.0
    scale = min(1.0, max_side / float(max(ph, pw)))
    sw = max(64, int(round(pw * scale)))
    sh = max(64, int(round(ph * scale)))
    small = cv2.resize(page_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    bw = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 19, 10
    )
    # Mask outer 2% border to ignore page scan frame lines
    bx, by = max(2, int(sw * 0.02)), max(2, int(sh * 0.02))
    bw[:by, :] = 0
    bw[sh - by :, :] = 0
    bw[:, :bx] = 0
    bw[:, sw - bx :] = 0

    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(26, sw // 12), 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(22, sh // 16)))
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel)
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN, v_kernel)

    joints = cv2.bitwise_and(horiz, vert)
    grid = cv2.dilate(cv2.bitwise_or(horiz, vert), cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(grid, connectivity=8)
    tables: list[tuple[int, int, int, int]] = []

    for lbl in range(1, num_labels):
        rx = int(stats[lbl, cv2.CC_STAT_LEFT])
        ry = int(stats[lbl, cv2.CC_STAT_TOP])
        rw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        rh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        if rw < 0.18 * sw or rh < 0.06 * sh:
            continue
        roi_joints = cv2.bitwise_and(joints[ry : ry + rh, rx : rx + rw], (labels[ry : ry + rh, rx : rx + rw] == lbl).astype(np.uint8) * 255)
        n_joint_cc, _, _, _ = cv2.connectedComponentsWithStats(
            cv2.dilate(roi_joints, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))),
            connectivity=8,
        )
        # At least 4 grid intersections (e.g. >= 2x2 or 3x2 ruled grid)
        if (n_joint_cc - 1) < 4:
            continue
        ox1 = max(0, int(round(rx / scale)))
        oy1 = max(0, int(round(ry / scale)))
        ox2 = min(pw, int(round((rx + rw) / scale)))
        oy2 = min(ph, int(round((ry + rh) / scale)))
        tables.append((ox1, oy1, ox2, oy2))

    return tables


def detect_borderless_table_regions(
    feats: list[dict[str, Any]],
    skip_mask: list[bool],
    body_w: float,
    med_h: float,
) -> list[tuple[int, int, int, int]]:
    """Detect borderless aligned multi-cell tables while avoiding 2-column prose false positives."""
    pool = [f for i, f in enumerate(feats) if not skip_mask[i]]
    if len(pool) < 6:
        return []

    by_y = sorted(pool, key=lambda d: d["cy"])
    row_tol = max(6.0, med_h * 0.56)
    rows: list[list[dict[str, Any]]] = []
    for item in by_y:
        if not rows or abs(item["cy"] - rows[-1][0]["cy"]) > row_tol:
            rows.append([item])
        else:
            rows[-1].append(item)

    def _is_tabular_row(r: list[dict[str, Any]]) -> bool:
        if len(r) >= 3:
            return max(c["w"] for c in r) <= 0.46 * body_w
        if len(r) == 2:
            c0, c1 = sorted(r, key=lambda d: d["x1"])
            gap = c1["x1"] - c0["x2"]
            # Short cell values with clear column separation (not wide 2-column prose lines)
            return (
                gap >= 1.2 * med_h
                and max(c0["w"], c1["w"]) <= 0.33 * body_w
                and max(len(c0["text"]), len(c1["text"])) <= 18
            )
        return False

    regions: list[tuple[int, int, int, int]] = []
    run: list[list[dict[str, Any]]] = []

    def _flush_run(cur_run: list[list[dict[str, Any]]]) -> None:
        if len(cur_run) < 3:
            return
        cells = [c for r in cur_run for c in r]
        x1 = min(c["x1"] for c in cells)
        y1 = min(c["y1"] for c in cells)
        x2 = max(c["x2"] for c in cells)
        y2 = max(c["y2"] for c in cells)
        regions.append((x1, y1, x2, y2))

    for r in rows:
        if _is_tabular_row(r):
            if run:
                prev_y2 = max(c["y2"] for c in run[-1])
                cur_y1 = min(c["y1"] for c in r)
                if (cur_y1 - prev_y2) > 2.6 * med_h:
                    _flush_run(run)
                    run = [r]
                else:
                    run.append(r)
            else:
                run = [r]
        else:
            _flush_run(run)
            run = []
    _flush_run(run)
    return regions


def _cluster_line_positions(mask_1d: np.ndarray, min_gap: int = 6) -> list[float]:
    """Group contiguous True indices in a 1D mask into single center coordinates."""
    idxs = np.flatnonzero(mask_1d)
    if idxs.size == 0:
        return []
    clusters: list[list[int]] = [[int(idxs[0])]]
    for idx in idxs[1:]:
        v = int(idx)
        if v - clusters[-1][-1] <= min_gap:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return [float(np.mean(c)) for c in clusters]


def _detect_table_grid_lines(
    table_bgr: np.ndarray,
    med_h: float,
) -> tuple[list[float], list[float]]:
    """Detect horizontal row dividers (Y) and vertical column dividers (X) in a table crop."""
    if table_bgr is None or table_bgr.size == 0:
        return [], []
    th, tw = table_bgr.shape[:2]
    if th < 24 or tw < 24:
        return [], []

    gray = cv2.cvtColor(table_bgr, cv2.COLOR_BGR2GRAY) if table_bgr.ndim == 3 else table_bgr
    bw = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 19, 10
    )

    h_klen = max(20, tw // 8)
    v_klen = max(20, th // 6)
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (h_klen, 1))
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, v_klen))
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel)
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN, v_kernel)

    # Projection across table width/height to tolerate slightly broken scanned lines
    h_proj = (horiz > 0).mean(axis=1)
    v_proj = (vert > 0).mean(axis=0)
    min_gap = max(5, int(round(med_h * 0.28)))

    h_lines = _cluster_line_positions(h_proj >= 0.45, min_gap=min_gap)
    v_lines = _cluster_line_positions(v_proj >= 0.45, min_gap=min_gap)
    return h_lines, v_lines


def _build_bands(dividers: list[float], total_size: float, min_band: float) -> list[tuple[float, float]]:
    """Turn sorted 1D divider positions into contiguous non-tiny [start, end) bands."""
    if not dividers:
        return []
    pts = sorted(float(d) for d in dividers)
    if pts[0] > min_band:
        pts.insert(0, 0.0)
    if total_size - pts[-1] > min_band:
        pts.append(float(total_size))
    bands: list[tuple[float, float]] = []
    for a, b in zip(pts, pts[1:]):
        if (b - a) >= min_band:
            bands.append((a, b))
    return bands


def _assign_band_index(pos: float, bands: list[tuple[float, float]]) -> int:
    for idx, (a, b) in enumerate(bands):
        if a <= pos < b:
            return idx
    if pos < bands[0][0]:
        return 0
    return len(bands) - 1


def _cluster_column_intervals(cell_feats: list[dict[str, Any]], med_h: float) -> list[list[float]]:
    """Cluster horizontal cell intervals [x1, x2] into column spans."""
    intervals = sorted([(float(c["x1"]), float(c["x2"])) for c in cell_feats], key=lambda t: t[0])
    col_spans: list[list[float]] = []
    min_sep = max(6.0, med_h * 0.35)
    for x1, x2 in intervals:
        if not col_spans:
            col_spans.append([x1, x2])
            continue
        prev = col_spans[-1]
        overlap = min(prev[1], x2) - max(prev[0], x1)
        if overlap > -min_sep:
            # Merge into existing column if substantial overlap; avoid merging distinct adjacent cols
            if overlap >= 0.20 * min(max(1.0, prev[1] - prev[0]), max(1.0, x2 - x1)):
                prev[0] = min(prev[0], x1)
                prev[1] = max(prev[1], x2)
            else:
                col_spans.append([x1, x2])
        else:
            col_spans.append([x1, x2])
    return col_spans


def reconstruct_table_markdown(
    cell_feats: list[dict[str, Any]],
    med_h: float,
    *,
    table_bgr: np.ndarray | None = None,
    table_offset: tuple[float, float] = (0.0, 0.0),
) -> tuple[list[list[str]], str]:
    """Reconstruct a 2D ``rows`` matrix and Markdown pipe table from cell bounding boxes.

    When ``table_bgr`` is supplied and ruled horizontal (and optionally vertical)
    grid lines are detected, rows (and columns) are sliced by those pixel dividers
    so multi-line wrapped text inside a single cell stays in the same row.
    """
    if not cell_feats:
        return [], ""

    ox, oy = float(table_offset[0]), float(table_offset[1])
    row_bands: list[tuple[float, float]] = []
    col_bands: list[tuple[float, float]] = []
    if table_bgr is not None and table_bgr.size > 0:
        th, tw = table_bgr.shape[:2]
        h_lines, v_lines = _detect_table_grid_lines(table_bgr, med_h)
        min_row_h = max(6.0, med_h * 0.45)
        min_col_w = max(8.0, med_h * 0.50)
        cand_row_bands = _build_bands(h_lines, float(th), min_row_h)
        cand_col_bands = _build_bands(v_lines, float(tw), min_col_w)
        # Only use grid-line slicing when there is at least one internal divider
        if len(cand_row_bands) >= 2:
            row_bands = cand_row_bands
        if len(cand_col_bands) >= 2:
            col_bands = cand_col_bands

    # 1. Group cells into horizontal rows (grid-line slicing if available, else Y clustering)
    if row_bands:
        buckets: list[list[dict[str, Any]]] = [[] for _ in range(len(row_bands))]
        for c in cell_feats:
            r_idx = _assign_band_index(float(c["cy"]) - oy, row_bands)
            buckets[r_idx].append(c)
        raw_rows = [b for b in buckets if b]
    else:
        by_y = sorted(cell_feats, key=lambda d: d["cy"])
        row_tol = max(6.0, med_h * 0.58)
        raw_rows = []
        for c in by_y:
            if not raw_rows or abs(c["cy"] - np.mean([x["cy"] for x in raw_rows[-1]])) > row_tol:
                raw_rows.append([c])
            else:
                raw_rows[-1].append(c)

    # 2. Group columns (vertical grid-line slicing if available, else X-interval clustering)
    use_col_bands = bool(col_bands)
    if use_col_bands:
        num_cols = len(col_bands)
        col_spans: list[list[float]] = []
        col_centers: list[float] = []
    else:
        col_spans = _cluster_column_intervals(cell_feats, med_h)
        num_cols = max(1, len(col_spans))
        col_centers = [0.5 * (a + b) for a, b in col_spans]

    line_y_bucket = max(4.0, med_h * 0.40)
    matrix: list[list[str]] = []
    row_cys: list[float] = []
    for r in raw_rows:
        row_cells: list[list[dict[str, Any]]] = [[] for _ in range(num_cols)]
        for c in r:
            if use_col_bands:
                best_col = _assign_band_index(float(c["cx"]) - ox, col_bands)
            else:
                # Match cell to column with largest X overlap or nearest center
                best_col = min(
                    range(num_cols),
                    key=lambda k: (
                        -max(0.0, min(col_spans[k][1], float(c["x2"])) - max(col_spans[k][0], float(c["x1"]))),
                        abs(c["cx"] - col_centers[k]),
                    ),
                )
            val = c["text"].replace("|", "¦").strip()
            if val:
                row_cells[best_col].append(c)

        joined_row: list[str] = []
        for parts in row_cells:
            parts.sort(key=lambda d: (round(float(d["cy"]) / line_y_bucket), float(d["x1"])))
            joined_row.append(" ".join(p["text"].replace("|", "¦").strip() for p in parts))
        matrix.append(joined_row)
        row_cys.append(float(np.mean([float(c["cy"]) for c in r])))

    # 3. For tables without internal horizontal dividers, merge sparse wrapped continuation rows
    #    (e.g. a 2-line header where line 2 only populates 1 column while the rest are blank).
    if not row_bands and len(matrix) >= 2 and num_cols >= 2:
        merged_matrix: list[list[str]] = [matrix[0]]
        merged_cys: list[float] = [row_cys[0]]
        for row, cy in zip(matrix[1:], row_cys[1:]):
            prev = merged_matrix[-1]
            cur_filled = [k for k, v in enumerate(row) if v]
            prev_filled = [k for k, v in enumerate(prev) if v]
            dy = cy - merged_cys[-1]
            is_sparse_cont = (
                bool(cur_filled)
                and len(cur_filled) <= max(1, len(prev_filled) // 2)
                and len(cur_filled) < len(prev_filled)
                and all(bool(prev[k]) for k in cur_filled)
                and 0.0 <= dy <= max(28.0, med_h * 2.2)
            )
            if is_sparse_cont:
                for k in cur_filled:
                    prev[k] = f"{prev[k]} {row[k]}".strip()
                merged_cys[-1] = cy
            else:
                merged_matrix.append(row)
                merged_cys.append(cy)
        matrix = merged_matrix

    # Drop completely empty columns if any
    keep_cols = [k for k in range(num_cols) if any(row[k] for row in matrix)]
    if keep_cols:
        matrix = [[row[k] for k in keep_cols] for row in matrix]

    if not matrix:
        return [], ""

    ncol = len(matrix[0])
    md_lines = [
        "| " + " | ".join(matrix[0]) + " |",
        "| " + " | ".join(["---"] * ncol) + " |",
    ]
    for row in matrix[1:]:
        md_lines.append("| " + " | ".join(row) + " |")
    return matrix, "\n".join(md_lines)


# ---------------------------------------------------------------------------
# Visual Figure / Illustration Region Detector
# ---------------------------------------------------------------------------

def detect_figure_regions(
    page_bgr: np.ndarray,
    text_bboxes: list[tuple[int, int, int, int]],
    med_h: float,
) -> list[tuple[int, int, int, int]]:
    """Detect non-text illustration, photo, diagram, or artwork regions on ``page_bgr``."""
    ph, pw = page_bgr.shape[:2]
    if ph < 120 or pw < 120:
        return []

    max_side = 800.0
    scale = min(1.0, max_side / float(max(ph, pw)))
    sw = max(32, int(round(pw * scale)))
    sh = max(32, int(round(ph * scale)))
    small = cv2.resize(page_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    # Build mask of known text boxes so paragraphs never trigger as figures
    text_mask = np.zeros((sh, sw), dtype=np.uint8)
    pad = max(3, int(round(med_h * scale * 0.35)))
    for x1, y1, x2, y2 in text_bboxes:
        sx1 = max(0, int(round(x1 * scale)) - pad)
        sy1 = max(0, int(round(y1 * scale)) - pad)
        sx2 = min(sw, int(round(x2 * scale)) + pad)
        sy2 = min(sh, int(round(y2 * scale)) + pad)
        text_mask[sy1:sy2, sx1:sx2] = 255

    # Combine edge density + dark/midtone foreground against paper background
    paper_bg = float(np.percentile(gray, 82))
    ink_fg = (gray < max(55.0, paper_bg - 34.0)).astype(np.uint8) * 255
    edges = cv2.Canny(gray, 55, 145)
    visual = cv2.bitwise_or(ink_fg, edges)

    # Zero out text regions and outer 3% scanner border/gutter shadows
    visual[text_mask > 0] = 0
    bx = max(2, int(round(sw * 0.035)))
    by = max(2, int(round(sh * 0.025)))
    visual[:by, :] = 0
    visual[sh - by :, :] = 0
    visual[:, :bx] = 0
    visual[:, sw - bx :] = 0

    # Morphological close to group strokes/halftones of an illustration, then open specks
    k_close = cv2.getStructuringElement(cv2.MORPH_RECT, (max(9, sw // 28), max(9, sh // 36)))
    k_open = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    closed = cv2.morphologyEx(visual, cv2.MORPH_CLOSE, k_close)
    cleaned = cv2.morphologyEx(closed, cv2.MORPH_OPEN, k_open)

    num_labels, _, stats, _ = cv2.connectedComponentsWithStats(cleaned, connectivity=8)
    page_area = float(sw * sh)
    figures: list[tuple[int, int, int, int]] = []

    for lbl in range(1, num_labels):
        rx = int(stats[lbl, cv2.CC_STAT_LEFT])
        ry = int(stats[lbl, cv2.CC_STAT_TOP])
        rw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        rh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        box_area = float(rw * rh)

        if rw < 0.16 * sw or rh < 0.085 * sh:
            continue
        if box_area < 0.028 * page_area or box_area > 0.92 * page_area:
            continue
        aspect = rw / float(max(1, rh))
        if aspect > 6.0 or aspect < 0.14:
            continue

        # Ensure genuine internal visual energy (reject smooth gutter/lighting gradients)
        roi_edges = edges[ry : ry + rh, rx : rx + rw]
        roi_visual = visual[ry : ry + rh, rx : rx + rw]
        edge_density = float((roi_edges > 0).mean())
        fg_density = float((roi_visual > 0).mean())
        if edge_density < 0.012 and fg_density < 0.045:
            continue

        # Reject if heavily overlapping text boxes
        roi_text = text_mask[ry : ry + rh, rx : rx + rw]
        if float((roi_text > 0).mean()) > 0.30:
            continue

        ox1 = max(0, int(round(rx / scale)))
        oy1 = max(0, int(round(ry / scale)))
        ox2 = min(pw, int(round((rx + rw) / scale)))
        oy2 = min(ph, int(round((ry + rh) / scale)))
        figures.append((ox1, oy1, ox2, oy2))

    return figures


# ---------------------------------------------------------------------------
# Cross-Page & Whole-Book Metadata Tracker
# ---------------------------------------------------------------------------

class CrossPageTagTracker:
    """Tracks recurring headers/footers/watermarks and extracts book-level title & author."""

    def __init__(self) -> None:
        self.top_counts: Counter[str] = Counter()
        self.top_raw_by_key: dict[str, str] = {}
        self.bottom_counts: Counter[str] = Counter()
        self.watermark_keys: set[str] = set()
        self.book_title: str | None = None
        self.author: str | None = None
        self.pages_seen: int = 0

    def get_metadata(self) -> dict[str, str | None]:
        title = self.book_title
        if not title and self.top_counts:
            # Infer book title from the most frequent recurring running header (>= 2 pages)
            best_key, cnt = self.top_counts.most_common(1)[0]
            if cnt >= 2:
                candidate = self.top_raw_by_key.get(best_key, "")
                if candidate and candidate != self.author:
                    title = candidate
        return {
            "book_title": title,
            "author": self.author,
        }

    def observe_and_refine(self, lines: list[TaggedLine], page_h: int) -> None:
        self.pages_seen += 1
        h = max(1, page_h)
        seen_top: set[str] = set()
        seen_bot: set[str] = set()

        for ln in lines:
            if ln.tag == "book_title" and not self.book_title and ln.text.strip():
                self.book_title = ln.text.strip()
            elif ln.tag == "author" and not self.author and ln.text.strip():
                self.author = _clean_author_value(ln.text)

            if ln.tag == "figure":
                continue
            key = _normalize_key(ln.text)
            if len(key) < 2:
                continue
            cy_rel = 0.5 * (ln.bbox[1] + ln.bbox[3]) / h
            if ln.tag == "watermark":
                self.watermark_keys.add(key)
            elif cy_rel <= 0.15:
                seen_top.add(key)
                self.top_raw_by_key.setdefault(key, ln.text.strip())
            elif cy_rel >= 0.85:
                seen_bot.add(key)

        for k in seen_top:
            self.top_counts[k] += 1
        for k in seen_bot:
            self.bottom_counts[k] += 1

        # Upgrade recurring lines across pages
        for ln in lines:
            if ln.tag == "figure":
                continue
            key = _normalize_key(ln.text)
            if len(key) < 3:
                continue
            if key in self.watermark_keys and ln.tag != "watermark":
                ln.tag = "watermark"
                ln.reason = "recurring_watermark"
                continue
            cy_rel = 0.5 * (ln.bbox[1] + ln.bbox[3]) / h
            if ln.tag in {"body", "heading_1", "heading_2", "heading_3"}:
                if cy_rel <= 0.15 and self.top_counts[key] >= 2:
                    ln.tag = "header"
                    ln.reason = "recurring_top_header"
                elif cy_rel >= 0.85 and self.bottom_counts[key] >= 2:
                    ln.tag = "footer"
                    ln.reason = "recurring_bottom_footer"


# ---------------------------------------------------------------------------
# Per-Line Geometry, Appearance, and Book Element Classification
# ---------------------------------------------------------------------------

def _poly_geometry(poly: np.ndarray) -> tuple[int, int, int, int, float, bool]:
    pts = np.asarray(poly, dtype=np.float32).reshape(-1, 2)
    x1, y1 = pts.min(axis=0)
    x2, y2 = pts.max(axis=0)
    ix1, iy1 = int(round(float(x1))), int(round(float(y1)))
    ix2, iy2 = int(round(float(x2))), int(round(float(y2)))
    if len(pts) >= 4:
        dx = float(pts[1][0] - pts[0][0])
        dy = float(pts[1][1] - pts[0][1])
        edge_w = math.hypot(dx, dy)
        edge_h = float(np.linalg.norm(pts[3] - pts[0]))
        is_vert = (edge_h / max(edge_w, 1.0)) >= 1.6 and edge_h > 60
        angle = math.degrees(math.atan2(dy, max(abs(dx), 1e-3))) if not is_vert else 90.0
    else:
        w = max(1, ix2 - ix1)
        h = max(1, iy2 - iy1)
        is_vert = (h / float(w)) >= 1.8 and h > 60
        angle = 90.0 if is_vert else 0.0
    return ix1, iy1, max(ix1 + 1, ix2), max(iy1 + 1, iy2), angle, is_vert


def _crop_appearance(
    page_bgr: np.ndarray,
    crop_bgr: np.ndarray,
    bbox: tuple[int, int, int, int],
) -> dict[str, float | bool]:
    if crop_bgr is None or crop_bgr.size == 0:
        return {"contrast": 120.0, "ink_ratio": 0.15, "is_dark_badge": False, "is_color_stamp": False}

    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    p15 = float(np.percentile(gray, 15))
    p85 = float(np.percentile(gray, 85))
    p92 = float(np.percentile(gray, 92))
    mean_lum = float(gray.mean())
    dark_frac = float((gray < 110).mean())
    contrast = max(0.0, p85 - p15)

    ph, pw = page_bgr.shape[:2]
    x1, y1, x2, y2 = bbox
    pad_x = max(6, int((x2 - x1) * 0.08))
    pad_y = max(6, int((y2 - y1) * 0.25))
    patch = page_bgr[max(0, y1 - pad_y) : min(ph, y2 + pad_y), max(0, x1 - pad_x) : min(pw, x2 + pad_x)]
    if patch.size > 0:
        pgray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
        patch_dark_frac = float((pgray < 105).mean())
        patch_mean = float(pgray.mean())
    else:
        patch_dark_frac = dark_frac
        patch_mean = mean_lum

    is_dark_badge = (
        (dark_frac >= 0.52 or patch_dark_frac >= 0.55)
        and (mean_lum < 122 or patch_mean < 122)
        and p92 >= 140
    )

    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    sat = hsv[:, :, 1].astype(np.float32)
    fg_mask = gray < max(40.0, p85 - 25.0)
    bg_mask = ~fg_mask
    fg_sat = float(sat[fg_mask].mean()) if np.any(fg_mask) else 0.0
    bg_sat = float(sat[bg_mask].mean()) if np.any(bg_mask) else 0.0
    is_color_stamp = (fg_sat - bg_sat) >= 52.0 and fg_sat >= 70.0

    mid_thresh = 0.5 * (p15 + p85)
    ink_ratio = float((gray < mid_thresh).mean()) if not is_dark_badge else float((gray > mid_thresh).mean())

    return {
        "contrast": contrast,
        "ink_ratio": ink_ratio,
        "is_dark_badge": is_dark_badge,
        "is_color_stamp": is_color_stamp,
    }


def _is_page_number_text(text: str) -> bool:
    s = text.strip()
    if not s or len(s) > 22:
        return False
    if _EXPLICIT_PAGE_PREFIX_RE.match(s):
        return True
    core = _DECORATION_STRIP_RE.sub("", s)
    if not core or len(core) > 4:
        return False
    return bool(_PURE_DIGITS_RE.match(core) or _DIGITS_WITH_WA_ZERO_RE.match(core))


def _is_watermark_text(text: str) -> bool:
    s = text.strip()
    return bool(s and _WATERMARK_TEXT_RE.search(s))


def _is_ascii_only_short(text: str) -> bool:
    s = text.strip()
    return bool(s and len(s) <= 28 and not _MYANMAR_LETTER_RE.search(s) and _ASCII_ALPHA_RE.search(s))


def _is_explicit_author(text: str) -> bool:
    s = text.strip()
    return bool(_EXPLICIT_AUTHOR_PREFIX_RE.match(s) or _EXPLICIT_AUTHOR_SUFFIX_RE.match(s))


def tag_subpage_lines(
    page_bgr: np.ndarray,
    observations: list[RawLineObservation],
    *,
    page_number: int = 1,
    offset_x: int = 0,
    full_w: int | None = None,
    full_h: int | None = None,
    tracker: CrossPageTagTracker | None = None,
    detect_figures: bool = True,
) -> list[TaggedLine]:
    """Classify lines + visual figures on a subpage and assign multi-column reading order."""
    sub_h, sub_w = page_bgr.shape[:2]
    fw = float(max(1, full_w or sub_w))
    fh = float(max(1, full_h or sub_h))

    # Handle illustration-only pages with 0 text lines
    if not observations:
        if not detect_figures:
            return []
        figs = detect_figure_regions(page_bgr, [], 28.0)
        return [
            TaggedLine(
                text="[Figure]",
                tag="figure",
                score=1.0,
                bbox=[x1, y1, x2, y2],
                norm_bbox=[
                    round((offset_x + x1) / fw, 4),
                    round(y1 / fh, 4),
                    round((offset_x + x2) / fw, 4),
                    round(y2 / fh, 4),
                ],
                reading_order=idx,
                column=1,
                reason="visual_figure_region",
            )
            for idx, (x1, y1, x2, y2) in enumerate(figs, 1)
        ]

    # 1. Extract features per line
    feats: list[dict[str, Any]] = []
    angles: list[float] = []
    for idx, obs in enumerate(observations):
        x1, y1, x2, y2, angle, is_vert = _poly_geometry(obs.poly)
        app = _crop_appearance(page_bgr, obs.crop_bgr, (x1, y1, x2, y2))
        if not is_vert:
            angles.append(angle)
        feats.append({
            "idx": idx,
            "text": obs.text.strip(),
            "score": round(float(obs.score), 4),
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "w": max(1, x2 - x1),
            "h": max(1, y2 - y1),
            "cx": 0.5 * (x1 + x2),
            "cy": 0.5 * (y1 + y2),
            "angle": angle,
            "is_vert": is_vert,
            **app,
        })

    page_angle = float(np.median(angles)) if angles else 0.0

    # 2. Preliminary watermark & page-number pass
    prelim_watermark = [False] * len(feats)
    prelim_pagenum = [False] * len(feats)
    for i, f in enumerate(feats):
        txt = f["text"]
        tilted = abs(f["angle"] - page_angle) >= 9.5
        if _is_watermark_text(txt) or f["is_dark_badge"] or f["is_color_stamp"] or f["is_vert"] or tilted:
            prelim_watermark[i] = True
        elif _is_page_number_text(txt) and (f["cy"] <= 0.18 * sub_h or f["cy"] >= 0.82 * sub_h):
            prelim_pagenum[i] = True

    # 3. Estimate body block statistics
    body_candidates = [
        f
        for i, f in enumerate(feats)
        if not prelim_watermark[i]
        and not prelim_pagenum[i]
        and len(f["text"]) >= 8
        and bool(_MYANMAR_LETTER_RE.search(f["text"]))
    ]
    if not body_candidates:
        body_candidates = [f for i, f in enumerate(feats) if not prelim_watermark[i]] or list(feats)

    wide_candidates = sorted(body_candidates, key=lambda d: d["w"], reverse=True)
    top_wide = wide_candidates[: max(1, int(math.ceil(len(wide_candidates) * 0.65)))]
    body_x1 = float(np.percentile([d["x1"] for d in top_wide], 15))
    body_x2 = float(np.percentile([d["x2"] for d in top_wide], 85))
    body_w = max(float(sub_w) * 0.35, body_x2 - body_x1)
    body_cx = 0.5 * (body_x1 + body_x2)

    med_h = float(np.median([d["h"] for d in body_candidates]))
    med_contrast = float(np.median([d["contrast"] for d in body_candidates]))

    sorted_body_y = sorted(body_candidates, key=lambda d: d["cy"])
    y_steps = [
        sorted_body_y[k + 1]["cy"] - sorted_body_y[k]["cy"]
        for k in range(len(sorted_body_y) - 1)
        if sorted_body_y[k + 1]["cy"] - sorted_body_y[k]["cy"] > 0.35 * med_h
    ]
    med_step = float(np.median(y_steps)) if y_steps else (med_h * 1.65)
    med_gap = max(4.0, med_step - med_h)

    # 4. Detect ruled/borderless tables and visual figure regions on the page
    ruled_tables = detect_ruled_table_regions(page_bgr) if detect_figures else []
    skip_for_table = [prelim_watermark[k] or prelim_pagenum[k] for k in range(len(feats))]
    borderless_tables = (
        detect_borderless_table_regions(feats, skip_for_table, body_w, med_h) if detect_figures else []
    )

    # Merge overlapping candidate table boxes
    raw_table_boxes = ruled_tables + borderless_tables
    merged_tables: list[list[int]] = []
    for tx1, ty1, tx2, ty2 in sorted(raw_table_boxes, key=lambda b: (b[1], b[0])):
        placed = False
        for m in merged_tables:
            ix = min(m[2], tx2) - max(m[0], tx1)
            iy = min(m[3], ty2) - max(m[1], ty1)
            if ix > 0 and iy > 0:
                m[0], m[1] = min(m[0], tx1), min(m[1], ty1)
                m[2], m[3] = max(m[2], tx2), max(m[3], ty2)
                placed = True
                break
        if not placed:
            merged_tables.append([tx1, ty1, tx2, ty2])

    absorbed_in_table = [False] * len(feats)
    reconstructed_tables: list[TaggedLine] = []
    confirmed_table_boxes: list[tuple[int, int, int, int]] = []

    for tx1, ty1, tx2, ty2 in merged_tables:
        pad_t = max(4, int(med_h * 0.25))
        cell_idxs = [
            idx
            for idx, f in enumerate(feats)
            if not prelim_watermark[idx]
            and (tx1 - pad_t) <= f["cx"] <= (tx2 + pad_t)
            and (ty1 - pad_t) <= f["cy"] <= (ty2 + pad_t)
        ]
        if len(cell_idxs) < 3:
            continue
        cell_feats = [feats[idx] for idx in cell_idxs]
        table_crop = page_bgr[max(0, ty1) : min(sub_h, ty2), max(0, tx1) : min(sub_w, tx2)]
        rows_2d, md_table = reconstruct_table_markdown(
            cell_feats,
            med_h,
            table_bgr=table_crop,
            table_offset=(max(0, tx1), max(0, ty1)),
        )
        if len(rows_2d) < 2 or (len(rows_2d[0]) < 2 and (tx1, ty1, tx2, ty2) not in ruled_tables):
            continue
        for idx in cell_idxs:
            absorbed_in_table[idx] = True
        bx1 = min(tx1, min(c["x1"] for c in cell_feats))
        by1 = min(ty1, min(c["y1"] for c in cell_feats))
        bx2 = max(tx2, max(c["x2"] for c in cell_feats))
        by2 = max(ty2, max(c["y2"] for c in cell_feats))
        confirmed_table_boxes.append((bx1, by1, bx2, by2))
        avg_sc = round(float(np.mean([c["score"] for c in cell_feats])), 4)
        reconstructed_tables.append(
            TaggedLine(
                text=md_table,
                tag="table",
                score=avg_sc,
                bbox=[bx1, by1, bx2, by2],
                norm_bbox=[
                    round(max(0.0, min(1.0, (offset_x + bx1) / fw)), 4),
                    round(max(0.0, min(1.0, by1 / fh)), 4),
                    round(max(0.0, min(1.0, (offset_x + bx2) / fw)), 4),
                    round(max(0.0, min(1.0, by2 / fh)), 4),
                ],
                reason="reconstructed_table_grid",
                rows=rows_2d,
            )
        )

    text_bboxes = [(f["x1"], f["y1"], f["x2"], f["y2"]) for f in feats] + confirmed_table_boxes
    figure_boxes = detect_figure_regions(page_bgr, text_bboxes, med_h) if detect_figures else []

    # 5. Detect Cover / Frontmatter Title Page (e.g. Page 1-4 cover or title leaf)
    non_wm_indices = [
        i for i in range(len(feats)) if not prelim_watermark[i] and not prelim_pagenum[i] and not absorbed_in_table[i]
    ]
    long_prose_lines = [
        i for i in non_wm_indices if len(feats[i]["text"]) >= 28 and feats[i]["w"] >= 0.58 * sub_w
    ]
    is_cover_or_title_page = (
        not confirmed_table_boxes
        and page_number <= 5
        and 1 <= len(non_wm_indices) <= 11
        and len(long_prose_lines) <= 1
    )

    tags: list[str] = ["body"] * len(feats)
    reasons: list[str] = ["body_line"] * len(feats)

    # 6. Cover / Title Page specialized tagging (book_title + author + subtitle)
    if is_cover_or_title_page:
        for i in range(len(feats)):
            if prelim_watermark[i]:
                tags[i], reasons[i] = "watermark", "cover_watermark"
            elif prelim_pagenum[i]:
                tags[i], reasons[i] = "page_number", "cover_page_number"

        title_pool = [
            i
            for i in non_wm_indices
            if not _PURE_DIGITS_RE.match(_DECORATION_STRIP_RE.sub("", feats[i]["text"]))
            and not _is_explicit_author(feats[i]["text"])
        ]
        if title_pool:
            max_title_h = max(feats[i]["h"] for i in title_pool)
            # Pick tallest non-edition Burmese/display line(s) as book_title
            non_edition_pool = [i for i in title_pool if not _COVER_NON_AUTHOR_RE.search(feats[i]["text"])]
            best_pool = non_edition_pool or title_pool
            best_h = max(feats[i]["h"] for i in best_pool)
            primary_idx = min(
                (i for i in best_pool if feats[i]["h"] >= 0.88 * best_h),
                key=lambda i: feats[i]["cy"],
            )
            tags[primary_idx] = "book_title"
            reasons[primary_idx] = "cover_display_book_title"
            title_y1 = feats[primary_idx]["y1"]
            title_y2 = feats[primary_idx]["y2"]

            # Multi-line wrapped book title with matching display height right below primary_idx
            for i in best_pool:
                if i == primary_idx:
                    continue
                if (
                    abs(feats[i]["h"] - feats[primary_idx]["h"]) <= 0.18 * feats[primary_idx]["h"]
                    and 0 <= (feats[i]["y1"] - title_y2) <= 0.95 * feats[primary_idx]["h"]
                ):
                    tags[i] = "book_title"
                    reasons[i] = "cover_multiline_book_title"
                    title_y2 = max(title_y2, feats[i]["y2"])

            # Tag remaining lines on cover/title page (author, subtitle H2, edition footer)
            author_assigned = False
            for i in non_wm_indices:
                if tags[i] == "book_title":
                    continue
                txt = feats[i]["text"]
                if _is_explicit_author(txt):
                    tags[i], reasons[i] = "author", "explicit_author_line"
                    author_assigned = True
                elif _COVER_NON_AUTHOR_RE.search(txt):
                    if re.search(r"ဝတ္ထု|ဆောင်းပါး|ကဗျာ|အက်ဆေး", txt):
                        tags[i], reasons[i] = "heading_2", "cover_genre_subtitle"
                    else:
                        tags[i], reasons[i] = "footer", "cover_edition_imprint"
                elif _PURE_DIGITS_RE.match(_DECORATION_STRIP_RE.sub("", txt)):
                    tags[i], reasons[i] = "footer", "cover_year_imprint"
                elif (
                    not author_assigned
                    and 2 <= len(txt) <= 28
                    and not txt.endswith("။")
                    and bool(_MYANMAR_LETTER_RE.search(txt))
                    and (feats[i]["y2"] <= title_y1 + 0.3 * max_title_h or feats[i]["y1"] >= title_y2)
                ):
                    tags[i], reasons[i] = "author", "cover_author_name"
                    author_assigned = True
                else:
                    tags[i], reasons[i] = "heading_2", "cover_subtitle"

    else:
        # 7. Interior Page Classification
        all_non_wm = [i for i in range(len(feats)) if not prelim_watermark[i] and not absorbed_in_table[i]]
        last_non_wm = max(all_non_wm, key=lambda i: feats[i]["cy"]) if all_non_wm else None

        for i, f in enumerate(feats):
            if absorbed_in_table[i]:
                continue
            txt = f["text"]
            cy_rel = f["cy"] / float(max(1, sub_h))

            # --- A. Watermark checks ---
            if _is_watermark_text(txt):
                tags[i], reasons[i] = "watermark", "url_or_brand_watermark"
                continue
            if f["is_dark_badge"]:
                tags[i], reasons[i] = "watermark", "dark_stamp_badge"
                continue
            if f["is_color_stamp"]:
                tags[i], reasons[i] = "watermark", "colored_stamp_seal"
                continue
            if f["is_vert"] or abs(f["angle"] - page_angle) >= 9.5:
                tags[i], reasons[i] = "watermark", "tilted_or_vertical_overlay"
                continue

            outside_right = len(body_candidates) >= 3 and f["x1"] >= (body_x2 - 0.03 * body_w) and f["w"] <= 0.45 * sub_w
            outside_left = len(body_candidates) >= 3 and f["x2"] <= (body_x1 + 0.03 * body_w) and f["w"] <= 0.45 * sub_w
            if (outside_right or outside_left) and not _is_page_number_text(txt):
                tags[i], reasons[i] = "watermark", "side_margin_stamp"
                continue

            if (
                med_contrast >= 95.0
                and f["contrast"] < 0.40 * med_contrast
                and f["contrast"] < 58.0
                and (_is_ascii_only_short(txt) or f["score"] < 0.65 or f["h"] >= 1.35 * med_h)
            ):
                tags[i], reasons[i] = "watermark", "faded_overlay_watermark"
                continue

            # --- B. Vertical neighbor gaps ---
            above_y2 = [feats[j]["y2"] for j in all_non_wm if j != i and feats[j]["cy"] < f["cy"] - 0.45 * med_h]
            below_y1 = [feats[j]["y1"] for j in all_non_wm if j != i and feats[j]["cy"] > f["cy"] + 0.45 * med_h]
            gap_above = (f["y1"] - max(above_y2)) if above_y2 else float(f["y1"])
            gap_below = (min(below_y1) - f["y2"]) if below_y1 else float(sub_h - f["y2"])
            has_above = bool(above_y2)
            has_below = bool(below_y1)

            # --- C. Explicit Author line ---
            if _is_explicit_author(txt) and f["w"] <= 0.80 * body_w:
                tags[i], reasons[i] = "author", "explicit_author_line"
                continue

            # --- D. Page number checks ---
            if _is_page_number_text(txt):
                is_top_edge = (cy_rel <= 0.16) or (not has_above and cy_rel <= 0.22)
                is_bot_edge = (cy_rel >= 0.84) or (not has_below and cy_rel >= 0.78)
                if is_top_edge or is_bot_edge or _EXPLICIT_PAGE_PREFIX_RE.match(txt):
                    tags[i], reasons[i] = "page_number", "margin_page_number"
                    continue
                if f["w"] <= 0.35 * body_w and abs(f["cx"] - body_cx) <= 0.16 * body_w:
                    tags[i], reasons[i] = "heading_2", "section_number_divider"
                    continue

            # --- E. Figure / Table Caption checks ---
            visual_boxes = figure_boxes + confirmed_table_boxes
            near_visual_below = any(
                (0 <= f["y1"] - fy2 <= 2.4 * med_h)
                and (min(f["x2"], fx2) - max(f["x1"], fx1)) >= 0.25 * min(f["w"], max(1, fx2 - fx1))
                for fx1, fy1, fx2, fy2 in visual_boxes
            )
            if _CAPTION_PREFIX_RE.match(txt) and f["w"] <= 0.88 * body_w and len(txt) <= 85:
                tags[i], reasons[i] = "caption", "explicit_caption_prefix"
                continue
            if near_visual_below and f["w"] <= 0.82 * body_w and len(txt) <= 75:
                tags[i], reasons[i] = "caption", "below_figure_or_table_caption"
                continue

            # --- F. Explicit Heading keywords (H1 & H3) ---
            if _EXPLICIT_H1_RE.match(txt) and f["w"] <= 0.86 * body_w:
                tags[i], reasons[i] = "heading_1", "explicit_h1_keyword"
                continue
            if _EXPLICIT_H3_RE.match(txt) and f["w"] <= 0.84 * body_w and not txt.endswith("။"):
                tags[i], reasons[i] = "heading_3", "numbered_subheading_h3"
                continue

            # --- G. Running Header (top margin) ---
            is_short_line = f["w"] <= 0.72 * body_w and len(txt) <= 42
            ends_with_period = txt.endswith("။")

            same_row_pagenum_top = any(
                prelim_pagenum[j] and abs(feats[j]["cy"] - f["cy"]) <= 0.85 * med_h and cy_rel <= 0.18
                for j in range(len(feats))
                if j != i
            )
            if same_row_pagenum_top and is_short_line:
                tags[i], reasons[i] = "header", "top_header_beside_page_number"
                continue

            if (
                not has_above
                and has_below
                and cy_rel <= 0.135
                and is_short_line
                and not ends_with_period
                and f["h"] <= 1.18 * med_h
                and gap_below >= max(1.25 * med_gap, 0.55 * med_h)
                and len(body_candidates) >= 5
            ):
                tags[i], reasons[i] = "header", "top_running_header"
                continue

            # --- H. Running Footer / Signature Catchword (bottom margin) ---
            same_row_pagenum_bot = any(
                prelim_pagenum[j] and abs(feats[j]["cy"] - f["cy"]) <= 0.85 * med_h and cy_rel >= 0.82
                for j in range(len(feats))
                if j != i
            )
            if same_row_pagenum_bot and is_short_line:
                tags[i], reasons[i] = "footer", "bottom_footer_beside_page_number"
                continue

            if not has_below and has_above and cy_rel >= 0.85 and len(body_candidates) >= 5:
                if _BOTTOM_SIGNATURE_RE.match(txt):
                    tags[i], reasons[i] = "footer", "bottom_signature_mark"
                    continue
                if (
                    f["w"] <= 0.78 * body_w
                    and (gap_above >= max(1.45 * med_gap, 0.75 * med_h) or f["h"] <= 0.86 * med_h)
                ):
                    tags[i], reasons[i] = "footer", "bottom_margin_footer"
                    continue

            # --- I. End-of-preface / End-of-story right-aligned Author signature ---
            if (
                i == last_non_wm
                and has_above
                and len(body_candidates) >= 4
                and not ends_with_period
                and 2 <= len(txt) <= 28
                and bool(_MYANMAR_LETTER_RE.search(txt))
                and f["x1"] >= body_x1 + 0.45 * body_w
                and f["w"] <= 0.48 * body_w
                and gap_above >= 0.85 * med_gap
            ):
                tags[i], reasons[i] = "author", "right_aligned_signature_author"
                continue

            # --- J. Typographic / Geometric Heading Hierarchy (H1 / H2 / H3) ---
            left_indent = f["x1"] - body_x1
            right_indent = body_x2 - f["x2"]
            is_centered = (
                len(body_candidates) >= 3
                and f["w"] <= 0.76 * body_w
                and left_indent >= 0.10 * body_w
                and right_indent >= 0.10 * body_w
                and abs(f["cx"] - body_cx) <= 0.11 * body_w
            )
            h_ratio = f["h"] / max(1.0, med_h)
            has_title_spacing = (not has_above) or (gap_above >= 1.18 * med_gap) or (gap_below >= 1.18 * med_gap)

            if len(body_candidates) >= 3 and not ends_with_period and len(txt) <= 68 and f["w"] <= 0.90 * body_w:
                if h_ratio >= 1.42:
                    tags[i], reasons[i] = "heading_1", "large_display_h1"
                    continue
                if h_ratio >= 1.22:
                    if is_centered and (not has_above or cy_rel <= 0.36):
                        tags[i], reasons[i] = "heading_1", "centered_large_h1"
                    else:
                        tags[i], reasons[i] = "heading_2", "medium_large_h2"
                    continue
                if is_centered and has_title_spacing and 2 <= len(txt) <= 48 and i != last_non_wm:
                    if not has_above and cy_rel <= 0.38:
                        tags[i], reasons[i] = "heading_1", "top_centered_chapter_h1"
                    else:
                        tags[i], reasons[i] = "heading_2", "centered_section_h2"
                    continue
                if (
                    h_ratio >= 1.10
                    and f["w"] <= 0.60 * body_w
                    and gap_above >= 1.30 * med_gap
                    and 2 <= len(txt) <= 42
                    and i != last_non_wm
                ):
                    tags[i], reasons[i] = "heading_3", "standalone_subheading_h3"
                    continue

    # 8. Spatial Stamp Badge Clustering (e.g. stacked "BURMESE" / "CLASSIC" / ".com")
    badge_groups: list[int | None] = [None] * len(feats)
    next_group = 1
    changed = True
    while changed:
        changed = False
        for i, fi in enumerate(feats):
            if tags[i] != "watermark":
                continue
            for j, fj in enumerate(feats):
                if i == j:
                    continue
                x_overlap = min(fi["x2"], fj["x2"]) - max(fi["x1"], fj["x1"])
                min_w = min(fi["w"], fj["w"])
                v_dist = max(0, max(fi["y1"], fj["y1"]) - min(fi["y2"], fj["y2"]))
                max_h = max(fi["h"], fj["h"])
                if x_overlap >= 0.30 * min_w and v_dist <= 0.95 * max_h:
                    if tags[j] == "watermark":
                        g = badge_groups[i] or badge_groups[j]
                        if g is None:
                            g = next_group
                            next_group += 1
                        if badge_groups[i] != g or badge_groups[j] != g:
                            badge_groups[i] = badge_groups[j] = g
                            changed = True
                    elif _is_ascii_only_short(fj["text"]) and fj["w"] <= 0.48 * sub_w:
                        tags[j] = "watermark"
                        reasons[j] = "stacked_watermark_cluster"
                        g = badge_groups[i] or next_group
                        if badge_groups[i] is None:
                            next_group += 1
                        badge_groups[i] = badge_groups[j] = g
                        changed = True

    # 9. Build TaggedLine list (text lines + reconstructed tables + visual figure regions)
    raw_tagged: list[TaggedLine] = []
    for i, f in enumerate(feats):
        if absorbed_in_table[i]:
            continue
        raw_tagged.append(
            TaggedLine(
                text=f["text"],
                tag=tags[i],
                score=f["score"],
                bbox=[f["x1"], f["y1"], f["x2"], f["y2"]],
                norm_bbox=[
                    round(max(0.0, min(1.0, (offset_x + f["x1"]) / fw)), 4),
                    round(max(0.0, min(1.0, f["y1"] / fh)), 4),
                    round(max(0.0, min(1.0, (offset_x + f["x2"]) / fw)), 4),
                    round(max(0.0, min(1.0, f["y2"] / fh)), 4),
                ],
                reason=reasons[i],
                badge_group=badge_groups[i],
            )
        )

    raw_tagged.extend(reconstructed_tables)

    for fx1, fy1, fx2, fy2 in figure_boxes:
        raw_tagged.append(
            TaggedLine(
                text="[Figure]",
                tag="figure",
                score=1.0,
                bbox=[fx1, fy1, fx2, fy2],
                norm_bbox=[
                    round(max(0.0, min(1.0, (offset_x + fx1) / fw)), 4),
                    round(max(0.0, min(1.0, fy1 / fh)), 4),
                    round(max(0.0, min(1.0, (offset_x + fx2) / fw)), 4),
                    round(max(0.0, min(1.0, fy2 / fh)), 4),
                ],
                reason="visual_figure_region",
            )
        )

    # 10. Cross-page refinement (if in multi-page PDF mode)
    if tracker is not None:
        tracker.observe_and_refine(raw_tagged, sub_h)

    # 11. Multi-column XY-Cut reading order across non-watermark elements,
    # keeping top/bottom metadata in place and preventing side-margin watermarks from breaking sentences
    content_indices = [
        idx for idx, ln in enumerate(raw_tagged) if ln.tag not in {"watermark", "header", "footer", "page_number"}
    ]
    top_meta: list[TaggedLine] = []
    bot_meta: list[TaggedLine] = []
    watermarks_top: list[TaggedLine] = []
    watermarks_bot: list[TaggedLine] = []

    first_cy = (
        min(0.5 * (raw_tagged[i].bbox[1] + raw_tagged[i].bbox[3]) for i in content_indices)
        if content_indices
        else 0.5 * sub_h
    )
    last_cy = (
        max(0.5 * (raw_tagged[i].bbox[1] + raw_tagged[i].bbox[3]) for i in content_indices)
        if content_indices
        else 0.5 * sub_h
    )

    for idx, ln in enumerate(raw_tagged):
        cy = 0.5 * (ln.bbox[1] + ln.bbox[3])
        if ln.tag in {"header", "page_number"} and cy <= 0.5 * sub_h:
            top_meta.append(ln)
        elif ln.tag in {"footer", "page_number"} and cy > 0.5 * sub_h:
            bot_meta.append(ln)
        elif ln.tag in {"header", "footer"}:
            (top_meta if ln.tag == "header" else bot_meta).append(ln)
        elif ln.tag == "watermark":
            if cy <= last_cy:
                watermarks_top.append(ln)
            else:
                watermarks_bot.append(ln)

    top_meta.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
    bot_meta.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
    watermarks_top.sort(key=lambda l: (l.bbox[1], l.bbox[0]))
    watermarks_bot.sort(key=lambda l: (l.bbox[1], l.bbox[0]))

    ordered_content: list[TaggedLine] = []
    if content_indices:
        all_bboxes = [(ln.bbox[0], ln.bbox[1], ln.bbox[2], ln.bbox[3]) for ln in raw_tagged]
        xy_pairs = _xy_cut_recursive(content_indices, all_bboxes, med_h)
        for item_idx, col_num in xy_pairs:
            ln = raw_tagged[item_idx]
            ln.column = col_num
            ordered_content.append(ln)

    final_ordered = top_meta + watermarks_top + ordered_content + bot_meta + watermarks_bot
    for order_num, ln in enumerate(final_ordered, 1):
        ln.reading_order = order_num

    return final_ordered


def format_tagged_lines(
    lines: list[TaggedLine],
    *,
    fmt: str = "tagged",
    enabled_tags: set[str] | None = None,
) -> str:
    """Format tagged lines into 'tagged' (<tag>...</tag>), 'markdown', or 'clean' text."""
    allowed = enabled_tags if enabled_tags is not None else set(ALL_TAGS)
    filtered = [ln for ln in lines if ln.tag in allowed and ln.text.strip()]
    if not filtered:
        return ""

    # Merge consecutive lines belonging to the same multi-line watermark stamp badge
    merged: list[tuple[str, str]] = []
    idx = 0
    while idx < len(filtered):
        cur = filtered[idx]
        if cur.tag == "watermark" and cur.badge_group is not None:
            parts = [cur.text.strip()]
            g = cur.badge_group
            idx += 1
            while idx < len(filtered) and filtered[idx].tag == "watermark" and filtered[idx].badge_group == g:
                parts.append(filtered[idx].text.strip())
                idx += 1
            merged.append(("watermark", " ".join(parts)))
        elif cur.tag == "book_title":
            parts = [cur.text.strip()]
            idx += 1
            while idx < len(filtered) and filtered[idx].tag == "book_title":
                parts.append(filtered[idx].text.strip())
                idx += 1
            merged.append(("book_title", " ".join(parts)))
        else:
            merged.append((cur.tag, cur.text.strip()))
            idx += 1

    out_lines: list[str] = []
    for tag, txt in merged:
        if fmt == "clean":
            if tag in NOISE_TAGS or tag == "figure":
                continue
            out_lines.append(txt)
        elif fmt == "markdown":
            if tag == "book_title":
                out_lines.append(f"# {txt}\n")
            elif tag == "author":
                out_lines.append(f"**Author:** {txt}\n")
            elif tag == "heading_1":
                out_lines.append(f"\n# {txt}\n")
            elif tag == "heading_2":
                out_lines.append(f"\n## {txt}\n")
            elif tag == "heading_3":
                out_lines.append(f"\n### {txt}\n")
            elif tag == "table":
                out_lines.append(f"\n{txt}\n")
            elif tag == "figure":
                out_lines.append("![Figure]()")
            elif tag == "caption":
                out_lines.append(f"*{txt}*")
            elif tag in {"header", "footer", "page_number", "watermark"}:
                out_lines.append(f"<!-- {tag}: {txt} -->")
            else:
                out_lines.append(txt)
        else:
            if tag == "body":
                out_lines.append(txt)
            elif tag == "figure":
                out_lines.append("<figure/>")
            elif tag == "table":
                out_lines.append(f"<table>\n{txt}\n</table>")
            else:
                out_lines.append(f"<{tag}>{txt}</{tag}>")

    return "\n".join(out_lines).strip()
