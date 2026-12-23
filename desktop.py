"""Desktop launcher for BurVision OCR Studio (FastAPI + pywebview)."""
from __future__ import annotations

import ctypes
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path


def _get_dpi_scale() -> float:
    if os.name == "nt":
        try:
            dpi = ctypes.windll.user32.GetDpiForSystem()
            if dpi and dpi > 0:
                return float(dpi) / 96.0
        except Exception:  # noqa: BLE001
            pass
    return 1.0


def _get_logical_work_area() -> tuple[int, int, int, int]:
    """Return primary monitor working area in LOGICAL pixels (excluding Windows taskbar).

    pywebview's WinForms backend multiplies x/y/width/height by DPI scale, so passing
    logical pixels aligns the frameless window pixel-perfectly above the taskbar at any DPI.
    """
    if os.name == "nt":
        try:
            # Make sure we read physical pixels consistently, then divide by DPI scale
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:  # noqa: BLE001
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:  # noqa: BLE001
                    pass

            class _RECT(ctypes.Structure):
                _fields_ = [
                    ("left", ctypes.c_long),
                    ("top", ctypes.c_long),
                    ("right", ctypes.c_long),
                    ("bottom", ctypes.c_long),
                ]

            rect = _RECT()
            SPI_GETWORKAREA = 0x0030
            if ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
                scale = _get_dpi_scale()
                lx = int(round(rect.left / scale))
                ly = int(round(rect.top / scale))
                lw = max(960, int(round((rect.right - rect.left) / scale)))
                lh = max(620, int(round((rect.bottom - rect.top) / scale)))
                return lx, ly, lw, lh
        except Exception:  # noqa: BLE001
            pass
    return 0, 0, 1440, 860


