"""Persistent library catalog for finished OCR books, covers, and exports."""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .exporter import build_book_metadata, export_book_content
from .paths import (
    EXPORTS_DIR,
    LIBRARY_COVERS_DIR,
    LIBRARY_DIR,
    LIBRARY_INDEX_PATH,
    LIBRARY_TEXTS_DIR,
)
from .pdf_utils import render_pdf_page

if TYPE_CHECKING:
    from .project_store import BookRecord

logger = logging.getLogger(__name__)

COVERS_DIR = LIBRARY_COVERS_DIR
TEXTS_DIR = LIBRARY_TEXTS_DIR
INDEX_PATH = LIBRARY_INDEX_PATH

for _d in (LIBRARY_DIR, COVERS_DIR, TEXTS_DIR, EXPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _stable_id(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" ._")
    return cleaned or "book"


_AUTHOR_PREFIXES = (
    "ဦး", "ဒေါ်", "ဆရာ", "အရှင်", "သခင်", "ဒဂုန်", "မောင်", "ကို", "မ", "ဒေါက်တာ", "ဗိုလ်", "သုတေသီ",
)
_KNOWN_AUTHORS = {
    "ပုညခင်", "ကြည်အေး", "ခင်ခင်ထူး", "တင်မိုး", "တင်နိုင်တိုး", "နေဝင်းမြင့်", "နေဝင်းမြင့်",
    "မိုးမိုးအင်းလျား", "ဆန်နီညိမ်း", "ဆရာအောင်သင်း", "အောင်သင်း", "သခင်သန်းထွန်း",
    "အရှင်ဇနကာဘိဝံသ", "ဦးနု", "ဒဂုန်ဦးစန်းငွေ", "သုတေသီဆရာငြိမ်း", "မင်းသုဝဏ်",
    "ဇော်ဂျီ", "တာရာမင်းဝေ", "ဂျူး", "မစန္ဒာ", "ဖေမြင့်", "မြသန်းတင့်", "ပါရဂူ",
}


def _clean_part(s: str) -> str:
    return re.sub(r"[\s_]+", " ", s.replace("\u200c", "").replace("\u200b", "")).strip(" ,၊-_")


def _norm_author_check(s: str) -> str:
    return s.replace("\u103a\u1037", "\u1037\u103a").replace(" ", "")


def _is_author_token(part: str) -> bool:
    p = _clean_part(part)
    if not p:
        return False
    compact = p.replace(" ", "")
    if compact in _KNOWN_AUTHORS or _norm_author_check(compact) in _KNOWN_AUTHORS:
        return True
    if any(p.startswith(pref) for pref in _AUTHOR_PREFIXES) and len(p) <= 22:
        return True
    return False


def _guess_title_author_from_text_and_name(stem: str, text: str) -> tuple[str, str]:
    base_stem = re.sub(r"_clean$", "", stem).strip()
    clean_stem = _clean_part(base_stem)

    # 1. Explicit "Title - Author" header line in text (from new exports)
    first_line = ""
    for ln in text.splitlines():
        s = ln.strip()
        if s:
            first_line = s
            break
    if first_line and len(first_line) <= 140 and " - " in first_line:
        parts = first_line.split(" - ", 1)
        t = parts[0].strip()
        a = parts[1].strip()
        if t and a:
            return t, a

    # 2. Burmese comma separator "၊" in filename (e.g. "ကဗျာမမီ၊ပုညခင်" or "ကြည်အေး၊မီ")
    if "၊" in base_stem:
        parts = [_clean_part(p) for p in base_stem.split("၊") if _clean_part(p)]
        if len(parts) == 2:
            left, right = parts
            if _is_author_token(left) and not _is_author_token(right):
                return right, left
            if _is_author_token(right) and not _is_author_token(left):
                return left, right
            # Default: trailing short token after ၊ is usually the author
            if len(right) <= 20 and len(right) <= len(left):
                return left, right
            return left, right

    # 3. Underscore-separated author token in filename (e.g. "ခင်ခင်ထူး_ရက်ကန်းလွန်း", "ကဗျာရေးသူနှင့်_စာတမ်း_တင်မိုး")
    if "_" in base_stem:
        uparts = [_clean_part(p) for p in base_stem.split("_") if _clean_part(p)]
        if len(uparts) >= 2:
            if _is_author_token(uparts[-1]):
                return " ".join(uparts[:-1]), uparts[-1]
            if _is_author_token(uparts[0]):
                return " ".join(uparts[1:]), uparts[0]

    # 4. Conservative author cue line in opening text (e.g. "ရေးသူ - ...", "စာရေးသူ ...", "ပြုစုသူ ...")
    if text:
        head = text[:2000]
        m = re.search(
            r"(?:^|\n)\s*(?:စာရေးသူ|စာရေးဆရာ|ရေးသူ|ရေးသားသူ|ပြုစုသူ|ဘာသာပြန်သူ|ဘာသာပြန်)\s*[:：\-–—]\s*([^\n]{2,40})",
            head,
        )
        if m:
            cand = _clean_part(m.group(1))
            if cand and len(cand) <= 30 and not re.search(r"[။?()]", cand):
                return clean_stem or base_stem, cand

    return clean_stem or base_stem, ""


class LibraryStore:
    """Thread-safe JSON-backed library of completed OCR books."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not INDEX_PATH.exists():
                self._items = {}
                return
            try:
                raw = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._items = {str(item["id"]): item for item in raw if isinstance(item, dict) and item.get("id")}
                elif isinstance(raw, dict):
                    self._items = {str(k): v for k, v in raw.items() if isinstance(v, dict)}
            except Exception:  # noqa: BLE001
                logger.exception("Failed to load library index from %s", INDEX_PATH)
                self._items = {}

    def _save(self) -> None:
        with self._lock:
            items = sorted(
                self._items.values(),
                key=lambda x: x.get("finished_at") or "",
                reverse=True,
            )
            tmp = INDEX_PATH.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(INDEX_PATH)

    def _cover_path(self, item_id: str) -> Path:
        return COVERS_DIR / f"{item_id}.jpg"

    def _text_path(self, item_id: str, fmt: str) -> Path:
        ext = "md" if fmt == "md" else ("json" if fmt == "json" else "txt")
        return TEXTS_DIR / f"{item_id}.{ext}"

    def _render_and_save_cover(self, item_id: str, pdf_bytes: bytes) -> bool:
        try:
            rendered = render_pdf_page(pdf_bytes, page_number=1, dpi=96)
            img = rendered.image.convert("RGB")
            max_w = 420
            if img.width > max_w:
                ratio = max_w / float(img.width)
                img = img.resize((max_w, max(1, int(img.height * ratio))))
            out = self._cover_path(item_id)
            img.save(out, format="JPEG", quality=82, optimize=True)
            return True
        except Exception:  # noqa: BLE001
            logger.exception("Failed to render cover for library item %s", item_id)
            return False

    def save_from_book(
        self,
        book: "BookRecord",
        *,
        real_text_only: bool = True,
        exported_path: str | None = None,
    ) -> dict[str, Any]:
        """Persist a finished OCR BookRecord (metadata, cover photo, txt/md/json) into the library."""
        source_loc = (getattr(book, "source_location", "") or "").strip() or book.filename
        item_id = _stable_id(f"book:{source_loc}:{book.filename}")

        meta = build_book_metadata(book, real_text_only=real_text_only, text_fmt="txt")
        _, txt_content = export_book_content(book, fmt="txt", real_text_only=real_text_only)
        _, md_content = export_book_content(book, fmt="md", real_text_only=real_text_only)
        _, json_content = export_book_content(book, fmt="json", real_text_only=real_text_only)

        self._text_path(item_id, "txt").write_text(txt_content, encoding="utf-8")
        self._text_path(item_id, "md").write_text(md_content, encoding="utf-8")
        self._text_path(item_id, "json").write_text(json_content, encoding="utf-8")

        has_cover = self._render_and_save_cover(item_id, book.pdf_bytes)
        if not has_cover and self._cover_path(item_id).exists():
            has_cover = True

        done_pages = sum(1 for p in book.pages.values() if p.status in ("done", "skipped"))
        title = (book.title or "").strip()
        author = (book.author or "").strip()
        if not author:
            guessed_t, guessed_a = _guess_title_author_from_text_and_name(Path(book.filename).stem, txt_content)
            if guessed_a:
                author = guessed_a
                if not getattr(book, "title_manual", False) and guessed_t:
                    title = guessed_t
        if not title:
            title = Path(book.filename).stem.replace("_", " ").strip()

        record = {
            "id": item_id,
            "filename": book.filename,
            "title": title,
            "author": author,
            "source_location": source_loc,
            "exported_path": exported_path or book.exported_path or str(self._text_path(item_id, "txt")),
            "total_pages": book.total_pages,
            "done_pages": done_pages,
            "exported_page_count": meta.get("exported_page_count", 0),
            "char_count": meta.get("char_count", len(txt_content)),
            "block_count": meta.get("block_count", 0),
            "avg_sec_per_page": meta.get("avg_sec_per_page"),
            "total_ocr_seconds": meta.get("total_ocr_seconds"),
            "total_book_seconds": meta.get("total_book_seconds"),
            "est_book_seconds": meta.get("est_book_seconds"),
            "ocr_pages_timed": meta.get("ocr_pages_timed", 0),
            "stage_totals_sec": meta.get("stage_totals_sec", {}),
            "stage_avg_per_page_sec": meta.get("stage_avg_per_page_sec", {}),
            "has_cover": has_cover,
            "available_formats": ["txt", "md", "json"],
            "finished_at": _now_iso(),
            "origin": "ocr",
        }
        with self._lock:
            self._items[item_id] = record
            self._save()
        return dict(record)

    def sync_exports(self) -> int:
        """Index any finished *_clean.txt files in exports/ that are not yet in the library."""
        if not EXPORTS_DIR.exists():
            return 0
        added = 0
        with self._lock:
            known_exported = {
                str(Path(item["exported_path"]).resolve()).lower()
                for item in self._items.values()
                if item.get("exported_path")
            }
            for txt_file in sorted(EXPORTS_DIR.glob("*_clean.txt")):
                resolved = str(txt_file.resolve())
                if resolved.lower() in known_exported:
                    continue
                item_id = _stable_id(f"export:{txt_file.name}")
                if item_id in self._items:
                    continue
                try:
                    content = txt_file.read_text(encoding="utf-8", errors="replace")
                except Exception:  # noqa: BLE001
                    logger.exception("Failed reading export file %s", txt_file)
                    continue
                stem = txt_file.stem
                base_stem = re.sub(r"_clean$", "", stem)
                title, author = _guess_title_author_from_text_and_name(stem, content)
                stat = txt_file.stat()
                finished_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
                self._items[item_id] = {
                    "id": item_id,
                    "filename": f"{base_stem}.pdf",
                    "title": title,
                    "author": author,
                    "source_location": resolved,
                    "exported_path": resolved,
                    "total_pages": 0,
                    "done_pages": 0,
                    "exported_page_count": 0,
                    "char_count": len(content),
                    "block_count": len([p for p in content.split("\n\n") if p.strip()]),
                    "has_cover": self._cover_path(item_id).exists(),
                    "available_formats": ["txt"],
                    "finished_at": finished_at,
                    "origin": "exports",
                }
                added += 1
            if added:
                self._save()
        self._backfill_legacy_authors()
        return added

    def _backfill_legacy_authors(self) -> None:
        changed = False
        with self._lock:
            for item in self._items.values():
                if item.get("origin") != "exports" or (item.get("author") or "").strip():
                    continue
                stem = Path(item.get("filename") or "").stem
                exp_path = item.get("exported_path") or ""
                text_head = ""
                if exp_path and Path(exp_path).exists():
                    try:
                        with Path(exp_path).open("r", encoding="utf-8", errors="replace") as fh:
                            text_head = fh.read(2200)
                    except OSError:
                        pass
                title, author = _guess_title_author_from_text_and_name(stem, text_head)
                if author:
                    item["title"] = title
                    item["author"] = author
                    changed = True
            if changed:
                self._save()

    def list_items(self, *, sync: bool = True) -> list[dict[str, Any]]:
        if sync:
            self.sync_exports()
        with self._lock:
            items = sorted(
                self._items.values(),
                key=lambda x: x.get("finished_at") or "",
                reverse=True,
            )
            return [dict(x) for x in items]

    def get_item(self, item_id: str) -> dict[str, Any]:
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                raise KeyError(f"Library item '{item_id}' not found.")
            return dict(item)

    def get_cover_bytes(self, item_id: str) -> bytes:
        with self._lock:
            if item_id not in self._items:
                raise KeyError(f"Library item '{item_id}' not found.")
        path = self._cover_path(item_id)
        if not path.exists():
            raise FileNotFoundError(f"No cover image for '{item_id}'.")
        return path.read_bytes()

    def get_content(self, item_id: str, fmt: str = "txt") -> tuple[str, str]:
        item = self.get_item(item_id)
        base_stem = _safe_filename(Path(item["filename"]).stem)
        if fmt == "meta":
            return f"{base_stem}_meta.json", json.dumps(item, ensure_ascii=False, indent=2)

        lib_path = self._text_path(item_id, fmt)
        if lib_path.exists():
            ext = "md" if fmt == "md" else ("json" if fmt == "json" else "txt")
            return f"{base_stem}_clean.{ext}", lib_path.read_text(encoding="utf-8", errors="replace")

        # Fallback for legacy synced exports (only txt exists on disk)
        exp_path = item.get("exported_path")
        if exp_path and Path(exp_path).exists():
            text = Path(exp_path).read_text(encoding="utf-8", errors="replace")
            if fmt == "json":
                payload = {
                    **item,
                    "text": text,
                }
                return f"{base_stem}_clean.json", json.dumps(payload, ensure_ascii=False, indent=2)
            ext = "md" if fmt == "md" else "txt"
            return f"{base_stem}_clean.{ext}", text

        raise FileNotFoundError(f"No exported file found for '{item_id}'.")

    def _sync_header_in_files(
        self,
        item_id: str,
        item: dict[str, Any],
        old_title: str,
        old_author: str,
    ) -> None:
        new_title = (item.get("title") or "").strip()
        new_author = (item.get("author") or "").strip()
        new_header = f"{new_title} - {new_author}" if (new_title and new_author) else (new_title or new_author)
        if not new_header:
            return
        old_headers = {
            h.strip()
            for h in (
                f"{old_title} - {old_author}" if (old_title and old_author) else "",
                old_title,
                f"{old_title} -",
            )
            if h.strip()
        }

        def _replace_top_line(content: str, *, is_md: bool) -> str:
            target = f"# {new_header}" if is_md else new_header
            lines = content.splitlines()
            first_idx = next((i for i, ln in enumerate(lines) if ln.strip()), None)
            if first_idx is None:
                return target
            first_clean = lines[first_idx].strip()
            first_no_hash = first_clean[2:].strip() if (is_md and first_clean.startswith("# ")) else first_clean
            if (is_md and first_clean.startswith("# ")) or first_no_hash in old_headers or " - " in first_no_hash and len(first_no_hash) <= 140:
                lines[first_idx] = target
                return "\n".join(lines)
            return f"{target}\n\n{content.lstrip()}"

        # Update .md
        md_path = self._text_path(item_id, "md")
        if md_path.is_file():
            try:
                updated_md = _replace_top_line(md_path.read_text(encoding="utf-8", errors="replace"), is_md=True)
                md_path.write_text(updated_md, encoding="utf-8")
            except OSError:
                pass

        # Update .txt (and synced exports/ file if present)
        txt_path = self._text_path(item_id, "txt")
        if txt_path.is_file():
            try:
                updated_txt = _replace_top_line(txt_path.read_text(encoding="utf-8", errors="replace"), is_md=False)
                txt_path.write_text(updated_txt, encoding="utf-8")
                item["char_count"] = len(updated_txt)
            except OSError:
                pass
        exp_path = item.get("exported_path")
        if exp_path:
            try:
                ep = Path(exp_path)
                if ep.is_file() and ep.resolve().parent == EXPORTS_DIR.resolve():
                    updated_exp = _replace_top_line(ep.read_text(encoding="utf-8", errors="replace"), is_md=False)
                    ep.write_text(updated_exp, encoding="utf-8")
                    item["char_count"] = len(updated_exp)
            except OSError:
                pass

        # Update .json title/author fields
        json_path = self._text_path(item_id, "json")
        if json_path.is_file():
            try:
                jobj = json.loads(json_path.read_text(encoding="utf-8", errors="replace"))
                if isinstance(jobj, dict):
                    jobj["title"] = new_title
                    jobj["author"] = new_author
                    json_path.write_text(json.dumps(jobj, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass

    def update_item(
        self,
        item_id: str,
        *,
        title: str | None = None,
        author: str | None = None,
        source_location: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                raise KeyError(f"Library item '{item_id}' not found.")
            old_title = (item.get("title") or "").strip()
            old_author = (item.get("author") or "").strip()
            if title is not None:
                clean_t = title.strip()
                item["title"] = clean_t or Path(item["filename"]).stem
            if author is not None:
                item["author"] = author.strip()
            if source_location is not None:
                item["source_location"] = source_location.strip()
            if title is not None or author is not None:
                self._sync_header_in_files(item_id, item, old_title, old_author)
            self._save()
            return dict(item)

    def save_content(self, item_id: str, fmt: str, content: str) -> dict[str, Any]:
        if fmt not in ("txt", "md", "json"):
            raise ValueError(f"Unsupported format: {fmt}")
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                raise KeyError(f"Library item '{item_id}' not found.")
            out_path = self._text_path(item_id, fmt)
            tmp = out_path.with_suffix(out_path.suffix + ".tmp")
            tmp.write_text(content, encoding="utf-8")
            tmp.replace(out_path)

            fmts = set(item.get("available_formats") or [])
            fmts.add(fmt)
            item["available_formats"] = sorted(fmts)

            if fmt == "txt":
                exp_path = item.get("exported_path")
                if exp_path:
                    try:
                        ep = Path(exp_path)
                        if ep.exists() and ep.resolve().parent == EXPORTS_DIR.resolve():
                            ep.write_text(content, encoding="utf-8")
                    except OSError:
                        logger.warning("Could not sync edited txt to %s", exp_path)
                item["char_count"] = len(content)
                item["block_count"] = len([p for p in content.split("\n\n") if p.strip()])
            self._save()
            return dict(item)

    def delete_item(self, item_id: str) -> dict[str, Any]:
        with self._lock:
            item = self._items.pop(item_id, None)
            if not item:
                raise KeyError(f"Library item '{item_id}' not found.")
            self._save()
        for p in (
            self._cover_path(item_id),
            self._text_path(item_id, "txt"),
            self._text_path(item_id, "md"),
            self._text_path(item_id, "json"),
        ):
            try:
                if p.exists():
                    p.unlink()
            except OSError:
                logger.warning("Could not delete library file %s", p)

        # Also delete the matching exported file in exports/ so it doesn't re-sync back
        exp_path = item.get("exported_path")
        if exp_path:
            try:
                ep = Path(exp_path).resolve()
                if ep.exists() and ep.parent == EXPORTS_DIR.resolve():
                    ep.unlink()
            except OSError:
                logger.warning("Could not delete export file %s", exp_path)
        return {"deleted": item_id, "count": len(self._items)}

    def delete_items(self, item_ids: list[str]) -> dict[str, Any]:
        deleted: list[str] = []
        for item_id in item_ids:
            try:
                self.delete_item(item_id)
                deleted.append(item_id)
            except KeyError:
                continue
        return {"deleted": deleted, "count": len(self._items)}

    def export_zip(self, item_ids: list[str], fmt: str = "txt") -> bytes:
        buf = io.BytesIO()
        metadata_only: list[dict[str, Any]] = []
        full_with_text: list[dict[str, Any]] = []
        used_names: set[str] = set()

        def _unique(name: str) -> str:
            candidate = name
            n = 2
            while candidate.lower() in used_names:
                stem, ext = name.rsplit(".", 1) if "." in name else (name, "txt")
                candidate = f"{stem}_{n}.{ext}"
                n += 1
            used_names.add(candidate.lower())
            return candidate

        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item_id in item_ids:
                try:
                    item = self.get_item(item_id)
                    txt_name, txt_content = self.get_content(item_id, fmt="txt")
                except (KeyError, FileNotFoundError):
                    continue

                # 1. Clean text file (.txt) for each book
                actual_txt = _unique(txt_name)
                zf.writestr(actual_txt, txt_content.encode("utf-8"))

                meta_obj = {
                    **item,
                    "text_file": actual_txt,
                }
                meta_obj.pop("text", None)
                metadata_only.append(meta_obj)
                full_with_text.append({
                    **meta_obj,
                    "text": txt_content,
                })

            # 2. One JSON with ONLY metadata (no texts)
            zf.writestr(
                "books_metadata.json",
                json.dumps(metadata_only, ensure_ascii=False, indent=2).encode("utf-8"),
            )
            # 3. One big JSON with all metadata + full texts inside
            zf.writestr(
                "books_full.json",
                json.dumps(full_with_text, ensure_ascii=False, indent=2).encode("utf-8"),
            )
        return buf.getvalue()

    def import_zip(self, zip_bytes: bytes) -> dict[str, Any]:
        """Import books from a library/export ZIP archive (.txt, .md, .json + optional metadata JSON)."""
        meta_by_stem: dict[str, dict[str, Any]] = {}
        files_by_stem: dict[str, dict[str, str]] = {}

        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            names = [n for n in zf.namelist() if not n.endswith("/") and "__MACOSX" not in n]

            # Pass 1: collect metadata files if present
            for name in names:
                base = Path(name).name
                low = base.lower()
                if low in ("library_metadata.json", "books_metadata.json", "books_full.json"):
                    try:
                        parsed = json.loads(zf.read(name).decode("utf-8", errors="replace"))
                        if isinstance(parsed, list):
                            for entry in parsed:
                                if not isinstance(entry, dict):
                                    continue
                                fn = str(entry.get("filename") or entry.get("text_file") or "")
                                if fn:
                                    s = re.sub(r"_clean$", "", Path(fn).stem).lower()
                                    meta_by_stem[s] = entry
                    except Exception:  # noqa: BLE001
                        logger.warning("Skipping invalid metadata JSON %s in zip", name)
                elif low.endswith("_meta.json"):
                    try:
                        entry = json.loads(zf.read(name).decode("utf-8", errors="replace"))
                        if isinstance(entry, dict):
                            s = re.sub(r"_meta$", "", Path(base).stem).lower()
                            meta_by_stem[s] = entry
                    except Exception:  # noqa: BLE001
                        logger.warning("Skipping invalid meta file %s in zip", name)

            # Pass 2: collect book content files
            for name in names:
                base = Path(name).name
                low = base.lower()
                if low.startswith(".") or low in ("library_metadata.json", "books_metadata.json", "books_full.json") or low.endswith("_meta.json"):
                    continue
                if "." not in base:
                    continue
                stem, ext = base.rsplit(".", 1)
                ext = ext.lower()
                if ext not in ("txt", "md", "json"):
                    continue
                norm_stem = re.sub(r"_clean$", "", stem)
                text = zf.read(name).decode("utf-8", errors="replace")
                files_by_stem.setdefault(norm_stem, {})[ext] = text

        imported_items: list[dict[str, Any]] = []
        with self._lock:
            for norm_stem, fmt_map in files_by_stem.items():
                meta = meta_by_stem.get(norm_stem.lower(), {})
                primary_text = fmt_map.get("txt") or fmt_map.get("md") or ""
                if not primary_text and "json" in fmt_map:
                    try:
                        jobj = json.loads(fmt_map["json"])
                        if isinstance(jobj, dict) and isinstance(jobj.get("text"), str):
                            primary_text = jobj["text"]
                        if isinstance(jobj, dict):
                            meta = {**jobj, **meta}
                    except Exception:  # noqa: BLE001
                        pass

                guessed_title, guessed_author = _guess_title_author_from_text_and_name(norm_stem, primary_text)
                filename = str(meta.get("filename") or f"{norm_stem}.pdf")
                source_loc = str(meta.get("source_location") or f"zip:{filename}")
                title = str(meta.get("title") or guessed_title).strip() or norm_stem
                author = str(meta.get("author") or guessed_author).strip()
                item_id = _stable_id(f"import:{norm_stem}:{filename}")

                for fmt, content in fmt_map.items():
                    self._text_path(item_id, fmt).write_text(content, encoding="utf-8")

                existing = self._items.get(item_id, {})
                avail = sorted(set(existing.get("available_formats") or []) | set(fmt_map.keys()))
                record = {
                    "id": item_id,
                    "filename": filename,
                    "title": title,
                    "author": author,
                    "source_location": source_loc,
                    "exported_path": str(self._text_path(item_id, "txt" if "txt" in fmt_map else avail[0])),
                    "total_pages": int(meta.get("total_pages") or 0),
                    "done_pages": int(meta.get("done_pages") or 0),
                    "exported_page_count": int(meta.get("exported_page_count") or 0),
                    "char_count": len(primary_text) if primary_text else int(meta.get("char_count") or 0),
                    "block_count": len([p for p in primary_text.split("\n\n") if p.strip()]) if primary_text else int(meta.get("block_count") or 0),
                    "has_cover": self._cover_path(item_id).exists(),
                    "available_formats": avail,
                    "finished_at": str(meta.get("finished_at") or _now_iso()),
                    "origin": "import",
                }
                self._items[item_id] = record
                imported_items.append(dict(record))
            if imported_items:
                self._save()

        return {
            "imported": len(imported_items),
            "items": imported_items,
            "total": len(self._items),
        }
