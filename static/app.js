const state = {
  books: [],
  currentBookId: null,
  currentBook: null,
  currentPageNum: 1,
  currentPage: null,
  selectedBlockId: null,
  resultTab: "edit",
  showBlocks: true,
  lastBookSig: "",
  blockKinds: ["body", "heading", "header", "footer", "page_number", "watermark", "table", "figure", "caption"],
  pollTimer: null,
  uploading: false,
};

const els = {
  addPdfMenuBtn: document.getElementById("addPdfMenuBtn"),
  addPdfMenu: document.getElementById("addPdfMenu"),
  pickPdfFilesBtn: document.getElementById("pickPdfFilesBtn"),
  pickPdfFolderBtn: document.getElementById("pickPdfFolderBtn"),
  pdfInput: document.getElementById("pdfInput"),
  pdfFolderInput: document.getElementById("pdfFolderInput"),
  bookSelect: document.getElementById("bookSelect"),
  bookTitleInput: document.getElementById("bookTitleInput"),
  bookAuthorInput: document.getElementById("bookAuthorInput"),
  removeBookBtn: document.getElementById("removeBookBtn"),
  bookMeta: document.getElementById("bookMeta"),
  progressText: document.getElementById("progressText"),
  progressFill: document.getElementById("progressFill"),
  fullAutoBtn: document.getElementById("fullAutoBtn"),
  pauseBtn: document.getElementById("pauseBtn"),
  realTextOnlyChk: document.getElementById("realTextOnlyChk"),
  libraryBtn: document.getElementById("libraryBtn"),
  saveToLibraryBtn: document.getElementById("saveToLibraryBtn"),
  libraryDialog: document.getElementById("libraryDialog"),
  librarySearchInput: document.getElementById("librarySearchInput"),
  libraryAuthorFilter: document.getElementById("libraryAuthorFilter"),
  libraryCoverFilter: document.getElementById("libraryCoverFilter"),
  librarySourceFilter: document.getElementById("librarySourceFilter"),
  librarySortSelect: document.getElementById("librarySortSelect"),
  libraryResetFiltersBtn: document.getElementById("libraryResetFiltersBtn"),
  libraryCount: document.getElementById("libraryCount"),
  librarySelectAllBtn: document.getElementById("librarySelectAllBtn"),
  libraryImportBtn: document.getElementById("libraryImportBtn"),
  libraryImportInput: document.getElementById("libraryImportInput"),
  libraryExportSelectedBtn: document.getElementById("libraryExportSelectedBtn"),
  libraryDeleteSelectedBtn: document.getElementById("libraryDeleteSelectedBtn"),
  libraryGrid: document.getElementById("libraryGrid"),
  libraryPreviewDialog: document.getElementById("libraryPreviewDialog"),
  libPrevTitle: document.getElementById("libPrevTitle"),
  libPrevRawWrap: document.getElementById("libPrevRawWrap"),
  libPrevRawChk: document.getElementById("libPrevRawChk"),
  libPrevEditChk: document.getElementById("libPrevEditChk"),
  libPrevSaveTextBtn: document.getElementById("libPrevSaveTextBtn"),
  libPrevMeta: document.getElementById("libPrevMeta"),
  libPrevCopyBtn: document.getElementById("libPrevCopyBtn"),
  libPrevExportTxtBtn: document.getElementById("libPrevExportTxtBtn"),
  libPrevExportMdBtn: document.getElementById("libPrevExportMdBtn"),
  libPrevExportJsonBtn: document.getElementById("libPrevExportJsonBtn"),
  libPrevCoverWrap: document.getElementById("libPrevCoverWrap"),
  libEditTitle: document.getElementById("libEditTitle"),
  libEditAuthor: document.getElementById("libEditAuthor"),
  libEditSource: document.getElementById("libEditSource"),
  libPrevInfo: document.getElementById("libPrevInfo"),
  libSaveMetaBtn: document.getElementById("libSaveMetaBtn"),
  libSelectToggleBtn: document.getElementById("libSelectToggleBtn"),
  libDeleteItemBtn: document.getElementById("libDeleteItemBtn"),
  libPrevBody: document.getElementById("libPrevBody"),
  allBooksBtn: document.getElementById("allBooksBtn"),
  booksDialog: document.getElementById("booksDialog"),
  booksFilterInput: document.getElementById("booksFilterInput"),
  booksStatusFilter: document.getElementById("booksStatusFilter"),
  booksFilterCount: document.getElementById("booksFilterCount"),
  booksTableBody: document.getElementById("booksTableBody"),
  previewAllBtn: document.getElementById("previewAllBtn"),
  previewDialog: document.getElementById("previewDialog"),
  previewBody: document.getElementById("previewBody"),
  previewMeta: document.getElementById("previewMeta"),
  previewRawChk: document.getElementById("previewRawChk"),
  previewRawWrap: document.getElementById("previewRawWrap"),
  previewEditChk: document.getElementById("previewEditChk"),
  previewSaveLibBtn: document.getElementById("previewSaveLibBtn"),
  previewCopyBtn: document.getElementById("previewCopyBtn"),
  pageList: document.getElementById("pageList"),
  pdfPaneTitle: document.getElementById("pdfPaneTitle"),
  showBlocksChk: document.getElementById("showBlocksChk"),
  pdfCanvasWrap: document.getElementById("pdfCanvasWrap"),
  resultBody: document.getElementById("resultBody"),
  inspPageTitle: document.getElementById("inspPageTitle"),
  inspPageBadge: document.getElementById("inspPageBadge"),
  rereadPageBtn: document.getElementById("rereadPageBtn"),
  inspBlockTitle: document.getElementById("inspBlockTitle"),
  blockInspEmpty: document.getElementById("blockInspEmpty"),
  blockInspControls: document.getElementById("blockInspControls"),
  blockPreviewText: document.getElementById("blockPreviewText"),
  blockKindSelect: document.getElementById("blockKindSelect"),
  toggleBlockExcludeBtn: document.getElementById("toggleBlockExcludeBtn"),
  removeAllPagesBtn: document.getElementById("removeAllPagesBtn"),
  moveUpBtn: document.getElementById("moveUpBtn"),
  moveDownBtn: document.getElementById("moveDownBtn"),
  deleteBlockBtn: document.getElementById("deleteBlockBtn"),
  kindToggles: document.getElementById("kindToggles"),
  globalRulesList: document.getElementById("globalRulesList"),
  exportPathNote: document.getElementById("exportPathNote"),
  setupDialog: document.getElementById("setupDialog"),
  setupModeBadge: document.getElementById("setupModeBadge"),
  setupSystemGrid: document.getElementById("setupSystemGrid"),
  setupWarnings: document.getElementById("setupWarnings"),
  setupModelsList: document.getElementById("setupModelsList"),
  setupDlLabel: document.getElementById("setupDlLabel"),
  setupDlStats: document.getElementById("setupDlStats"),
  setupProgressFill: document.getElementById("setupProgressFill"),
  setupError: document.getElementById("setupError"),
  setupDownloadBtn: document.getElementById("setupDownloadBtn"),
  setupDataPath: document.getElementById("setupDataPath"),
  settingsBtn: document.getElementById("settingsBtn"),
  settingsDialog: document.getElementById("settingsDialog"),
  settingsDeviceBadge: document.getElementById("settingsDeviceBadge"),
  settingsHardwareInfo: document.getElementById("settingsHardwareInfo"),
  settingsDeviceWarn: document.getElementById("settingsDeviceWarn"),
  settingsModelsList: document.getElementById("settingsModelsList"),
  settingsDlWrap: document.getElementById("settingsDlWrap"),
  settingsDlLabel: document.getElementById("settingsDlLabel"),
  settingsDlStats: document.getElementById("settingsDlStats"),
  settingsProgressFill: document.getElementById("settingsProgressFill"),
  settingsDownloadBtn: document.getElementById("settingsDownloadBtn"),
  settingsDataPath: document.getElementById("settingsDataPath"),
  settingsUpdateInfo: document.getElementById("settingsUpdateInfo"),
  settingsCheckUpdatesBtn: document.getElementById("settingsCheckUpdatesBtn"),
  settingsUpdateModelsBtn: document.getElementById("settingsUpdateModelsBtn"),
  settingsAppReleaseLink: document.getElementById("settingsAppReleaseLink"),
  winControls: document.getElementById("winControls"),
  winMinBtn: document.getElementById("winMinBtn"),
  winMaxBtn: document.getElementById("winMaxBtn"),
  winCloseBtn: document.getElementById("winCloseBtn"),
};

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || `HTTP ${res.status}`);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}

function renderKindToggles() {
  const excluded = new Set(state.currentBook?.excluded_kinds || []);
  els.kindToggles.innerHTML = "";
  for (const kind of state.blockKinds) {
    const label = document.createElement("label");
    label.className = "kind-chk";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = excluded.has(kind);
    cb.disabled = !state.currentBookId;
    cb.addEventListener("change", async () => {
      if (!state.currentBookId) return;
      const next = new Set(state.currentBook.excluded_kinds);
      if (cb.checked) next.add(kind);
      else next.delete(kind);
      state.currentBook = await api(`/api/books/${state.currentBookId}/excluded-kinds`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kinds: [...next] }),
      });
      await loadPage(state.currentPageNum);
      await refreshBook();
    });
    label.append(cb, document.createTextNode(kind.replace("_", " ")));
    els.kindToggles.appendChild(label);
  }
}

function renderGlobalRules() {
  const rules = state.currentBook?.global_rules || [];
  if (!rules.length) {
    els.globalRulesList.innerHTML = `<div class="muted">No rules yet. Select a running header, footer, or watermark and click "Auto-hide across book".</div>`;
    return;
  }
  els.globalRulesList.innerHTML = "";
  for (const r of rules) {
    const row = document.createElement("div");
    row.className = "rule-item";
    const txt = document.createElement("span");
    txt.className = "rule-text";
    txt.title = r.sample_text;
    txt.textContent = `[${r.kind}] ${r.sample_text}`;
    const btn = document.createElement("button");
    btn.className = "btn";
    btn.textContent = "Restore";
    btn.addEventListener("click", async () => {
      await api(`/api/books/${state.currentBookId}/global-rules/${r.id}`, { method: "DELETE" });
      await refreshBook();
      await loadPage(state.currentPageNum);
    });
    row.append(txt, btn);
    els.globalRulesList.appendChild(row);
  }
}

