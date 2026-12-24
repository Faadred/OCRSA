"""Hardware detection and automatic runtime tuning for normal PCs, laptops, and desktop GPUs.

Probes OS, CPU cores, RAM, and GPU/VRAM safely (never opens a console window on Windows, never raises),
classifies the machine into a profile (`high`, `medium`, `lite`, `cpu`), and computes sensible
llama-server settings (`gpu_layers`, `parallel`, `ctx_per_slot`, KV-cache quantization, embedder GPU use).
"""

from __future__ import annotations

import functools
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Config
    from .engines.base import Engine

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PROFILES = ("high", "medium", "lite", "cpu")
KV_QUANT_ARGS = ("--flash-attn", "on", "-ctk", "q8_0", "-ctv", "q8_0")


@dataclass(frozen=True)
class HardwareInfo:
    os_name: str
    cpu_cores: int
    ram_gb: float
    gpu_name: str = ""
    gpu_vendor: str = "none"  # "nvidia" | "amd" | "intel" | "apple" | "none"
    vram_gb: float = 0.0
    profile: str = "cpu"  # "high" | "medium" | "lite" | "cpu"
    backend: str = "cpu"  # "cuda" | "vulkan" | "metal" | "cpu"
    recommended_engine: str = "athr08b_q4"

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        gpu = f"{self.gpu_name} ({self.vram_gb:.1f} GB)" if self.gpu_name else "no dedicated GPU"
        return f"{self.profile.upper()} · {self.backend.upper()} · {gpu} · {self.ram_gb:.0f} GB RAM · {self.cpu_cores} cores"


@dataclass(frozen=True)
class RuntimeSettings:
    profile: str
    gpu_layers: int
    parallel: int
    ctx_per_slot: int
    extra_args: tuple[str, ...]
    embed_gpu_layers: int


def classify_profile(
    gpu_vendor: str,
    vram_gb: float,
    ram_gb: float,
    os_name: str | None = None,
    has_cuda: bool = False,
    commercial: bool | None = None,
) -> tuple[str, str, str]:
    """Return (profile, backend, recommended_engine) from raw hardware facts."""
    os_name = os_name or sys.platform
    if commercial is None:
        from .engines import commercial_build

        commercial = commercial_build()

    if vram_gb >= 10.0:
        profile = "high"
    elif vram_gb >= 6.0:
        profile = "medium"
    elif vram_gb >= 2.0 or (gpu_vendor in ("amd", "intel", "apple") and ram_gb >= 8.0):
        profile = "lite"
    else:
        profile = "cpu"

    if gpu_vendor == "apple" and os_name == "darwin":
        backend = "metal"
    elif gpu_vendor == "nvidia" and has_cuda:
        backend = "cuda"
    elif gpu_vendor in ("nvidia", "amd", "intel") and profile != "cpu":
        backend = "vulkan"
    else:
        backend = "cpu"

    if profile == "high":
        rec = "nuqta4b"
    elif profile == "medium":
        rec = "nuqta4b_q4"
    elif profile == "lite":
        rec = "nuqta08b" if commercial else "athr08b"
    else:
        rec = "nuqta08b_q4" if commercial else "athr08b_q4"
    return profile, backend, rec


def _run_probe(cmd: list[str], timeout: float = 3.0) -> str:
    try:
        res = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=NO_WINDOW,
            encoding="utf-8",
            errors="replace",
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _detect_ram_gb() -> float:
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(stat)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullTotalPhys / (1024**3), 1)
        elif sys.platform == "darwin":
            out = _run_probe(["sysctl", "-n", "hw.memsize"])
            if out.isdigit():
                return round(int(out) / (1024**3), 1)
        elif os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        return round(kb / (1024**2), 1)
    except (OSError, ValueError, AttributeError):
        pass
    return 0.0


def _vendor_from_name(name: str) -> str:
    low = name.lower()
    if any(k in low for k in ("nvidia", "geforce", "rtx", "gtx", "quadro", "tesla")):
        return "nvidia"
    if any(k in low for k in ("amd", "radeon", "ryzen")):
        return "amd"
    if any(k in low for k in ("intel", "iris", "uhd", "arc")):
        return "intel"
    if "apple" in low:
        return "apple"
    return "none"


