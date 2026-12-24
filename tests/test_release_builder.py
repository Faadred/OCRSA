"""Tests for the portable release bundle builder (tools/build_release.py)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_release import build_release


def test_build_release_dry_run(tmp_path: Path):
    bundle = build_release(out_root=tmp_path, backend="vulkan", skip_vendor=True, make_zip=True)
    assert bundle.is_dir()
    for rel in (
        "OCRSA.bat",
        "OCRSA-MCP.bat",
        "OCRSA-Serve.bat",
        "env.ps1",
        "README.md",
        "LICENSE",
        "INSTALL.txt",
        "pyproject.toml",
        "THIRD_PARTY_LICENSES.txt",
        "agent/SKILL.md",
        "agent/mcp.json.example",
        "ocrsa/__init__.py",
        "ocrsa/mcp_server.py",
    ):
        assert (bundle / rel).is_file(), f"missing {rel}"
    zips = list(tmp_path.glob("*.zip"))
    assert len(zips) == 1 and zips[0].stat().st_size > 10_000