function renderPagesList() {
  if (!state.currentBook) {
    els.pageList.innerHTML = `<div class="empty-hint">Click <strong>+ Add PDFs</strong> to load one or more books.</div>`;
    return;
  }
  const pages = state.currentBook.pages || [];
  els.pageList.innerHTML = "";
  for (const p of pages) {
    const div = document.createElement("div");
    div.dataset.page = p.page_number;
    div.className = `page-item ${p.page_number === state.currentPageNum ? "active" : ""}`;
    const isSkipped = p.status === "skipped" || p.mode === "skip";
    const statusLabel = p.page_number === 1 && isSkipped ? "Cover" : p.status;
    div.innerHTML = `
      <div class="page-item-top">
        <span>Page ${p.page_number}</span>
        <span class="badge ${p.status}">${statusLabel}</span>
      </div>
      <div class="page-item-top">
        <span class="page-item-sub">${p.block_count} blocks • ${p.left_out_count} left out</span>
        <label class="page-skip-chk" title="Check to skip this page during Full Auto">
          <input type="checkbox" class="skip-cb" ${isSkipped ? "checked" : ""} />
          Skip
        </label>
      </div>
    `;
    const skipCb = div.querySelector(".skip-cb");
    skipCb.addEventListener("click", (e) => e.stopPropagation());
    skipCb.addEventListener("change", async () => {
      const nextMode = skipCb.checked ? "skip" : "ocr";
      const updated = await api(`/api/books/${state.currentBookId}/pages/${p.page_number}/mode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: nextMode }),
      });
      if (state.currentPageNum === p.page_number) {
        state.currentPage = updated;
        renderPdfPane();
        renderResultPane();
        renderPageInspector();
      }
      await refreshBook(true);
    });
    div.addEventListener("click", () => loadPage(p.page_number));
    els.pageList.appendChild(div);
  }
}

function renderPdfPane() {
  if (!state.currentBookId || !state.currentPage) {
    els.pdfPaneTitle.textContent = "PDF • page -";
    els.pdfCanvasWrap.innerHTML = `<div class="empty-hint">Select a page to inspect blocks.</div>`;
    return;
  }
  const p = state.currentPage;
  els.pdfPaneTitle.textContent = `PDF • page ${p.page_number}`;
  els.pdfCanvasWrap.innerHTML = "";
  const stage = document.createElement("div");
  stage.className = "pdf-stage";

  const img = document.createElement("img");
  img.src = `/api/books/${state.currentBookId}/pages/${p.page_number}/image`;
  img.alt = `Page ${p.page_number}`;
  stage.appendChild(img);

  img.addEventListener("load", () => {
    if (!state.showBlocks || !p.blocks?.length) return;
    const natW = p.width || img.naturalWidth || 1;
    const natH = p.height || img.naturalHeight || 1;
    for (const blk of p.blocks) {
      const [x1, y1, x2, y2] = blk.bbox;
      const box = document.createElement("div");
      box.dataset.blockId = blk.id;
      box.className = `bbox-overlay kind-${blk.kind} ${blk.effective_excluded ? "excluded" : ""} ${
        blk.id === state.selectedBlockId ? "selected" : ""
      }`;
      box.style.left = `${(x1 / natW) * 100}%`;
      box.style.top = `${(y1 / natH) * 100}%`;
      box.style.width = `${((x2 - x1) / natW) * 100}%`;
      box.style.height = `${((y2 - y1) / natH) * 100}%`;

      const num = document.createElement("span");
      num.className = "bbox-num";
      num.textContent = blk.index;
      box.appendChild(num);

      box.addEventListener("click", (e) => {
        e.stopPropagation();
        selectBlock(blk.id);
      });
      stage.appendChild(box);
    }
  });

  els.pdfCanvasWrap.appendChild(stage);
}

function _escHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function _renderMarkdownTableHtml(txt) {
  const rawLines = txt.split("\n").map((r) => r.trim()).filter(Boolean);
  const rows = [];
  for (const ln of rawLines) {
    const inner = ln.replace(/^\|/, "").replace(/\|$/, "").trim();
    const cells = inner.split("|").map((c) => c.replace(/\.{2,}/g, "").trim());
    // Skip existing Markdown separator rows like | --- | --- |
    if (cells.length && cells.every((c) => /^:?-{3,}:?$/.test(c))) continue;
    rows.push(cells);
  }
  if (!rows.length) return `<p>${_escHtml(txt)}</p>`;
  const maxCols = Math.max(...rows.map((r) => r.length));
  const padded = rows.map((r) => {
    const copy = r.slice();
    while (copy.length < maxCols) copy.push("");
    return copy;
  });
  const headHtml = padded[0].map((c) => `<th>${_escHtml(c)}</th>`).join("");
  const bodyHtml = padded
    .slice(1)
    .map((r) => `<tr>${r.map((c) => `<td>${_escHtml(c)}</td>`).join("")}</tr>`)
    .join("");
  return `<table class="md-table"><thead><tr>${headHtml}</tr></thead>${
    bodyHtml ? `<tbody>${bodyHtml}</tbody>` : ""
  }</table>`;
}

function renderResultPane() {
  const p = state.currentPage;
  if (!p) {
    els.resultBody.innerHTML = `<div class="empty-hint">Select a page to view blocks.</div>`;
    return;
  }
  if (p.status === "skipped") {
    els.resultBody.innerHTML = `<div class="empty-hint">Page ${p.page_number} is skipped (${
      p.page_number === 1 ? "Cover" : "Left out"
    }). Click <strong>OCR</strong> on the right if you want to read it.</div>`;
    return;
  }
  if (p.status === "error") {
    els.resultBody.innerHTML = `<div class="setup-error"><strong>Page ${p.page_number} OCR error:</strong><br>${_escHtml(
      p.error || "Unknown error"
    )}</div>`;
    return;
  }
  if (p.status === "pending") {
    els.resultBody.innerHTML = `<div class="empty-hint">Not read yet. Click <strong>Read page again</strong> or start <strong>Full Auto</strong>.</div>`;
    return;
  }

  const blocks = p.blocks || [];
  if (state.resultTab === "clean") {
    const cleanText = blocks
      .filter((b) => !b.effective_excluded && b.text && b.text !== "[Figure]")
      .map((b) => b.text.trim())
      .join("\n\n");
    els.resultBody.innerHTML = `<textarea class="clean-preview" readonly></textarea>`;
    els.resultBody.querySelector("textarea").value = cleanText;
    return;
  }

  if (state.resultTab === "markdown") {
    const htmlParts = [];
    for (const b of blocks) {
      if (b.effective_excluded || !b.text || b.text === "[Figure]") continue;
      const txt = b.text.trim();
      if (b.kind === "heading") {
        htmlParts.push(`<h2>${_escHtml(txt)}</h2>`);
      } else if (b.kind === "table" && txt.includes("|")) {
        htmlParts.push(_renderMarkdownTableHtml(txt));
      } else if (b.kind === "caption") {
        htmlParts.push(`<p class="md-caption"><em>${_escHtml(txt)}</em></p>`);
      } else {
        htmlParts.push(`<p>${_escHtml(txt).replace(/\n/g, "<br>")}</p>`);
      }
    }
    els.resultBody.innerHTML = `<div class="md-preview">${
      htmlParts.length ? htmlParts.join("") : `<div class="empty-hint">No content to preview.</div>`
    }</div>`;
    return;
  }

  els.resultBody.innerHTML = "";
  for (const blk of blocks) {
    const card = document.createElement("div");
    card.dataset.blockId = blk.id;
    card.className = `block-card ${blk.effective_excluded ? "excluded" : ""} ${
      blk.id === state.selectedBlockId ? "selected" : ""
    }`;
    card.addEventListener("click", () => selectBlock(blk.id));

    const head = document.createElement("div");
    head.className = "block-card-head";
    const warnBadge =
      !blk.effective_excluded && Array.isArray(blk.warnings) && blk.warnings.length
        ? `<span title="${_escHtml(blk.warnings.join(", "))}" style="color:#d97706;font-weight:600;margin-right:6px;">⚠️ Check</span>`
        : "";
    head.innerHTML = `
      <div><span class="block-num">${blk.index}</span><span class="block-kind-tag">${blk.kind}</span></div>
      <span class="muted">${warnBadge}${blk.effective_excluded ? "Left out" : `${Math.round(blk.score * 100)}%`}</span>
    `;
    card.appendChild(head);

    if (state.resultTab === "edit") {
      const ta = document.createElement("textarea");
      ta.className = "block-textarea";
      ta.value = blk.text;
      ta.addEventListener("click", (e) => {
        e.stopPropagation();
        if (state.selectedBlockId !== blk.id) selectBlock(blk.id);
      });
      ta.addEventListener("change", async () => {
        state.currentPage = await api(
          `/api/books/${state.currentBookId}/pages/${p.page_number}/blocks/${blk.id}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: ta.value }),
          }
        );
        renderBlockInspector();
      });
      card.appendChild(ta);
    } else if (blk.kind === "table" && blk.text.includes("|")) {
      const tbl = document.createElement("table");
      tbl.className = "block-table";
      for (const rowLine of blk.text.split("\n")) {
        if (!rowLine.trim()) continue;
        const tr = document.createElement("tr");
        for (const cell of rowLine.split("|")) {
          const td = document.createElement("td");
          td.textContent = cell.trim();
          tr.appendChild(td);
        }
        tbl.appendChild(tr);
      }
      card.appendChild(tbl);
    } else {
      const div = document.createElement("div");
      div.className = "block-read-text";
      div.textContent = blk.text;
      card.appendChild(div);
    }

    els.resultBody.appendChild(card);
  }
}

function renderPageInspector() {
  const p = state.currentPage;
  if (!p) {
    els.inspPageTitle.textContent = "Page -";
    els.inspPageBadge.textContent = "-";
    return;
  }
  els.inspPageTitle.textContent = `Page ${p.page_number}`;
  els.inspPageBadge.textContent = p.status;
  els.inspPageBadge.className = `badge ${p.status}`;

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.mode === p.mode);
  });
  document.querySelectorAll(".col-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.col === p.columns);
  });
}

function renderBlockInspector() {
  const p = state.currentPage;
  const blk = p?.blocks?.find((b) => b.id === state.selectedBlockId);
  if (!blk) {
    els.inspBlockTitle.textContent = "Selected Region";
    els.blockInspEmpty.classList.remove("hidden");
    els.blockInspControls.classList.add("hidden");
    return;
  }
  els.inspBlockTitle.textContent = `Region #${blk.index}`;
  els.blockInspEmpty.classList.add("hidden");
  els.blockInspControls.classList.remove("hidden");
  els.blockPreviewText.textContent = blk.text || "[Empty]";
  els.blockKindSelect.value = blk.kind;
  els.toggleBlockExcludeBtn.textContent = blk.excluded ? "Restore on this page" : "Hide on this page";
}

