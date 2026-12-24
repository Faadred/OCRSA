"""PyInstaller entrypoint for OCRSA.exe (Desktop App)."""

from ocrsa.ui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
