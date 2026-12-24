"""Upload local OCRSA GGUF models and the dataset card to Hugging Face (`datasets/Faadred/OCRSA-Models`).

Usage:
    .venv\\Scripts\\python tools\\upload_hf_models.py --dry-run
    .venv\\Scripts\\python tools\\upload_hf_models.py --only ocrsa,athr08b_q4
    .venv\\Scripts\\python tools\\upload_hf_models.py --readme-only

Requires `huggingface_hub` login (`hf auth login` or `HF_TOKEN`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
README_SRC = ROOT / "packaging" / "hf_dataset_readme.md"
DEFAULT_REPO = "Faadred/OCRSA-Models"
DEFAULT_TYPE = "dataset"

# Map local folder id -> remote folder name under models/
SUBDIR_MAP = {
    "surya2_ocrsa": "ocrsa",
}


def discover_files(only: set[str] | None = None) -> list[tuple[Path, str, str]]:
    """Return `(local_path, remote_path, model_id)` tuples for all locally present model files."""
    search_roots = [ROOT / "data" / "models", ROOT / "models" / "gguf"]
    from ocrsa import embed
    from ocrsa.engines import ENGINES

    wanted_by_id: dict[str, list[str]] = {
        eid: [cls.files.model, cls.files.mmproj] for eid, cls in ENGINES.items()
    }
    wanted_by_id["embed"] = [embed.FILE]

    found: list[tuple[Path, str, str]] = []
    seen_remote: set[str] = set()
    for mid, filenames in wanted_by_id.items():
        remote_id = SUBDIR_MAP.get(mid, mid)
        if only and mid not in only and remote_id not in only:
            continue
        for base in search_roots:
            folder = base / mid
            if not folder.is_dir():
                continue
            for fname in filenames:
                local = folder / fname
                remote = f"models/{remote_id}/{fname}"
                if local.is_file() and remote not in seen_remote:
                    seen_remote.add(remote)
                    found.append((local, remote, mid))
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=DEFAULT_REPO, help="Hugging Face repo ID")
    ap.add_argument("--repo-type", default=DEFAULT_TYPE, choices=("dataset", "model"))
    ap.add_argument("--only", default="", help="Comma-separated model IDs (e.g. ocrsa,athr08b_q4,nuqta4b)")
    ap.add_argument("--readme-only", action="store_true", help="Upload only packaging/hf_dataset_readme.md")
    ap.add_argument("--dry-run", action="store_true", help="Print upload plan without hitting Hugging Face")
    args = ap.parse_args()

    only = {x.strip() for x in args.only.split(",") if x.strip()} or None
    uploads: list[tuple[Path, str, str]] = []
    if README_SRC.is_file():
        uploads.append((README_SRC, "README.md", "readme"))
    if not args.readme_only:
        uploads.extend(discover_files(only=only))

    if not uploads:
        print("No matching files found to upload.")
        return 0

    total_mb = sum(p.stat().st_size for p, _, _ in uploads) / (1024 * 1024)
    print(f"Target: {args.repo_type}s/{args.repo} ({len(uploads)} files, {total_mb:,.1f} MB)")
    for local, remote, _ in uploads:
        size_mb = local.stat().st_size / (1024 * 1024)
        print(f"  {local.relative_to(ROOT)} -> {remote}  ({size_mb:,.1f} MB)")

    if args.dry_run:
        print("\n[dry-run] No files were uploaded.")
        return 0

    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(repo_id=args.repo, repo_type=args.repo_type, exist_ok=True)
    for local, remote, _ in uploads:
        print(f"Uploading {remote} ...")
        api.upload_file(
            path_or_fileobj=str(local),
            path_in_repo=remote,
            repo_id=args.repo,
            repo_type=args.repo_type,
            commit_message=f"Add {remote}",
        )
    print(f"\nDone: https://huggingface.co/{args.repo_type}s/{args.repo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
