"""Deterministic Burmese Unicode & post-OCR cleaner + QA flagger (tag-aware)."""
from __future__ import annotations

import gzip
import pickle
import re
import sys
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_LM_PATH = _PROJECT_ROOT / "training" / "post_ocr" / "burmese_lm.pkl.gz"
_LM_LOCK = threading.Lock()
_LM_LOADED = False
_LM_INSTANCE: Any = None

_MY_SYL_RE = re.compile(
    r"(?:"
    r"[\u1000-\u1021](?:\u1039[\u1000-\u1021])*"
    r"[\u103b-\u103e]*"
    r"[\u102b-\u1032]*"
    r"[\u1036-\u103a]*"
    r"(?:[\u1000-\u1021]\u103a[\u1037\u1038]*)*"
    r"|[\u1023-\u102a\u103f\u104c-\u104f]"
    r"|[\u1040-\u1049]+"
    r"|[\u104a\u104b]"
    r")"
)
_ORPHAN_MARK_RE = re.compile(r"(?:^|\s)[\u102b-\u103e]")
_MY_CONSONANT_RE = re.compile(r"[\u1000-\u1021]")


def _get_burmese_lm() -> Any:
    """Lazy-load training/post_ocr/burmese_lm.pkl.gz once (thread-safe); returns None if absent."""
    global _LM_LOADED, _LM_INSTANCE
    if _LM_LOADED:
        return _LM_INSTANCE
    with _LM_LOCK:
        if _LM_LOADED:
            return _LM_INSTANCE
        try:
            if _DEFAULT_LM_PATH.is_file():
                post_ocr_dir = str(_DEFAULT_LM_PATH.parent)
                if post_ocr_dir not in sys.path:
                    sys.path.insert(0, post_ocr_dir)
                import build_syllable_lm  # noqa: F401 — needed for pickle class lookup

                # Also alias under __main__ in case the pickle was created via __main__
                main_mod = sys.modules.get("__main__")
                if main_mod is not None and not hasattr(main_mod, "BurmeseNGramLM"):
                    setattr(main_mod, "BurmeseNGramLM", build_syllable_lm.BurmeseNGramLM)

                with gzip.open(_DEFAULT_LM_PATH, "rb") as f:
                    _LM_INSTANCE = pickle.load(f)
        except Exception:  # noqa: BLE001
            _LM_INSTANCE = None
        _LM_LOADED = True
        return _LM_INSTANCE


def check_burmese_lm_warnings(text: str) -> list[str]:
    """Flag-only OCR noise check using the trained Burmese LM (never modifies text)."""
    s = (text or "").strip()
    if not s or "|" in s:
        return []
    mm_count = len(_MY_CONSONANT_RE.findall(s))
    if mm_count < 6:
        return []

    warns: list[str] = []
    if _ORPHAN_MARK_RE.search(s):
        warns.append("orphan_myanmar_mark")

    lm = _get_burmese_lm()
    if lm is not None:
        syl_vocab = getattr(lm, "syl_unigrams", None)
        if isinstance(syl_vocab, dict):
            syls = [
                m.group(0)
                for m in _MY_SYL_RE.finditer(s)
                if len(m.group(0)) >= 2 and _MY_CONSONANT_RE.search(m.group(0))
            ]
            unknown_count = sum(1 for syl in syls if syl not in syl_vocab)
            if unknown_count >= 2:
                warns.append(f"lm_unusual_syllables:{unknown_count}")
    return warns

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_ZAWGYI_YA_ASAT_RE = re.compile(r"\u103b\u103a")   # ျ+် -> ်+ျ
_DOT_BELOW_ASAT_RE = re.compile(r"\u1037\u103a")     # ့+် -> ်+့
_MULTI_MYANMAR_PERIOD_RE = re.compile(r"။{2,}")
_MULTI_COMMA_RE = re.compile(r",{2,}")
# Myanmar letter wa (U+101D) adjacent to Myanmar digits should be Myanmar digit zero (U+1040).
_WA_NEAR_DIGIT_RE = re.compile(r"(?<=[\u1040-\u1049])\u101d|\u101d(?=[\u1040-\u1049])")
_TAGGED_LINE_RE = re.compile(
    r"^<(book_title|author|heading_1|heading_2|heading_3|heading|header|footer|page_number|table|caption|watermark)>(.*)</\1>$",
    re.DOTALL,
)

_CONFIRMED_TYPOS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"ဝတ္တု"), "ဝတ္ထု", "ဝတ္တု→ဝတ္ထု"),
    (re.compile(r"ခံစာမှ"), "ခံစားမှု", "ခံစာမှ→ခံစားမှု"),
    (re.compile(r"ခံစာမှု"), "ခံစားမှု", "ခံစာမှု→ခံစားမှု"),
    (re.compile(r"ကျွန့်တော်"), "ကျွန်တော်", "ကျွန့်တော်→ကျွန်တော်"),
    (re.compile(r"ကဲ့သို(?![့း])"), "ကဲ့သို့", "ကဲ့သို→ကဲ့သို့"),
    (re.compile(r"ဖေါက်"), "ဖောက်", "ဖေါက်→ဖောက်"),
]


@dataclass
class CleanResult:
    text: str
    fixes: list[str]
    warnings: list[str]


