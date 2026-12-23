"""Book export formatting, real-text-only frontmatter filtering, and ZIP bundling."""
from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .metadata_extractor import _COPYRIGHT_RE, _PREFACE_RE, _TOC_RE

if TYPE_CHECKING:
    from .project_store import BookRecord, PageRecord

_MD_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
_BOILERPLATE_FRONT_RE = re.compile(
    r"(?:ဒို့တာဝန်အရေးသုံးပါး|တို့တာဝန်အရေးသုံးပါး|"
    r"ပြည်ထောင်စုမပြိုကွဲရေး|တိုင်းရင်းသားစည်းလုံးညီညွတ်မှုမပြိုကွဲရေး|အချုပ်အခြာအာဏာတည်တံ့ခိုင်မြဲရေး|"
    r"နိုင်ငံရေးဦးတည်ချက်|စီးပွားရေးဦးတည်ချက်|လူမှုရေးဦးတည်ချက်|ဦးတည်ချက်\s*\(?\s*[၄4]\s*\)?\s*ရပ်)",
    re.IGNORECASE,
)


def normalize_markdown_table(text: str) -> str:
    """Ensure a pipe-delimited table block has valid Markdown table syntax & separator row."""
    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(raw_lines) < 2:
        return text
    if _MD_TABLE_SEP_RE.match(raw_lines[1]):
        return text
    if not any("|" in ln for ln in raw_lines):
        return text

    parsed_rows: list[list[str]] = []
    for ln in raw_lines:
        stripped = ln.strip("|").strip()
        cells = [re.sub(r"\.{2,}", "", c).strip() for c in stripped.split("|")]
        cells = [c for c in cells if c and not re.fullmatch(r"[\s.\-–—_•·…]+", c)]
        if cells:
            parsed_rows.append(cells)

    if len(parsed_rows) < 2:
        return text
    max_cols = max(len(r) for r in parsed_rows)
    if max_cols < 2:
        return text

    padded = [r + [""] * (max_cols - len(r)) for r in parsed_rows]
    md_lines = [
        "| " + " | ".join(padded[0]) + " |",
        "| " + " | ".join(["---"] * max_cols) + " |",
    ]
    for r in padded[1:]:
        md_lines.append("| " + " | ".join(r) + " |")
    return "\n".join(md_lines)


def _is_non_content_blocks(blocks: list[Any], *, is_front: bool) -> bool:
    """Return True if a list of blocks (one page or one half of a spread) is non-content."""
    content = [
        b
        for b in blocks
        if b.kind in ("body", "heading", "table") and not b.excluded and b.excluded_by_rule is None
    ]
    if not content:
        return True

    full_text = "\n".join(b.text for b in content)
    body_blocks = [b for b in content if b.kind == "body"]
    long_prose = [b for b in body_blocks if len(b.text.strip()) >= 80]

    # Always keep prefaces/introductions (နိဒါန်း / အမှာစာ / ထုတ်ဝေသူအမှာ / စကားချီး / မိတ်ဆက်)
    if any(_PREFACE_RE.match(b.text.strip()) for b in content):
        return False

    # Skip Burmese frontmatter boilerplate (ဒို့တာဝန်အရေးသုံးပါး / ဦးတည်ချက် ၄ ရပ်)
    if is_front and len(_BOILERPLATE_FRONT_RE.findall(full_text)) >= 2:
        return True

    # Never drop real prose pages (>= 2 long body paragraphs)
    if len(long_prose) >= 2:
        return False

    # Skip copyright / publisher / printing metadata pages (only when not a full prose page)
    if len(_COPYRIGHT_RE.findall(full_text)) >= 2:
        return True

    # Skip Table of Contents (မာတိကာ / Contents / dot-leader lines)
    if any(_TOC_RE.match(b.text.strip()) for b in content) or full_text.count("...") >= 4:
        return True

    # Skip nearly-empty title-only front divider pages (keeps short preface/ending pages!)
    if is_front and len(full_text.strip()) < 35:
        return True

    return False


def filter_page_export_blocks(page: "PageRecord", total_pages: int, *, real_text_only: bool = True) -> list[Any]:
    """Return the blocks to export for ``page``, checking left/right spread halves independently."""
    if not real_text_only:
        return list(page.blocks)

    is_front = page.page_number <= 14
    is_back = total_pages >= 20 and page.page_number >= total_pages - 2
    if not (is_front or is_back):
        return list(page.blocks)

    # Detect 2-page spread (landscape scan or distinct left/right halves)
    if page.width > 0 and page.width > page.height * 1.12 and page.blocks:
        mid_x = page.width * 0.5
        left_blocks = [b for b in page.blocks if ((b.bbox[0] + b.bbox[2]) * 0.5) < mid_x]
        right_blocks = [b for b in page.blocks if ((b.bbox[0] + b.bbox[2]) * 0.5) >= mid_x]
        if left_blocks and right_blocks:
            skip_left = _is_non_content_blocks(left_blocks, is_front=is_front)
            skip_right = _is_non_content_blocks(right_blocks, is_front=is_front)
            if skip_left and skip_right:
                return []
            if skip_left:
                return right_blocks
            if skip_right:
                return left_blocks
            return list(page.blocks)

    return [] if _is_non_content_blocks(page.blocks, is_front=is_front) else list(page.blocks)


def is_non_content_export_page(page: "PageRecord", total_pages: int) -> bool:
    """Return True if a page has no exportable content under real_text_only."""
    return len(filter_page_export_blocks(page, total_pages, real_text_only=True)) == 0


