"""PyInstaller entrypoint for OCRSA.exe (Desktop App)."""

from ocrsa import ensure_stdio
from ocrsa.ui.app import main

if __name__ == "__main__":
    ensure_stdio("app.log")
    raise SystemExit(main())
