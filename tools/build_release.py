"""Build a portable Windows release bundle for OCRSA.

    .venv\\Scripts\\python tools\\build_release.py                       # Vulkan bundle (universal laptops)
    .venv\\Scripts\\python tools\\build_release.py --backend cuda --zip  # CUDA bundle + zip archive
    .venv\\Scripts\\python tools\\build_release.py --skip-vendor         # dry-run without fetching llama.cpp

Produces: dist/OCRSA-<version>-win64-<backend>/ (and optional .zip).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ocrsa import __version__

OCRSA_MCP_BAT = """@echo off
rem Start OCRSA stdio MCP server for AI agents (Claude Desktop, Claude Code, Cursor, Hermes, Antigravity).
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "HF_HOME=%~dp0models\\hf"
if exist ".venv\\Scripts\\python.exe" (
  ".venv\\Scripts\\python.exe" -m ocrsa mcp %*
) else (
  python -m ocrsa mcp %*
)
"""

OCRSA_SERVE_BAT = """@echo off
rem Start OCRSA warm local HTTP daemon (keeps OCR models loaded, auto-unloads after 5 min idle).
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "HF_HOME=%~dp0models\\hf"
if exist ".venv\\Scripts\\python.exe" (
  ".venv\\Scripts\\python.exe" -m ocrsa serve --port 8765 --idle-minutes 5 %*
) else (
  python -m ocrsa serve --port 8765 --idle-minutes 5 %*
)
"""

INSTALL_TXT = """OCRSA {version} — Portable Windows Edition ({backend})
================================================================

1. First-time setup (requires Python 3.12 or uv):
   Open PowerShell in this folder and run:
     . .\\env.ps1 -Setup

2. Launch the desktop app:
   Double-click OCRSA.bat
   The onboarding wizard will pick the best OCR preset for your PC and download
   one model (~650 MB for laptops, ~3.6 GB balanced, or ~5.3 GB high accuracy).

   Note: The chat LLM for "Ask" is completely optional and never downloaded automatically.

3. Connect to an AI agent (MCP):
   Point your agent's MCP config at OCRSA-MCP.bat, or open Settings -> Show advanced options
   inside OCRSA and click "Copy MCP config". See agent\\SKILL.md for tool usage.

4. Optional warm local HTTP daemon:
   Run OCRSA-Serve.bat (http://127.0.0.1:8765, auto-unloads after 5 minutes idle).

5. Licences:
   OCRSA code is licensed under GNU AGPL-3.0-or-later (see LICENSE).
   Third-party libraries and model licences are listed in THIRD_PARTY_LICENSES.txt.
"""


def _ignore_pycache(_dir: str, names: list[str]) -> set[str]:
    return {n for n in names if n == "__pycache__" or n.endswith(".pyc")}


def build_release(
    out_root: Path | None = None,
    backend: str = "vulkan",
    skip_vendor: bool = False,
    make_zip: bool = False,
) -> Path:
    out_root = out_root or (ROOT / "dist")
    name = f"OCRSA-{__version__}-win64-{backend}"
    bundle = out_root / name
    if bundle.exists():
        shutil.rmtree(bundle)
    bundle.mkdir(parents=True, exist_ok=True)

    # Copy application package and agent files
    shutil.copytree(ROOT / "ocrsa", bundle / "ocrsa", ignore=_ignore_pycache)
    shutil.copytree(ROOT / "agent", bundle / "agent", ignore=_ignore_pycache)

    for fname in ("OCRSA.bat", "OCRSA-Web.bat", "env.ps1", "README.md", "LICENSE", "pyproject.toml"):
        src = ROOT / fname
        if src.exists():
            shutil.copy2(src, bundle / fname)

    (bundle / "OCRSA-MCP.bat").write_text(OCRSA_MCP_BAT, encoding="utf-8")
    (bundle / "OCRSA-Serve.bat").write_text(OCRSA_SERVE_BAT, encoding="utf-8")
    (bundle / "INSTALL.txt").write_text(
        INSTALL_TXT.format(version=__version__, backend=backend), encoding="utf-8"
    )

    # Generate fresh THIRD_PARTY_LICENSES.txt inside the bundle
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "make_licenses.py"),
            "--out",
            str(bundle / "THIRD_PARTY_LICENSES.txt"),
        ],
        check=True,
    )

    # Bundle llama.cpp runtime for selected backend
    if not skip_vendor:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools" / "fetch_vendor.py"),
                "--backend",
                backend,
                "--dest",
                str(bundle / "vendor" / "llama"),
            ],
            check=True,
        )

    if make_zip:
        zip_path = out_root / f"{name}.zip"
        if zip_path.exists():
            zip_path.unlink()
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(bundle.rglob("*")):
                if item.is_file():
                    zf.write(item, item.relative_to(out_root))
        print(f"created archive: {zip_path}")

    print(f"built release bundle: {bundle}")
    return bundle


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=("vulkan", "cuda", "cpu"), default="vulkan")
    ap.add_argument("--out", type=Path, default=ROOT / "dist", help="output directory (default: dist)")
    ap.add_argument("--skip-vendor", action="store_true", help="skip downloading llama.cpp runtime")
    ap.add_argument("--zip", action="store_true", help="also create a .zip archive")
    args = ap.parse_args(argv)
    build_release(out_root=args.out, backend=args.backend, skip_vendor=args.skip_vendor, make_zip=args.zip)


if __name__ == "__main__":
    main()
