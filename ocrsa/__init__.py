"""OCRSA: Arabic document OCR that runs on your own PC."""

import os
import shutil
import sys
from pathlib import Path

__version__ = "0.2.1"

PROJECT_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)


def data_dir() -> Path:
    """Where models, settings and the document library live.

    OCRSA_HOME wins if set; otherwise a `data` folder next to the program (everything stays in one folder,
    like Subloc).
    """
    return Path(os.environ.get("OCRSA_HOME") or PROJECT_DIR / "data")


def ensure_stdio(log_name: str = "app.log") -> None:
    """Ensure `sys.stdout` and `sys.stderr` are writable in windowed (`console=False`) builds."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        log = data_dir() / "logs" / log_name
        log.parent.mkdir(parents=True, exist_ok=True)
        stream = log.open("a", encoding="utf-8", errors="replace", buffering=1)
    except OSError:
        stream = Path(os.devnull).open("w", encoding="utf-8", errors="replace")  # noqa: SIM115
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def llama_server_exe() -> Path:
    """The llama.cpp server binary: checks OCRSA_LLAMA_SERVER, vendor/llama (and cuda/vulkan/cpu subfolders),
    then PATH."""
    env = os.environ.get("OCRSA_LLAMA_SERVER")
    if env:
        return Path(env)
    names = ("llama-server.exe", "llama-server") if sys.platform == "win32" else ("llama-server",)
    vendor = PROJECT_DIR / "vendor" / "llama"
    dirs = (vendor, vendor / "cuda", vendor / "vulkan", vendor / "cpu")
    for d in dirs:
        for name in names:
            candidate = d / name
            if candidate.exists():
                return candidate
    found = shutil.which("llama-server")
    if found:
        return Path(found)
    return vendor / names[0]


def llama_backend_info(exe: Path | None = None) -> str:
    """Best-effort detection of which GPU/CPU backend the located llama-server ships with."""
    path = exe or llama_server_exe()
    if not path.exists():
        return "missing"
    folder = path.parent
    files = {p.name.lower() for p in folder.iterdir()} if folder.is_dir() else set()
    if any("ggml-cuda" in f or "cublas" in f for f in files):
        return "cuda"
    if any("ggml-vulkan" in f or "vulkan-1" in f for f in files):
        return "vulkan"
    if any("ggml-metal" in f for f in files) or sys.platform == "darwin":
        return "metal"
    return "cpu"


def mcp_python_exe(executable: str | None = None) -> str:
    """Python interpreter path safe for stdio MCP clients (never pythonw.exe, which lacks stdio)."""
    exe = Path(executable or sys.executable)
    if exe.name.lower() == "pythonw.exe":
        sibling = exe.with_name("python.exe")
        if sibling.exists():
            return str(sibling)
    return str(exe)


def mcp_command() -> tuple[str, list[str]]:
    """Return `(command, args)` for stdio MCP clients (uses `ocrsa-cli.exe` when frozen)."""
    if getattr(sys, "frozen", False):
        cli_exe = PROJECT_DIR / ("ocrsa-cli.exe" if sys.platform == "win32" else "ocrsa-cli")
        if cli_exe.exists():
            return str(cli_exe), ["mcp"]
    return mcp_python_exe(), ["-m", "ocrsa", "mcp"]