function selectBlock(blockId, scrollToResult = true) {
  state.selectedBlockId = blockId;
  document.querySelectorAll(".bbox-overlay.selected, .block-card.selected").forEach((el) => el.classList.remove("selected"));
  const boxEl = els.pdfCanvasWrap.querySelector(`.bbox-overlay[data-block-id="${blockId}"]`);
  if (boxEl) boxEl.classList.add("selected");
  const cardEl = els.resultBody.querySelector(`.block-card[data-block-id="${blockId}"]`);
  if (cardEl) {
    cardEl.classList.add("selected");
    if (scrollToResult) {
      cardEl.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }
  renderBlockInspector();
}

async function loadPage(pageNum) {
  if (!state.currentBookId) return;
  state.currentPageNum = pageNum;
  state.selectedBlockId = null;
  document.querySelectorAll(".page-item.active").forEach((el) => el.classList.remove("active"));
  const activeEl = els.pageList.querySelector(`.page-item[data-page="${pageNum}"]`);
  if (activeEl) activeEl.classList.add("active");
  state.currentPage = await api(`/api/books/${state.currentBookId}/pages/${pageNum}`);
  renderPdfPane();
  renderResultPane();
  renderPageInspector();
  renderBlockInspector();
}

async function refreshBook(force = false) {
  if (!state.currentBookId) return;
  const book = await api(`/api/books/${state.currentBookId}`);
  const sig = JSON.stringify({
    s: book.status,
    d: book.done_pages,
    e: book.excluded_kinds,
    r: book.global_rules,
    p: book.pages.map((x) => `${x.status}:${x.block_count}:${x.left_out_count}`),
  });
  state.currentBook = book;
  els.exportPathNote.textContent = book.exported_path
    ? `Auto-saved: ${book.exported_path}`
    : "";
  if (force || sig !== state.lastBookSig) {
    state.lastBookSig = sig;
    renderPagesList();
    renderKindToggles();
    renderGlobalRules();
  }
}

function updateBatchUI(batch) {
  state.books = batch.books || [];
  const prev = state.currentBookId;
  els.bookSelect.innerHTML = "";
  if (!state.books.length) {
    els.bookSelect.innerHTML = `<option value="">No PDFs loaded yet</option>`;
  } else {
    for (const b of state.books) {
      const opt = document.createElement("option");
      opt.value = b.id;
      opt.textContent = `${b.filename} (${b.done_pages}/${b.total_pages})`;
      els.bookSelect.appendChild(opt);
    }
    if (!prev || !state.books.some((b) => b.id === prev)) {
      state.currentBookId = state.books[0].id;
    }
    els.bookSelect.value = state.currentBookId;
  }

  const hasBooks = state.books.length > 0;
  els.removeBookBtn.disabled = !hasBooks;
  els.bookTitleInput.disabled = !hasBooks;
  els.bookAuthorInput.disabled = !hasBooks;
  if (hasBooks && state.currentBook) {
    if (document.activeElement !== els.bookTitleInput) {
      els.bookTitleInput.value = state.currentBook.title || "";
    }
    if (document.activeElement !== els.bookAuthorInput) {
      els.bookAuthorInput.value = state.currentBook.author || "";
    }
  } else {
    els.bookTitleInput.value = "";
    els.bookAuthorInput.value = "";
  }
  els.allBooksBtn.disabled = !hasBooks;
  els.previewAllBtn.disabled = !hasBooks;
  els.saveToLibraryBtn.disabled = !hasBooks;
  els.pauseBtn.disabled = !batch.running;
  els.pauseBtn.textContent = batch.paused ? "Resume" : "Pause";

  const pct = batch.total_pages ? Math.round((batch.done_pages / batch.total_pages) * 100) : 0;
  if (!state.uploading) {
    els.progressFill.style.width = `${pct}%`;
    if (batch.running) {
      const eta = batch.eta_seconds ? ` • ~${Math.ceil(batch.eta_seconds / 60)} min left` : "";
      els.progressText.textContent = batch.paused
        ? `Paused (${batch.done_pages}/${batch.total_pages})`
        : `Reading ${batch.done_pages} of ${batch.total_pages}${eta}`;
    } else if (hasBooks) {
      els.progressText.textContent = `${batch.done_pages} of ${batch.total_pages} pages done`;
    } else {
      els.progressText.textContent = "Ready";
    }
  }
}

async function pollStatus() {
  const batch = await api("/api/batch/status");
  updateBatchUI(batch);
  if (state.currentBookId) {
    await refreshBook();
    if (state.currentPage && (state.currentPage.status === "pending" || state.currentPage.status === "reading")) {
      await loadPage(state.currentPageNum);
    }
  }
  if (!batch.running && state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

function ensurePolling() {
  if (!state.pollTimer) {
    state.pollTimer = setInterval(() => pollStatus().catch(console.error), 3000);
  }
}

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 1024) return `${bytes || 0} B`;
  const mb = bytes / (1024 * 1024);
  if (mb >= 1) return `${mb.toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

// Event Listeners
async function uploadPdfFiles(rawFiles) {
  if (state.uploading) return;
  const pdfs = [...rawFiles]
    .filter((f) => f.name.toLowerCase().endsWith(".pdf"))
    .sort((a, b) => (a.webkitRelativePath || a.name).localeCompare(b.webkitRelativePath || b.name));
  if (!pdfs.length) {
    alert("No .pdf files found.");
    return;
  }

  state.uploading = true;
  els.addPdfMenuBtn.disabled = true;
  els.addPdfMenuBtn.textContent = `Uploading 0/${pdfs.length}…`;
  els.progressFill.style.width = "0%";
  els.progressText.textContent = `Preparing ${pdfs.length} PDF${pdfs.length === 1 ? "" : "s"}…`;
  els.progressText.title = "";

  let uploadedCount = 0;
  let lastBatch = null;
  let firstAdded = false;
  const failed = [];

  try {
    for (let i = 0; i < pdfs.length; i++) {
      const f = pdfs[i];
      const idx = i + 1;
      const pctStart = Math.round((i / pdfs.length) * 100);
      els.addPdfMenuBtn.textContent = `Uploading ${idx}/${pdfs.length}…`;
      els.progressFill.style.width = `${pctStart}%`;
      const label = `Uploading ${idx}/${pdfs.length}: ${f.name} (${formatFileSize(f.size)})`;
      els.progressText.textContent = label;
      els.progressText.title = label;

      const fd = new FormData();
      fd.append("files", f, f.name);
      fd.append("source_paths", f.webkitRelativePath || f.name);
      try {
        const res = await api("/api/books/upload", { method: "POST", body: fd });
        uploadedCount += 1;
        lastBatch = res.batch;
        updateBatchUI(res.batch);
        if (!firstAdded && res.added.length) {
          firstAdded = true;
          state.currentBookId = res.added[0].id;
          els.bookSelect.value = state.currentBookId;
          await refreshBook();
          await loadPage(1);
        }
        els.progressFill.style.width = `${Math.round((idx / pdfs.length) * 100)}%`;
      } catch (err) {
        console.error("Failed to upload PDF:", f.name, err);
        failed.push(`${f.name}: ${err.message}`);
      }
    }
  } finally {
    state.uploading = false;
    els.addPdfMenuBtn.disabled = false;
    els.addPdfMenuBtn.textContent = "+ Import PDFs ▾";
    els.progressText.title = "";
    if (lastBatch) {
      updateBatchUI(lastBatch);
      if (!lastBatch.running && uploadedCount > 0) {
        const suffix = failed.length ? ` • ${failed.length} failed` : "";
        els.progressText.textContent = `Uploaded ${uploadedCount}/${pdfs.length} PDF${pdfs.length === 1 ? "" : "s"}${suffix}`;
      }
    } else if (failed.length) {
      els.progressText.textContent = `Upload failed (${failed.length} error${failed.length === 1 ? "" : "s"})`;
      els.progressFill.style.width = "0%";
    } else {
      els.progressText.textContent = "Ready";
    }
    if (failed.length) {
      const preview = failed.slice(0, 10).join("\n");
      const extra = failed.length > 10 ? `\n…and ${failed.length - 10} more` : "";
      alert(`Some PDFs failed to upload:\n\n${preview}${extra}`);
    }
  }
}

els.addPdfMenuBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  els.addPdfMenu.hidden = !els.addPdfMenu.hidden;
});
document.addEventListener("click", (e) => {
  if (!els.addPdfMenu.hidden && !els.addPdfMenu.contains(e.target) && e.target !== els.addPdfMenuBtn) {
    els.addPdfMenu.hidden = true;
  }
});
async function addLocalPdfPaths(paths) {
  if (state.uploading) return;
  const pdfs = (paths || []).filter((p) => String(p).toLowerCase().endsWith(".pdf"));
  if (!pdfs.length) {
    alert("No .pdf files found.");
    return;
  }

  state.uploading = true;
  els.addPdfMenuBtn.disabled = true;
  els.addPdfMenuBtn.textContent = `Loading 0/${pdfs.length}…`;
  els.progressFill.style.width = "0%";
  els.progressText.textContent = `Preparing ${pdfs.length} PDF${pdfs.length === 1 ? "" : "s"}…`;
  els.progressText.title = "";

  let addedCount = 0;
  let lastBatch = null;
  let firstAdded = false;
  const failed = [];

  try {
    for (let i = 0; i < pdfs.length; i++) {
      const fullPath = pdfs[i];
      const baseName = fullPath.split(/[\\/]/).pop() || fullPath;
      const idx = i + 1;
      els.addPdfMenuBtn.textContent = `Loading ${idx}/${pdfs.length}…`;
      els.progressFill.style.width = `${Math.round((i / pdfs.length) * 100)}%`;
      const label = `Loading ${idx}/${pdfs.length}: ${baseName}`;
      els.progressText.textContent = label;
      els.progressText.title = fullPath;

      try {
        const res = await api("/api/books/add-local", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ paths: [fullPath] }),
        });
        addedCount += (res.added || []).length;
        lastBatch = res.batch;
        updateBatchUI(res.batch);
        if (!firstAdded && res.added?.length) {
          firstAdded = true;
          state.currentBookId = res.added[0].id;
          els.bookSelect.value = state.currentBookId;
          await refreshBook();
          await loadPage(1);
        }
        els.progressFill.style.width = `${Math.round((idx / pdfs.length) * 100)}%`;
      } catch (err) {
        console.error("Failed to load local PDF:", fullPath, err);
        failed.push(`${baseName}: ${err.message}`);
      }
    }
  } finally {
    state.uploading = false;
    els.addPdfMenuBtn.disabled = false;
    els.addPdfMenuBtn.textContent = "+ Import PDFs ▾";
    els.progressText.title = "";
    if (lastBatch) {
      updateBatchUI(lastBatch);
      if (!lastBatch.running && addedCount > 0) {
        const suffix = failed.length ? ` • ${failed.length} failed` : "";
        els.progressText.textContent = `Loaded ${addedCount}/${pdfs.length} PDF${pdfs.length === 1 ? "" : "s"}${suffix}`;
      }
    } else if (failed.length) {
      els.progressText.textContent = `Load failed (${failed.length} error${failed.length === 1 ? "" : "s"})`;
      els.progressFill.style.width = "0%";
    } else {
      els.progressText.textContent = "Ready";
    }
    if (failed.length) {
      const preview = failed.slice(0, 10).join("\n");
      const extra = failed.length > 10 ? `\n…and ${failed.length - 10} more` : "";
      alert(`Some PDFs failed to load:\n\n${preview}${extra}`);
    }
  }
}

els.pickPdfFilesBtn.addEventListener("click", async () => {
  els.addPdfMenu.hidden = true;
  if (window.pywebview?.api?.pick_pdf_files) {
    try {
      const paths = await window.pywebview.api.pick_pdf_files();
      if (paths && paths.length) await addLocalPdfPaths(paths);
    } catch (err) {
      alert(`Could not open file picker: ${err.message}`);
    }
    return;
  }
  els.pdfInput.click();
});
els.pickPdfFolderBtn.addEventListener("click", async () => {
  els.addPdfMenu.hidden = true;
  if (window.pywebview?.api?.pick_pdf_folder) {
    try {
      const paths = await window.pywebview.api.pick_pdf_folder();
      if (paths && paths.length) await addLocalPdfPaths(paths);
      else if (paths) alert("No .pdf files found in that folder.");
    } catch (err) {
      alert(`Could not open folder picker: ${err.message}`);
    }
    return;
  }
  els.pdfFolderInput.click();
});

els.pdfInput.addEventListener("change", async () => {
  await uploadPdfFiles(els.pdfInput.files);
  els.pdfInput.value = "";
});

els.pdfFolderInput.addEventListener("change", async () => {
  await uploadPdfFiles(els.pdfFolderInput.files);
  els.pdfFolderInput.value = "";
});

els.bookSelect.addEventListener("change", async () => {
  state.currentBookId = els.bookSelect.value || null;
  await refreshBook(true);
  if (state.currentBookId) await loadPage(1);
});

els.removeBookBtn.addEventListener("click", async () => {
  if (!state.currentBookId) return;
  const batch = await api(`/api/books/${state.currentBookId}`, { method: "DELETE" });
  state.currentBookId = null;
  state.currentBook = null;
  state.currentPage = null;
  state.selectedBlockId = null;
  state.lastBookSig = "";
  updateBatchUI(batch);
  if (state.currentBookId) {
    await refreshBook(true);
    await loadPage(1);
  } else {
    renderPagesList();
    renderPdfPane();
    renderResultPane();
    renderPageInspector();
    renderBlockInspector();
    renderKindToggles();
    renderGlobalRules();
  }
});

els.fullAutoBtn.addEventListener("click", async () => {
  if (!state.books.length) return;
  const batch = await api("/api/batch/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ auto_export: true }),
  });
  updateBatchUI(batch);
  ensurePolling();
});

els.pauseBtn.addEventListener("click", async () => {
  const isPaused = els.pauseBtn.textContent === "Resume";
  const batch = await api(isPaused ? "/api/batch/resume" : "/api/batch/pause", { method: "POST" });
  updateBatchUI(batch);
});

async function saveBookMetadata() {
  if (!state.currentBookId) return;
  const updated = await api(`/api/books/${state.currentBookId}/metadata`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: els.bookTitleInput.value,
      author: els.bookAuthorInput.value,
    }),
  });
  if (state.currentBook) {
    state.currentBook.title = updated.title;
    state.currentBook.author = updated.author;
  }
}
els.bookTitleInput.addEventListener("change", () => saveBookMetadata().catch(console.error));
els.bookAuthorInput.addEventListener("change", () => saveBookMetadata().catch(console.error));

function exportQuery(fmt) {
  const realOnly = els.realTextOnlyChk.checked ? "true" : "false";
  return `fmt=${fmt}&real_text_only=${realOnly}`;
}

// ---- Combined all-pages preview (Markdown / Text + Edit) ----
const preview = { fmt: "md", editing: false, dirty: false, content: { md: "", txt: "" } };

function _updatePreviewSaveBtn() {
  if (!els.previewSaveLibBtn) return;
  els.previewSaveLibBtn.hidden = !preview.editing;
  els.previewSaveLibBtn.disabled = !preview.dirty;
  els.previewSaveLibBtn.textContent = preview.dirty ? "Save to Library *" : "Save to Library";
}

async function saveFullPreviewToLibrary() {
  if (!state.currentBookId || !preview.editing) return;
  const ta = els.previewBody.querySelector("textarea.lib-editor-textarea");
  if (!ta) return;
  const fmt = preview.fmt;
  const newContent = ta.value;
  els.previewSaveLibBtn.disabled = true;
  els.previewSaveLibBtn.textContent = "Saving…";
  try {
    const realOnly = els.realTextOnlyChk.checked ? "true" : "false";
    const saved = await api(`/api/library/save/${state.currentBookId}?real_text_only=${realOnly}`, {
      method: "POST",
    });
    await api(`/api/library/${encodeURIComponent(saved.id)}/content`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fmt, content: newContent }),
    });
    preview.content[fmt] = newContent;
    preview.dirty = false;
    els.exportPathNote.textContent = `Saved edited ${fmt.toUpperCase()} to Library: ${saved.title}`;
    els.previewSaveLibBtn.textContent = "Saved!";
    setTimeout(_updatePreviewSaveBtn, 1200);
  } catch (err) {
    alert(`Failed to save edits: ${err.message}`);
    _updatePreviewSaveBtn();
  }
}

function _renderCombinedMarkdown(md) {
  const parts = [];
  for (const chunk of md.split(/\n{2,}/)) {
    const txt = chunk.trim();
    if (!txt) continue;
    const lines = txt.split("\n");
    if (txt.startsWith("# ")) {
      parts.push(`<h1>${_escHtml(txt.slice(2))}</h1>`);
    } else if (txt.startsWith("## ")) {
      parts.push(`<h2>${_escHtml(txt.slice(3))}</h2>`);
    } else if (txt.startsWith("### ")) {
      parts.push(`<h3>${_escHtml(txt.slice(4))}</h3>`);
    } else if (lines.every((l) => l.trim().startsWith("|"))) {
      parts.push(_renderMarkdownTableHtml(txt));
    } else {
      parts.push(`<p>${_escHtml(txt).replace(/\n/g, "<br>")}</p>`);
    }
  }
  return parts.join("");
}

function renderPreview() {
  document.querySelectorAll(".preview-tab").forEach((t) => {
    const on = t.dataset.fmt === preview.fmt;
    t.classList.toggle("active", on);
    t.setAttribute("aria-selected", String(on));
  });
  els.previewRawWrap.hidden = preview.fmt !== "md" || preview.editing;
  if (els.previewEditChk) els.previewEditChk.checked = preview.editing;
  _updatePreviewSaveBtn();

  const text = preview.content[preview.fmt] || "";
  const chars = text.length.toLocaleString();
  const paras = text ? text.split(/\n{2,}/).filter((s) => s.trim()).length : 0;
  els.previewMeta.textContent = `${paras.toLocaleString()} blocks • ${chars} chars`;

  if (preview.editing) {
    els.previewBody.innerHTML = `<textarea class="clean-preview lib-editor-textarea" spellcheck="false"></textarea>`;
    const ta = els.previewBody.querySelector("textarea");
    ta.value = text;
    ta.addEventListener("input", () => {
      preview.dirty = ta.value !== (preview.content[preview.fmt] || "");
      const c = ta.value.length.toLocaleString();
      const p = ta.value ? ta.value.split(/\n{2,}/).filter((s) => s.trim()).length : 0;
      els.previewMeta.textContent = `${p.toLocaleString()} blocks • ${c} chars${preview.dirty ? " • unsaved" : ""}`;
      _updatePreviewSaveBtn();
    });
    ta.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveFullPreviewToLibrary();
      }
    });
    ta.focus();
    return;
  }

  if (!text.trim()) {
    els.previewBody.innerHTML = `<div class="empty-hint">Nothing to preview yet. Read some pages first (only finished pages are included).</div>`;
    return;
  }
  if (preview.fmt === "md" && !els.previewRawChk.checked) {
    els.previewBody.innerHTML = `<div class="md-preview">${_renderCombinedMarkdown(text)}</div>`;
  } else {
    els.previewBody.innerHTML = `<textarea class="clean-preview" readonly></textarea>`;
    els.previewBody.querySelector("textarea").value = text;
  }
}

async function openPreview() {
  if (!state.currentBookId) return;
  preview.editing = false;
  preview.dirty = false;
  if (els.previewEditChk) els.previewEditChk.checked = false;
  _updatePreviewSaveBtn();
  const book = state.books.find((b) => b.id === state.currentBookId);
  document.getElementById("previewTitle").textContent = `All pages • ${book?.filename || ""}`;
  els.previewBody.innerHTML = `<div class="empty-hint">Loading…</div>`;
  els.previewMeta.textContent = "";
  els.previewDialog.showModal();
  try {
    const [md, txt] = await Promise.all([
      api(`/api/books/${state.currentBookId}/export?${exportQuery("md")}`),
      api(`/api/books/${state.currentBookId}/export?${exportQuery("txt")}`),
    ]);
    preview.content = { md, txt };
    renderPreview();
  } catch (err) {
    els.previewBody.innerHTML = `<div class="empty-hint">Failed to load preview: ${_escHtml(err.message)}</div>`;
  }
}

els.previewAllBtn.addEventListener("click", openPreview);

let _allBooksMeta = [];
function renderBooksTable() {
  const q = (els.booksFilterInput.value || "").trim().toLowerCase();
  const st = els.booksStatusFilter.value || "all";
  const rows = _allBooksMeta.filter((b) => {
    if (st !== "all" && b.status !== st) return false;
    if (!q) return true;
    return (
      (b.title || "").toLowerCase().includes(q) ||
      (b.author || "").toLowerCase().includes(q) ||
      (b.filename || "").toLowerCase().includes(q)
    );
  });
  els.booksFilterCount.textContent = `${rows.length} / ${_allBooksMeta.length} books`;
  els.booksTableBody.innerHTML = "";
  rows.forEach((b, idx) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td><input class="meta-input books-title-edit" type="text" value="${_escHtml(b.title || "")}" /></td>
      <td><input class="meta-input books-author-edit" type="text" value="${_escHtml(b.author || "")}" /></td>
      <td class="muted">${_escHtml(b.filename)}</td>
      <td>${b.done_pages}/${b.total_pages} <span class="muted">(${b.exported_page_count} real)</span></td>
      <td>${(b.char_count || 0).toLocaleString()}</td>
      <td><span class="badge ${b.status}">${b.status}</span></td>
      <td class="books-actions">
        <button type="button" class="btn btn-xs books-open-btn">Open</button>
        <button type="button" class="btn btn-xs books-prev-btn">Preview</button>
        <button type="button" class="btn btn-xs books-txt-btn">.txt</button>
      </td>
    `;
    const titleInp = tr.querySelector(".books-title-edit");
    const authorInp = tr.querySelector(".books-author-edit");
    const saveRow = async () => {
      const updated = await api(`/api/books/${b.id}/metadata`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: titleInp.value, author: authorInp.value }),
      });
      b.title = updated.title;
      b.author = updated.author;
      if (state.currentBookId === b.id && state.currentBook) {
        state.currentBook.title = updated.title;
        state.currentBook.author = updated.author;
        els.bookTitleInput.value = updated.title || "";
        els.bookAuthorInput.value = updated.author || "";
      }
    };
    titleInp.addEventListener("change", () => saveRow().catch(console.error));
    authorInp.addEventListener("change", () => saveRow().catch(console.error));

    tr.querySelector(".books-open-btn").addEventListener("click", async () => {
      els.booksDialog.close();
      state.currentBookId = b.id;
      els.bookSelect.value = b.id;
      await refreshBook(true);
      await loadPage(1);
    });
    tr.querySelector(".books-prev-btn").addEventListener("click", async () => {
      els.booksDialog.close();
      state.currentBookId = b.id;
      els.bookSelect.value = b.id;
      await refreshBook(true);
      await openPreview();
    });
    tr.querySelector(".books-txt-btn").addEventListener("click", () => {
      window.location.href = `/api/books/${b.id}/export?${exportQuery("txt")}`;
    });
    els.booksTableBody.appendChild(tr);
  });
}