def _detect_nvidia_gpu() -> tuple[str, float]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return "", 0.0
    out = _run_probe([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if not out:
        return "", 0.0
    best_name, best_mb = "", 0.0
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            try:
                mb = float(parts[1])
            except ValueError:
                continue
            if mb > best_mb:
                best_name, best_mb = parts[0], mb
    return best_name, round(best_mb / 1024.0, 2)


def _detect_windows_gpu_fallback(ram_gb: float) -> tuple[str, str, float]:
    """Detect AMD/Intel GPUs on Windows without nvidia-smi via PowerShell CIM (or wmic)."""
    if sys.platform != "win32":
        return "", "none", 0.0
    ps = shutil.which("powershell")
    lines: list[tuple[str, float]] = []
    if ps:
        out = _run_probe(
            [
                ps,
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | ForEach-Object { '{0}|{1}' -f $_.Name, $_.AdapterRAM }",
            ],
            timeout=5.0,
        )
        for line in out.splitlines():
            if "|" not in line:
                continue
            name, raw_ram = line.split("|", 1)
            name = name.strip()
            if not name:
                continue
            try:
                gb = int(raw_ram.strip()) / (1024**3)
            except ValueError:
                gb = 0.0
            lines.append((name, gb))
    if not lines:
        wmic = shutil.which("wmic")
        if wmic:
            out = _run_probe([wmic, "path", "win32_VideoController", "get", "Name,AdapterRAM", "/value"])
            cur_name, cur_ram = "", 0.0
            for line in out.splitlines() + [""]:
                if line.startswith("Name="):
                    cur_name = line.split("=", 1)[1].strip()
                elif line.startswith("AdapterRAM="):
                    val = line.split("=", 1)[1].strip()
                    cur_ram = int(val) / (1024**3) if val.isdigit() else 0.0
                elif not line.strip() and cur_name:
                    lines.append((cur_name, cur_ram))
                    cur_name, cur_ram = "", 0.0
    best = ("", "none", 0.0)
    for name, gb in lines:
        vendor = _vendor_from_name(name)
        if vendor == "none":
            continue
        # Win32_VideoController.AdapterRAM is uint32 (~4 GB cap) and often small for integrated GPUs.
        est_gb = round(gb, 2)
        if vendor in ("intel", "amd") and est_gb < 2.0 and ram_gb >= 8.0:
            est_gb = round(min(4.0, ram_gb * 0.25), 2)
        if est_gb > best[2] or (best[1] == "none"):
            best = (name, vendor, est_gb)
    return best


def _has_cuda_runtime() -> bool:
    from . import llama_backend_info

    if llama_backend_info() == "cuda":
        return True
    return shutil.which("nvidia-smi") is not None


@functools.lru_cache(maxsize=1)
def _probe_hardware() -> HardwareInfo:
    cpu_cores = os.cpu_count() or 4
    ram_gb = _detect_ram_gb()
    gpu_name, vram_gb = _detect_nvidia_gpu()
    gpu_vendor = "nvidia" if gpu_name else "none"

    if not gpu_name and sys.platform == "darwin" and platform.machine() == "arm64":
        gpu_name = "Apple Silicon"
        gpu_vendor = "apple"
        vram_gb = round(ram_gb * 0.65, 1) if ram_gb else 8.0
    elif not gpu_name and sys.platform == "win32":
        gpu_name, gpu_vendor, vram_gb = _detect_windows_gpu_fallback(ram_gb)

    has_cuda = gpu_vendor == "nvidia" and _has_cuda_runtime()
    profile, backend, rec = classify_profile(gpu_vendor, vram_gb, ram_gb, sys.platform, has_cuda=has_cuda)
    return HardwareInfo(
        os_name=sys.platform,
        cpu_cores=cpu_cores,
        ram_gb=ram_gb,
        gpu_name=gpu_name,
        gpu_vendor=gpu_vendor,
        vram_gb=vram_gb,
        profile=profile,
        backend=backend,
        recommended_engine=rec,
    )


def detect_hardware(refresh: bool = False) -> HardwareInfo:
    """Detect machine capabilities (cached unless `refresh=True`)."""
    if refresh:
        _probe_hardware.cache_clear()
    return _probe_hardware()


def _merge_extra_args(base: tuple[str, ...], additions: tuple[str, ...]) -> tuple[str, ...]:
    out = list(base)
    i = 0
    while i < len(additions):
        flag = additions[i]
        val = additions[i + 1] if i + 1 < len(additions) and not additions[i + 1].startswith("-") else None
        if flag not in out:
            out.append(flag)
            if val is not None:
                out.append(val)
        i += 2 if val is not None else 1
    return tuple(out)


def runtime_for(engine: Engine, cfg: Config | None = None, hw: HardwareInfo | None = None) -> RuntimeSettings:
    """Compute llama-server settings for `engine` on the current (or given) hardware and config."""
    hw = hw or detect_hardware()
    mode = (cfg.hardware_mode if cfg else "auto") or "auto"
    profile = mode if mode in PROFILES else hw.profile

    if profile == "high":
        gpu_layers = 99
        parallel = engine.parallel
        ctx_per_slot = engine.ctx_per_slot
        extra_args = tuple(engine.server_args)
        embed_gpu_layers = 99
    elif profile == "medium":
        gpu_layers = 99
        parallel = min(engine.parallel, 2)
        ctx_per_slot = min(engine.ctx_per_slot, 10240)
        extra_args = _merge_extra_args(tuple(engine.server_args), KV_QUANT_ARGS)
        embed_gpu_layers = 99
    elif profile == "lite":
        gpu_layers = 99
        parallel = 1
        ctx_per_slot = min(engine.ctx_per_slot, 8192)
        extra_args = _merge_extra_args(tuple(engine.server_args), KV_QUANT_ARGS)
        embed_gpu_layers = 0
    else:  # cpu
        gpu_layers = 0
        parallel = 1
        ctx_per_slot = min(engine.ctx_per_slot, 8192)
        extra_args = tuple(engine.server_args)
        embed_gpu_layers = 0

    if cfg is not None:
        if cfg.ocr_gpu_layers >= 0:
            gpu_layers = cfg.ocr_gpu_layers
        if cfg.ocr_parallel > 0:
            parallel = cfg.ocr_parallel

    return RuntimeSettings(
        profile=profile,
        gpu_layers=gpu_layers,
        parallel=parallel,
        ctx_per_slot=ctx_per_slot,
        extra_args=extra_args,
        embed_gpu_layers=embed_gpu_layers,
    )
