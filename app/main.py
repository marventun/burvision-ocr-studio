"""FastAPI server for PaddleOCR Clean-Text Book & Full-Auto Batch Studio."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .layout_engine import BLOCK_KINDS
from .library_store import LibraryStore
from .ocr_engine import BookOCREngine
from .paths import DATA_ROOT, STATIC_DIR
from .project_store import ProjectStore
from .settings_store import SettingsStore
from .setup_manager import SetupManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(title="BurVision OCR Studio", version="0.1")
settings_store = SettingsStore()
setup_manager = SetupManager()
ocr_engine = BookOCREngine(
    device_mode=settings_store.device_mode,
    det_model=settings_store.det_model,
)
library_store = LibraryStore()
store = ProjectStore(ocr_engine, library_store=library_store)


class ProcessPageRequest(BaseModel):
    mode: Literal["ocr", "skip"] | None = None
    columns: Literal["auto", "1", "2", "3"] | None = None


class UpdateBlockRequest(BaseModel):
    text: str | None = None
    kind: str | None = None
    excluded: bool | None = None


class MoveBlockRequest(BaseModel):
    direction: Literal["up", "down"]


class ExcludedKindsRequest(BaseModel):
    kinds: list[str]


class StartAutoRequest(BaseModel):
    book_ids: list[str] | None = None
    auto_export: bool = True


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/info")
def info() -> dict[str, Any]:
    return {
        "model": ocr_engine.model_name,
        "layout_engine": ocr_engine.layout_engine_name,
        "device": ocr_engine.device,
        "device_mode": settings_store.device_mode,
        "block_kinds": list(BLOCK_KINDS),
        "data_root": str(DATA_ROOT),
    }


class SettingsUpdateReq(BaseModel):
    device_mode: Literal["auto", "gpu", "cpu"] | None = None


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    st = setup_manager.status(refresh_system=True)
    return {
        "settings": settings_store.get(),
        "active_device": ocr_engine.device,
        "model": ocr_engine.model_name,
        "layout_engine": ocr_engine.layout_engine_name,
        "data_root": str(DATA_ROOT),
        "system": st["system"],
        "models": st["models"],
        "download": st["download"],
        "ready": st["ready"],
    }


@app.post("/api/settings")
def update_settings(req: SettingsUpdateReq) -> dict[str, Any]:
    updated = settings_store.update(device_mode=req.device_mode)
    if req.device_mode is not None:
        ocr_engine.set_device_mode(req.device_mode)
    st = setup_manager.status(refresh_system=False)
    return {
        "settings": updated,
        "active_device": ocr_engine.device,
        "model": ocr_engine.model_name,
        "layout_engine": ocr_engine.layout_engine_name,
        "data_root": str(DATA_ROOT),
        "system": st["system"],
        "models": st["models"],
        "download": st["download"],
        "ready": st["ready"],
    }


@app.get("/api/setup/status")
def setup_status(refresh: bool = False) -> dict[str, Any]:
    return setup_manager.status(refresh_system=refresh)


@app.post("/api/setup/download")
def setup_download() -> dict[str, Any]:
    return setup_manager.start_download()


@app.get("/api/updates/check")
def check_updates() -> dict[str, Any]:
    return setup_manager.check_updates()


class UpdateModelsReq(BaseModel):
    model_keys: list[str] | None = None


@app.post("/api/updates/models")
def update_models(req: UpdateModelsReq) -> dict[str, Any]:
    keys = req.model_keys or ["rtdetr_layout", "burvision_svtr"]
    for k in keys:
        ocr_engine.unload_model(k)
    return setup_manager.start_update(keys)


@app.delete("/api/models/{model_key}")
def delete_model(model_key: str) -> dict[str, Any]:
    ocr_engine.unload_model(model_key)
    try:
        st = setup_manager.delete_model(model_key)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "settings": settings_store.get(),
        "active_device": ocr_engine.device,
        "model": ocr_engine.model_name,
        "layout_engine": ocr_engine.layout_engine_name,
        "data_root": str(DATA_ROOT),
        "system": st["system"],
        "models": st["models"],
        "download": st["download"],
        "ready": st["ready"],
    }


class AddLocalBooksReq(BaseModel):
    paths: list[str]
    dpi: int = 160


@app.post("/api/books/add-local")
def add_local_books(req: AddLocalBooksReq) -> dict[str, Any]:
    added: list[dict[str, Any]] = []
    errors: list[str] = []
    dpi = max(100, min(300, int(req.dpi or 160)))
    for raw_path in req.paths:
        p = Path(raw_path)
        if not p.is_file() or p.suffix.lower() != ".pdf":
            errors.append(f"Not a valid PDF file: {raw_path}")
            continue
        try:
            data = p.read_bytes()
            book = store.add_pdf(p.name, data, dpi=dpi, source_location=str(p.resolve()))
            added.append(book.summary())
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{p.name}: {exc}")
    if not added and errors:
        raise HTTPException(status_code=400, detail="\n".join(errors[:5]))
    return {"added": added, "errors": errors, "batch": store.batch_status()}


@app.post("/api/books/upload")
async def upload_books(
    files: list[UploadFile] = File(...),
    source_paths: list[str] = Form(default=[]),
    dpi: int = Query(default=160, ge=100, le=300),
) -> dict[str, Any]:
    added: list[dict[str, Any]] = []
    for idx, f in enumerate(files):
        if not f.filename or not f.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Only PDF files are supported: {f.filename}")
        data = await f.read()
        src_loc = source_paths[idx] if idx < len(source_paths) and source_paths[idx] else f.filename
        book = store.add_pdf(f.filename, data, dpi=dpi, source_location=src_loc)
        added.append(book.summary())
    return {"added": added, "batch": store.batch_status()}


@app.get("/api/batch/status")
def batch_status() -> dict[str, Any]:
    return store.batch_status()


@app.post("/api/batch/start")
def batch_start(req: StartAutoRequest) -> dict[str, Any]:
    if not setup_manager.status()["ready"]:
        raise HTTPException(
            status_code=400,
            detail="Required models are missing. Please download all 3 models first.",
        )
    return store.start_full_auto(
        book_ids=req.book_ids,
        auto_export=req.auto_export,
    )


@app.post("/api/batch/pause")
def batch_pause() -> dict[str, Any]:
    return store.pause_auto()


@app.post("/api/batch/resume")
def batch_resume() -> dict[str, Any]:
    return store.resume_auto()


@app.get("/api/books/metadata")
def list_books_metadata(real_text_only: bool = True) -> list[dict[str, Any]]:
    return store.all_books_metadata(real_text_only=real_text_only)


@app.get("/api/books/{book_id}")
def get_book(book_id: str) -> dict[str, Any]:
    try:
        book = store.get_book(book_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        **book.summary(),
        "pages": [
            book.pages[p].summary(book.excluded_kinds)
            for p in range(1, book.total_pages + 1)
        ],
    }


@app.delete("/api/books/{book_id}")
def delete_book(book_id: str) -> dict[str, Any]:
    try:
        return store.remove_book(book_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/books/{book_id}/pages/{page_number}/image")
def get_page_image(book_id: str, page_number: int) -> Response:
    try:
        jpeg = store.get_page_image_jpeg(book_id, page_number)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=jpeg,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/api/books/{book_id}/pages/{page_number}")
def get_page(book_id: str, page_number: int) -> dict[str, Any]:
    try:
        return store.get_page_detail(book_id, page_number)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class PageModeRequest(BaseModel):
    mode: Literal["ocr", "skip"]


@app.post("/api/books/{book_id}/pages/{page_number}/mode")
def set_page_mode(book_id: str, page_number: int, req: PageModeRequest) -> dict[str, Any]:
    try:
        return store.set_page_mode(book_id, page_number, req.mode)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/books/{book_id}/pages/{page_number}/process")
def process_page(book_id: str, page_number: int, req: ProcessPageRequest) -> dict[str, Any]:
    if req.mode != "skip" and not setup_manager.status()["ready"]:
        raise HTTPException(
            status_code=400,
            detail="Required models are missing. Please download all 3 models first.",
        )
    try:
        store.process_page(
            book_id,
            page_number,
            mode=req.mode,
            columns=req.columns,
        )
        return store.get_page_detail(book_id, page_number)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.patch("/api/books/{book_id}/pages/{page_number}/blocks/{block_id}")
def update_block(book_id: str, page_number: int, block_id: str, req: UpdateBlockRequest) -> dict[str, Any]:
    try:
        return store.update_block(
            book_id,
            page_number,
            block_id,
            text=req.text,
            kind=req.kind,
            excluded=req.excluded,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/books/{book_id}/pages/{page_number}/blocks/{block_id}/move")
def move_block(book_id: str, page_number: int, block_id: str, req: MoveBlockRequest) -> dict[str, Any]:
    try:
        return store.move_block(book_id, page_number, block_id, req.direction)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/books/{book_id}/pages/{page_number}/blocks/{block_id}")
def delete_block(book_id: str, page_number: int, block_id: str) -> dict[str, Any]:
    try:
        return store.delete_block(book_id, page_number, block_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.put("/api/books/{book_id}/excluded-kinds")
def set_excluded_kinds(book_id: str, req: ExcludedKindsRequest) -> dict[str, Any]:
    try:
        return store.set_excluded_kinds(book_id, req.kinds)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/books/{book_id}/pages/{page_number}/blocks/{block_id}/remove-all")
def remove_all_pages(book_id: str, page_number: int, block_id: str) -> dict[str, Any]:
    try:
        return store.add_global_rule_from_block(book_id, page_number, block_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.delete("/api/books/{book_id}/global-rules/{rule_id}")
def delete_global_rule(book_id: str, rule_id: str) -> dict[str, Any]:
    try:
        return store.remove_global_rule(book_id, rule_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class BookMetadataReq(BaseModel):
    title: str | None = None
    author: str | None = None


@app.patch("/api/books/{book_id}/metadata")
def update_book_metadata(book_id: str, req: BookMetadataReq) -> dict[str, Any]:
    try:
        return store.set_book_metadata(book_id, title=req.title, author=req.author)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/batch/export")
def export_all(
    fmt: Literal["txt", "md", "json"] = "txt",
    real_text_only: bool = True,
) -> Response:
    zip_bytes = store.export_all_zip(fmt=fmt, real_text_only=real_text_only)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="clean_texts.zip"'},
    )


@app.get("/api/books/{book_id}/export")
def export_book(
    book_id: str,
    fmt: Literal["txt", "md", "json", "meta"] = "txt",
    real_text_only: bool = True,
) -> Response:
    try:
        out_name, content = store.export_book(book_id, fmt=fmt, real_text_only=real_text_only)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    media = "application/json" if fmt in ("json", "meta") else "text/plain; charset=utf-8"
    ext = out_name.rsplit(".", 1)[-1] if "." in out_name else fmt
    ascii_fallback = f"export_clean.{ext}"
    utf8_name = quote(out_name, safe="")
    return Response(
        content=content.encode("utf-8"),
        media_type=media,
        headers={
            "Content-Disposition": f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{utf8_name}"
        },
    )


class LibraryUpdateReq(BaseModel):
    title: str | None = None
    author: str | None = None
    source_location: str | None = None


class LibraryExportReq(BaseModel):
    ids: list[str]
    fmt: Literal["txt", "md", "json"] = "txt"


class LibraryContentReq(BaseModel):
    fmt: Literal["txt", "md", "json"] = "txt"
    content: str


class LibraryDeleteReq(BaseModel):
    ids: list[str]


@app.get("/api/library")
def list_library(sync: bool = True) -> dict[str, Any]:
    items = library_store.list_items(sync=sync)
    return {"items": items, "count": len(items)}


@app.post("/api/library/save/{book_id}")
def save_book_to_library(book_id: str, real_text_only: bool = True) -> dict[str, Any]:
    try:
        return store.save_book_to_library(book_id, real_text_only=real_text_only)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/library/{item_id}/cover")
def get_library_cover(item_id: str) -> Response:
    try:
        data = library_store.get_cover_bytes(item_id)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/api/library/{item_id}/preview")
def preview_library_item(
    item_id: str,
    fmt: Literal["txt", "md", "json", "meta"] = "txt",
) -> Response:
    try:
        _, content = library_store.get_content(item_id, fmt=fmt)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    media = "application/json" if fmt in ("json", "meta") else "text/plain; charset=utf-8"
    return Response(content=content.encode("utf-8"), media_type=media)


@app.patch("/api/library/{item_id}")
def update_library_item(item_id: str, req: LibraryUpdateReq) -> dict[str, Any]:
    try:
        return library_store.update_item(
            item_id,
            title=req.title,
            author=req.author,
            source_location=req.source_location,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.put("/api/library/{item_id}/content")
def save_library_item_content(item_id: str, req: LibraryContentReq) -> dict[str, Any]:
    try:
        return library_store.save_content(item_id, req.fmt, req.content)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/library/{item_id}")
def delete_library_item(item_id: str) -> dict[str, Any]:
    try:
        return library_store.delete_item(item_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/library/delete")
def delete_library_items(req: LibraryDeleteReq) -> dict[str, Any]:
    if not req.ids:
        raise HTTPException(status_code=400, detail="No books selected for deletion.")
    return library_store.delete_items(req.ids)


@app.post("/api/library/export")
def export_library_selected(req: LibraryExportReq) -> Response:
    if not req.ids:
        raise HTTPException(status_code=400, detail="No books selected for export.")
    zip_bytes = library_store.export_zip(req.ids, fmt=req.fmt)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="library_export.zip"'},
    )


class ImportLocalZipReq(BaseModel):
    path: str


@app.post("/api/library/import-local")
def import_library_local_zip(req: ImportLocalZipReq) -> dict[str, Any]:
    p = Path(req.path)
    if not p.is_file() or p.suffix.lower() != ".zip":
        raise HTTPException(status_code=400, detail="Please select a valid .zip file.")
    try:
        return library_store.import_zip(p.read_bytes())
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Failed to import ZIP: {exc}") from exc


@app.post("/api/library/import")
async def import_library_zip(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please select a .zip file.")
    data = await file.read()
    try:
        return library_store.import_zip(data)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Failed to import ZIP: {exc}") from exc


@app.get("/api/library/{item_id}/export")
def export_library_item(
    item_id: str,
    fmt: Literal["txt", "md", "json", "meta"] = "txt",
) -> Response:
    try:
        out_name, content = library_store.get_content(item_id, fmt=fmt)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    media = "application/json" if fmt in ("json", "meta") else "text/plain; charset=utf-8"
    ext = out_name.rsplit(".", 1)[-1] if "." in out_name else fmt
    ascii_fallback = f"library_export.{ext}"
    utf8_name = quote(out_name, safe="")
    return Response(
        content=content.encode("utf-8"),
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_name}'
        },
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