async function openAllBooksModal() {
  if (!state.books.length) return;
  const realOnly = els.realTextOnlyChk.checked ? "true" : "false";
  els.booksTableBody.innerHTML = `<tr><td colspan="8" class="muted">Loading…</td></tr>`;
  els.booksDialog.showModal();
  _allBooksMeta = await api(`/api/books/metadata?real_text_only=${realOnly}`);
  renderBooksTable();
}

els.allBooksBtn.addEventListener("click", () => openAllBooksModal().catch(console.error));
els.booksFilterInput.addEventListener("input", renderBooksTable);
els.booksStatusFilter.addEventListener("change", renderBooksTable);
document.querySelectorAll(".preview-tab").forEach((t) =>
  t.addEventListener("click", () => {
    if (preview.dirty && !confirm("Discard unsaved preview edits?")) return;
    preview.dirty = false;
    preview.fmt = t.dataset.fmt;
    renderPreview();
  })
);
els.previewRawChk.addEventListener("change", renderPreview);
els.previewEditChk?.addEventListener("change", () => {
  if (!els.previewEditChk.checked && preview.dirty && !confirm("Discard unsaved preview edits?")) {
    els.previewEditChk.checked = true;
    return;
  }
  preview.dirty = false;
  preview.editing = els.previewEditChk.checked;
  renderPreview();
});
els.previewSaveLibBtn?.addEventListener("click", () => saveFullPreviewToLibrary().catch(console.error));
els.previewCopyBtn.addEventListener("click", async () => {
  const ta = els.previewBody.querySelector("textarea.lib-editor-textarea");
  const txt = ta ? ta.value : (preview.content[preview.fmt] || "");
  await navigator.clipboard.writeText(txt);
  els.previewCopyBtn.textContent = "Copied!";
  setTimeout(() => (els.previewCopyBtn.textContent = "Copy"), 1200);
});
// ---- Persistent Library (finished OCR books, covers, multi-select export) ----
const lib = {
  items: [],
  selected: new Set(),
  activeItem: null,
  previewFmt: "md",
  editing: false,
  dirty: false,
  content: { md: "", txt: "", json: "" },
};

function _libCoverHtml(item) {
  const title = (item.title || item.filename || "Untitled").trim();
  const author = (item.author || "").trim();
  const coverLabel = author ? `${title} - ${author}` : title;
  const fallback = `
    <div class="lib-cover-fallback">
      <div class="lib-cover-fallback-title">${_escHtml(coverLabel)}</div>
      <div class="lib-cover-fallback-badge">${author ? "Book" : "No cover page"}</div>
    </div>`;
  if (!item.has_cover) return fallback;
  const src = `/api/library/${encodeURIComponent(item.id)}/cover`;
  return `<img src="${src}" alt="${_escHtml(coverLabel)}" loading="lazy" />`;
}

