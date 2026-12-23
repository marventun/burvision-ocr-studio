"""Multi-PDF project store, Full Auto background worker, block editor, and clean-text exporter."""
from __future__ import annotations

import difflib
import io
import json
import logging
import re
import shutil
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .exporter import build_book_metadata, export_book_content, export_books_zip
from .layout_engine import DEFAULT_REMOVED_KINDS
from .library_store import LibraryStore
from .metadata_extractor import recommend_book_metadata
from .ocr_engine import BookOCREngine
from .paths import EXPORTS_DIR, WORKSPACE_BOOKS_DIR, WORKSPACE_DIR, WORKSPACE_ORDER_PATH
from .pdf_utils import get_pdf_page_count, render_pdf_page

logger = logging.getLogger(__name__)

EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
WORKSPACE_BOOKS_DIR.mkdir(parents=True, exist_ok=True)


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _strip_markdown_table_pipes(text: str) -> str:
    """Convert Markdown pipe-table text back into clean plain prose when changed from table -> body/heading."""
    if "|" not in text:
        return text
    lines: list[str] = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        # Skip Markdown table separator rows like | --- | or | :---: | --- |
        if re.fullmatch(r"\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?", s):
            continue
        if s.startswith("|") or s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|") if c.strip()]
            if cells:
                lines.append(" ".join(cells))
        else:
            lines.append(s)
    return "\n".join(lines).strip()


def _norm_rule_text(text: str) -> str:
    # Normalize digits so running headers/footers with changing page numbers match cleanly
    s = re.sub(r"[\u1040-\u10490-9]+", "#", text.strip().lower())
    return re.sub(r"\s+", " ", s)


@dataclass
class BlockRecord:
    id: str
    index: int
    bbox: list[int]
    kind: str
    text: str
    score: float = 1.0
    excluded: bool = False
    excluded_by_rule: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "index": self.index,
            "bbox": self.bbox,
            "kind": self.kind,
            "text": self.text,
            "score": self.score,
            "excluded": self.excluded,
            "excluded_by_rule": self.excluded_by_rule,
            "warnings": self.warnings,
        }


@dataclass
class PageRecord:
    page_number: int
    status: str = "pending"  # "pending" | "reading" | "done" | "skipped" | "error"
    mode: str = "ocr"  # "ocr" | "skip"
    columns: str = "auto"  # "auto" | "1" | "2" | "3"
    width: int = 0
    height: int = 0
    blocks: list[BlockRecord] = field(default_factory=list)
    error: str | None = None
    ocr_seconds: float | None = None
    timings: dict[str, float] = field(default_factory=dict)

    def summary(self, excluded_kinds: set[str]) -> dict[str, Any]:
        left_out = sum(
            1 for b in self.blocks if b.excluded or b.kind in excluded_kinds or b.excluded_by_rule is not None
        )
        low_conf = any(
            not (b.excluded or b.kind in excluded_kinds or b.excluded_by_rule is not None)
            and b.kind in ("body", "heading")
            and b.score < 0.78
            for b in self.blocks
        )
        return {
            "page_number": self.page_number,
            "status": self.status,
            "mode": self.mode,
            "columns": self.columns,
            "block_count": len(self.blocks),
            "left_out_count": left_out,
            "needs_check": low_conf,
            "error": self.error,
            "ocr_seconds": round(self.ocr_seconds, 2) if self.ocr_seconds is not None else None,
        }


@dataclass
class GlobalRule:
    id: str
    kind: str
    sample_text: str
    norm_text: str
    cy_ratio: float

    def matches(self, blk: BlockRecord, page_h: int) -> bool:
        if self.norm_text:
            blk_norm = _norm_rule_text(blk.text)
            if blk_norm == self.norm_text:
                return True
            if len(self.norm_text) >= 4 and difflib.SequenceMatcher(None, blk_norm, self.norm_text).ratio() >= 0.84:
                blk_cy = ((blk.bbox[1] + blk.bbox[3]) * 0.5) / float(max(page_h, 1))
                if abs(blk_cy - self.cy_ratio) <= 0.12:
                    return True
        return False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "sample_text": self.sample_text,
            "norm_text": self.norm_text,
            "cy_ratio": round(self.cy_ratio, 3),
        }


