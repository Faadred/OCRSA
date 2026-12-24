"""Download an engine's model files from Hugging Face: resumable, checked against the published SHA-256.

A broken or partial download never looks like a good model: data goes to `<file>.part`, continues where it
stopped, and only replaces the target once its checksum matches.
"""

from __future__ import annotations

import hashlib
import os
import threading
import urllib.request
from collections.abc import Callable
from pathlib import Path

from huggingface_hub import HfApi, hf_hub_url

from . import data_dir
from .engines import Engine
from .errors import OcrsaError

DEFAULT_MIRROR_REPO = "Faadred/OCRSA-Models"
DEFAULT_MIRROR_TYPE = "dataset"

CHUNK = 1024 * 1024
Progress = Callable[[int, int], None]  # (bytes done, bytes total) over all files of the engine


class Cancelled(Exception):
    pass


def mirror_config() -> tuple[str, str]:
    """Return `(repo, repo_type)` for the central OCRSA models hub.

    Defaults to `datasets/Faadred/OCRSA-Models`. Set `OCRSA_MODELS_REPO=off` (or `none` / `0`) to skip the
    mirror and download directly from upstream repos.
    """
    raw = os.environ.get("OCRSA_MODELS_REPO")
    if raw is not None:
        val = raw.strip()
        if val.lower() in ("", "0", "off", "none", "false"):
            return "", DEFAULT_MIRROR_TYPE
        repo = val
    else:
        repo = DEFAULT_MIRROR_REPO
    repo_type = (os.environ.get("OCRSA_MODELS_REPO_TYPE") or DEFAULT_MIRROR_TYPE).strip() or "dataset"
    return repo, repo_type


def mirror_subdir(engine_id: str) -> str:
    return "models/ocrsa" if engine_id == "surya2_ocrsa" else f"models/{engine_id}"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def download_engine(
    engine: Engine, on_progress: Progress | None = None, cancel: threading.Event | None = None
) -> Path:
    """Fetch the engine's model + vision files into data/models/<id>/.

    Tries the central OCRSA Hugging Face hub (`datasets/Faadred/OCRSA-Models/models/<id>/`) first, then
    falls back to the upstream model repo if a file is not yet mirrored there.
    """
    dest = data_dir() / "models" / engine.id
    wanted = [engine.files.model, engine.files.mmproj]
    mirror_repo, mirror_type = mirror_config()
    last_err: OcrsaError | None = None

    if mirror_repo:
        try:
            return download_files(
                mirror_repo,
                wanted,
                dest,
                engine.name,
                on_progress,
                cancel,
                repo_type=mirror_type,
                remote_prefix=mirror_subdir(engine.id),
            )
        except Cancelled:
            raise
        except OcrsaError as e:
            last_err = e

    upstream = engine.files.repo
    if upstream and not (upstream == mirror_repo and mirror_type == "dataset"):
        return download_files(
            upstream,
            wanted,
            dest,
            engine.name,
            on_progress,
            cancel,
            repo_type="model",
        )
    if last_err is not None:
        raise last_err
    raise OcrsaError("This reading engine isn't available for download yet.")


def download_files(
    repo: str,
    wanted: list[str],
    dest: Path,
    label: str,
    on_progress: Progress | None = None,
    cancel: threading.Event | None = None,
    *,
    repo_type: str = "model",
    remote_prefix: str = "",
) -> Path:
    """Fetch files of a Hugging Face repo into `dest` (resumable, SHA-256 checked). Returns `dest`."""
    cancel = cancel or threading.Event()
    dest.mkdir(parents=True, exist_ok=True)
    prefix = remote_prefix.strip("/")
    remote_map = {name: (f"{prefix}/{name}" if prefix else name) for name in wanted}
    try:
        info = HfApi().repo_info(repo, repo_type=repo_type, files_metadata=True)
    except Exception as e:
        raise OcrsaError(f"Can't reach Hugging Face to download {label}: {e}") from e
    meta = {s.rfilename: s for s in info.siblings or []}
    for name in wanted:
        rname = remote_map[name]
        if rname not in meta:
            raise OcrsaError(f"{rname} is missing from {repo}.")
    total = sum(meta[remote_map[n]].size or 0 for n in wanted)
    done_before = 0
    for name in wanted:
        rname = remote_map[name]
        m = meta[rname]
        sha = m.lfs.sha256 if m.lfs else None
        target = dest / Path(name).name
        if target.exists() and target.stat().st_size == m.size and (not sha or _sha256(target) == sha):
            done_before += m.size or 0
            if on_progress:
                on_progress(done_before, total)
            continue
        _fetch(
            hf_hub_url(repo, rname, repo_type=repo_type), target, sha, done_before, total, on_progress, cancel
        )
        done_before += m.size or 0
    return dest


def _fetch(url, target: Path, sha, offset, total, on_progress, cancel) -> None:
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    try:
        with (
            urllib.request.urlopen(req, timeout=60) as r,
            part.open("ab" if have and r.status == 206 else "wb") as f,
        ):
            if r.status != 206:
                have = 0
            while chunk := r.read(CHUNK):
                if cancel.is_set():
                    raise Cancelled
                f.write(chunk)
                have += len(chunk)
                if on_progress:
                    on_progress(offset + have, total)
    except Cancelled:
        raise
    except Exception as e:
        raise OcrsaError(
            f"The download stopped ({type(e).__name__}). Check the internet connection and try again: it continues "
            "where it stopped."
        ) from e
    if sha and _sha256(part) != sha:
        part.unlink(missing_ok=True)
        raise OcrsaError("A downloaded file arrived damaged. Please download it again.")
    part.replace(target)
