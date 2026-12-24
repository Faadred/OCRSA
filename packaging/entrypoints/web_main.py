"""PyInstaller entrypoint for OCRSA-Web.exe (Local Web Studio launcher)."""

import sys

from ocrsa import ensure_stdio
from ocrsa.cli import main

if __name__ == "__main__":
    ensure_stdio("web.log")
    args = sys.argv[1:] or ["web", "--port", "8765"]
    raise SystemExit(main(args))
