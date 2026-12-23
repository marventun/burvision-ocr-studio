<p align="center">
  <img src="assets/banner.png" alt="BurVision OCR Studio Banner" width="100%" />
</p>

<h1 align="center">BurVision OCR Studio v0.1</h1>

<p align="center">
  မြန်မာ + အင်္ဂလိပ် စာအုပ်တွေကို <strong>မြန်မြန်ဆန်ဆန်နဲ့ သန့်သန့်ရှင်းရှင်း</strong> စာသားပြောင်းပေးမယ့် Desktop OCR App — <strong>စာအုပ်တစ်အုပ်လုံး ၁–၅ မိနစ်အတွင်း</strong>၊ <strong>ကိုယ့်စက်ထဲမှာပဲ ၁၀၀% Offline &amp; Private</strong>။
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Language-English-64748B?style=for-the-badge" alt="Switch to English" /></a>
  <a href="README.my.md"><img src="https://img.shields.io/badge/မြန်မာဘာသာ-Burmese-7C3AED?style=for-the-badge" alt="Burmese" /></a>
  <a href="docs/SCREENSHOTS.md"><img src="https://img.shields.io/badge/ကြည့်ရှုရန်-Screenshots%20%26%20Walkthrough-2563EB?style=for-the-badge" alt="Screenshots & Walkthrough" /></a>
</p>

---

## ဘယ်မော်ဒယ်တွေ သုံးထားလဲ? (3-Stage OCR Pipeline)
App ကို ပထမဆုံးအကြိမ် ဖွင့်လိုက်တာနဲ့ လိုအပ်တဲ့ မော်ဒယ် ၃ ခုလုံးကို အလိုအလျောက် ဒေါင်းလုဒ်ဆွဲပြီး ကိုယ့်စက်ထဲမှာပဲ သိမ်းပေးထားမှာပါ — ဘာမှ ကိုယ်တိုင် လိုက်ချိန်နေစရာ မလိုပါဘူး။

