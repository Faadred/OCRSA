"""Fetch the llama.cpp build OCRSA was tested with into vendor/llama (Windows).

    .venv\\Scripts\\python tools\\fetch_vendor.py                   # auto-detects cuda / vulkan / cpu
    .venv\\Scripts\\python tools\\fetch_vendor.py --backend vulkan  # AMD / Intel / NVIDIA laptops
    .venv\\Scripts\\python tools\\fetch_vendor.py --backend cpu     # CPU-only fallback
    .venv\\Scripts\\python tools\\fetch_vendor.py --backend cuda    # NVIDIA CUDA 13.4

Checked against the SHA-256 GitHub publishes for each release file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BUILD = "b13682"
BACKEND_ASSETS = {
    "cuda": (
        f"llama-{BUILD}-bin-win-cuda-13.5-x64.zip",
        "cudart-llama-bin-win-cuda-13.5-x64.zip",
    ),
    "vulkan": (f"llama-{BUILD}-bin-win-vulkan-x64.zip",),
    "cpu": (f"llama-{BUILD}-bin-win-cpu-x64.zip",),
}
DEST = ROOT / "vendor" / "llama"
CACHE = ROOT / ".tools" / "downloads"


def _pick_backend(requested: str) -> str:
    if requested != "auto":
        return requested
    from ocrsa.hardware import detect_hardware

    hw = detect_hardware()
    if hw.gpu_vendor == "nvidia":
        return "cuda"
    if hw.gpu_vendor in ("amd", "intel") and hw.profile != "cpu":
        return "vulkan"
    return "cpu"


def _match_assets(assets: dict[str, dict], backend: str) -> list[dict]:
    wanted = BACKEND_ASSETS[backend]
    found: list[dict] = []
    for name in wanted:
        if name in assets:
            found.append(assets[name])
            continue
        # Fallback pattern match if release suffix changes slightly
        token = f"win-{backend}"
        matches = [
            a
            for n, a in assets.items()
            if n.startswith(f"llama-{BUILD}-bin-{token}") and n.endswith("-x64.zip")
        ]
        if matches:
            found.append(matches[0])
            continue
        raise SystemExit(f"Release asset {name!r} not found in llama.cpp {BUILD}")
    return found


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=("auto", "cuda", "vulkan", "cpu"), default="auto")
    ap.add_argument("--dest", type=Path, default=DEST, help="output folder for extracted binaries")
    args = ap.parse_args(argv)

    backend = _pick_backend(args.backend)
    dest = args.dest
    print(f"Fetching llama.cpp {BUILD} ({backend})...")
    with urllib.request.urlopen(
        f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{BUILD}"
    ) as r:
        assets = {a["name"]: a for a in json.loads(r.read())["assets"]}

    selected = _match_assets(assets, backend)
    CACHE.mkdir(parents=True, exist_ok=True)
    dest.mkdir(parents=True, exist_ok=True)
    for asset in selected:
        name = asset["name"]
        want = (asset.get("digest") or "").removeprefix("sha256:")
        zpath = CACHE / name
        if not zpath.exists() or (want and hashlib.sha256(zpath.read_bytes()).hexdigest() != want):
            print(f"downloading {name} ({asset['size'] / 1e6:.0f} MB)")
            urllib.request.urlretrieve(asset["browser_download_url"], zpath)
        got = hashlib.sha256(zpath.read_bytes()).hexdigest()
        if want and got != want:
            raise SystemExit(f"checksum mismatch for {name}")
        with zipfile.ZipFile(zpath) as z:
            z.extractall(dest)
        print(f"ok {name}")
    print(f"llama.cpp {BUILD} ({backend}) in {dest}")


if __name__ == "__main__":
    main()
