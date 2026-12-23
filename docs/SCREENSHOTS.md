# BurVision OCR Studio — Screenshots & Walkthrough

<p align="center">
  <a href="../README.md"><img src="https://img.shields.io/badge/Back%20to-README%20(English)-7C3AED?style=for-the-badge" alt="Back to English README" /></a>
  <a href="../README.my.md"><img src="https://img.shields.io/badge/ပြန်သွားရန်-README%20(မြန်မာ)-EC4899?style=for-the-badge" alt="Back to Burmese README" /></a>
</p>

A visual tour of **BurVision OCR Studio v0.1** — showing first-time local model setup, bilingual Burmese + English OCR output with Markdown table reconstruction & timing analytics, and the persistent Book Library.

---

## 1. First-Time Setup & Hardware Check
**ပထမဆုံးအကြိမ် ဖွင့်ချိန် (Hardware စစ်ဆေးခြင်းနဲ့ မော်ဒယ်ဒေါင်းလုဒ်)**

![First-Time Setup Screen](screenshots/first_setup.png)

- **Automatic System Check:** Detects your **GPU**, **VRAM**, **RAM**, and **Free Disk** space automatically on launch (shows `GPU Ready` when CUDA is available, or switches smoothly to CPU mode on non-NVIDIA machines).
- **One-Click Local Model Setup:** Downloads the 3 fixed OCR models (`BurVision-BookLayout-RTDETR-v0.1`, `PP-OCRv5_mobile_det`, and `BurVision-SVTR-v0.1`) once into your local data folder with live progress. After this step, everything runs **100% offline and locally** with zero data leaks.
- *(မြန်မာ)* App ကို ပထမဆုံးဖွင့်လိုက်တာနဲ့ ကိုယ့်စက်ရဲ့ GPU / VRAM / RAM / Disk ကို အလိုအလျောက် စစ်ပေးပြီး လိုအပ်တဲ့ မော်ဒယ် ၃ ခုကို စက်ထဲ တစ်ခါတည်း ဒေါင်းပေးထားပါတယ်။ ဒါပြီးတာနဲ့ အင်တာနက်မလိုဘဲ ၁၀၀% Offline & Private သုံးလို့ရပြီ။

---

## 2. Main OCR Workspace, Two-Page Spread & Layout Overlays
**အဓိက OCR Workspace၊ ၂ မျက်နှာတွဲ Scan ခွဲခြင်းနဲ့ Layout Overlay များ**

![Main OCR Workspace with Two-Page Spread](screenshots/main_workspace.png)

- **Automatic Two-Page Spread Splitting:** Detects facing-page scans with a center spine shadow and reads the left and right pages independently in proper reading order with numbered RT-DETR bounding-box overlays.
- **Interactive Region Editor & Auto-Filter:** Click any highlighted box on the PDF to inspect or change its type (`heading`, `body`, `table`, `header`, `footer`, `page number`, `watermark`, `figure`), reorder or delete blocks, hide a block on one page, or **Auto-hide across book**. Checked elements in **Auto-Filter Elements** are automatically left out of clean text & exports.
- *(မြန်မာ)* ၂ မျက်နှာတွဲ scan ဖတ်ထားတဲ့ စာမျက်နှာတွေကို အလယ်ကနေ အလိုအလျောက် ခွဲပြီး ဘယ်ဘက်ပြီးမှ ညာဘက်ကို စီစဉ်တကျ ဖတ်ပေးထားတာပါ။ PDF ပေါ်က box တစ်ခုချင်းစီကို နှိပ်ပြီး Region type ပြောင်းတာ၊ အပေါ်/အောက် ရွှေ့တာ၊ Header/Footer/Page Number တွေကို စာအုပ်တစ်အုပ်လုံးကနေ Auto-hide လုပ်တာတွေ အလွယ်တကူ လုပ်လို့ရပါတယ်။

---

## 3. Full Book Preview, Table Reconstruction & Timing Breakdown
**စာအုပ်အပြည့်အစုံ Preview၊ ဇယားဖတ်ရှုမှုနဲ့ အချိန်မှတ်တမ်း**

![Full Book Preview and Timing Breakdown](screenshots/workspace_preview.png)

- **Clean Bilingual Unicode Output:** Accurately reads mixed Burmese + English text, headings, and paragraphs — and automatically reconstructs tables into clean **Markdown tables**.
- **Built-in Editor & Multi-Format Export:** Switch between **Markdown**, **Text**, and **JSON** views, edit text inline, update book title/author metadata, or export directly as **Copy / `.txt` / `.md` / `.json`**.
- **Transparent Per-Stage Timing:** The left panel displays the book cover, page/character counts, **average seconds per page**, **full book time**, and exact per-stage breakdown (`Render`, `RT-DETR`, `PP-OCRv5`, `SVTR`, `App/IO`).
- *(မြန်မာ)* မြန်မာ + အင်္ဂလိပ် ရောရေးထားတဲ့ စာသားတွေနဲ့ ဇယားတွေကို Markdown table အတိုင်း သန့်သန့်ရှင်းရှင်း ထုတ်ပေးထားတာပါ။ ဘယ်ဘက် panel မှာ စာအုပ်မျက်နှာဖုံး၊ တစ်မျက်နှာပျမ်းမျှကြာချိန်၊ စာအုပ်တစ်အုပ်လုံးကြာချိန်နဲ့ မော်ဒယ်တစ်ခုချင်းစီ ယူသွားတဲ့အချိန်ကို အတိအကျ ကြည့်လို့ရပြီး စာသားတွေကိုလည်း တစ်ခါတည်း ဝင်ပြင်/Export လုပ်လို့ရပါတယ်။

---

## 4. Persistent Visual Book Library
**စာအုပ်တိုက် (Visual Book Library)**

![Visual Book Library](screenshots/book_library.png)

- **Cover-Card Library:** Every OCR'd book is automatically saved with its cover image, title, author, page/character count, and completion date — persisting cleanly across app restarts.
- **Search, Filter & Batch Export:** Search by title, author, or source path; filter by author/cover/source; select multiple books for one-click **Export ZIP** (`*.txt` + `books_metadata.json` + `books_full.json`) or **Import ZIP** to back up and transfer your library.
- *(မြန်မာ)* OCR ဖတ်ပြီးသား စာအုပ်တွေအကုန် မျက်နှာဖုံးပုံ၊ ခေါင်းစဉ်၊ စာရေးသူနဲ့တကွ အမြဲသိမ်းပေးထားလို့ App ပိတ်ပြီး ပြန်ဖွင့်လည်း မပျောက်ပါဘူး။ စာအုပ်ရှာတာ၊ စစ်ထုတ်တာအပြင် စာအုပ်တွေ အများကြီးရွေးပြီး ZIP နဲ့ Export/Import လုပ်လို့ရပါတယ်။
