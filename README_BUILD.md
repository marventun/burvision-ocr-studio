# BurVision OCR Studio v0.1 — Desktop App (`desktop_app/`)

Standalone Windows desktop wrapper powered by **BurVision-SVTR-v0.1** (OCR), **PP-OCRv5_mobile_det** (Line Detection), and **BurVision-BookLayout-RTDETR-v0.1** (Layout).

## Models (downloaded on first launch from Hugging Face)
- **Recognition (~16 MB):** `htoomyattun/BurVision-SVTR-v0.1` (`burvision_svtr_fp32.onnx` + `charset.json`)
- **Layout (~126 MB):** `htoomyattun/BurVision-BookLayout-RTDETR-v0.1` (`best.onnx`)
- Total first-time download: **~142 MB**, saved persistently to `%LOCALAPPDATA%\BurVisionOCRStudio\models\` (or `desktop_app/data/models/` when running from source).

## Persistent local data
- `models/` — downloaded Hugging Face ONNX models
- `workspace/` — in-progress PDFs & `state.json`
- `library/` — `index.json`, `covers/`, `texts/`
- `exports/` — exported files

## Run from source
```powershell
cd desktop_app
python desktop.py
```
If `pywebview` isn't installed yet, it falls back to opening in your default browser.

## Build the Windows `.exe` (`--onedir`)
```powershell
cd desktop_app
.\build_exe.ps1
```
Output:
```text
desktop_app\dist\BurVisionOCRStudio\BurVisionOCRStudio.exe
```

> **Tip:** To ship as a single `Setup.exe` installer, point [Inno Setup](https://jrsoftware.org/isinfo.php) at `desktop_app\dist\BurVisionOCRStudio\*`.

## Hardware / GPU requirements
- **Recommended:** Windows 10/11 (64-bit), **NVIDIA GPU with 4 GB+ VRAM**, **8 GB+ RAM**, **2 GB+ free disk space**.
- `BurVision-SVTR-v0.1` ONNX is compact (~16 MB / 4M params), so it runs smoothly on GPU (`CUDAExecutionProvider`) and reasonably fast on CPU (`CPUExecutionProvider`) as a fallback.