@dataclass
class BookRecord:
    id: str
    filename: str
    pdf_bytes: bytes
    total_pages: int
    dpi: int = 160
    status: str = "queued"  # "queued" | "reading" | "paused" | "done"
    pages: dict[int, PageRecord] = field(default_factory=dict)
    excluded_kinds: set[str] = field(default_factory=lambda: set(DEFAULT_REMOVED_KINDS))
    global_rules: list[GlobalRule] = field(default_factory=list)
    exported_path: str | None = None
    source_location: str = ""
    title: str = ""
    author: str = ""
    title_manual: bool = False
    author_manual: bool = False
    book_wall_seconds: float | None = None

    def __post_init__(self) -> None:
        if not self.title:
            self.title = Path(self.filename).stem.replace("_", " ").strip()
        if not self.pages:
            for p in range(1, self.total_pages + 1):
                if p == 1 and self.total_pages > 1:
                    # Skip page 1 (cover) by default; user can re-enable OCR anytime
                    self.pages[p] = PageRecord(page_number=p, status="skipped", mode="skip")
                else:
                    self.pages[p] = PageRecord(page_number=p)

    def timing_stats(self) -> dict[str, Any]:
        timed_pages = [p for p in self.pages.values() if p.ocr_seconds is not None and p.ocr_seconds > 0]
        n = len(timed_pages)
        pages_sum_sec = round(sum(float(p.ocr_seconds or 0.0) for p in timed_pages), 2) if n else 0.0
        total_book_sec = (
            round(float(self.book_wall_seconds), 2)
            if self.book_wall_seconds is not None and self.book_wall_seconds > 0
            else pages_sum_sec
        )
        avg_page = round(total_book_sec / n, 2) if n and total_book_sec > 0 else (round(pages_sum_sec / n, 2) if n else None)
        content_pages = sum(1 for p in self.pages.values() if p.mode != "skip")
        est_book = round(avg_page * content_pages, 2) if avg_page is not None else None

        stage_keys = ("render", "layout_rtdetr", "line_det_ppocrv5", "rec_svtr", "postprocess_and_io")
        stage_totals: dict[str, float] = {}
        stage_avg: dict[str, float] = {}
        for k in stage_keys:
            vals = [float(p.timings.get(k, 0.0)) for p in timed_pages if k in p.timings]
            if vals:
                s = round(sum(vals), 2)
                stage_totals[k] = s
                stage_avg[k] = round(s / len(vals), 3)

        return {
            "ocr_pages_timed": n,
            "total_ocr_seconds": total_book_sec,
            "total_book_seconds": total_book_sec,
            "avg_sec_per_page": avg_page,
            "est_book_seconds": est_book,
            "stage_totals_sec": stage_totals,
            "stage_avg_per_page_sec": stage_avg,
        }

    def summary(self) -> dict[str, Any]:
        done_count = sum(1 for p in self.pages.values() if p.status in ("done", "skipped"))
        return {
            "id": self.id,
            "filename": self.filename,
            "title": self.title,
            "author": self.author,
            "total_pages": self.total_pages,
            "done_pages": done_count,
            "status": self.status,
            "excluded_kinds": sorted(self.excluded_kinds),
            "global_rules": [r.to_dict() for r in self.global_rules],
            "exported_path": self.exported_path,
            "source_location": self.source_location or self.filename,
            **self.timing_stats(),
        }


