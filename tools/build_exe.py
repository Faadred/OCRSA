"""Build standalone Windows executables (`OCRSA.exe`, `OCRSA-Web.exe`, `ocrsa-cli.exe`), portable zip, and installer.

Usage:
    .venv\\Scripts\\python tools\\build_exe.py --backend vulkan --skip-vendor
    .venv\\Scripts\\python tools\\build_exe.py --backend vulkan --zip --installer

Outputs under `dist/`:
  - `dist/OCRSA-<version>-win64-<backend>/`
  - `dist/OCRSA-<version>-Portable-win64-<backend>.zip` (with `--zip`)
  - `dist/OCRSA-<version>-Setup-win64-<backend>.exe`    (with `--installer`)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ocrsa import __version__


def _find_iscc() -> str | None:
    found = shutil.which("iscc") or shutil.which("ISCC")
    if found:
        return found
    for candidate in (
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ):
        if candidate.exists():
            return str(candidate)
    return None


def _ignore_pycache(_dir: str, names: list[str]) -> set[str]:
    return {n for n in names if n == "__pycache__" or n.endswith(".pyc")}


def build_exe(
    out_root: Path | None = None,
    backend: str = "vulkan",
    skip_vendor: bool = False,
    make_zip: bool = False,
    make_installer: bool = False,
) -> Path:
    out_root = (out_root or (ROOT / "dist")).resolve()
    work_dir = ROOT / "build" / "pyinstaller"
    raw_bundle = out_root / "OCRSA"
    bundle_name = f"OCRSA-{__version__}-win64-{backend}"
    bundle = out_root / bundle_name

    for p in (raw_bundle, bundle):
        if p.exists():
            shutil.rmtree(p)

    spec = ROOT / "packaging" / "ocrsa.spec"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(out_root),
        "--workpath",
        str(work_dir),
        str(spec),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    raw_bundle.rename(bundle)

    # Copy agent docs, README, LICENSE, and regenerate third-party licenses.
    shutil.copytree(ROOT / "agent", bundle / "agent", ignore=_ignore_pycache)
    for fname in ("README.md", "LICENSE"):
        src = ROOT / fname
        if src.is_file():
            shutil.copy2(src, bundle / fname)

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "make_licenses.py"),
            "--out",
            str(bundle / "THIRD_PARTY_LICENSES.txt"),
        ],
        check=True,
    )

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
        zip_path = out_root / f"OCRSA-{__version__}-Portable-win64-{backend}.zip"
        if zip_path.exists():
            zip_path.unlink()
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(bundle.rglob("*")):
                if item.is_file():
                    zf.write(item, item.relative_to(out_root))
        print(f"Created portable zip: {zip_path}")

    if make_installer:
        iscc = _find_iscc()
        if not iscc:
            raise RuntimeError("Inno Setup (ISCC.exe) not found on PATH or in Program Files.")
        iss = ROOT / "packaging" / "ocrsa.iss"
        subprocess.run(
            [
                iscc,
                f"/DMyAppVersion={__version__}",
                f"/DMyBackend={backend}",
                str(iss),
            ],
            check=True,
        )

    print(f"Built Windows EXE bundle: {bundle}")
    return bundle


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=("vulkan", "cuda", "cpu"), default="vulkan")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    ap.add_argument("--skip-vendor", action="store_true", help="skip fetching llama.cpp runtime")
    ap.add_argument("--zip", action="store_true", help="create portable .zip archive")
    ap.add_argument("--installer", action="store_true", help="compile Inno Setup .exe installer")
    args = ap.parse_args(argv)
    build_exe(
        out_root=args.out,
        backend=args.backend,
        skip_vendor=args.skip_vendor,
        make_zip=args.zip,
        make_installer=args.installer,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