function _populateLibraryFilters() {
  const prevAuthor = els.libraryAuthorFilter.value || "all";
  const authors = [...new Set(lib.items.map((x) => (x.author || "").trim()).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b)
  );
  els.libraryAuthorFilter.innerHTML = `<option value="all">All authors</option><option value="__none__">No author</option>`;
  for (const a of authors) {
    const opt = document.createElement("option");
    opt.value = a;
    opt.textContent = a;
    els.libraryAuthorFilter.appendChild(opt);
  }
  if (prevAuthor === "all" || prevAuthor === "__none__" || authors.includes(prevAuthor)) {
    els.libraryAuthorFilter.value = prevAuthor;
  } else {
    els.libraryAuthorFilter.value = "all";
  }

  const prevSource = els.librarySourceFilter.value || "all";
  const folders = new Set();
  for (const it of lib.items) {
    const src = (it.source_location || "").trim();
    if (!src) continue;
    const norm = src.replace(/\\/g, "/");
    if (norm.includes("/")) {
      const folder = norm.slice(0, norm.lastIndexOf("/"));
      if (folder) folders.add(folder);
    }
  }
  els.librarySourceFilter.innerHTML =
    `<option value="all">All sources</option><option value="ocr">OCR finished</option><option value="exports">From exports</option>`;
  for (const folder of [...folders].sort((a, b) => a.localeCompare(b))) {
    const opt = document.createElement("option");
    opt.value = `folder:${folder}`;
    opt.textContent = `📁 ${folder}`;
    els.librarySourceFilter.appendChild(opt);
  }
  const hasPrev = [...els.librarySourceFilter.options].some((o) => o.value === prevSource);
  els.librarySourceFilter.value = hasPrev ? prevSource : "all";
}

function _filteredLibraryItems() {
  const q = (els.librarySearchInput.value || "").trim().toLowerCase();
  const authorFilter = els.libraryAuthorFilter.value || "all";
  const coverFilter = els.libraryCoverFilter.value || "all";
  const sourceFilter = els.librarySourceFilter.value || "all";
  const sortBy = els.librarySortSelect.value || "newest";

  const rows = lib.items.filter((it) => {
    const author = (it.author || "").trim();
    if (authorFilter === "__none__" && author) return false;
    if (authorFilter !== "all" && authorFilter !== "__none__" && author !== authorFilter) return false;

    if (coverFilter === "has_cover" && !it.has_cover) return false;
    if (coverFilter === "no_cover" && it.has_cover) return false;

    if (sourceFilter === "ocr" && it.origin !== "ocr") return false;
    if (sourceFilter === "exports" && it.origin !== "exports") return false;
    if (sourceFilter.startsWith("folder:")) {
      const wanted = sourceFilter.slice(7);
      const norm = (it.source_location || "").replace(/\\/g, "/");
      if (!norm.startsWith(wanted)) return false;
    }

    if (!q) return true;
    return (
      (it.title || "").toLowerCase().includes(q) ||
      author.toLowerCase().includes(q) ||
      (it.filename || "").toLowerCase().includes(q) ||
      (it.source_location || "").toLowerCase().includes(q)
    );
  });
  rows.sort((a, b) => {
    if (sortBy === "title") return (a.title || "").localeCompare(b.title || "");
    if (sortBy === "author") return (a.author || "").localeCompare(b.author || "");
    if (sortBy === "chars") return (b.char_count || 0) - (a.char_count || 0);
    if (sortBy === "pages") return (b.total_pages || 0) - (a.total_pages || 0);
    return (b.finished_at || "").localeCompare(a.finished_at || "");
  });
  return rows;
}

function _allVisibleSelected() {
  const rows = _filteredLibraryItems();
  return rows.length > 0 && rows.every((it) => lib.selected.has(it.id));
}

function _updateLibExportBtn() {
  const n = lib.selected.size;
  els.libraryExportSelectedBtn.textContent = `Export ZIP (${n})`;
  els.libraryExportSelectedBtn.disabled = n === 0;
  els.libraryDeleteSelectedBtn.textContent = `Delete (${n})`;
  els.libraryDeleteSelectedBtn.disabled = n === 0;
  if (els.librarySelectAllBtn) {
    els.librarySelectAllBtn.textContent = _allVisibleSelected() ? "Unselect All" : "Select All";
  }
  if (lib.activeItem) {
    els.libSelectToggleBtn.textContent = lib.selected.has(lib.activeItem.id)
      ? "Deselect from Export"
      : "Select for Export";
  }
}

function _shortDate(iso) {
  if (!iso) return "";
  return String(iso).slice(0, 10);
}