def _clean_segment(segment: str, *, is_watermark: bool = False) -> CleanResult:
    fixes: list[str] = []
    warnings: list[str] = []
    text = unicodedata.normalize("NFC", segment or "")

    if _ZERO_WIDTH_RE.search(text):
        text = _ZERO_WIDTH_RE.sub("", text)
        fixes.append("stripped_zero_width")

    if is_watermark:
        return CleanResult(text=text.strip(), fixes=fixes, warnings=warnings)

    if _ZAWGYI_YA_ASAT_RE.search(text):
        text = _ZAWGYI_YA_ASAT_RE.sub("\u103a\u103b", text)
        fixes.append("fixed_ya_asat_order")

    if _DOT_BELOW_ASAT_RE.search(text):
        text = _DOT_BELOW_ASAT_RE.sub("\u103a\u1037", text)
        fixes.append("fixed_dot_below_asat_order")

    if _WA_NEAR_DIGIT_RE.search(text):
        text = _WA_NEAR_DIGIT_RE.sub("\u1040", text)
        fixes.append("fixed_wa_zero_in_numbers")

    if _MULTI_MYANMAR_PERIOD_RE.search(text):
        text = _MULTI_MYANMAR_PERIOD_RE.sub("။", text)
        fixes.append("collapsed_double_period")

    if _MULTI_COMMA_RE.search(text):
        text = _MULTI_COMMA_RE.sub(",", text)
        fixes.append("collapsed_double_comma")

    for pattern, replacement, label in _CONFIRMED_TYPOS:
        if pattern.search(text):
            text = pattern.sub(replacement, text)
            fixes.append(label)

    if re.search(r"(?:က|တော့|ရှိ|ပါ)လဲ(?![\s?？])", text):
        warnings.append("check_particle_လဲ_vs_လည်း")
    if re.search(r"[\u1000-\u1021]\s+[\u103a\u103b\u103c\u103d\u103e]", text):
        warnings.append("possible_word_fragmentation")
    for w in check_burmese_lm_warnings(text):
        if w not in warnings:
            warnings.append(w)

    return CleanResult(text=text.strip(), fixes=fixes, warnings=warnings)


def clean_myanmar_ocr(raw_text: str) -> CleanResult:
    """Apply safe, deterministic Burmese Unicode and OCR typo fixes while preserving <tag> wrappers."""
    all_fixes: list[str] = []
    all_warnings: list[str] = []
    out_lines: list[str] = []

    for raw_line in (raw_text or "").splitlines():
        s = raw_line.strip()
        if not s:
            out_lines.append("")
            continue
        if s in ("<figure/>", "<table>", "</table>"):
            out_lines.append(s)
            continue
        m = _TAGGED_LINE_RE.match(s)
        if m:
            tag_name, inner = m.group(1), m.group(2)
            res = _clean_segment(inner, is_watermark=(tag_name == "watermark"))
            out_lines.append(f"<{tag_name}>{res.text}</{tag_name}>")
        else:
            res = _clean_segment(raw_line, is_watermark=False)
            out_lines.append(res.text)
        for fx in res.fixes:
            if fx not in all_fixes:
                all_fixes.append(fx)
        for wn in res.warnings:
            if wn not in all_warnings:
                all_warnings.append(wn)

    return CleanResult(text="\n".join(out_lines).strip(), fixes=all_fixes, warnings=all_warnings)


def clean_tagged_blocks(blocks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Clean Burmese Unicode inside structured tagged blocks."""
    all_fixes: list[str] = []
    all_warnings: list[str] = []
    cleaned_blocks: list[dict[str, Any]] = []

    for blk in blocks:
        new_lines: list[dict[str, Any]] = []
        for ln in blk.get("lines", []):
            tag = str(ln.get("tag", "body"))
            if tag == "figure":
                new_lines.append(dict(ln))
                continue
            new_ln = dict(ln)
            if tag == "table":
                raw_tbl_lines = str(ln.get("text", "")).splitlines()
                cleaned_tbl_lines: list[str] = []
                for tbl_line in raw_tbl_lines:
                    res = _clean_segment(tbl_line, is_watermark=False)
                    cleaned_tbl_lines.append(res.text)
                    for fx in res.fixes:
                        if fx not in all_fixes:
                            all_fixes.append(fx)
                    for wn in res.warnings:
                        if wn not in all_warnings:
                            all_warnings.append(wn)
                new_ln["text"] = "\n".join(cleaned_tbl_lines)
                if isinstance(ln.get("rows"), list):
                    cleaned_rows: list[list[str]] = []
                    for row in ln["rows"]:
                        if not isinstance(row, list):
                            continue
                        c_row: list[str] = []
                        for cell in row:
                            cres = _clean_segment(str(cell), is_watermark=False)
                            c_row.append(cres.text)
                            for fx in cres.fixes:
                                if fx not in all_fixes:
                                    all_fixes.append(fx)
                            for wn in cres.warnings:
                                if wn not in all_warnings:
                                    all_warnings.append(wn)
                        cleaned_rows.append(c_row)
                    new_ln["rows"] = cleaned_rows
                new_lines.append(new_ln)
                continue
            res = _clean_segment(str(ln.get("text", "")), is_watermark=(tag == "watermark"))
            new_ln["text"] = res.text
            new_lines.append(new_ln)
            for fx in res.fixes:
                if fx not in all_fixes:
                    all_fixes.append(fx)
            for wn in res.warnings:
                if wn not in all_warnings:
                    all_warnings.append(wn)
        new_blk = dict(blk)
        new_blk["lines"] = new_lines
        cleaned_blocks.append(new_blk)

    return cleaned_blocks, all_fixes, all_warnings
