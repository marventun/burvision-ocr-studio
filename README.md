<p align="center">
  <img src="assets/banner.png" alt="BurVision OCR Studio Banner" width="100%" />
</p>

<h1 align="center">BurVision OCR Studio v0.1</h1>

<p align="center">
  <strong>Fast</strong>, Clean-Text Burmese &amp; English Book OCR Desktop Studio for Windows, macOS, and Linux — <strong>Full Books in 1–5 Minutes</strong>, <strong>100% Local &amp; Private</strong>.
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Language-English-7C3AED?style=for-the-badge" alt="English" /></a>
  <a href="README.my.md"><img src="https://img.shields.io/badge/မြန်မာဘာသာ-Burmese-EC4899?style=for-the-badge" alt="Switch to Burmese" /></a>
  <a href="docs/SCREENSHOTS.md"><img src="https://img.shields.io/badge/View-Screenshots%20%26%20Walkthrough-2563EB?style=for-the-badge" alt="Screenshots & Walkthrough" /></a>
</p>

---

## OCR Pipeline (3 Fixed Models)
All 3 models are downloaded automatically on first launch and stored locally:

1. **Layout Detection:** [`htoomyattun/BurVision-BookLayout-RTDETR-v0.1`](https://huggingface.co/htoomyattun/BurVision-BookLayout-RTDETR-v0.1) (`best.onnx`, ~126 MB)
2. **Line Detection:** `PP-OCRv5_mobile_det` via PaddleOCR (~5 MB)
3. **Text Recognition:** [`htoomyattun/BurVision-SVTR-v0.1`](https://huggingface.co/htoomyattun/BurVision-SVTR-v0.1) (`burvision_svtr_fp32.onnx` + `charset.json`, ~16 MB)

## Performance & Speed
- **Full Book in ~1–5 Minutes (GPU):** Powered by the compact 4M-parameter **`BurVision-SVTR-v0.1`** ONNX recognizer and **`BurVision-BookLayout-RTDETR-v0.1`**, a full book typically completes in **1 to 5 minutes** on an NVIDIA GPU (actual time depends on page count, text density, 2-page spreads, scan quality, and hardware).
- **Transparent Timing Stats:** Every finished book automatically records real wall-clock total time, average seconds per page, and per-stage breakdown (`render`, `RT-DETR`, `PP-OCRv5`, `SVTR`, and post-processing/IO) inside its metadata and Library view.

## Privacy & 100% Local Processing (Zero Data Leaks)
- **No Cloud Uploads, Ever:** All OCR inference (layout detection, line detection, and text recognition) runs **100% locally on your own machine** using locally stored models. Your PDFs, scanned pages, and extracted text **never leave your computer** — zero third-party OCR APIs, zero telemetry, and zero risk of document or data leaks.
- **Works Offline After Setup:** Internet access is only needed once during First-Time Setup to download the 3 model weights (and optionally when you click *Check for Updates* in Settings). After that, you can disconnect from the internet completely and OCR private books, manuscripts, or sensitive documents safely offline.

## Features
- **Batch PDF & Folder Loading** with native file/folder pickers and live progress.
- **Batch OCR** with pause/resume, 2-page spread splitting, color & inverted quote-box handling, layout region editing, and per-page / per-model timing stats.
- **Persistent Local Workspace & Library** — all books, covers, and text edits stay saved across restarts.
- **Visual Book Library** with cover photos, search & filters, built-in text editor (`Ctrl+S`), full CRUD delete, ZIP import, and batch **Export ZIP** (`*.txt` + `books_metadata.json` + `books_full.json`).
- **Settings & About** for switching **Auto / GPU (CUDA) / CPU**, managing downloaded models, and checking GitHub & Hugging Face for updates.

### Auto Title & Author Detection
- **How it works:** After OCR finishes, BurVision automatically guesses the book's **Title** and **Author** locally using lightweight heuristics — checking explicit Burmese/English author cues in the first pages (e.g., `ရေးသူ`, `စာရေးသူ`, `ဘာသာပြန်သူ`, `... ရေးသားသည်`), recurring running headers/footers, front-page headings (filtering out TOC/copyright/preface), and the PDF filename.
- **Note on accuracy:** Because this runs 100% locally with rule-based heuristics (no cloud LLM), **it can occasionally guess wrong** — especially on stylized book covers, books without running headers, or messy filenames. You can edit the Title and Author anytime from the top bar or inside **Full Preview / Library → Save Details** (which also updates the title heading in the exported text).

## System Requirements (GPU & CPU Supported)
- **Runs on both GPU and CPU:** automatically uses an **NVIDIA CUDA GPU** when available for fast OCR, and runs on **CPU** on any Windows, macOS, or Linux machine without a GPU (slower than GPU, but fully supported). You can switch between **Auto / GPU / CPU** anytime inside **Settings**.
- **Recommended (Fastest):** NVIDIA GPU with 4 GB+ VRAM (Windows / Linux), 8 GB+ RAM, 2 GB+ free disk space.
- **Python (source runs):** 3.10 – 3.12.

---

## Installation & Usage

### Windows
**Option A — Installer (easiest):**
Download `BurVisionOCRStudio-Setup-v0.1.exe` from [Releases](https://github.com/marventun/burvision-ocr-studio/releases) and run it (no admin rights required).

**Option B — Run from source:**
```powershell
git clone https://github.com/marventun/burvision-ocr-studio.git
cd burvision-ocr-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-desktop.txt
python desktop.py
```

### Linux (Ubuntu / Debian / Fedora / Arch)
1. Install Python 3.10–3.12 and (optional) WebKitGTK for the native desktop window:
   ```bash
   # Ubuntu / Debian
   sudo apt update && sudo apt install -y python3-venv python3-gi gir1.2-webkit2-4.1
   ```
   *(If WebKitGTK is not installed, `desktop.py` automatically opens the studio in your default browser.)*
2. Clone, install dependencies, and run:
   ```bash
   git clone https://github.com/marventun/burvision-ocr-studio.git
   cd burvision-ocr-studio
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-desktop.txt
   # If you do NOT have an NVIDIA GPU, use CPU onnxruntime instead of onnxruntime-gpu:
   # pip uninstall -y onnxruntime-gpu && pip install onnxruntime
   python desktop.py
   ```

### macOS (Apple Silicon M1/M2/M3/M4 & Intel)
> **Note:** macOS does not support NVIDIA CUDA, so replace `onnxruntime-gpu` with standard `onnxruntime` (CPU). The native desktop window uses macOS's built-in WKWebView automatically.

```bash
git clone https://github.com/marventun/burvision-ocr-studio.git
cd burvision-ocr-studio
python3 -m venv .venv
source .venv/bin/activate
pip install fastapi "uvicorn[standard]" python-multipart pillow pymupdf numpy opencv-contrib-python-headless pyyaml onnxruntime paddlepaddle paddleocr pywebview
python desktop.py
```

---

## Where Data Is Stored
- **Windows (`.exe` installer):** `%LOCALAPPDATA%\BurVisionOCRStudio\`
- **Source runs (Windows / macOS / Linux):** `./data/` inside the repo folder (override with `BURVISION_OCR_DATA_DIR`)
- Inside the data folder: `models/`, `workspace/`, `library/`, `exports/`, `settings.json`