class ProjectStore:
    """Central thread-safe manager for books, pages, block edits, and Full Auto batching."""

    def __init__(self, engine: BookOCREngine, library_store: LibraryStore | None = None) -> None:
        self.engine = engine
        self.library_store = library_store or LibraryStore()
        self._lock = threading.RLock()
        self._books: dict[str, BookRecord] = {}
        self._book_order: list[str] = []
        self._preview_cache: OrderedDict[tuple[str, int], bytes] = OrderedDict()
        self._auto_thread: threading.Thread | None = None
        self._pause_event = threading.Event()
        self._stop_event = threading.Event()
        self._auto_running = False
        self._auto_export = True
        self._auto_use_layout_model = False
        self._current_book_id: str | None = None
        self._current_page_num: int | None = None
        self._avg_sec_per_page: float = 0.0
        self._load_workspace()

    def _book_dir(self, book_id: str) -> Path:
        return WORKSPACE_BOOKS_DIR / book_id

    def _save_order(self) -> None:
        with self._lock:
            _atomic_write_json(WORKSPACE_ORDER_PATH, list(self._book_order))

    def _save_book_state(self, book: BookRecord) -> None:
        bdir = self._book_dir(book.id)
        bdir.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": book.id,
            "filename": book.filename,
            "total_pages": book.total_pages,
            "dpi": book.dpi,
            "status": book.status,
            "excluded_kinds": sorted(book.excluded_kinds),
            "global_rules": [r.to_dict() for r in book.global_rules],
            "exported_path": book.exported_path,
            "source_location": book.source_location or book.filename,
            "title": book.title,
            "author": book.author,
            "title_manual": book.title_manual,
            "author_manual": book.author_manual,
            "book_wall_seconds": book.book_wall_seconds,
            "pages": {
                str(p_num): {
                    "page_number": p.page_number,
                    "status": p.status,
                    "mode": p.mode,
                    "columns": p.columns,
                    "width": p.width,
                    "height": p.height,
                    "error": p.error,
                    "ocr_seconds": p.ocr_seconds,
                    "timings": p.timings,
                    "blocks": [b.to_dict() for b in p.blocks],
                }
                for p_num, p in sorted(book.pages.items())
            },
        }
        try:
            _atomic_write_json(bdir / "state.json", payload)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to save workspace state for book %s", book.id)

    def _load_workspace(self) -> None:
        order: list[str] = []
        if WORKSPACE_ORDER_PATH.exists():
            try:
                raw_order = json.loads(WORKSPACE_ORDER_PATH.read_text(encoding="utf-8"))
                if isinstance(raw_order, list):
                    order = [str(x) for x in raw_order]
            except Exception:  # noqa: BLE001
                logger.exception("Failed to read workspace order.json")

        discovered = [p.name for p in sorted(WORKSPACE_BOOKS_DIR.iterdir()) if p.is_dir()]
        all_ids = order + [bid for bid in discovered if bid not in order]
        loaded = 0
        for bid in all_ids:
            bdir = self._book_dir(bid)
            state_path = bdir / "state.json"
            pdf_path = bdir / "source.pdf"
            if not state_path.exists() or not pdf_path.exists():
                continue
            try:
                data = json.loads(state_path.read_text(encoding="utf-8"))
                pdf_bytes = pdf_path.read_bytes()
                pages: dict[int, PageRecord] = {}
                for k, pd in (data.get("pages") or {}).items():
                    p_num = int(pd.get("page_number", k))
                    st = pd.get("status", "pending")
                    if st == "reading":
                        st = "pending"
                    blocks = [
                        BlockRecord(
                            id=str(b.get("id") or uuid.uuid4().hex[:8]),
                            index=int(b.get("index", i)),
                            bbox=list(b.get("bbox") or [0, 0, 0, 0]),
                            kind=str(b.get("kind", "body")),
                            text=str(b.get("text", "")),
                            score=float(b.get("score", 1.0)),
                            excluded=bool(b.get("excluded", False)),
                            excluded_by_rule=b.get("excluded_by_rule"),
                            warnings=list(b.get("warnings") or []),
                        )
                        for i, b in enumerate(pd.get("blocks") or [], start=1)
                    ]
                    pages[p_num] = PageRecord(
                        page_number=p_num,
                        status=st,
                        mode=str(pd.get("mode", "ocr")),
                        columns=str(pd.get("columns", "auto")),
                        width=int(pd.get("width", 0)),
                        height=int(pd.get("height", 0)),
                        blocks=blocks,
                        error=pd.get("error"),
                        ocr_seconds=float(pd["ocr_seconds"]) if pd.get("ocr_seconds") is not None else None,
                        timings={str(tk): float(tv) for tk, tv in (pd.get("timings") or {}).items()},
                    )
                rules = [
                    GlobalRule(
                        id=str(r["id"]),
                        kind=str(r.get("kind", "header")),
                        sample_text=str(r.get("sample_text", "")),
                        norm_text=str(r.get("norm_text", "")),
                        cy_ratio=float(r.get("cy_ratio", 0.0)),
                    )
                    for r in (data.get("global_rules") or [])
                    if isinstance(r, dict) and r.get("id")
                ]
                status = str(data.get("status", "queued"))
                if status in ("reading", "paused"):
                    status = "queued"
                book = BookRecord(
                    id=str(data.get("id", bid)),
                    filename=str(data.get("filename", f"{bid}.pdf")),
                    pdf_bytes=pdf_bytes,
                    total_pages=int(data.get("total_pages", len(pages))),
                    dpi=int(data.get("dpi", 160)),
                    status=status,
                    pages=pages,
                    excluded_kinds=set(data.get("excluded_kinds") or DEFAULT_REMOVED_KINDS),
                    global_rules=rules,
                    exported_path=data.get("exported_path"),
                    source_location=str(data.get("source_location") or data.get("filename") or ""),
                    title=str(data.get("title") or ""),
                    author=str(data.get("author") or ""),
                    title_manual=bool(data.get("title_manual", False)),
                    author_manual=bool(data.get("author_manual", False)),
                    book_wall_seconds=float(data["book_wall_seconds"]) if data.get("book_wall_seconds") is not None else None,
                )
                with self._lock:
                    self._books[book.id] = book
                    self._book_order.append(book.id)
                loaded += 1
            except Exception:  # noqa: BLE001
                logger.exception("Failed to restore book %s from workspace", bid)
        if loaded:
            logger.info("Restored %d book(s) from local workspace: %s", loaded, WORKSPACE_DIR)

    def add_pdf(
        self,
        filename: str,
        pdf_bytes: bytes,
        dpi: int = 160,
        source_location: str = "",
    ) -> BookRecord:
        total = get_pdf_page_count(pdf_bytes)
        if total <= 0:
            raise ValueError(f"PDF '{filename}' has 0 pages.")
        book_id = uuid.uuid4().hex[:10]
        book = BookRecord(
            id=book_id,
            filename=filename,
            pdf_bytes=pdf_bytes,
            total_pages=total,
            dpi=dpi,
            source_location=(source_location or filename).strip(),
        )
        with self._lock:
            self._books[book_id] = book
            self._book_order.append(book_id)
            bdir = self._book_dir(book_id)
            bdir.mkdir(parents=True, exist_ok=True)
            try:
                (bdir / "source.pdf").write_bytes(pdf_bytes)
            except Exception:  # noqa: BLE001
                logger.exception("Failed writing source PDF for %s", book_id)
            self._save_book_state(book)
            self._save_order()
        return book

    def list_books(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._books[bid].summary() for bid in self._book_order if bid in self._books]

    def get_book(self, book_id: str) -> BookRecord:
        with self._lock:
            if book_id not in self._books:
                raise KeyError(f"Book '{book_id}' not found.")
            return self._books[book_id]

    def remove_book(self, book_id: str) -> dict[str, Any]:
        with self._lock:
            if book_id not in self._books:
                raise KeyError(f"Book '{book_id}' not found.")
            del self._books[book_id]
            self._book_order = [bid for bid in self._book_order if bid != book_id]
            stale_keys = [k for k in self._preview_cache if k[0] == book_id]
            for k in stale_keys:
                del self._preview_cache[k]
            self._save_order()
            bdir = self._book_dir(book_id)
            if bdir.exists():
                shutil.rmtree(bdir, ignore_errors=True)
            return self.batch_status()

    def get_page_image_jpeg(self, book_id: str, page_number: int) -> bytes:
        key = (book_id, page_number)
        with self._lock:
            cached = self._preview_cache.get(key)
            if cached is not None:
                self._preview_cache.move_to_end(key)
                return cached
        book = self.get_book(book_id)
        rendered = render_pdf_page(book.pdf_bytes, page_number=page_number, dpi=book.dpi)
        buf = io.BytesIO()
        rendered.image.save(buf, format="JPEG", quality=85, optimize=True)
        data = buf.getvalue()
        with self._lock:
            self._preview_cache[key] = data
            while len(self._preview_cache) > 30:
                self._preview_cache.popitem(last=False)
        return data

    def _apply_global_rules(self, book: BookRecord, page: PageRecord) -> None:
        for blk in page.blocks:
            blk.excluded_by_rule = None
            for rule in book.global_rules:
                if rule.matches(blk, page.height or 1000):
                    blk.excluded_by_rule = rule.id
                    break

    def process_page(
        self,
        book_id: str,
        page_number: int,
        *,
        mode: str | None = None,
        columns: str | None = None,
    ) -> PageRecord:
        book = self.get_book(book_id)
        with self._lock:
            if page_number not in book.pages:
                raise KeyError(f"Page {page_number} not found.")
            page = book.pages[page_number]
            if mode is not None:
                page.mode = mode
            if columns is not None:
                page.columns = columns
            active_mode = page.mode
            active_cols = page.columns
            if active_mode == "skip":
                page.status = "skipped"
                page.blocks = []
                return page
            page.status = "reading"
            page.error = None

        t0 = time.perf_counter()
        try:
            t_render0 = time.perf_counter()
            rendered = render_pdf_page(book.pdf_bytes, page_number=page_number, dpi=book.dpi)
            t_render = time.perf_counter() - t_render0

            results = self.engine.process_page_image(
                rendered.image,
                page_number=page_number,
                columns=active_cols,
            )
            model_timings = self.engine.last_page_timings

            block_records = [
                BlockRecord(
                    id=uuid.uuid4().hex[:8],
                    index=r["index"],
                    bbox=r["bbox"],
                    kind=r["kind"],
                    text=r["text"],
                    score=r["score"],
                    warnings=list(r.get("warnings") or []),
                )
                for r in results
            ]

            with self._lock:
                page.width = rendered.width
                page.height = rendered.height
                page.blocks = block_records
                page.status = "done"
                self._apply_global_rules(book, page)
                recommend_book_metadata(book)
                self._save_book_state(book)
                dt = time.perf_counter() - t0
                known_models = (
                    t_render
                    + float(model_timings.get("layout_rtdetr", 0.0))
                    + float(model_timings.get("line_det_ppocrv5", 0.0))
                    + float(model_timings.get("rec_svtr", 0.0))
                )
                post_io = max(0.0, dt - known_models)
                page.ocr_seconds = round(dt, 3)
                page.timings = {
                    "render": round(t_render, 3),
                    "layout_rtdetr": round(float(model_timings.get("layout_rtdetr", 0.0)), 3),
                    "line_det_ppocrv5": round(float(model_timings.get("line_det_ppocrv5", 0.0)), 3),
                    "rec_svtr": round(float(model_timings.get("rec_svtr", 0.0)), 3),
                    "postprocess_and_io": round(post_io, 3),
                }
                if self._avg_sec_per_page <= 0:
                    self._avg_sec_per_page = dt
                else:
                    self._avg_sec_per_page = 0.7 * self._avg_sec_per_page + 0.3 * dt
                self._save_book_state(book)
            return page
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed processing %s page %s", book_id, page_number)
            with self._lock:
                page.status = "error"
                page.error = str(exc)
                self._save_book_state(book)
            return page

    def set_page_mode(self, book_id: str, page_number: int, mode: str) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            page.mode = mode
            if mode == "skip":
                page.status = "skipped"
                page.blocks = []
            elif page.status == "skipped":
                page.status = "pending"
            self._save_book_state(book)
            return self.get_page_detail(book_id, page_number)

    def get_page_detail(self, book_id: str, page_number: int) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            return {
                "book_id": book.id,
                "page_number": page.page_number,
                "status": page.status,
                "mode": page.mode,
                "columns": page.columns,
                "width": page.width,
                "height": page.height,
                "error": page.error,
                "excluded_kinds": sorted(book.excluded_kinds),
                "blocks": [
                    {
                        **b.to_dict(),
                        "effective_excluded": bool(
                            b.excluded or b.kind in book.excluded_kinds or b.excluded_by_rule is not None
                        ),
                    }
                    for b in page.blocks
                ],
            }

    def update_block(
        self,
        book_id: str,
        page_number: int,
        block_id: str,
        *,
        text: str | None = None,
        kind: str | None = None,
        excluded: bool | None = None,
    ) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            for blk in page.blocks:
                if blk.id == block_id:
                    prev_kind = blk.kind
                    if text is not None:
                        blk.text = text
                    if kind is not None:
                        blk.kind = kind
                        if prev_kind == "table" and kind != "table" and text is None:
                            blk.text = _strip_markdown_table_pipes(blk.text)
                    if excluded is not None:
                        blk.excluded = excluded
                    self._save_book_state(book)
                    return self.get_page_detail(book_id, page_number)
        raise KeyError(f"Block '{block_id}' not found.")

    def move_block(self, book_id: str, page_number: int, block_id: str, direction: str) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            idx = next((i for i, b in enumerate(page.blocks) if b.id == block_id), None)
            if idx is None:
                raise KeyError(f"Block '{block_id}' not found.")
            new_idx = idx - 1 if direction == "up" else idx + 1
            if 0 <= new_idx < len(page.blocks):
                page.blocks[idx], page.blocks[new_idx] = page.blocks[new_idx], page.blocks[idx]
                for i, b in enumerate(page.blocks, start=1):
                    b.index = i
                self._save_book_state(book)
            return self.get_page_detail(book_id, page_number)

    def delete_block(self, book_id: str, page_number: int, block_id: str) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            page.blocks = [b for b in page.blocks if b.id != block_id]
            for i, b in enumerate(page.blocks, start=1):
                b.index = i
            self._save_book_state(book)
            return self.get_page_detail(book_id, page_number)

    def set_excluded_kinds(self, book_id: str, kinds: list[str]) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            book.excluded_kinds = set(kinds)
            self._save_book_state(book)
            return book.summary()

    def add_global_rule_from_block(self, book_id: str, page_number: int, block_id: str) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            page = book.pages[page_number]
            blk = next((b for b in page.blocks if b.id == block_id), None)
            if blk is None:
                raise KeyError(f"Block '{block_id}' not found.")
            cy_ratio = ((blk.bbox[1] + blk.bbox[3]) * 0.5) / float(max(page.height or 1000, 1))
            rule = GlobalRule(
                id=uuid.uuid4().hex[:8],
                kind=blk.kind,
                sample_text=blk.text[:80],
                norm_text=_norm_rule_text(blk.text),
                cy_ratio=cy_ratio,
            )
            book.global_rules.append(rule)
            for p in book.pages.values():
                if p.blocks:
                    self._apply_global_rules(book, p)
            self._save_book_state(book)
            return book.summary()

    def remove_global_rule(self, book_id: str, rule_id: str) -> dict[str, Any]:
        book = self.get_book(book_id)
        with self._lock:
            book.global_rules = [r for r in book.global_rules if r.id != rule_id]
            for p in book.pages.values():
                if p.blocks:
                    self._apply_global_rules(book, p)
            self._save_book_state(book)
            return book.summary()

    def set_book_metadata(
        self,
        book_id: str,
        *,
        title: str | None = None,
        author: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            book = self.get_book(book_id)
            if title is not None:
                clean_t = title.strip()
                book.title = clean_t or Path(book.filename).stem.replace("_", " ").strip()
                book.title_manual = bool(clean_t)
            if author is not None:
                clean_a = author.strip()
                book.author = clean_a
                book.author_manual = bool(clean_a)
            if not book.title_manual or not book.author_manual:
                recommend_book_metadata(book)
            self._save_book_state(book)
            return book.summary()

    def book_metadata_dict(
        self,
        book_id: str,
        *,
        real_text_only: bool = True,
        text_fmt: str = "txt",
    ) -> dict[str, Any]:
        with self._lock:
            return build_book_metadata(self.get_book(book_id), real_text_only=real_text_only, text_fmt=text_fmt)

    def export_book(
        self,
        book_id: str,
        fmt: str = "txt",
        *,
        real_text_only: bool = True,
    ) -> tuple[str, str]:
        """Return ``(filename, content)`` for ``txt``, ``md``, ``json``, or ``meta``."""
        with self._lock:
            return export_book_content(self.get_book(book_id), fmt=fmt, real_text_only=real_text_only)

    def all_books_metadata(self, *, real_text_only: bool = True) -> list[dict[str, Any]]:
        with self._lock:
            out: list[dict[str, Any]] = []
            for bid in self._book_order:
                book = self._books.get(bid)
                if not book:
                    continue
                meta = build_book_metadata(book, real_text_only=real_text_only, text_fmt="txt")
                meta["status"] = book.status
                meta["done_pages"] = sum(1 for p in book.pages.values() if p.status in ("done", "skipped"))
                out.append(meta)
            return out

    def export_all_zip(self, fmt: str = "txt", *, real_text_only: bool = True) -> bytes:
        with self._lock:
            books = [self._books[bid] for bid in self._book_order if bid in self._books]
            return export_books_zip(books, fmt=fmt, real_text_only=real_text_only)

    def save_book_to_library(self, book_id: str, *, real_text_only: bool = True) -> dict[str, Any]:
        book = self.get_book(book_id)
        return self.library_store.save_from_book(book, real_text_only=real_text_only)

    def start_full_auto(
        self,
        book_ids: list[str] | None = None,
        auto_export: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            self._auto_export = auto_export
            self._pause_event.clear()
            self._stop_event.clear()
            if self._auto_running and self._auto_thread and self._auto_thread.is_alive():
                return self.batch_status()

            targets = book_ids or list(self._book_order)
            for bid in targets:
                if bid in self._books and self._books[bid].status != "done":
                    self._books[bid].status = "queued"

            self._auto_running = True
            self._auto_thread = threading.Thread(
                target=self._run_auto_worker,
                args=(targets,),
                daemon=True,
                name="full-auto-ocr",
            )
            self._auto_thread.start()
            return self.batch_status()

    def pause_auto(self) -> dict[str, Any]:
        self._pause_event.set()
        return self.batch_status()

    def resume_auto(self) -> dict[str, Any]:
        self._pause_event.clear()
        return self.batch_status()

    def batch_status(self) -> dict[str, Any]:
        with self._lock:
            total_pages = sum(b.total_pages for b in self._books.values())
            done_pages = sum(
                sum(1 for p in b.pages.values() if p.status in ("done", "skipped"))
                for b in self._books.values()
            )
            remaining = max(0, total_pages - done_pages)
            eta_sec = round(remaining * self._avg_sec_per_page, 1) if self._avg_sec_per_page > 0 else None
            return {
                "running": self._auto_running,
                "paused": self._pause_event.is_set(),
                "current_book_id": self._current_book_id,
                "current_page_number": self._current_page_num,
                "total_pages": total_pages,
                "done_pages": done_pages,
                "eta_seconds": eta_sec,
                "books": self.list_books(),
            }

    def _run_auto_worker(self, initial_targets: list[str]) -> None:
        try:
            seen: set[str] = set()
            while not self._stop_event.is_set():
                next_book_id: str | None = None
                with self._lock:
                    candidates = list(initial_targets) + [
                        bid for bid in self._book_order if bid not in initial_targets
                    ]
                    for bid in candidates:
                        if bid in seen:
                            continue
                        b = self._books.get(bid)
                        if b and any(p.status == "pending" for p in b.pages.values()):
                            next_book_id = bid
                            break
                if next_book_id is None:
                    break

                seen.add(next_book_id)
                book = self.get_book(next_book_id)
                book_t0 = time.perf_counter()
                paused_total = 0.0
                with self._lock:
                    book.status = "reading"
                    self._current_book_id = next_book_id

                for p_num in range(1, book.total_pages + 1):
                    if self._stop_event.is_set():
                        break
                    if self._pause_event.is_set() and not self._stop_event.is_set():
                        p_t0 = time.perf_counter()
                        while self._pause_event.is_set() and not self._stop_event.is_set():
                            with self._lock:
                                book.status = "paused"
                            time.sleep(0.25)
                        paused_total += time.perf_counter() - p_t0
                    if self._stop_event.is_set():
                        break
                    with self._lock:
                        book.status = "reading"
                        pg = book.pages[p_num]
                        if pg.status != "pending":
                            continue
                        self._current_page_num = p_num
                    self.process_page(next_book_id, p_num)
                    time.sleep(0.05)

                with self._lock:
                    all_finished = all(p.status in ("done", "skipped", "error") for p in book.pages.values())
                    if all_finished:
                        book.status = "done"
                        book.book_wall_seconds = round(max(0.0, time.perf_counter() - book_t0 - paused_total), 2)
                    self._save_book_state(book)

                if self._auto_export and all_finished:
                    out_name, content = self.export_book(next_book_id, fmt="txt")
                    out_path = EXPORTS_DIR / out_name
                    out_path.write_text(content, encoding="utf-8")
                    with self._lock:
                        book.exported_path = str(out_path)
                        book.book_wall_seconds = round(max(0.0, time.perf_counter() - book_t0 - paused_total), 2)
                        self._save_book_state(book)
                    try:
                        self.library_store.save_from_book(book, exported_path=str(out_path))
                    except Exception:  # noqa: BLE001
                        logger.exception("Failed saving %s to library", book.filename)
        finally:
            with self._lock:
                self._auto_running = False
                self._current_book_id = None
                self._current_page_num = None
