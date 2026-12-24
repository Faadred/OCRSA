"""PyInstaller entrypoint for ocrsa-cli.exe (CLI & MCP server)."""

from ocrsa.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
