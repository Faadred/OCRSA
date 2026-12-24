"""PyInstaller entrypoint for OCRSA-Web.exe (Local Web Studio launcher)."""

import sys

from ocrsa.cli import main

if __name__ == "__main__":
    args = sys.argv[1:] or ["web", "--port", "8765"]
    raise SystemExit(main(args))