function renderLibraryGrid() {
  const rows = _filteredLibraryItems();
  els.libraryCount.textContent = `${rows.length} / ${lib.items.length} books`;
  _updateLibExportBtn();

  if (!rows.length) {
    els.libraryGrid.innerHTML = `<div class="empty-hint">${
      lib.items.length
        ? "No books match your search."
        : "Your library is empty yet. Finish OCR on a book or click <strong>Save to Library</strong>."
    }</div>`;
    return;
  }

  els.libraryGrid.innerHTML = "";
  for (const item of rows) {
    const card = document.createElement("article");
    card.className = `lib-card ${lib.selected.has(item.id) ? "selected" : ""}`;
    card.dataset.id = item.id;

    const pagesText = item.total_pages
      ? `${item.exported_page_count || item.done_pages || item.total_pages}p`
      : "Export";
    const charsText = `${(item.char_count || 0).toLocaleString()} chars`;
    const sourceText = item.source_location || item.filename || "";

    card.innerHTML = `
      <label class="lib-card-check" title="Select for export">
        <input type="checkbox" ${lib.selected.has(item.id) ? "checked" : ""} />
      </label>
      <div class="lib-cover">${_libCoverHtml(item)}</div>
      <div class="lib-card-body">
        <div class="lib-card-title" title="${_escHtml(item.title || item.filename)}">${_escHtml(item.title || item.filename)}</div>
        ${
          item.author
            ? `<div class="lib-card-author" title="${_escHtml(item.author)}">${_escHtml(item.author)}</div>`
            : `<button type="button" class="lib-add-author-btn" title="Add missing author name">+ Add author</button>`
        }
        <div class="lib-card-source" title="${_escHtml(sourceText)}">📁 ${_escHtml(sourceText)}</div>
        <div class="lib-card-meta">
          <span>${pagesText} • ${charsText}</span>
          <span>${_shortDate(item.finished_at)}</span>
        </div>
      </div>
    `;

    const img = card.querySelector(".lib-cover img");
    if (img) {
      img.addEventListener("error", () => {
        const cover = card.querySelector(".lib-cover");
        if (cover) {
          cover.innerHTML = _libCoverHtml({ ...item, has_cover: false });
        }
      });
    }

    const chkLabel = card.querySelector(".lib-card-check");
    const chk = chkLabel.querySelector("input");
    chkLabel.addEventListener("click", (e) => e.stopPropagation());
    chk.addEventListener("change", () => {
      if (chk.checked) lib.selected.add(item.id);
      else lib.selected.delete(item.id);
      card.classList.toggle("selected", chk.checked);
      _updateLibExportBtn();
    });

    const addAuthorBtn = card.querySelector(".lib-add-author-btn");
    if (addAuthorBtn) {
      addAuthorBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const entered = prompt(`Add author for "${item.title || item.filename}":`, item.author || "");
        if (entered === null) return;
        const clean = entered.trim();
        if (!clean) return;
        const updated = await api(`/api/library/${encodeURIComponent(item.id)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ author: clean }),
        });
        Object.assign(item, updated);
        const idx = lib.items.findIndex((x) => x.id === updated.id);
        if (idx >= 0) lib.items[idx] = updated;
        _populateLibraryFilters();
        renderLibraryGrid();
      });
    }

    card.addEventListener("click", () => openLibraryPreview(item));
    els.libraryGrid.appendChild(card);
  }
}

async function openLibrary() {
  els.libraryGrid.innerHTML = `<div class="empty-hint">Loading library…</div>`;
  els.libraryDialog.showModal();
  try {
    const res = await api("/api/library");
    lib.items = res.items || [];
    const validIds = new Set(lib.items.map((x) => x.id));
    for (const id of [...lib.selected]) {
      if (!validIds.has(id)) lib.selected.delete(id);
    }
    _populateLibraryFilters();
    renderLibraryGrid();
  } catch (err) {
    els.libraryGrid.innerHTML = `<div class="empty-hint">Failed to load library: ${_escHtml(err.message)}</div>`;
  }
}

function _updateLibSaveBtn() {
  els.libPrevSaveTextBtn.hidden = !lib.editing;
  els.libPrevSaveTextBtn.disabled = !lib.dirty;
  els.libPrevSaveTextBtn.textContent = lib.dirty ? "Save Text *" : "Save Text";
}

function _fmtDuration(sec) {
  if (sec === null || sec === undefined || !Number.isFinite(sec) || sec <= 0) return "—";
  if (sec < 60) return `${sec.toFixed(1)}s`;
  const mins = Math.floor(sec / 60);
  const rem = Math.round(sec % 60);
  return `${mins}m ${String(rem).padStart(2, "0")}s`;
}

function _renderLibPrevInfo(item) {
  const fullBookSec = item.total_book_seconds ?? item.total_ocr_seconds;
  const stageAvg = item.stage_avg_per_page_sec || {};
  const stageParts = [];
  if (stageAvg.render !== undefined) stageParts.push(`Render ${stageAvg.render}s`);
  if (stageAvg.layout_rtdetr !== undefined) stageParts.push(`RT-DETR ${stageAvg.layout_rtdetr}s`);
  if (stageAvg.line_det_ppocrv5 !== undefined) stageParts.push(`PP-OCRv5 ${stageAvg.line_det_ppocrv5}s`);
  if (stageAvg.rec_svtr !== undefined) stageParts.push(`SVTR ${stageAvg.rec_svtr}s`);
  if (stageAvg.postprocess_and_io !== undefined) stageParts.push(`App/IO ${stageAvg.postprocess_and_io}s`);

  const infoLines = [
    `<strong>File:</strong> ${_escHtml(item.filename || "")}`,
    `<strong>Pages:</strong> ${item.total_pages ? `${item.exported_page_count || item.done_pages}/${item.total_pages}` : "—"}`,
    `<strong>Chars:</strong> ${(item.char_count || 0).toLocaleString()}`,
    `<strong>Avg / page:</strong> ${item.avg_sec_per_page ? `${item.avg_sec_per_page}s` : "—"}`,
    `<strong>Full book time:</strong> ${_fmtDuration(fullBookSec)}`,
    stageParts.length ? `<strong>Per-page breakdown:</strong><br><span class="small-note">${_escHtml(stageParts.join(" • "))}</span>` : "",
    `<strong>Finished:</strong> ${_shortDate(item.finished_at) || "—"}`,
    item.exported_path ? `<strong>Exported:</strong> ${_escHtml(item.exported_path)}` : "",
  ].filter(Boolean);
  els.libPrevInfo.innerHTML = infoLines.join("<br>");
}

async function saveLibraryText() {
  if (!lib.activeItem || !lib.editing) return;
  const ta = els.libPrevBody.querySelector("textarea.lib-editor-textarea");
  if (!ta) return;
  const fmt = lib.previewFmt;
  const newContent = ta.value;
  els.libPrevSaveTextBtn.disabled = true;
  els.libPrevSaveTextBtn.textContent = "Saving…";
  try {
    const updated = await api(`/api/library/${encodeURIComponent(lib.activeItem.id)}/content`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fmt, content: newContent }),
    });
    lib.content[fmt] = newContent;
    lib.dirty = false;
    Object.assign(lib.activeItem, updated);
    const idx = lib.items.findIndex((x) => x.id === updated.id);
    if (idx >= 0) lib.items[idx] = updated;
    _renderLibPrevInfo(updated);
    renderLibraryGrid();
    els.libPrevSaveTextBtn.textContent = "Saved!";
    setTimeout(_updateLibSaveBtn, 1200);
  } catch (err) {
    alert(`Failed to save text: ${err.message}`);
    _updateLibSaveBtn();
  }
}

function renderLibraryPreviewBody() {
  document.querySelectorAll(".lib-prev-tab").forEach((t) => {
    const on = t.dataset.fmt === lib.previewFmt;
    t.classList.toggle("active", on);
    t.setAttribute("aria-selected", String(on));
  });
  els.libPrevRawWrap.hidden = lib.previewFmt !== "md" || lib.editing;
  els.libPrevEditChk.checked = lib.editing;
  _updateLibSaveBtn();

  const text = lib.content[lib.previewFmt] || "";
  const chars = text.length.toLocaleString();
  const paras = text ? text.split(/\n{2,}/).filter((s) => s.trim()).length : 0;
  els.libPrevMeta.textContent = `${paras.toLocaleString()} blocks • ${chars} chars`;

  if (lib.editing) {
    els.libPrevBody.innerHTML = `<textarea class="clean-preview lib-editor-textarea" spellcheck="false"></textarea>`;
    const ta = els.libPrevBody.querySelector("textarea");
    ta.value = text;
    ta.addEventListener("input", () => {
      lib.dirty = ta.value !== (lib.content[lib.previewFmt] || "");
      const c = ta.value.length.toLocaleString();
      const p = ta.value ? ta.value.split(/\n{2,}/).filter((s) => s.trim()).length : 0;
      els.libPrevMeta.textContent = `${p.toLocaleString()} blocks • ${c} chars${lib.dirty ? " • unsaved" : ""}`;
      _updateLibSaveBtn();
    });
    ta.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveLibraryText();
      }
    });
    ta.focus();
    return;
  }

  if (!text.trim()) {
    els.libPrevBody.innerHTML = `<div class="empty-hint">No content available.</div>`;
    return;
  }
  if (lib.previewFmt === "md" && !els.libPrevRawChk.checked) {
    els.libPrevBody.innerHTML = `<div class="md-preview">${_renderCombinedMarkdown(text)}</div>`;
  } else {
    els.libPrevBody.innerHTML = `<textarea class="clean-preview" readonly></textarea>`;
    els.libPrevBody.querySelector("textarea").value = text;
  }
}

async function openLibraryPreview(item) {
  lib.activeItem = item;
  lib.previewFmt = "md";
  lib.editing = false;
  lib.dirty = false;
  lib.content = { md: "", txt: "", json: "" };

  const fullTitle = item.title || item.filename || "Book preview";
  els.libPrevTitle.textContent = fullTitle;
  els.libPrevTitle.title = fullTitle;
  els.libEditTitle.value = item.title || "";
  els.libEditAuthor.value = item.author || "";
  els.libEditSource.value = item.source_location || "";
  els.libPrevCoverWrap.innerHTML = _libCoverHtml(item);
  const img = els.libPrevCoverWrap.querySelector("img");
  if (img) {
    img.addEventListener("error", () => {
      els.libPrevCoverWrap.innerHTML = _libCoverHtml({ ...item, has_cover: false });
    });
  }
  _renderLibPrevInfo(item);
  els.libPrevMeta.textContent = "";
  els.libPrevBody.innerHTML = `<div class="empty-hint">Loading preview…</div>`;
  els.libPrevEditChk.checked = false;
  _updateLibSaveBtn();
  _updateLibExportBtn();

  els.libraryPreviewDialog.showModal();
  try {
    const id = encodeURIComponent(item.id);
    const [md, txt, json] = await Promise.all([
      api(`/api/library/${id}/preview?fmt=md`),
      api(`/api/library/${id}/preview?fmt=txt`),
      api(`/api/library/${id}/preview?fmt=json`),
    ]);
    lib.content = {
      md: typeof md === "string" ? md : JSON.stringify(md, null, 2),
      txt: typeof txt === "string" ? txt : JSON.stringify(txt, null, 2),
      json: typeof json === "string" ? json : JSON.stringify(json, null, 2),
    };
    renderLibraryPreviewBody();
  } catch (err) {
    els.libPrevBody.innerHTML = `<div class="empty-hint">Failed to load preview: ${_escHtml(err.message)}</div>`;
  }
}

els.libraryBtn.addEventListener("click", () => openLibrary().catch(console.error));
els.saveToLibraryBtn.addEventListener("click", async () => {
  if (!state.currentBookId) return;
  const prevLabel = els.saveToLibraryBtn.textContent;
  els.saveToLibraryBtn.disabled = true;
  els.saveToLibraryBtn.textContent = "Saving…";
  try {
    const realOnly = els.realTextOnlyChk.checked ? "true" : "false";
    const saved = await api(`/api/library/save/${state.currentBookId}?real_text_only=${realOnly}`, {
      method: "POST",
    });
    els.saveToLibraryBtn.textContent = "Saved!";
    els.exportPathNote.textContent = `Saved to Library: ${saved.title}`;
    setTimeout(() => {
      els.saveToLibraryBtn.textContent = prevLabel;
      els.saveToLibraryBtn.disabled = !state.books.length;
    }, 1200);
  } catch (err) {
    alert(`Failed to save to Library: ${err.message}`);
    els.saveToLibraryBtn.textContent = prevLabel;
    els.saveToLibraryBtn.disabled = !state.books.length;
  }
});

els.librarySearchInput.addEventListener("input", renderLibraryGrid);
els.libraryAuthorFilter.addEventListener("change", renderLibraryGrid);
els.libraryCoverFilter.addEventListener("change", renderLibraryGrid);
els.librarySourceFilter.addEventListener("change", renderLibraryGrid);
els.librarySortSelect.addEventListener("change", renderLibraryGrid);
els.libraryResetFiltersBtn.addEventListener("click", () => {
  els.librarySearchInput.value = "";
  els.libraryAuthorFilter.value = "all";
  els.libraryCoverFilter.value = "all";
  els.librarySourceFilter.value = "all";
  els.librarySortSelect.value = "newest";
  renderLibraryGrid();
});

els.librarySelectAllBtn.addEventListener("click", () => {
  const rows = _filteredLibraryItems();
  if (_allVisibleSelected()) {
    for (const item of rows) lib.selected.delete(item.id);
  } else {
    for (const item of rows) lib.selected.add(item.id);
  }
  renderLibraryGrid();
});

els.libraryImportBtn.addEventListener("click", async () => {
  if (window.pywebview?.api?.pick_zip_file) {
    const zipPath = await window.pywebview.api.pick_zip_file();
    if (!zipPath) return;
    const prevLabel = els.libraryImportBtn.textContent;
    els.libraryImportBtn.disabled = true;
    els.libraryImportBtn.textContent = "Importing…";
    try {
      const res = await api("/api/library/import-local", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: zipPath }),
      });
      const listRes = await api("/api/library");
      lib.items = listRes.items || [];
      _populateLibraryFilters();
      renderLibraryGrid();
      alert(`Imported ${res.imported || 0} book${res.imported === 1 ? "" : "s"} into Library.`);
    } catch (err) {
      alert(`Import failed: ${err.message}`);
    } finally {
      els.libraryImportBtn.disabled = false;
      els.libraryImportBtn.textContent = prevLabel;
    }
    return;
  }
  els.libraryImportInput.click();
});
els.libraryImportInput.addEventListener("change", async () => {
  const file = els.libraryImportInput.files?.[0];
  els.libraryImportInput.value = "";
  if (!file) return;
  const prevLabel = els.libraryImportBtn.textContent;
  els.libraryImportBtn.disabled = true;
  els.libraryImportBtn.textContent = "Importing…";
  try {
    const fd = new FormData();
    fd.append("file", file, file.name);
    const res = await api("/api/library/import", { method: "POST", body: fd });
    const listRes = await api("/api/library");
    lib.items = listRes.items || [];
    _populateLibraryFilters();
    renderLibraryGrid();
    alert(`Imported ${res.imported || 0} book${res.imported === 1 ? "" : "s"} into Library.`);
  } catch (err) {
    alert(`Import failed: ${err.message}`);
  } finally {
    els.libraryImportBtn.disabled = false;
    els.libraryImportBtn.textContent = prevLabel;
  }
});

els.libraryExportSelectedBtn.addEventListener("click", async () => {
  if (!lib.selected.size) return;
  const ids = [...lib.selected];
  const prevLabel = els.libraryExportSelectedBtn.textContent;
  els.libraryExportSelectedBtn.disabled = true;
  els.libraryExportSelectedBtn.textContent = "Exporting…";
  try {
    if (window.pywebview?.api?.save_library_zip) {
      const result = await window.pywebview.api.save_library_zip(ids);
      if (result?.saved) {
        els.exportPathNote.textContent = `Exported ZIP: ${result.path}`;
        alert(`Exported ${ids.length} book${ids.length === 1 ? "" : "s"} to:\n${result.path}`);
      }
      return;
    }
    const res = await fetch("/api/library/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids, fmt: "txt" }),
    });
    if (!res.ok) throw new Error((await res.text()) || `HTTP ${res.status}`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "library_export.zip";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    alert(`Export failed: ${err.message}`);
  } finally {
    els.libraryExportSelectedBtn.textContent = prevLabel;
    _updateLibExportBtn();
  }
});

els.libraryDeleteSelectedBtn.addEventListener("click", async () => {
  const ids = [...lib.selected];
  if (!ids.length) return;
  if (!confirm(`Delete ${ids.length} selected book${ids.length === 1 ? "" : "s"} from Library?`)) return;
  els.libraryDeleteSelectedBtn.disabled = true;
  try {
    await api("/api/library/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids }),
    });
    const removed = new Set(ids);
    lib.selected.clear();
    lib.items = lib.items.filter((x) => !removed.has(x.id));
    _populateLibraryFilters();
    renderLibraryGrid();
  } catch (err) {
    alert(`Delete failed: ${err.message}`);
    _updateLibExportBtn();
  }
});

document.querySelectorAll(".lib-prev-tab").forEach((t) =>
  t.addEventListener("click", () => {
    if (lib.dirty && !confirm("Discard unsaved text edits?")) return;
    lib.dirty = false;
    lib.previewFmt = t.dataset.fmt;
    renderLibraryPreviewBody();
  })
);
els.libPrevRawChk.addEventListener("change", renderLibraryPreviewBody);
els.libPrevEditChk.addEventListener("change", () => {
  if (!els.libPrevEditChk.checked && lib.dirty && !confirm("Discard unsaved text edits?")) {
    els.libPrevEditChk.checked = true;
    return;
  }
  lib.dirty = false;
  lib.editing = els.libPrevEditChk.checked;
  renderLibraryPreviewBody();
});
els.libPrevSaveTextBtn.addEventListener("click", () => saveLibraryText().catch(console.error));
els.libraryPreviewDialog.addEventListener("cancel", (e) => {
  if (lib.dirty && !confirm("Discard unsaved text edits?")) {
    e.preventDefault();
    return;
  }
  lib.dirty = false;
  lib.editing = false;
});
els.libPrevCopyBtn.addEventListener("click", async () => {
  const ta = els.libPrevBody.querySelector("textarea.lib-editor-textarea");
  const txt = ta ? ta.value : (lib.content[lib.previewFmt] || "");
  await navigator.clipboard.writeText(txt);
  els.libPrevCopyBtn.textContent = "Copied!";
  setTimeout(() => (els.libPrevCopyBtn.textContent = "Copy"), 1200);
});
for (const [btn, fmt] of [
  [els.libPrevExportTxtBtn, "txt"],
  [els.libPrevExportMdBtn, "md"],
  [els.libPrevExportJsonBtn, "json"],
]) {
  btn.addEventListener("click", async () => {
    if (!lib.activeItem) return;
    if (window.pywebview?.api?.save_library_file) {
      try {
        const result = await window.pywebview.api.save_library_file(lib.activeItem.id, fmt);
        if (result?.saved) {
          els.exportPathNote.textContent = `Saved: ${result.path}`;
          alert(`Saved to:\n${result.path}`);
        }
      } catch (err) {
        alert(`Export failed: ${err.message}`);
      }
      return;
    }
    window.location.href = `/api/library/${encodeURIComponent(lib.activeItem.id)}/export?fmt=${fmt}`;
  });
}

els.libSaveMetaBtn.addEventListener("click", async () => {
  if (!lib.activeItem) return;
  const updated = await api(`/api/library/${encodeURIComponent(lib.activeItem.id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: els.libEditTitle.value,
      author: els.libEditAuthor.value,
      source_location: els.libEditSource.value,
    }),
  });
  Object.assign(lib.activeItem, updated);
  const idx = lib.items.findIndex((x) => x.id === updated.id);
  if (idx >= 0) lib.items[idx] = updated;
  const fullTitle = updated.title || updated.filename || "Book preview";
  els.libPrevTitle.textContent = fullTitle;
  els.libPrevTitle.title = fullTitle;
  els.libSaveMetaBtn.textContent = "Saved!";
  _populateLibraryFilters();
  renderLibraryGrid();
  // Reload updated top header line in preview immediately
  try {
    const id = encodeURIComponent(updated.id);
    const [md, txt, json] = await Promise.all([
      api(`/api/library/${id}/preview?fmt=md`),
      api(`/api/library/${id}/preview?fmt=txt`),
      api(`/api/library/${id}/preview?fmt=json`),
    ]);
    lib.content = {
      md: typeof md === "string" ? md : JSON.stringify(md, null, 2),
      txt: typeof txt === "string" ? txt : JSON.stringify(txt, null, 2),
      json: typeof json === "string" ? json : JSON.stringify(json, null, 2),
    };
    renderLibraryPreviewBody();
  } catch (err) {
    console.error("Failed refreshing preview after metadata save:", err);
  }
  setTimeout(() => (els.libSaveMetaBtn.textContent = "Save Details"), 1200);
});