def collect_export_pages(
    book: "BookRecord",
    *,
    real_text_only: bool = True,
) -> tuple[list[tuple["PageRecord", list[Any]]], list[int]]:
    kept_pages: list[tuple["PageRecord", list[Any]]] = []
    skipped_pages: list[int] = []
    for p in sorted(book.pages.values(), key=lambda x: x.page_number):
        if p.status != "done":
            continue
        blocks = filter_page_export_blocks(p, book.total_pages, real_text_only=real_text_only)
        if real_text_only and not blocks:
            skipped_pages.append(p.page_number)
            continue
        kept_pages.append((p, blocks))
    return kept_pages, skipped_pages


def build_book_metadata(
    book: "BookRecord",
    *,
    real_text_only: bool = True,
    text_fmt: str = "txt",
) -> dict[str, Any]:
    stem = Path(book.filename).stem
    ext = "md" if text_fmt == "md" else ("json" if text_fmt == "json" else "txt")
    kept_pages, skipped_pages = collect_export_pages(book, real_text_only=real_text_only)
    kept_blocks = 0
    char_count = 0
    for p, p_blocks in kept_pages:
        for b in p_blocks:
            if b.excluded or b.kind in book.excluded_kinds or b.excluded_by_rule is not None:
                continue
            txt = b.text.strip()
            if not txt or txt == "[Figure]":
                continue
            kept_blocks += 1
            char_count += len(txt)
    timing = book.timing_stats() if hasattr(book, "timing_stats") else {}
    return {
        "id": book.id,
        "filename": book.filename,
        "title": book.title,
        "author": book.author,
        "total_pages": book.total_pages,
        "exported_page_count": len(kept_pages),
        "exported_pages": [p.page_number for p, _ in kept_pages],
        "skipped_frontmatter_pages": skipped_pages,
        "block_count": kept_blocks,
        "char_count": char_count,
        "text_file": f"{stem}_clean.{ext}",
        "avg_sec_per_page": timing.get("avg_sec_per_page"),
        "total_ocr_seconds": timing.get("total_ocr_seconds"),
        "total_book_seconds": timing.get("total_book_seconds"),
        "est_book_seconds": timing.get("est_book_seconds"),
        "ocr_pages_timed": timing.get("ocr_pages_timed", 0),
        "stage_totals_sec": timing.get("stage_totals_sec", {}),
        "stage_avg_per_page_sec": timing.get("stage_avg_per_page_sec", {}),
    }


def export_book_content(
    book: "BookRecord",
    fmt: str = "txt",
    *,
    real_text_only: bool = True,
) -> tuple[str, str]:
    """Return ``(filename, content)`` for ``txt``, ``md``, ``json``, or ``meta``."""
    stem = Path(book.filename).stem
    if fmt == "meta":
        meta = build_book_metadata(book, real_text_only=real_text_only, text_fmt="txt")
        return f"{stem}_meta.json", json.dumps(meta, ensure_ascii=False, indent=2)

    kept_pages, skipped_pages = collect_export_pages(book, real_text_only=real_text_only)
    if fmt == "json":
        payload = {
            "filename": book.filename,
            "title": book.title,
            "author": book.author,
            "total_pages": book.total_pages,
            "skipped_frontmatter_pages": skipped_pages,
            "excluded_kinds": sorted(book.excluded_kinds),
            "pages": [
                {
                    "page_number": p.page_number,
                    "status": p.status,
                    "blocks": [
                        b.to_dict()
                        for b in p_blocks
                        if not (b.excluded or b.kind in book.excluded_kinds or b.excluded_by_rule is not None)
                    ],
                }
                for p, p_blocks in kept_pages
            ],
        }
        return f"{stem}_clean.json", json.dumps(payload, ensure_ascii=False, indent=2)

    chunks: list[str] = []
    title_str = (book.title or "").strip()
    author_str = (book.author or "").strip()
    if title_str and author_str:
        header_line = f"{title_str} - {author_str}"
    else:
        header_line = title_str or author_str
    if header_line:
        chunks.append(f"# {header_line}" if fmt == "md" else header_line)

    for p, p_blocks in kept_pages:
        for b in p_blocks:
            if b.excluded or b.kind in book.excluded_kinds or b.excluded_by_rule is not None:
                continue
            txt = b.text.strip()
            if not txt or txt == "[Figure]":
                continue
            if fmt == "md" and b.kind == "heading":
                chunks.append(f"## {txt}")
            elif fmt == "md" and b.kind == "table":
                chunks.append(normalize_markdown_table(txt))
            else:
                chunks.append(txt)

    ext = "md" if fmt == "md" else "txt"
    return f"{stem}_clean.{ext}", "\n\n".join(chunks)


def export_books_zip(
    books: list["BookRecord"],
    fmt: str = "txt",
    *,
    real_text_only: bool = True,
) -> bytes:
    buf = io.BytesIO()
    combined_meta: list[dict[str, Any]] = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for book in books:
            out_name, content = export_book_content(book, fmt=fmt, real_text_only=real_text_only)
            zf.writestr(out_name, content.encode("utf-8"))
            meta = build_book_metadata(book, real_text_only=real_text_only, text_fmt=fmt)
            combined_meta.append(meta)
            stem = Path(book.filename).stem
            zf.writestr(f"{stem}_meta.json", json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))
        zf.writestr("books_metadata.json", json.dumps(combined_meta, ensure_ascii=False, indent=2).encode("utf-8"))
    return buf.getvalue()