1. **Layout Detection:** [`htoomyattun/BurVision-BookLayout-RTDETR-v0.1`](https://huggingface.co/htoomyattun/BurVision-BookLayout-RTDETR-v0.1) (`best.onnx`, ~126 MB) — ခေါင်းစဉ်၊ စာပိုဒ်၊ ဇယား၊ ပုံ၊ Header/Footer နဲ့ စာမျက်နှာနံပါတ်တွေကို ခွဲပေးတယ်
2. **Line Detection:** `PP-OCRv5_mobile_det` via PaddleOCR (~5 MB) — စာကြောင်းတစ်ကြောင်းချင်းစီကို တိတိကျကျ ရှာပေးတယ်
3. **Text Recognition:** [`htoomyattun/BurVision-SVTR-v0.1`](https://huggingface.co/htoomyattun/BurVision-SVTR-v0.1) (`burvision_svtr_fp32.onnx` + `charset.json`, ~16 MB) — မြန်မာ + အင်္ဂလိပ် စာသားတွေကို Unicode အမှန်အတိုင်း ဖတ်ပေးတယ်

## ဘယ်လောက်မြန်လဲ?
- **GPU နဲ့ဆို စာအုပ်တစ်အုပ်လုံး ၁–၅ မိနစ်လောက်ပဲ:** 4M-parameter ပဲရှိတဲ့ ပေါ့ပေါ့ပါးပါး **`BurVision-SVTR-v0.1`** ONNX မော်ဒယ်နဲ့ **`BurVision-BookLayout-RTDETR-v0.1`** ကို တွဲသုံးထားလို့ NVIDIA GPU ရှိတဲ့စက်မှာ စာအုပ်တစ်အုပ်လုံးကို **၁ မိနစ်ကနေ ၅ မိနစ်အတွင်း** ပြီးတတ်ပါတယ် (စာမျက်နှာအရေအတွက်၊ စာသားများ/နည်း၊ ၂ မျက်နှာတွဲ scan နဲ့ GPU အမျိုးအစားပေါ်တော့ မူတည်ပါတယ်)။
- **အချိန်မှတ်တမ်း အတိအကျ ပြပေးတယ်:** စာအုပ်တစ်အုပ် ဖတ်ပြီးတိုင်း စုစုပေါင်း ဘယ်လောက်ကြာလဲ၊ တစ်မျက်နှာပျမ်းမျှ ဘယ်နှစက္ကန့်ကြာလဲ၊ `Render` / `RT-DETR` / `PP-OCRv5` / `SVTR` / `App/IO` တစ်ဆင့်ချင်းစီ ဘယ်လောက်ယူသွားလဲဆိုတာ Library ထဲမှာ တစ်ခါတည်း ကြည့်လို့ရပါတယ်။

## Privacy & 100% Local (ဒေတာ လုံးဝ မပေါက်ကြားဘူး)
- **Cloud ပေါ် ဘာဖိုင်မှ မတင်ဘူး:** OCR အဆင့်အားလုံးက ကိုယ့်ကွန်ပျူတာထဲက Local Model တွေနဲ့ပဲ ၁၀၀% အလုပ်လုပ်တာပါ။ ကိုယ်ထည့်လိုက်တဲ့ PDF တွေ၊ စာမျက်နှာပုံတွေ၊ ထွက်လာတဲ့ စာသားတွေ ဘာတစ်ခုမှ အပြင် server ဆီ မရောက်ပါဘူး — API မသုံးဘူး၊ telemetry မရှိဘူး၊ data leak ဖြစ်မှာ လုံးဝ စိတ်ပူစရာမလိုပါဘူး။
- **Setup ပြီးတာနဲ့ Offline သုံးလို့ရပြီ:** ပထမဆုံးအကြိမ် မော်ဒယ် ၃ ခု ဒေါင်းလုဒ်ဆွဲတုန်း (နဲ့ Settings ထဲက *Check for Updates* နှိပ်တဲ့အချိန်) ပဲ အင်တာနက်လိုတာပါ။ ပြီးသွားရင် အင်တာနက်ဖြုတ်ထားပြီး ကိုယ်ပိုင်စာအုပ်တွေ၊ အရေးကြီးဖိုင်တွေကို စိတ်ချလက်ချ OCR ဖတ်လို့ရပါတယ်။

## ဘာတွေ လုပ်လို့ရလဲ?
- **PDF တွေ၊ Folder လိုက်တွေ တစ်ခါတည်း ထည့်လို့ရတယ်** — စာအုပ်အများကြီးကို Queue တန်းစီပြီး Batch OCR လုပ်လို့ရတယ်။
- **စာအုပ်စစ်စစ်တွေအတွက် သီးသန့်ချိန်ထားတဲ့ OCR** — Pause/Resume လုပ်လို့ရတယ်၊ ၂ မျက်နှာတွဲ scan တွေကို အလိုအလျောက် ခွဲပေးတယ်၊ အရောင်စာသားနဲ့ နောက်ခံအမည်း/အရောင်ရင့် Quote box တွေပါ ဖတ်နိုင်တယ်၊ ဇယားတွေကို Markdown table ပြန်ဆောက်ပေးတယ်၊ Header/Footer/Page Number/Watermark တွေကိုလည်း Auto-filter နဲ့ ဖယ်ထုတ်လို့ရတယ်။
- **App ပိတ်လိုက်လည်း ဘာမှ မပျောက်ဘူး** — ဖတ်ထားတဲ့ စာအုပ်တွေ၊ မျက်နှာဖုံးပုံတွေ၊ ကိုယ်ပြင်ထားတဲ့ စာသားတွေအကုန် ကိုယ့်စက်ထဲက Workspace နဲ့ Library မှာ အမြဲသိမ်းပေးထားတယ်။
- **Visual Book Library** — စာအုပ်မျက်နှာဖုံးလေးတွေနဲ့ ကြည့်လို့ရတယ်၊ ခေါင်းစဉ်/စာရေးသူနဲ့ ရှာလို့ရတယ်၊ App ထဲမှာတင် စာသားပြန်တည်းဖြတ် (`Ctrl+S`) လို့ရတယ်၊ `.txt` / `.md` / `.json` ထုတ်လို့ရသလို ZIP နဲ့ Import/Export (`*.txt` + `books_metadata.json` + `books_full.json`) လုပ်ပြီး Backup ယူထားလို့ရတယ်။
- **Settings & About** — **Auto / GPU (CUDA) / CPU** ကိုယ်ကြိုက်သလို ပြောင်းလို့ရတယ်၊ မော်ဒယ်အခြေအနေ ကြည့်လို့ရတယ်၊ GitHub နဲ့ Hugging Face က Update ရှိ/မရှိ စစ်လို့ရတယ်။

### စာအုပ်ခေါင်းစဉ်နဲ့ စာရေးသူ အလိုအလျောက် ခန့်မှန်းပေးတဲ့စနစ် (Auto Title & Author)
- **ဘယ်လို အလုပ်လုပ်လဲ:** OCR ဖတ်ပြီးသွားတာနဲ့ ရှေ့စာမျက်နှာတွေထဲက စာရေးသူညွှန်းတဲ့ စာကြောင်းတွေ (`ရေးသူ`, `စာရေးသူ`, `ဘာသာပြန်သူ`, `... ရေးသားသည်`)၊ စာမျက်နှာတိုင်းမှာ ထပ်နေတတ်တဲ့ Header/Footer တွေ၊ ရှေ့ခေါင်းစဉ်တွေ (မာတိကာ/မူပိုင်/အမှာစာတွေကို ဖယ်ပြီး) နဲ့ PDF ဖိုင်နာမည်တွေကို ကြည့်ပြီး Title နဲ့ Author ကို အလိုအလျောက် ခန့်မှန်းဖြည့်ပေးပါတယ်။
- **သတိပြုရန်:** Cloud LLM မသုံးဘဲ ကိုယ့်စက်ထဲမှာပဲ Rule-based heuristics နဲ့ တွက်တာမို့ **တစ်ခါတလေ ခန့်မှန်းတာ လွဲတတ်ပါတယ်** (အထူးသဖြင့် ဒီဇိုင်းဆန်းတဲ့ မျက်နှာဖုံးတွေ၊ Header မပါတဲ့ စာအုပ်တွေ ဒါမှမဟုတ် ဖိုင်နာမည် ရှုပ်နေရင်)။ လွဲနေရင် အပေါ်ဘားမှာပဲဖြစ်ဖြစ် **Full Preview / Library → Save Details** မှာပဲဖြစ်ဖြစ် ကိုယ်တိုင် အလွယ်တကူ ပြန်ပြင်လို့ရပြီး စာသားထိပ်က ခေါင်းစဉ်ကိုပါ အလိုအလျောက် လိုက်ပြောင်းပေးပါတယ်။

> App ရဲ့ UI ပုံတွေနဲ့ အသေးစိတ်ကို [Screenshots & Walkthrough](docs/SCREENSHOTS.md) မှာ ဝင်ကြည့်လို့ရပါတယ်။

## စက်လိုအပ်ချက် (GPU ရော CPU ရော ရတယ်)
- **GPU ရှိရင် GPU၊ မရှိရင် CPU:** NVIDIA CUDA GPU ရှိရင် အလိုအလျောက် GPU နဲ့ အမြန်ဆုံး run ပေးမှာပါ။ GPU မရှိတဲ့ Windows, macOS, Linux စက်တွေမှာလည်း **CPU** နဲ့ အေးဆေး သုံးလို့ရပါတယ် (GPU လောက်တော့ မမြန်ပေမဲ့ အပြည့်အဝ အလုပ်လုပ်တယ်)။ Settings ထဲမှာ **Auto / GPU / CPU** ကို အချိန်မရွေး ပြောင်းလို့ရတယ်။
- **အကောင်းဆုံးကတော့:** NVIDIA GPU (4 GB+ VRAM), 8 GB+ RAM, 2 GB+ နေရာလွတ်။
- **Python (Source code ကနေ run မယ်ဆိုရင်):** 3.10 – 3.12။

---

## ဘယ်လို Install လုပ်ပြီး သုံးမလဲ?

### Windows
**နည်းလမ်း (၁) — Installer နဲ့ (အလွယ်ဆုံး):**
[Releases](https://github.com/marventun/burvision-ocr-studio/releases) ထဲက `BurVisionOCRStudio-Setup-v0.1.exe` ကို ဒေါင်းပြီး Install လုပ်လိုက်ရုံပါပဲ (Admin permission တောင် မလိုပါဘူး)။

**နည်းလမ်း (၂) — Source code ကနေ run မယ်ဆိုရင်:**
```powershell
git clone https://github.com/marventun/burvision-ocr-studio.git
cd burvision-ocr-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-desktop.txt
python desktop.py
```

### Linux (Ubuntu / Debian / Fedora / Arch)
1. Python 3.10–3.12 နဲ့ (Desktop window နဲ့ ဖွင့်ချင်ရင်) WebKitGTK ကို အရင်သွင်းထားပါ-
   ```bash
   # Ubuntu / Debian
   sudo apt update && sudo apt install -y python3-venv python3-gi gir1.2-webkit2-4.1
   ```
   *(WebKitGTK မသွင်းထားရင်လည်း `desktop.py` က ကိုယ့် browser ထဲမှာ အလိုအလျောက် ဖွင့်ပေးပါလိမ့်မယ်။)*
2. Clone ဆွဲပြီး run လိုက်ရုံပါပဲ-
   ```bash
   git clone https://github.com/marventun/burvision-ocr-studio.git
   cd burvision-ocr-studio
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-desktop.txt
   # NVIDIA GPU မရှိရင် onnxruntime-gpu အစား CPU onnxruntime ကို ပြောင်းသွင်းပါ-
   # pip uninstall -y onnxruntime-gpu && pip install onnxruntime
   python desktop.py
   ```

### macOS (Apple Silicon M1/M2/M3/M4 & Intel)
> **မှတ်ချက်:** macOS မှာ NVIDIA CUDA မရှိလို့ `onnxruntime-gpu` အစား ရိုးရိုး `onnxruntime` (CPU) ကို သုံးရပါမယ်။ Desktop window ကတော့ macOS ရဲ့ built-in WKWebView နဲ့ အလိုအလျောက် ပွင့်ပါတယ်။

```bash
git clone https://github.com/marventun/burvision-ocr-studio.git
cd burvision-ocr-studio
python3 -m venv .venv
source .venv/bin/activate
pip install fastapi "uvicorn[standard]" python-multipart pillow pymupdf numpy opencv-contrib-python-headless pyyaml onnxruntime paddlepaddle paddleocr pywebview
python desktop.py
```

---

## ဖိုင်တွေ ဘယ်မှာ သိမ်းထားလဲ?
- **Windows (`.exe` installer):** `%LOCALAPPDATA%\BurVisionOCRStudio\`
- **Source ကနေ run ရင် (Windows / macOS / Linux):** repo folder ထဲက `./data/` (`BURVISION_OCR_DATA_DIR` နဲ့ ကိုယ်ကြိုက်တဲ့နေရာ ပြောင်းလို့ရတယ်)
- အထဲမှာ `models/`, `workspace/`, `library/`, `exports/`, `settings.json` ဆိုပြီး သပ်သပ်ရပ်ရပ် သိမ်းပေးထားပါတယ်။