def _ensure_std_streams() -> None:
    """PyInstaller console=False leaves stdout/stderr as None, breaking uvicorn logging."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


_ensure_std_streams()


def _configure_frozen_runtime() -> None:
    """Block broken namespace imports of excluded packages (e.g. torch) and expose CUDA DLLs."""
    if not getattr(sys, "frozen", False):
        return
    for _mod in ("torch", "torchvision", "torchaudio"):
        sys.modules[_mod] = None  # type: ignore[assignment]
    if os.name == "nt":
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        added: list[str] = []
        for rel in ("nvidia/cudnn/bin", "nvidia/cu13/bin/x86_64", "paddle/libs", "."):
            d = meipass / rel
            if d.is_dir():
                try:
                    os.add_dll_directory(str(d))
                    added.append(str(d))
                except OSError:
                    pass
        if added:
            os.environ["PATH"] = os.pathsep.join(added) + os.pathsep + os.environ.get("PATH", "")


_configure_frozen_runtime()

import uvicorn

from app.main import app, library_store
from app.paths import APP_ROOT


class DesktopAPI:
    """Native Windows file/folder dialog bridge exposed to JS via window.pywebview.api."""

    def __init__(self, work_area: tuple[int, int, int, int]) -> None:
        self._window = None
        self._work_area = work_area  # (x, y, w, h)
        self._is_maximized = True

    def bind(self, window) -> None:
        self._window = window

    def window_minimize(self) -> dict:
        if self._window is not None:
            self._window.minimize()
        return {"ok": True}

    def window_toggle_maximize(self) -> dict:
        if self._window is None:
            return {"maximized": self._is_maximized}
        wx, wy, ww, wh = _get_logical_work_area()
        self._work_area = (wx, wy, ww, wh)
        if self._is_maximized:
            # Compact centered window with safe minimum bounds to protect UX
            nw = max(960, min(1180, int(ww * 0.78)))
            nh = max(620, min(740, int(wh * 0.82)))
            nx = wx + max(0, (ww - nw) // 2)
            ny = wy + max(0, (wh - nh) // 2)
            self._window.resize(nw, nh)
            self._window.move(nx, ny)
            self._is_maximized = False
        else:
            self._window.move(wx, wy)
            self._window.resize(ww, wh)
            self._is_maximized = True
        return {"maximized": self._is_maximized}

    def window_close(self) -> dict:
        if self._window is not None:
            self._window.destroy()
        return {"ok": True}

    def pick_pdf_files(self) -> list[str]:
        if self._window is None:
            return []
        import webview

        dlg_type = getattr(getattr(webview, "FileDialog", None), "OPEN", webview.OPEN_DIALOG)
        res = self._window.create_file_dialog(
            dlg_type,
            allow_multiple=True,
            file_types=("PDF Files (*.pdf)", "All files (*.*)"),
        )
        if not res:
            return []
        return [str(p) for p in res if str(p).lower().endswith(".pdf")]

    def pick_pdf_folder(self) -> list[str] | None:
        if self._window is None:
            return None
        import webview

        dlg_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", webview.FOLDER_DIALOG)
        res = self._window.create_file_dialog(dlg_type)
        if not res:
            return None
        folder = Path(res[0] if isinstance(res, (list, tuple)) else str(res))
        if not folder.is_dir():
            return []
        pdfs = sorted(
            (p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"),
            key=lambda p: str(p).lower(),
        )
        return [str(p) for p in pdfs]

    def pick_zip_file(self) -> str:
        if self._window is None:
            return ""
        import webview

        dlg_type = getattr(getattr(webview, "FileDialog", None), "OPEN", webview.OPEN_DIALOG)
        res = self._window.create_file_dialog(
            dlg_type,
            allow_multiple=False,
            file_types=("ZIP Archives (*.zip)", "All files (*.*)"),
        )
        if not res:
            return ""
        return str(res[0] if isinstance(res, (list, tuple)) else res)

    def save_library_zip(self, item_ids: list[str]) -> dict:
        if self._window is None or not item_ids:
            return {"saved": False, "cancelled": True}
        import webview

        dlg_type = getattr(getattr(webview, "FileDialog", None), "SAVE", webview.SAVE_DIALOG)
        res = self._window.create_file_dialog(
            dlg_type,
            save_filename="library_export.zip",
            file_types=("ZIP Archives (*.zip)", "All files (*.*)"),
        )
        if not res:
            return {"saved": False, "cancelled": True}
        out_path = Path(res[0] if isinstance(res, (list, tuple)) else str(res))
        if out_path.suffix.lower() != ".zip":
            out_path = out_path.with_suffix(".zip")
        zip_bytes = library_store.export_zip(list(item_ids), fmt="txt")
        out_path.write_bytes(zip_bytes)
        return {"saved": True, "path": str(out_path), "bytes": len(zip_bytes)}

    def save_library_file(self, item_id: str, fmt: str = "txt") -> dict:
        if self._window is None or not item_id:
            return {"saved": False, "cancelled": True}
        import webview

        out_name, content = library_store.get_content(item_id, fmt=fmt)
        ext = out_name.rsplit(".", 1)[-1] if "." in out_name else fmt
        dlg_type = getattr(getattr(webview, "FileDialog", None), "SAVE", webview.SAVE_DIALOG)
        res = self._window.create_file_dialog(
            dlg_type,
            save_filename=out_name,
            file_types=(f"{ext.upper()} Files (*.{ext})", "All files (*.*)"),
        )
        if not res:
            return {"saved": False, "cancelled": True}
        out_path = Path(res[0] if isinstance(res, (list, tuple)) else str(res))
        out_path.write_text(content, encoding="utf-8")
        return {"saved": True, "path": str(out_path)}


def _find_port(preferred: int = 7865) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_server(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/info", timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    return False


def _run_smoke_test(pdf_path: str, log_path: str) -> int:
    """Headless self-test inside the frozen .exe (tests both auto/GPU and CPU OCR)."""
    import json
    import traceback
    import fitz
    from PIL import Image
    from app.ocr_engine import BookOCREngine

    out: dict = {"pdf": pdf_path, "results": {}, "ok": False}
    try:
        doc = fitz.open(pdf_path)
        page_idx = 1 if len(doc) > 1 else 0
        pix = doc[page_idx].get_pixmap(dpi=150)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()

        eng = BookOCREngine(device_mode="auto")
        for mode in ("auto", "cpu"):
            eng.set_device_mode(mode)
            t0 = time.perf_counter()
            blocks = eng.process_page_image(img, page_number=page_idx + 1)
            dt = round(time.perf_counter() - t0, 3)
            non_empty = [b for b in blocks if (b.get("text") or "").strip()]
            out["results"][mode] = {
                "device": eng.device,
                "blocks": len(blocks),
                "non_empty": len(non_empty),
                "elapsed_sec": dt,
                "sample": (non_empty[0]["text"][:80] if non_empty else ""),
            }
        out["ok"] = all(r["non_empty"] > 0 for r in out["results"].values())
    except Exception:  # noqa: BLE001
        out["error"] = traceback.format_exc()
    Path(log_path).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if out["ok"] else 1


def main() -> None:
    if len(sys.argv) >= 4 and sys.argv[1] == "--smoke-test":
        raise SystemExit(_run_smoke_test(sys.argv[2], sys.argv[3]))

    port = _find_port(7865)
    url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
        log_config=None,
        use_colors=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True, name="burvision-ocr-server")
    thread.start()

    _wait_for_server(url)

    try:
        import webview

        if os.name == "nt":
            try:
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BurVision.OCRStudio.0.1")
            except Exception:  # noqa: BLE001
                pass

        icon_path = APP_ROOT / "assets" / "icon.ico"
        wx, wy, ww, wh = _get_logical_work_area()
        bridge = DesktopAPI((wx, wy, ww, wh))
        win = webview.create_window(
            title="BurVision OCR Studio v0.1",
            url=url,
            x=wx,
            y=wy,
            width=ww,
            height=wh,
            min_size=(960, 620),
            frameless=True,
            easy_drag=False,
            js_api=bridge,
        )
        bridge.bind(win)
        webview.start(icon=str(icon_path) if icon_path.is_file() else None)
    except ImportError:
        webbrowser.open(url)
        try:
            while thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
