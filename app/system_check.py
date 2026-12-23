"""Hardware and system requirements check for Kelly OCR Studio Desktop."""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from typing import Any

from .paths import DATA_ROOT

MIN_DISK_GB = 2.0
REC_VRAM_GB = 4.0
REC_RAM_GB = 8.0


def _detect_nvidia_gpu() -> dict[str, Any]:
    """Query nvidia-smi without importing torch/paddle so startup stays fast."""
    info: dict[str, Any] = {
        "present": False,
        "name": None,
        "vram_mb": None,
        "vram_gb": None,
        "driver": None,
    }
    smi = shutil.which("nvidia-smi")
    if not smi:
        return info
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(
            [
                smi,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            timeout=4,
            creationflags=creationflags,
        ).decode("utf-8", errors="replace").strip()
        if not out:
            return info
        first = out.splitlines()[0]
        parts = [p.strip() for p in first.split(",")]
        if parts:
            info["present"] = True
            info["name"] = parts[0]
        if len(parts) >= 2:
            vram_mb = float(parts[1])
            info["vram_mb"] = int(vram_mb)
            info["vram_gb"] = round(vram_mb / 1024.0, 1)
        if len(parts) >= 3:
            info["driver"] = parts[2]
    except Exception:  # noqa: BLE001
        pass
    return info


def _detect_ram_gb() -> float | None:
    if os.name == "nt":
        try:
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = _MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullTotalPhys / (1024**3), 1)
        except Exception:  # noqa: BLE001
            return None
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return round((pages * page_size) / (1024**3), 1)
    except Exception:  # noqa: BLE001
        return None


def _detect_paddle_cuda() -> bool:
    try:
        import paddle

        return bool(paddle.device.is_compiled_with_cuda())
    except Exception:  # noqa: BLE001
        return False


def get_system_report() -> dict[str, Any]:
    gpu = _detect_nvidia_gpu()
    ram_gb = _detect_ram_gb()
    try:
        usage = shutil.disk_usage(DATA_ROOT)
        disk_free_gb = round(usage.free / (1024**3), 1)
    except OSError:
        disk_free_gb = None

    warnings: list[str] = []
    if not gpu["present"]:
        warnings.append("No NVIDIA GPU detected — OCR will run on CPU and be much slower.")
    elif gpu["vram_gb"] is not None and gpu["vram_gb"] < REC_VRAM_GB:
        warnings.append(f"Low GPU VRAM ({gpu['vram_gb']} GB). {REC_VRAM_GB:.0f} GB+ is recommended.")

    if ram_gb is not None and ram_gb < REC_RAM_GB:
        warnings.append(f"Low system RAM ({ram_gb} GB). {REC_RAM_GB:.0f} GB+ is recommended.")

    if disk_free_gb is not None and disk_free_gb < MIN_DISK_GB:
        warnings.append(f"Low free disk space ({disk_free_gb} GB). At least {MIN_DISK_GB:.0f} GB free is needed.")

    if gpu["present"]:
        mode = "gpu_ready"
    else:
        mode = "cpu_only"

    return {
        "os": f"{platform.system()} {platform.release()}",
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": ram_gb,
        "disk_free_gb": disk_free_gb,
        "data_root": str(DATA_ROOT),
        "gpu": gpu,
        "paddle_cuda": _detect_paddle_cuda() if gpu["present"] else False,
        "mode": mode,
        "warnings": warnings,
        "requirements": {
            "min_disk_gb": MIN_DISK_GB,
            "recommended_vram_gb": REC_VRAM_GB,
            "recommended_ram_gb": REC_RAM_GB,
        },
    }