els.libSelectToggleBtn.addEventListener("click", () => {
  if (!lib.activeItem) return;
  if (lib.selected.has(lib.activeItem.id)) lib.selected.delete(lib.activeItem.id);
  else lib.selected.add(lib.activeItem.id);
  renderLibraryGrid();
});

els.libDeleteItemBtn.addEventListener("click", async () => {
  if (!lib.activeItem) return;
  const name = lib.activeItem.title || lib.activeItem.filename;
  if (!confirm(`Remove "${name}" from Library?`)) return;
  await api(`/api/library/${encodeURIComponent(lib.activeItem.id)}`, { method: "DELETE" });
  lib.selected.delete(lib.activeItem.id);
  lib.items = lib.items.filter((x) => x.id !== lib.activeItem.id);
  lib.activeItem = null;
  els.libraryPreviewDialog.close();
  _populateLibraryFilters();
  renderLibraryGrid();
});

// Light-dismiss fallback where <dialog closedby> is unsupported (Safari)
if (!("closedBy" in HTMLDialogElement.prototype)) {
  const outside = (e, d) => {
    const r = d.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  for (const dlg of [els.previewDialog, els.libraryDialog, els.libraryPreviewDialog]) {
    let pressedOutside = false;
    dlg.addEventListener("pointerdown", (e) => { pressedOutside = outside(e, dlg); });
    dlg.addEventListener("pointerup", (e) => {
      if (pressedOutside && outside(e, dlg)) dlg.close();
    });
  }
}

els.showBlocksChk.addEventListener("change", () => {
  state.showBlocks = els.showBlocksChk.checked;
  renderPdfPane();
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.resultTab = tab.dataset.tab;
    renderResultPane();
  });
});

document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    if (!state.currentBookId) return;
    state.currentPage = await api(`/api/books/${state.currentBookId}/pages/${state.currentPageNum}/mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: btn.dataset.mode }),
    });
    await refreshBook();
    renderPdfPane();
    renderResultPane();
    renderPageInspector();
  });
});

document.querySelectorAll(".col-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    if (!state.currentBookId) return;
    await rereadCurrentPage(btn.dataset.col);
  });
});

async function rereadCurrentPage(columnsOverride = null) {
  if (!state.currentBookId) return;
  els.rereadPageBtn.disabled = true;
  els.rereadPageBtn.textContent = "Reading...";
  try {
    state.currentPage = await api(`/api/books/${state.currentBookId}/pages/${state.currentPageNum}/process`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: state.currentPage?.mode === "skip" ? "ocr" : state.currentPage?.mode || "ocr",
        columns: columnsOverride || state.currentPage?.columns || "auto",
      }),
    });
    await refreshBook();
    renderPdfPane();
    renderResultPane();
    renderPageInspector();
    renderBlockInspector();
  } finally {
    els.rereadPageBtn.disabled = false;
    els.rereadPageBtn.textContent = "↻ Re-run OCR";
  }
}

els.rereadPageBtn.addEventListener("click", () => rereadCurrentPage());

els.blockKindSelect.addEventListener("change", async () => {
  if (!state.selectedBlockId) return;
  state.currentPage = await api(
    `/api/books/${state.currentBookId}/pages/${state.currentPageNum}/blocks/${state.selectedBlockId}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind: els.blockKindSelect.value }),
    }
  );
  await refreshBook();
  renderPdfPane();
  renderResultPane();
  renderBlockInspector();
});

