"""Pure-Python book title and author recommendation from OCR blocks."""
from __future__ import annotations

import re
from collections import Counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .project_store import BookRecord

_COPYRIGHT_RE = re.compile(
    r"(?:မူပိုင်|ပထမအကြိမ်|ဒုတိယအကြိမ်|တတိယအကြိမ်|ပုံနှိပ်|ထုတ်ဝေ|ဖြန့်ချိ|"
    r"စာပေတိုက်|စာအုပ်တိုက်|တန်ဖိုး|မျက်နှာဖုံး|ခွင့်ပြုချက်|အုပ်ရေ|"
    r"\bISBN\b|©|all\s+rights\s+reserved)",
    re.IGNORECASE,
)
_TOC_RE = re.compile(r"^(?:မာတိကာ|အကြောင်းအရာ|contents?)$", re.IGNORECASE)
_PREFACE_RE = re.compile(
    r"^(?:(?:စာရေးသူ|ထုတ်ဝေသူ|စာတည်း|ဘာသာပြန်သူ|မူရင်းစာရေးသူ)(?:၏|ရဲ့)?\s*)?"
    r"(?:နိဒါန်း|အမှာစာ|အမှာ|စကားချီး|မိတ်ဆက်|အဖွင့်စကား|ကျေးဇူးတင်လွှာ)",
    re.IGNORECASE,
)
_EXPLICIT_AUTHOR_PREFIX_RE = re.compile(
    r"^(?:ရေးသူ|စာရေးသူ|ပြုစုသူ|ဘာသာပြန်သူ|ဘာသာပြန်|မူရင်းစာရေးသူ|မူရင်းရေးသူ|စီစဉ်သူ|တည်းဖြတ်သူ)\s*[-–—:။]\s*(.{2,40})$"
)
_EXPLICIT_AUTHOR_SUFFIX_RE = re.compile(
    r"^(.{2,32}?)\s*(?:ရေးသားသည်|ရေးသည်|ဘာသာပြန်သည်|ဘာသာပြန်ဆိုသည်|ပြုစုသည်|\(ဘာသာပြန်\))$"
)
_STRIP_PAGE_NUM_RE = re.compile(
    r"^[\s\-–—.]*[\u1040-\u10490-9]+[\s\-–—.]*|[\s\-–—.]*[\u1040-\u10490-9]+[\s\-–—.]*$"
)


def recommend_book_metadata(book: "BookRecord") -> None:
    """Auto-recommend title and author from recurring headers/footers & front pages.

    Respects manual user overrides (``book.title_manual`` / ``book.author_manual``).
    """
    header_counts: Counter[str] = Counter()
    footer_counts: Counter[str] = Counter()
    explicit_author: str | None = None
    front_headings: list[str] = []

    for pnum in sorted(book.pages):
        page = book.pages[pnum]
        if page.status != "done":
            continue
        for b in page.blocks:
            txt = b.text.strip()
            if not txt:
                continue
            if pnum <= 10 and explicit_author is None:
                m1 = _EXPLICIT_AUTHOR_PREFIX_RE.match(txt)
                m2 = _EXPLICIT_AUTHOR_SUFFIX_RE.match(txt)
                if m1:
                    explicit_author = m1.group(1).strip()
                elif m2:
                    explicit_author = m2.group(1).strip()
            if pnum <= 4 and b.kind == "heading" and not _TOC_RE.match(txt) and not _PREFACE_RE.match(txt):
                if not _COPYRIGHT_RE.search(txt) and 2 <= len(txt) <= 60:
                    front_headings.append(txt)

            cleaned = _STRIP_PAGE_NUM_RE.sub("", txt).strip()
            if not cleaned or len(cleaned) < 2 or len(cleaned) > 55 or _COPYRIGHT_RE.search(cleaned):
                continue
            if b.kind == "header":
                header_counts[cleaned] += 1
            elif b.kind == "footer":
                footer_counts[cleaned] += 1

    rec_title: str | None = None
    if header_counts:
        top_h, cnt = header_counts.most_common(1)[0]
        if cnt >= 3:
            rec_title = top_h
    if not rec_title and front_headings:
        rec_title = front_headings[0]

    rec_author: str | None = explicit_author
    if not rec_author and footer_counts:
        for cand, cnt in footer_counts.most_common(3):
            if cnt >= 3 and cand != rec_title:
                rec_author = cand
                break
    if not rec_author and len(header_counts) >= 2:
        for cand, cnt in header_counts.most_common(3):
            if cnt >= 3 and cand != rec_title:
                rec_author = cand
                break

    if not book.title_manual and rec_title:
        book.title = rec_title
    if not book.author_manual and rec_author:
        book.author = rec_author
