"""First-time setup manager: downloads BurVision-SVTR-v0.1 + RT-DETR v0.1 from Hugging Face."""
from __future__ import annotations

import json
import logging
import shutil
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import (
    RTDETR_MODEL_DIR,
    RTDETR_ONNX_PATH,
    SETUP_MARKER_PATH,
    SVTR_CHARSET_PATH,
    SVTR_MODEL_DIR,
    SVTR_ONNX_PATH,
)
from .system_check import get_system_report

logger = logging.getLogger(__name__)

APP_VERSION = "0.1"
GITHUB_REPO = "marventun/burvision-ocr-studio"
HF_SVTR_REPO = "htoomyattun/BurVision-SVTR-v0.1"
HF_RTDETR_REPO = "htoomyattun/BurVision-BookLayout-RTDETR-v0.1"
PPOCR_DET_DIR = Path.home() / ".paddlex" / "official_models" / "PP-OCRv5_mobile_det"


def _parse_ver(v: str) -> tuple[int, ...]:
    nums = []
    for part in str(v or "").lstrip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        nums.append(int(digits) if digits else 0)
    return tuple(nums) or (0,)


def _fetch_hf_repo_meta(repo: str) -> dict[str, Any]:
    url = f"https://huggingface.co/api/models/{repo}"
    req = urllib.request.Request(url, headers={"User-Agent": f"BurVisionOCRStudio/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return {
        "sha": str(data.get("sha") or ""),
        "last_modified": str(data.get("lastModified") or ""),
    }


def _fetch_github_latest_release(repo: str) -> dict[str, Any]:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"BurVisionOCRStudio/{APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return {
        "tag": str(data.get("tag_name") or ""),
        "name": str(data.get("name") or ""),
        "url": str(data.get("html_url") or ""),
        "published_at": str(data.get("published_at") or ""),
    }

DOWNLOAD_TASKS: list[dict[str, Any]] = [
    {
        "key": "svtr_charset",
        "label": "BurVision-SVTR-v0.1 charset.json",
        "url": f"https://huggingface.co/{HF_SVTR_REPO}/resolve/main/charset.json",
        "dest": SVTR_CHARSET_PATH,
        "min_bytes": 500,
        "approx_bytes": 2_000,
    },
    {
        "key": "svtr_onnx",
        "label": "BurVision-SVTR-v0.1 (burvision_svtr_fp32.onnx)",
        "url": f"https://huggingface.co/{HF_SVTR_REPO}/resolve/main/burvision_svtr_fp32.onnx",
        "dest": SVTR_ONNX_PATH,
        "min_bytes": 14_000_000,
        "approx_bytes": 16_038_562,
    },
    {
        "key": "rtdetr_onnx",
        "label": "BurVision-BookLayout-RTDETR-v0.1 (best.onnx)",
        "url": f"https://huggingface.co/{HF_RTDETR_REPO}/resolve/main/best.onnx",
        "dest": RTDETR_ONNX_PATH,
        "min_bytes": 100_000_000,
        "approx_bytes": 131_836_000,
    },
]

TOTAL_APPROX_BYTES = sum(t["approx_bytes"] for t in DOWNLOAD_TASKS)