els.toggleBlockExcludeBtn.addEventListener("click", async () => {
  const blk = state.currentPage?.blocks?.find((b) => b.id === state.selectedBlockId);
  if (!blk) return;
  state.currentPage = await api(
    `/api/books/${state.currentBookId}/pages/${state.currentPageNum}/blocks/${blk.id}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ excluded: !blk.excluded }),
    }
  );
  await refreshBook();
  renderPdfPane();
  renderResultPane();
  renderBlockInspector();
});

els.removeAllPagesBtn.addEventListener("click", async () => {
  if (!state.selectedBlockId) return;
  state.currentBook = await api(
    `/api/books/${state.currentBookId}/pages/${state.currentPageNum}/blocks/${state.selectedBlockId}/remove-all`,
    { method: "POST" }
  );
  await loadPage(state.currentPageNum);
  await refreshBook();
});

async function moveSelectedBlock(dir) {
  if (!state.selectedBlockId) return;
  state.currentPage = await api(
    `/api/books/${state.currentBookId}/pages/${state.currentPageNum}/blocks/${state.selectedBlockId}/move`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ direction: dir }),
    }
  );
  renderPdfPane();
  renderResultPane();
}

els.moveUpBtn.addEventListener("click", () => moveSelectedBlock("up"));
els.moveDownBtn.addEventListener("click", () => moveSelectedBlock("down"));

els.deleteBlockBtn.addEventListener("click", async () => {
  if (!state.selectedBlockId) return;
  state.currentPage = await api(
    `/api/books/${state.currentBookId}/pages/${state.currentPageNum}/blocks/${state.selectedBlockId}`,
    { method: "DELETE" }
  );
  state.selectedBlockId = null;
  await refreshBook();
  renderPdfPane();
  renderResultPane();
  renderBlockInspector();
});

document.addEventListener("keydown", (e) => {
  if (els.previewDialog.open || els.libraryDialog.open || els.libraryPreviewDialog.open || els.settingsDialog?.open || els.setupDialog?.open) return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
  if (e.altKey && e.key === "ArrowUp") { e.preventDefault(); moveSelectedBlock("up"); }
  if (e.altKey && e.key === "ArrowDown") { e.preventDefault(); moveSelectedBlock("down"); }
  if (e.key === "Delete" && state.selectedBlockId) { e.preventDefault(); els.deleteBlockBtn.click(); }
  if ((e.key === "r" || e.key === "R") && state.currentBookId) { e.preventDefault(); rereadCurrentPage(); }
});

// ---- First-time Desktop Setup ----
let _setupPollTimer = null;

function _renderSetupStatus(data) {
  const sys = data.system || {};
  const gpu = sys.gpu || {};
  const isGpu = sys.mode === "gpu_ready";

  els.setupModeBadge.textContent = isGpu ? "GPU Ready" : "CPU Only (Slow)";
  els.setupModeBadge.className = `badge ${isGpu ? "gpu-ok" : "cpu-warn"}`;

  els.setupSystemGrid.innerHTML = `
    <div class="setup-kv"><span>GPU</span><strong>${_escHtml(gpu.present ? gpu.name : "No NVIDIA GPU detected")}</strong></div>
    <div class="setup-kv"><span>VRAM</span><strong>${gpu.vram_gb ? `${gpu.vram_gb} GB` : "—"}</strong></div>
    <div class="setup-kv"><span>RAM</span><strong>${sys.ram_gb ? `${sys.ram_gb} GB` : "—"}</strong></div>
    <div class="setup-kv"><span>Free Disk</span><strong>${sys.disk_free_gb ? `${sys.disk_free_gb} GB` : "—"}</strong></div>
  `;

  if (Array.isArray(sys.warnings) && sys.warnings.length) {
    els.setupWarnings.hidden = false;
    els.setupWarnings.innerHTML = sys.warnings.map((w) => `⚠️ ${_escHtml(w)}`).join("<br>");
  } else {
    els.setupWarnings.hidden = true;
  }

  const m = data.models || {};
  const modelList = [m.rtdetr_layout, m.ppocr_v5_det, m.burvision_svtr].filter(Boolean);
  els.setupModelsList.innerHTML = modelList
    .map(
      (mod) => `
    <div class="setup-model-row">
      <div><strong>${_escHtml(mod.name || "")}</strong><div class="muted small-note">${_escHtml(mod.hf_repo || "")} (~${mod.size_mb || "?"} MB)</div></div>
      <span class="badge ${mod.ready ? "done" : "pending"}">${mod.ready ? "Downloaded" : "Required"}</span>
    </div>`
    )
    .join("");

  const dl = data.download || {};
  const pct = dl.percent || 0;
  els.setupProgressFill.style.width = `${pct}%`;
  if (dl.status === "downloading") {
    const doneMb = ((dl.downloaded_bytes || 0) / (1024 * 1024)).toFixed(1);
    const totalMb = ((dl.total_bytes || 0) / (1024 * 1024)).toFixed(1);
    const cur = dl.current_file ? `${dl.current_file}` : "models";
    els.setupDlLabel.textContent = `Downloading ${cur}… ${pct}%`;
    els.setupDlStats.textContent = `${doneMb} / ${totalMb} MB • ${dl.speed_mbps || 0} MB/s`;
    els.setupDownloadBtn.disabled = true;
    els.setupDownloadBtn.textContent = "Downloading…";
    els.setupError.hidden = true;
  } else if (dl.status === "error") {
    els.setupDlLabel.textContent = "Download failed";
    els.setupDlStats.textContent = "";
    els.setupError.hidden = false;
    els.setupError.textContent = dl.error || "Unknown download error";
    els.setupDownloadBtn.disabled = false;
    els.setupDownloadBtn.textContent = "Retry Download";
  } else if (dl.status === "done" || data.ready) {
    els.setupDlLabel.textContent = "All 3 required models are ready!";
    els.setupDlStats.textContent = "100%";
    els.setupError.hidden = true;
    els.setupDownloadBtn.disabled = false;
    els.setupDownloadBtn.textContent = "Open Studio";
  } else {
    els.setupDlLabel.textContent = "All 3 models are required before starting (~147 MB)";
    els.setupDlStats.textContent = "First-time setup";
    els.setupError.hidden = true;
    els.setupDownloadBtn.disabled = false;
    els.setupDownloadBtn.textContent = "Download All & Start";
  }

  if (sys.data_root) {
    els.setupDataPath.textContent = `Data folder: ${sys.data_root}`;
  }
}

async function _pollSetupUntilDone() {
  if (_setupPollTimer) clearInterval(_setupPollTimer);
  _setupPollTimer = setInterval(async () => {
    try {
      const st = await api("/api/setup/status");
      _renderSetupStatus(st);
      if (st.ready || st.download?.status === "error") {
        clearInterval(_setupPollTimer);
        _setupPollTimer = null;
        if (st.ready && els.setupDialog.open) {
          setTimeout(() => els.setupDialog.close(), 600);
        }
      }
    } catch (err) {
      console.error("Setup poll failed:", err);
    }
  }, 600);
}

async function checkFirstTimeSetup() {
  if (!els.setupDialog) return;
  try {
    const st = await api("/api/setup/status");
    if (st.ready) return;
    _renderSetupStatus(st);
    els.setupDialog.showModal();
  } catch (err) {
    console.error("Setup status check failed:", err);
  }
}

if (els.setupDialog) {
  els.setupDialog.addEventListener("cancel", (e) => {
    // Mandatory setup: block Escape until all 3 models are ready
    if (els.setupDownloadBtn?.textContent !== "Open Studio") {
      e.preventDefault();
    }
  });
}

if (els.setupDownloadBtn) {
  els.setupDownloadBtn.addEventListener("click", async () => {
    if (els.setupDownloadBtn.textContent === "Open Studio") {
      els.setupDialog.close();
      return;
    }
    const st = await api("/api/setup/download", { method: "POST" });
    _renderSetupStatus(st);
    if (!st.ready) _pollSetupUntilDone();
    else els.setupDialog.close();
  });
}

// ---- Settings Dialog (Device GPU/CPU switch & model downloads) ----
let _settingsPollTimer = null;

function _renderSettings(data) {
  const mode = data.settings?.device_mode || "auto";
  const activeDev = data.active_device || "cpu";
  const isGpu = activeDev.startsWith("gpu");
  const sys = data.system || {};
  const gpu = sys.gpu || {};

  els.settingsDeviceBadge.textContent = `Active: ${activeDev}`;
  els.settingsDeviceBadge.className = `badge ${isGpu ? "gpu-ok" : "cpu-warn"}`;
  if (els.bookMeta && data.model && data.layout_engine) {
    els.bookMeta.textContent = `${data.model} • ${data.layout_engine} (${activeDev})`;
  }

  document.querySelectorAll(".settings-dev-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.device === mode);
  });

  const parts = [
    `GPU: ${gpu.present ? `${gpu.name} (${gpu.vram_gb || "?"} GB VRAM)` : "None detected"}`,
    `RAM: ${sys.ram_gb ? `${sys.ram_gb} GB` : "—"}`,
    `Disk free: ${sys.disk_free_gb ? `${sys.disk_free_gb} GB` : "—"}`,
  ];
  els.settingsHardwareInfo.textContent = parts.join(" • ");

  if (mode === "gpu" && !gpu.present) {
    els.settingsDeviceWarn.hidden = false;
    els.settingsDeviceWarn.textContent = "⚠️ No NVIDIA GPU detected on this PC — OCR will fall back to CPU.";
  } else if (mode === "cpu") {
    els.settingsDeviceWarn.hidden = false;
    els.settingsDeviceWarn.textContent = "Running on CPU mode. Switch to Auto or GPU for faster OCR if you have an NVIDIA GPU.";
  } else {
    els.settingsDeviceWarn.hidden = true;
  }

  const m = data.models || {};
  const rows = [m.rtdetr_layout, m.ppocr_v5_det, m.burvision_svtr].filter(Boolean);

  els.settingsModelsList.innerHTML = "";
  for (const mod of rows) {
    const row = document.createElement("div");
    row.className = "setup-model-row";
    row.innerHTML = `
      <div>
        <strong>${_escHtml(mod.name || "")}</strong>
        <div class="muted small-note">${_escHtml(mod.hf_repo || "")} (~${mod.size_mb || "?"} MB)</div>
      </div>
      <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">
        <span class="badge ${mod.ready ? "done" : "pending"}">${mod.ready ? "Downloaded" : "Missing"}</span>
        ${mod.ready ? `<button type="button" class="btn btn-danger-soft btn-xs settings-del-model-btn">Delete</button>` : ""}
      </div>
    `;
    const delBtn = row.querySelector(".settings-del-model-btn");
    if (delBtn) {
      delBtn.addEventListener("click", async () => {
        if (!confirm(`Delete "${mod.name}" from disk? You will need to re-download it before running OCR.`)) return;
        delBtn.disabled = true;
        try {
          const updated = await api(`/api/models/${encodeURIComponent(mod.key)}`, { method: "DELETE" });
          _renderSettings(updated);
          if (!updated.ready) {
            els.settingsDialog.close();
            const st = await api("/api/setup/status");
            _renderSetupStatus(st);
            if (!els.setupDialog.open) els.setupDialog.showModal();
          }
        } catch (err) {
          alert(`Could not delete model: ${err.message}`);
          delBtn.disabled = false;
        }
      });
    }
    els.settingsModelsList.appendChild(row);
  }

  const anyMissing = rows.some((r) => !r.ready);
  const dl = data.download || {};
  if (dl.status === "downloading") {
    els.settingsDlWrap.hidden = false;
    const pct = dl.percent || 0;
    const doneMb = ((dl.downloaded_bytes || 0) / (1024 * 1024)).toFixed(1);
    const totalMb = ((dl.total_bytes || 0) / (1024 * 1024)).toFixed(1);
    els.settingsDlLabel.textContent = `Downloading ${dl.current_file || "models"}… ${pct}%`;
    els.settingsDlStats.textContent = `${doneMb} / ${totalMb} MB • ${dl.speed_mbps || 0} MB/s`;
    els.settingsProgressFill.style.width = `${pct}%`;
    els.settingsDownloadBtn.disabled = true;
    els.settingsDownloadBtn.textContent = "Downloading…";
  } else {
    els.settingsDlWrap.hidden = true;
    els.settingsDownloadBtn.disabled = !anyMissing;
    els.settingsDownloadBtn.textContent = anyMissing ? "Download Missing Models" : "All Models Downloaded ✓";
  }

  els.settingsDataPath.textContent = data.data_root ? `Data folder: ${data.data_root}` : "";
}

async function openSettings() {
  if (!els.settingsDialog) return;
  els.settingsDialog.showModal();
  const data = await api("/api/settings");
  _renderSettings(data);
}

if (els.settingsBtn) {
  els.settingsBtn.addEventListener("click", () => openSettings().catch(console.error));
}
document.querySelectorAll(".settings-dev-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const data = await api("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ device_mode: btn.dataset.device }),
    });
    _renderSettings(data);
  });
});
if (els.settingsDownloadBtn) {
  els.settingsDownloadBtn.addEventListener("click", async () => {
    await api("/api/setup/download", { method: "POST" });
    const data = await api("/api/settings");
    _renderSettings(data);
    _pollSettingsDownload();
  });
}

let _outdatedModelKeys = [];

function _pollSettingsDownload() {
  if (_settingsPollTimer) clearInterval(_settingsPollTimer);
  _settingsPollTimer = setInterval(async () => {
    try {
      const cur = await api("/api/settings");
      _renderSettings(cur);
      if (cur.download?.status !== "downloading") {
        clearInterval(_settingsPollTimer);
        _settingsPollTimer = null;
      }
    } catch (err) {
      console.error(err);
    }
  }, 600);
}

if (els.settingsCheckUpdatesBtn) {
  els.settingsCheckUpdatesBtn.addEventListener("click", async () => {
    const prev = els.settingsCheckUpdatesBtn.textContent;
    els.settingsCheckUpdatesBtn.disabled = true;
    els.settingsCheckUpdatesBtn.textContent = "Checking…";
    els.settingsUpdateInfo.textContent = "Checking GitHub & Hugging Face…";
    els.settingsUpdateModelsBtn.hidden = true;
    els.settingsAppReleaseLink.hidden = true;
    try {
      const res = await api("/api/updates/check");
      const lines = [];
      const app = res.app || {};
      if (app.update_available) {
        lines.push(`🆕 App update available: v${_escHtml(app.current_version)} → v${_escHtml(app.latest_version)}`);
        els.settingsAppReleaseLink.href = app.release_url || "#";
        els.settingsAppReleaseLink.hidden = false;
      } else if (app.status === "up_to_date") {
        lines.push(`✅ App is up to date (v${_escHtml(app.current_version)})`);
      } else {
        lines.push(`ℹ️ App v${_escHtml(app.current_version)} — GitHub release check unavailable (repo may be private or no release yet)`);
      }

      _outdatedModelKeys = [];
      for (const m of Object.values(res.models || {})) {
        const label = m.key === "rtdetr_layout" ? "RT-DETR Layout" : "BurVision-SVTR";
        if (m.update_available) {
          _outdatedModelKeys.push(m.key);
          lines.push(`🔄 ${label}: update available (${_escHtml(m.remote_sha || "new")} • ${_escHtml(m.last_modified || "")})`);
        } else if (m.status === "up_to_date") {
          lines.push(`✅ ${label}: up to date (${_escHtml(m.local_sha || "latest")})`);
        } else {
          lines.push(`⚠️ ${label}: could not reach Hugging Face`);
        }
      }
      els.settingsUpdateInfo.innerHTML = lines.join("<br>");
      els.settingsUpdateModelsBtn.hidden = _outdatedModelKeys.length === 0;
    } catch (err) {
      els.settingsUpdateInfo.textContent = `Update check failed: ${err.message}`;
    } finally {
      els.settingsCheckUpdatesBtn.disabled = false;
      els.settingsCheckUpdatesBtn.textContent = prev;
    }
  });
}

if (els.settingsUpdateModelsBtn) {
  els.settingsUpdateModelsBtn.addEventListener("click", async () => {
    const keys = _outdatedModelKeys.length ? _outdatedModelKeys : ["rtdetr_layout", "burvision_svtr"];
    els.settingsUpdateModelsBtn.hidden = true;
    await api("/api/updates/models", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model_keys: keys }),
    });
    const data = await api("/api/settings");
    _renderSettings(data);
    _pollSettingsDownload();
  });
}

// ---- Custom frameless desktop window controls (pywebview) ----
function initWindowControls() {
  if (!els.winControls) return;
  const attach = () => {
    if (!window.pywebview?.api?.window_close) return false;
    els.winControls.hidden = false;
    return true;
  };
  if (!attach()) {
    window.addEventListener("pywebviewready", attach, { once: true });
    // Retry briefly in case pywebview injects api right after DOMContentLoaded
    setTimeout(attach, 250);
  }
  const toggleMax = async () => {
    const res = await window.pywebview?.api?.window_toggle_maximize?.();
    if (els.winMaxBtn && res) {
      els.winMaxBtn.innerHTML = res.maximized ? "&#10064;" : "&#9633;";
      els.winMaxBtn.title = res.maximized ? "Restore" : "Maximize";
    }
  };
  els.winMinBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    window.pywebview?.api?.window_minimize?.();
  });
  els.winMaxBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    toggleMax().catch(console.error);
  });
  els.winCloseBtn?.addEventListener("click", (e) => {
    e.stopPropagation();
    window.pywebview?.api?.window_close?.();
  });
  // Double-click titlebar empty area to toggle Restore / Maximize
  document.getElementById("windowTitlebar")?.addEventListener("dblclick", (e) => {
    if (e.target.closest("button, input, select, label, a")) return;
    if (window.pywebview?.api?.window_toggle_maximize) {
      toggleMax().catch(console.error);
    }
  });
}

// Initial load
(async () => {
  try {
    initWindowControls();
    await checkFirstTimeSetup();
    const info = await api("/api/info");
    if (info.block_kinds?.length) state.blockKinds = info.block_kinds;
    if (els.bookMeta && info.model && info.layout_engine) {
      els.bookMeta.textContent = `${info.model} • ${info.layout_engine} (${info.device})`;
    }
    renderKindToggles();
    await pollStatus();
    if (state.currentBookId && !state.currentPage) {
      await loadPage(1);
    }
  } catch (err) {
    console.error(err);
  }
})();
