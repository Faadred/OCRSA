"""Search by meaning: every passage of the library as a vector, so a question finds what it means, not only its
words (other wording, synonyms, an English question about an Arabic page).

Model: Qwen3-Embedding-0.6B (Apache-2.0, multilingual, Arabic included), Q8_0 GGUF, run with the bundled
llama-server in embedding mode. Passages are embedded as they are; questions get the model's instruction prefix.
Vectors are cached next to each document (`vectors.npz`, keyed by a hash of the passage text), so a document is
embedded once and again only where its text changed (an edit, a new reading).

    emb = Embedder(); emb.start()
    meaning = Meaning.build(index, emb, on_progress)   # embeds what's missing, loads the rest
    index.meaning = meaning                            # Index.search now blends word and meaning results
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from . import PROJECT_DIR, data_dir
from .errors import OcrsaError

if TYPE_CHECKING:
    from .search import Index

REPO = "Qwen/Qwen3-Embedding-0.6B-GGUF"
FILE = "Qwen3-Embedding-0.6B-Q8_0.gguf"
SIZE_MB = 639
QUERY_PREFIX = (
    "Instruct: Given a question, retrieve passages from the user's documents that answer it\nQuery: "
)
MAX_CHARS = 1200  # per passage; ~500 tokens, inside one llama.cpp batch
BATCH = 32
CACHE = "vectors.npz"


def model_path() -> Path | None:
    for d in (data_dir() / "models" / "embed", PROJECT_DIR / "models" / "gguf" / "embed"):
        if (d / FILE).exists():
            return d / FILE
    return None


def download(on_progress=None, cancel=None) -> Path:
    from .models import Cancelled, download_files, mirror_config

    dest = data_dir() / "models" / "embed"
    mirror_repo, mirror_type = mirror_config()
    if mirror_repo:
        try:
            return (
                download_files(
                    mirror_repo,
                    [FILE],
                    dest,
                    "the search model",
                    on_progress,
                    cancel,
                    repo_type=mirror_type,
                    remote_prefix="models/embed",
                )
                / FILE
            )
        except Cancelled:
            raise
        except OcrsaError:
            pass
    return (
        download_files(REPO, [FILE], dest, "the search model", on_progress, cancel, repo_type="model") / FILE
    )


def passage_text(section: str, text: str, context: str = "") -> str:
    """What gets embedded for a passage: its heading, a table row's caption and header row, and its text, cut to
    MAX_CHARS."""
    parts = [section if section and section not in text else "", context, text]
    return "\n".join(p for p in parts if p)[:MAX_CHARS]


def _key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


class Embedder:
    """llama-server in embedding mode (last-token pooling, as Qwen3-Embedding needs)."""

    def __init__(self, model: Path | None = None, gpu_layers: int | None = None, log: Path | None = None):
        self.model = model or model_path()
        if gpu_layers is None:
            from .hardware import detect_hardware

            gpu_layers = 0 if detect_hardware().profile in ("lite", "cpu") else 99
        self.gpu_layers = gpu_layers
        self.log = log
        self._proc: subprocess.Popen | None = None
        self._log_fh = None
        self.url = ""

    @property
    def available(self) -> bool:
        return self.model is not None and Path(self.model).exists()

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self, timeout: float = 180) -> None:
        from . import llama_server_exe, proc
        from .server import _free_port

        if self.running:
            return
        if not self.available:
            raise OcrsaError("The search model isn't downloaded yet (Settings > Search by meaning).")
        port = _free_port()
        cmd = [str(llama_server_exe()), "-m", str(self.model), "--embedding", "--pooling", "last",
               "-ngl", str(self.gpu_layers), "--host", "127.0.0.1", "--port", str(port), "-c", "8192",
               "-np", "4", "-b", "2048", "-ub", "2048", "--no-webui"]  # fmt: skip
        logs = data_dir() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        log_path = self.log or logs / "llama-embed.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_fh = log_path.open("w", encoding="utf-8")
        try:
            self._proc = proc.popen(cmd, stdout=self._log_fh, stderr=subprocess.STDOUT)
        except Exception:
            self._close_log()
            raise
        self.url = f"http://127.0.0.1:{port}"
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc.poll() is not None:
                self._proc = None
                raise OcrsaError("The search model stopped while loading (see data/logs/llama-embed.log).")
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=2) as r:
                    if r.status == 200:
                        return
            except OSError:
                pass
            time.sleep(0.3)
        self.stop()
        raise OcrsaError("The search model didn't start in time.")

    def _close_log(self) -> None:
        if self._log_fh is not None:
            try:
                self._log_fh.close()
            except OSError:
                pass
            self._log_fh = None

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        self._close_log()

    def embed(self, texts: list[str], query: bool = False) -> np.ndarray:
        """Unit vectors (len(texts) x dim), float32."""
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        from concurrent.futures import ThreadPoolExecutor

        self.start()

        def one(i: int) -> list[list[float]]:
            chunk = [
                (QUERY_PREFIX + t if query else t)[: MAX_CHARS + len(QUERY_PREFIX)] or " "
                for t in texts[i : i + BATCH]
            ]
            body = json.dumps({"input": chunk}).encode()
            req = urllib.request.Request(f"{self.url}/v1/embeddings", data=body,
                                         headers={"Content-Type": "application/json"})  # fmt: skip
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    data = json.loads(r.read())["data"]
            except urllib.error.HTTPError as e:
                raise OcrsaError(f"Search model error {e.code}: {e.read()[:200]!r}") from e
            except OSError as e:
                raise OcrsaError(f"Can't reach the search model: {e}") from e
            return [d["embedding"] for d in sorted(data, key=lambda d: d["index"])]

        # Batches in parallel: the server has 4 slots (-np 4).
        with ThreadPoolExecutor(max_workers=4) as pool:
            out = [v for part in pool.map(one, range(0, len(texts), BATCH)) for v in part]
        vecs = np.asarray(out, dtype=np.float32)
        vecs /= np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9)
        return vecs

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()


class Meaning:
    """Vectors for the entries of one search Index, in the same order."""

    MIN_SCORE = 0.30  # below this cosine a passage isn't returned on meaning alone

    def __init__(self, vectors: np.ndarray, embedder: Embedder):
        self.vectors, self.embedder = vectors, embedder

    @classmethod
    def build(
        cls, index: Index, embedder: Embedder, on_progress: Callable[[int, int], None] | None = None
    ) -> Meaning:
        """Load cached vectors per document, embed what's missing (reporting progress), save the caches."""
        texts = [passage_text(e.section, e.text, e.context) for e in index.entries]
        keys = [_key(t) for t in texts]
        by_doc: dict[str, list[int]] = defaultdict(list)
        for i, e in enumerate(index.entries):
            by_doc[e.doc_folder].append(i)
        found: dict[str, np.ndarray] = {}
        for folder in by_doc:
            found.update(_load(Path(folder) / CACHE))
        missing = [i for i, k in enumerate(keys) if k not in found]
        total, done = len(missing), 0
        if on_progress:
            on_progress(0, total)
        for start in range(0, total, BATCH * 4):
            part = missing[start : start + BATCH * 4]
            for i, v in zip(part, embedder.embed([texts[i] for i in part]), strict=True):
                found[keys[i]] = v
            done += len(part)
            if on_progress:
                on_progress(done, total)
        if missing:
            for folder, idx in by_doc.items():
                _save(Path(folder) / CACHE, {keys[i]: found[keys[i]] for i in idx})
        dim = next(iter(found.values())).shape[0] if found else 0
        vectors = np.stack([found[k] for k in keys]) if keys else np.zeros((0, dim), dtype=np.float32)
        return cls(vectors.astype(np.float32), embedder)

    def rank(self, query: str, limit: int = 50, only=None) -> list[tuple[int, float]]:
        """(entry index, cosine) of the passages closest in meaning to the question. `only`: a boolean mask over
        the entries (a folder or the ticked documents), so a small folder still gets its own best `limit`."""
        if not len(self.vectors):
            return []
        q = self.embedder.embed([query], query=True)[0]
        sims = self.vectors @ q
        if only is not None and len(only) == len(sims):
            sims = np.where(only, sims, -np.inf)
        top = np.argsort(-sims)[:limit]
        return [(int(i), float(sims[i])) for i in top if sims[i] >= self.MIN_SCORE]


def _load(path: Path) -> dict[str, np.ndarray]:
    try:
        with np.load(path, allow_pickle=False) as z:
            return dict(zip(z["keys"].tolist(), z["vecs"].astype(np.float32), strict=True))
    except (OSError, KeyError, ValueError):
        return {}


def _save(path: Path, vecs: dict[str, np.ndarray]) -> None:
    if not vecs:
        return
    keys = np.array(list(vecs), dtype="U16")
    tmp = path.with_name(path.name + ".tmp.npz")
    np.savez_compressed(tmp, keys=keys, vecs=np.stack(list(vecs.values())).astype(np.float16))
    tmp.replace(path)


def attach(index: Index, embedder: Embedder | None = None, on_progress=None) -> Embedder | None:
    """Give `index` meaning search when it's switched on (Config.meaning_search) and the model is downloaded.
    Returns the embedder it used (started if it wasn't), or None when meaning search is off or unavailable."""
    from .config import Config

    if index.meaning is not None:
        return embedder
    if not Config.load().meaning_search or model_path() is None or not index.entries:
        return None
    embedder = embedder or Embedder()
    index.meaning = Meaning.build(index, embedder, on_progress)
    return embedder