class SetupManager:
    """Checks and downloads both BurVision Hugging Face ONNX models on first launch."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._skipped = False
        self._cached_system: dict[str, Any] | None = None
        self._state: dict[str, Any] = {
            "status": "idle",  # idle | downloading | done | error
            "current_file": "",
            "downloaded_bytes": 0,
            "total_bytes": TOTAL_APPROX_BYTES,
            "percent": 0.0,
            "speed_mbps": 0.0,
            "error": None,
        }

    def _svtr_ready(self) -> bool:
        return (
            SVTR_ONNX_PATH.is_file()
            and SVTR_ONNX_PATH.stat().st_size >= 14_000_000
            and SVTR_CHARSET_PATH.is_file()
            and SVTR_CHARSET_PATH.stat().st_size >= 500
        )

    def _rtdetr_ready(self) -> bool:
        return RTDETR_ONNX_PATH.is_file() and RTDETR_ONNX_PATH.stat().st_size >= 100_000_000

    def _ppocr_det_size_bytes(self) -> int:
        if not PPOCR_DET_DIR.is_dir():
            return 0
        return sum(p.stat().st_size for p in PPOCR_DET_DIR.rglob("*") if p.is_file())

    def _ppocr_det_ready(self) -> bool:
        return self._ppocr_det_size_bytes() >= 1_000_000

    def _read_marker(self) -> dict[str, Any]:
        if not SETUP_MARKER_PATH.is_file():
            return {}
        try:
            raw = json.loads(SETUP_MARKER_PATH.read_text(encoding="utf-8"))
            return raw if isinstance(raw, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def _write_marker(self, repo_shas: dict[str, str] | None = None) -> None:
        existing = self._read_marker()
        shas = dict(existing.get("repo_shas") or {})
        if repo_shas:
            shas.update({k: v for k, v in repo_shas.items() if v})
        payload = {
            "app_version": APP_VERSION,
            "completed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "svtr_repo": HF_SVTR_REPO,
            "rtdetr_repo": HF_RTDETR_REPO,
            "det_model": "PP-OCRv5_mobile_det",
            "svtr_path": str(SVTR_ONNX_PATH),
            "rtdetr_path": str(RTDETR_ONNX_PATH),
            "ppocr_det_path": str(PPOCR_DET_DIR),
            "repo_shas": shas,
        }
        try:
            SETUP_MARKER_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            logger.warning("Could not write setup marker %s", SETUP_MARKER_PATH)

    def check_updates(self) -> dict[str, Any]:
        """Check GitHub latest release (app) and Hugging Face commit SHAs (models)."""
        marker = self._read_marker()
        local_shas: dict[str, str] = dict(marker.get("repo_shas") or {})

        # 1. Check App release on GitHub
        app_info: dict[str, Any] = {
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "update_available": False,
            "release_url": f"https://github.com/{GITHUB_REPO}/releases",
            "status": "up_to_date",
            "error": None,
        }
        try:
            rel = _fetch_github_latest_release(GITHUB_REPO)
            tag = rel.get("tag") or ""
            if tag:
                app_info["latest_version"] = tag.lstrip("vV")
                app_info["release_url"] = rel.get("url") or app_info["release_url"]
                if _parse_ver(tag) > _parse_ver(APP_VERSION):
                    app_info["update_available"] = True
                    app_info["status"] = "update_available"
        except Exception as exc:  # noqa: BLE001
            app_info["status"] = "unavailable"
            app_info["error"] = f"Could not check GitHub release ({exc})"

        # 2. Check Hugging Face models
        models_out: dict[str, Any] = {}
        any_model_update = False
        for key, repo, ready_fn in (
            ("rtdetr_layout", HF_RTDETR_REPO, self._rtdetr_ready),
            ("burvision_svtr", HF_SVTR_REPO, self._svtr_ready),
        ):
            local_sha = local_shas.get(key, "")
            entry: dict[str, Any] = {
                "key": key,
                "repo": repo,
                "installed": ready_fn(),
                "local_sha": local_sha[:8] if local_sha else "",
                "remote_sha": "",
                "last_modified": "",
                "update_available": False,
                "status": "up_to_date",
                "error": None,
            }
            try:
                remote = _fetch_hf_repo_meta(repo)
                rsha = remote.get("sha") or ""
                entry["remote_sha"] = rsha[:8] if rsha else ""
                entry["last_modified"] = (remote.get("last_modified") or "")[:10]
                if not entry["installed"]:
                    entry["update_available"] = True
                    entry["status"] = "missing"
                    any_model_update = True
                elif local_sha and rsha and local_sha != rsha:
                    entry["update_available"] = True
                    entry["status"] = "update_available"
                    any_model_update = True
                elif not local_sha and rsha:
                    # First check on an already-downloaded model: record current baseline SHA
                    local_shas[key] = rsha
                    entry["local_sha"] = rsha[:8]
                    self._write_marker(repo_shas={key: rsha})
            except Exception as exc:  # noqa: BLE001
                entry["status"] = "unavailable"
                entry["error"] = str(exc)
            models_out[key] = entry

        return {
            "app": app_info,
            "models": models_out,
            "any_update": bool(app_info["update_available"] or any_model_update),
            "any_model_update": any_model_update,
        }

    def start_update(self, model_keys: list[str] | None = None) -> dict[str, Any]:
        """Force re-download of specified HF model keys (or all HF models if omitted)."""
        keys = set(model_keys or ["rtdetr_layout", "burvision_svtr"])
        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.status()
            if "rtdetr_layout" in keys:
                for p in (RTDETR_ONNX_PATH, RTDETR_ONNX_PATH.with_suffix(".onnx.part")):
                    if p.exists():
                        p.unlink()
            if "burvision_svtr" in keys:
                for p in (SVTR_ONNX_PATH, SVTR_CHARSET_PATH, SVTR_ONNX_PATH.with_suffix(".onnx.part")):
                    if p.exists():
                        p.unlink()
        return self.start_download()

    def status(self, refresh_system: bool = False) -> dict[str, Any]:
        if refresh_system or self._cached_system is None:
            self._cached_system = get_system_report()

        svtr_ok = self._svtr_ready()
        rtdetr_ok = self._rtdetr_ready()
        det_ok = self._ppocr_det_ready()
        all_ok = svtr_ok and rtdetr_ok and det_ok

        with self._lock:
            dl = dict(self._state)
            if all_ok and dl["status"] in ("idle", "downloading"):
                dl["status"] = "done"
                dl["percent"] = 100.0
                dl["current_file"] = ""

        det_bytes = self._ppocr_det_size_bytes()
        return {
            "ready": all_ok,
            "system": self._cached_system,
            "models": {
                "rtdetr_layout": {
                    "key": "rtdetr_layout",
                    "name": "Layout Detection — BurVision-BookLayout-RTDETR-v0.1",
                    "source": HF_RTDETR_REPO,
                    "hf_repo": HF_RTDETR_REPO,
                    "ready": rtdetr_ok,
                    "path": str(RTDETR_ONNX_PATH),
                    "size_mb": round(RTDETR_ONNX_PATH.stat().st_size / (1024 * 1024), 1) if rtdetr_ok else 126,
                },
                "ppocr_v5_det": {
                    "key": "ppocr_v5_det",
                    "name": "Line Detection — PP-OCRv5_mobile_det",
                    "source": "PaddleOCR official server",
                    "hf_repo": "PaddleOCR (PP-OCRv5_mobile_det)",
                    "ready": det_ok,
                    "path": str(PPOCR_DET_DIR),
                    "size_mb": round(det_bytes / (1024 * 1024), 1) if det_ok else 5,
                },
                "burvision_svtr": {
                    "key": "burvision_svtr",
                    "name": "Text Recognition — BurVision-SVTR-v0.1",
                    "source": HF_SVTR_REPO,
                    "hf_repo": HF_SVTR_REPO,
                    "ready": svtr_ok,
                    "path": str(SVTR_ONNX_PATH),
                    "size_mb": round(SVTR_ONNX_PATH.stat().st_size / (1024 * 1024), 1) if svtr_ok else 16,
                },
            },
            "download": dl,
        }

    def delete_model(self, model_key: str) -> dict[str, Any]:
        with self._lock:
            if self._thread and self._thread.is_alive():
                raise RuntimeError("Cannot delete models while a download is in progress.")
            if model_key == "burvision_svtr":
                for p in (SVTR_ONNX_PATH, SVTR_CHARSET_PATH, SVTR_ONNX_PATH.with_suffix(".onnx.part")):
                    if p.exists():
                        p.unlink()
            elif model_key == "rtdetr_layout":
                for p in (RTDETR_ONNX_PATH, RTDETR_ONNX_PATH.with_suffix(".onnx.part")):
                    if p.exists():
                        p.unlink()
            elif model_key == "ppocr_v5_det":
                if PPOCR_DET_DIR.exists():
                    shutil.rmtree(PPOCR_DET_DIR, ignore_errors=True)
            else:
                raise KeyError(f"Unknown model key: {model_key}")
            if SETUP_MARKER_PATH.exists():
                try:
                    SETUP_MARKER_PATH.unlink()
                except OSError:
                    pass
            self._state["status"] = "idle"
            self._state["percent"] = 0.0
            self._state["error"] = None
        return self.status()

    def start_download(self) -> dict[str, Any]:
        if self._svtr_ready() and self._rtdetr_ready() and self._ppocr_det_ready():
            repo_shas: dict[str, str] = {}
            for key, repo in (("rtdetr_layout", HF_RTDETR_REPO), ("burvision_svtr", HF_SVTR_REPO)):
                try:
                    repo_shas[key] = _fetch_hf_repo_meta(repo).get("sha", "")
                except Exception:  # noqa: BLE001
                    pass
            self._write_marker(repo_shas=repo_shas)
            return self.status()

        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.status()
            self._state.update(
                {
                    "status": "downloading",
                    "current_file": "",
                    "downloaded_bytes": 0,
                    "total_bytes": TOTAL_APPROX_BYTES,
                    "percent": 0.0,
                    "speed_mbps": 0.0,
                    "error": None,
                }
            )
            self._thread = threading.Thread(
                target=self._download_worker,
                daemon=True,
                name="hf-burvision-download",
            )
            self._thread.start()
        return self.status()

    def _download_worker(self) -> None:
        t0 = time.perf_counter()
        pending = [
            t
            for t in DOWNLOAD_TASKS
            if not (t["dest"].is_file() and t["dest"].stat().st_size >= t["min_bytes"])
        ]
        total_est = sum(t["approx_bytes"] for t in pending) or 1
        completed_bytes = 0

        try:
            for task in pending:
                dest: Path = task["dest"]
                part: Path = dest.with_suffix(dest.suffix + ".part")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with self._lock:
                    self._state["current_file"] = task["label"]
                    self._state["total_bytes"] = total_est

                expected_len: int | None = None
                file_downloaded = part.stat().st_size if part.is_file() else 0
                max_attempts = 6

                for attempt in range(1, max_attempts + 1):
                    headers = {"User-Agent": "BurVisionOCRStudio/0.1"}
                    if file_downloaded > 0:
                        headers["Range"] = f"bytes={file_downloaded}-"
                    req = urllib.request.Request(task["url"], headers=headers)
                    try:
                        with urllib.request.urlopen(req, timeout=45) as resp:
                            status_code = getattr(resp, "status", 200)
                            cl = resp.headers.get("Content-Length")
                            cl_int = int(cl) if cl and cl.isdigit() else None
                            if status_code == 206 and cl_int is not None:
                                expected_len = file_downloaded + cl_int
                                mode = "ab"
                            else:
                                # Server returned full 200 response; restart cleanly
                                file_downloaded = 0
                                expected_len = cl_int
                                mode = "wb"

                            if expected_len is not None and attempt == 1:
                                delta = expected_len - task["approx_bytes"]
                                total_est = max(total_est + delta, 1)
                                with self._lock:
                                    self._state["total_bytes"] = total_est

                            with part.open(mode) as fh:
                                while True:
                                    chunk = resp.read(256 * 1024)
                                    if not chunk:
                                        break
                                    fh.write(chunk)
                                    file_downloaded += len(chunk)
                                    overall = completed_bytes + file_downloaded
                                    elapsed = max(time.perf_counter() - t0, 0.001)
                                    speed = (overall / (1024 * 1024)) / elapsed
                                    pct = min(99.9, (overall / max(total_est, 1)) * 100.0)
                                    with self._lock:
                                        self._state["downloaded_bytes"] = overall
                                        self._state["speed_mbps"] = round(speed, 2)
                                        self._state["percent"] = round(pct, 1)
                    except Exception as dl_exc:  # noqa: BLE001
                        logger.warning(
                            "Download attempt %d/%d for %s interrupted at %d bytes: %s",
                            attempt,
                            max_attempts,
                            dest.name,
                            file_downloaded,
                            dl_exc,
                        )
                        if attempt >= max_attempts:
                            raise
                        time.sleep(1.5)
                        continue

                    if expected_len is not None and file_downloaded < expected_len:
                        logger.warning(
                            "Truncated download for %s (%d / %d bytes), resuming (attempt %d/%d)...",
                            dest.name,
                            file_downloaded,
                            expected_len,
                            attempt,
                            max_attempts,
                        )
                        if attempt >= max_attempts:
                            raise RuntimeError(
                                f"Download of {dest.name} ended early ({file_downloaded:,} / {expected_len:,} bytes). Please click Retry."
                            )
                        time.sleep(1.5)
                        continue
                    break

                if file_downloaded < task["min_bytes"] or (expected_len is not None and file_downloaded != expected_len):
                    raise RuntimeError(
                        f"Downloaded file {dest.name} is incomplete ({file_downloaded:,} bytes). Please click Retry."
                    )
                part.replace(dest)
                completed_bytes += file_downloaded
                logger.info("Downloaded %s (%d bytes)", dest.name, file_downloaded)

            if not self._ppocr_det_ready():
                with self._lock:
                    self._state["current_file"] = "PP-OCRv5_mobile_det (PaddleOCR)"
                    self._state["percent"] = 96.0
                from paddleocr import TextDetection

                _det = TextDetection(
                    model_name="PP-OCRv5_mobile_det",
                    device="cpu",
                    enable_mkldnn=False,
                    cpu_threads=2,
                )
                del _det
                if not self._ppocr_det_ready():
                    raise RuntimeError("PP-OCRv5_mobile_det failed to download. Please click Retry.")

            repo_shas: dict[str, str] = {}
            for key, repo in (("rtdetr_layout", HF_RTDETR_REPO), ("burvision_svtr", HF_SVTR_REPO)):
                try:
                    repo_shas[key] = _fetch_hf_repo_meta(repo).get("sha", "")
                except Exception:  # noqa: BLE001
                    pass
            self._write_marker(repo_shas=repo_shas)
            with self._lock:
                self._state.update(
                    {
                        "status": "done",
                        "current_file": "",
                        "downloaded_bytes": completed_bytes,
                        "total_bytes": max(completed_bytes, total_est),
                        "percent": 100.0,
                        "error": None,
                    }
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed downloading BurVision models from Hugging Face")
            with self._lock:
                self._state["status"] = "error"
                self._state["error"] = str(exc)
