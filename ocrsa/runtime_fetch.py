"""Package-internal llama-server auto-fetcher so ``ocrsa setup`` works without ``tools/``."""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from . import PROJECT_DIR, data_dir, llama_backend_info, llama_server_exe
from .hardware import detect_hardware

BUILD = "b13682"
BACKEND_ASSETS: dict[str, tuple[str, ...]] = {
    "cuda": (
        f"llama-{BUILD}-bin-win-cuda-13.5-x64.zip",
        "cudart-llama-bin-win-cuda-13.5-x64.zip",
    ),
    "vulkan": (f"llama-{BUILD}-bin-win-vulkan-x64.zip",),
    "cpu": (f"llama-{BUILD}-bin-win-cpu-x64.zip",),
}
RELEASE_API_URL = f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{BUILD}"


def pick_backend(requested: str = "auto") -> str:
    if requested != "auto":
        return requested
    hw = detect_hardware()
    if hw.gpu_vendor == "nvidia":
        return "cuda"
    if hw.gpu_vendor in ("amd", "intel") and hw.profile != "cpu":
        return "vulkan"
    return "cpu"


def _match_assets(assets: dict[str, dict[str, Any]], backend: str) -> list[dict[str, Any]]:
    wanted = BACKEND_ASSETS[backend]
    found: list[dict[str, Any]] = []
    for name in wanted:
        if name in assets:
            found.append(assets[name])
            continue
        token = f"win-{backend}"
        matches = [
            a
            for n, a in assets.items()
            if n.startswith(f"llama-{BUILD}-bin-{token}") and n.endswith("-x64.zip")
        ]
        if matches:
            found.append(matches[0])
            continue
        raise RuntimeError(f"Release asset {name!r} not found in llama.cpp {BUILD}")
    return found


def ensure_llama_server(
    backend: str = "auto",
    dry_run: bool = False,
    dest: Path | None = None,
) -> dict[str, Any]:
    """Ensure ``llama-server`` is available, downloading the prebuilt Windows binary if needed."""
    if dest is None:
        exe = llama_server_exe()
        if exe.exists():
            return {
                "installed": True,
                "path": str(exe),
                "backend": llama_backend_info(exe),
                "downloaded": False,
                "dry_run": dry_run,
                "url": "",
            }
        target_dir = PROJECT_DIR / "vendor" / "llama"
    else:
        target_dir = Path(dest)
        for name in ("llama-server.exe", "llama-server"):
            candidate = target_dir / name
            if candidate.exists():
                return {
                    "installed": True,
                    "path": str(candidate),
                    "backend": llama_backend_info(candidate),
                    "downloaded": False,
                    "dry_run": dry_run,
                    "url": "",
                }

    chosen = pick_backend(backend)
    if chosen not in BACKEND_ASSETS:
        raise ValueError(f"Unknown backend {backend!r}; choose from auto, cuda, vulkan, cpu.")

    exe_name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    target_exe = target_dir / exe_name

    if dry_run:
        return {
            "installed": False,
            "path": str(target_exe),
            "backend": chosen,
            "downloaded": False,
            "dry_run": True,
            "url": RELEASE_API_URL,
        }

    if sys.platform != "win32":
        raise RuntimeError(
            "Automatic llama-server download currently supports Windows x64. "
            "Install llama.cpp via your package manager or set OCRSA_LLAMA_SERVER."
        )

    with urllib.request.urlopen(RELEASE_API_URL, timeout=60) as r:
        assets = {a["name"]: a for a in json.loads(r.read())["assets"]}

    selected = _match_assets(assets, chosen)
    cache = data_dir() / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)

    first_url = ""
    for asset in selected:
        name = asset["name"]
        url = asset["browser_download_url"]
        if not first_url:
            first_url = url
        want = (asset.get("digest") or "").removeprefix("sha256:")
        zpath = cache / name
        if not zpath.exists() or (want and hashlib.sha256(zpath.read_bytes()).hexdigest() != want):
            urllib.request.urlretrieve(url, zpath)
        got = hashlib.sha256(zpath.read_bytes()).hexdigest()
        if want and got != want:
            zpath.unlink(missing_ok=True)
            raise RuntimeError(f"Checksum mismatch for {name}")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(target_dir)

    return {
        "installed": target_exe.exists(),
        "path": str(target_exe),
        "backend": llama_backend_info(target_exe) if target_exe.exists() else chosen,
        "downloaded": True,
        "dry_run": False,
        "url": first_url,
    }
