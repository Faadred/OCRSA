"""Bring Your Own OCR Model: user-configured external vision APIs and local GGUF vision models.

Custom engines are stored in ``data_dir() / "custom_engines.json"`` and expose the same ``Engine``
interface as built-in models, so the pipeline, library, daemon, CLI, and UI treat them interchangeably.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Self

from PIL import Image

from .. import data_dir
from ..document import Block
from ..errors import OcrsaError
from ..server import Completion, LlamaServer, image_data_url
from . import nuqta
from .base import Engine, EngineFiles, mean_prob

DEFAULT_CUSTOM_OCR_PROMPT = (
    "OCR this document page accurately in reading order (Arabic and English). "
    "Return clean Markdown using headings, paragraphs, lists, and HTML <table> elements for tables. "
    "Include only the text and diacritics visible in the image without commentary."
)
MAX_NEW_TOKENS = 8192


@dataclass
class CustomEngineSpec:
    id: str = ""
    name: str = ""
    kind: str = "api"  # "api" | "gguf"
    model_path: str = ""
    mmproj_path: str = ""
    url: str = ""
    model: str = ""
    api_key: str = ""
    prompt: str = ""
    description: str = ""
    parallel: int = 2
    ctx_per_slot: int = 8192


def custom_engines_path() -> Path:
    return data_dir() / "custom_engines.json"


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if slug:
        return slug[:40]
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return f"model-{digest}"


def _write_specs(specs: list[CustomEngineSpec]) -> None:
    path = custom_engines_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps([asdict(s) for s in specs], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_custom_engines() -> list[CustomEngineSpec]:
    path = custom_engines_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(raw, list):
        return []
    valid_keys = {f.name for f in fields(CustomEngineSpec)}
    specs: list[CustomEngineSpec] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        filtered = {k: v for k, v in item.items() if k in valid_keys}
        try:
            spec = CustomEngineSpec(**filtered)
        except TypeError:
            continue
        if spec.id and spec.name:
            specs.append(spec)
    return specs


def save_custom_engine(spec: CustomEngineSpec) -> CustomEngineSpec:
    name = (spec.name or "").strip()
    if not name:
        raise ValueError("Custom engine name is required.")
    kind = (spec.kind or "").strip().lower()
    if kind not in ("api", "gguf"):
        raise ValueError(f"Custom engine kind must be 'api' or 'gguf', got {spec.kind!r}.")

    url = (spec.url or "").strip()
    model_path = (spec.model_path or "").strip()
    mmproj_path = (spec.mmproj_path or "").strip()
    if kind == "api":
        if not url or not url.lower().startswith(("http://", "https://")):
            raise ValueError("API base URL must start with http:// or https://.")
    else:
        if not model_path or not mmproj_path:
            raise ValueError("Both model_path (.gguf) and mmproj_path (.gguf) are required.")

    try:
        parallel = max(1, int(spec.parallel))
    except (TypeError, ValueError) as exc:
        raise ValueError("parallel must be a positive integer.") from exc
    try:
        ctx_per_slot = max(512, int(spec.ctx_per_slot))
    except (TypeError, ValueError) as exc:
        raise ValueError("ctx_per_slot must be an integer >= 512.") from exc

    existing = load_custom_engines()
    eid = (spec.id or "").strip()
    if eid:
        if not eid.startswith("custom:"):
            eid = f"custom:{_slugify(eid)}"
    else:
        base = f"custom:{_slugify(name)}"
        used = {s.id for s in existing}
        eid = base
        n = 2
        while eid in used:
            eid = f"{base}-{n}"
            n += 1

    saved = CustomEngineSpec(
        id=eid,
        name=name,
        kind=kind,
        model_path=model_path,
        mmproj_path=mmproj_path,
        url=url,
        model=(spec.model or "").strip(),
        api_key=(spec.api_key or "").strip(),
        prompt=(spec.prompt or "").strip(),
        description=(spec.description or "").strip(),
        parallel=parallel,
        ctx_per_slot=ctx_per_slot,
    )

    updated = False
    for i, item in enumerate(existing):
        if item.id == saved.id:
            existing[i] = saved
            updated = True
            break
    if not updated:
        existing.append(saved)
    _write_specs(existing)
    return saved


def delete_custom_engine(engine_id: str) -> bool:
    existing = load_custom_engines()
    remaining = [s for s in existing if s.id != engine_id]
    if len(remaining) == len(existing):
        return False
    _write_specs(remaining)
    return True


def _completions_url(base_url: str) -> str:
    clean = base_url.strip().rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    if clean.endswith("/v1"):
        return f"{clean}/chat/completions"
    return f"{clean}/v1/chat/completions"


class RemoteVisionServer:
    """OpenAI-compatible multimodal HTTP client, duck-type compatible with ``LlamaServer``."""

    def __init__(
        self,
        url: str,
        model: str = "",
        api_key: str = "",
        parallel: int = 2,
    ) -> None:
        self.url = url.strip().rstrip("/")
        self.model = model.strip()
        self.api_key = api_key.strip()
        self.parallel = max(1, int(parallel))
        self.running = False

    def start(self, timeout: float = 30) -> None:
        if not self.url:
            raise OcrsaError("Custom vision API URL is empty.")
        self.running = True

    def stop(self) -> None:
        self.running = False

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    def chat(
        self,
        image: Image.Image,
        prompt: str,
        max_tokens: int = MAX_NEW_TOKENS,
        temperature: float = 0.0,
        logprobs: bool = False,
        system: str | None = None,
        timeout: float = 900,
        extra: dict | None = None,
    ) -> Completion:
        content = [{"type": "image_url", "image_url": {"url": image_data_url(image)}}]
        if prompt:
            content.append({"type": "text", "text": prompt})
        messages = [{"role": "user", "content": content}]
        if system:
            messages.insert(0, {"role": "system", "content": system})

        body: dict = {
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            **(extra or {}),
        }
        if self.model:
            body["model"] = self.model
        if logprobs:
            body["logprobs"] = True

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(
            _completions_url(self.url),
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise OcrsaError(f"Custom OCR API error {e.code}: {e.read()[:300]!r}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise OcrsaError(f"Custom OCR API unreachable: {e}") from e

        choice = resp["choices"][0]
        message = choice.get("message") or {}
        raw_content = message.get("content") or ""
        if isinstance(raw_content, list):
            raw_content = "".join(part.get("text", "") for part in raw_content if isinstance(part, dict))
        lp = (choice.get("logprobs") or {}).get("content") or []
        return Completion(
            text=raw_content,
            finish_reason=choice.get("finish_reason") or "",
            completion_tokens=(resp.get("usage") or {}).get("completion_tokens", 0),
            token_logprobs=[(t.get("token", ""), t.get("logprob", 0.0)) for t in lp],
        )


class CustomEngine(Engine):
    """Engine wrapper for a user-defined ``CustomEngineSpec``."""

    route_tables = False
    commercial = True

    def __init__(self, spec: CustomEngineSpec) -> None:
        self.spec = spec
        self.id = spec.id
        self.name = spec.name
        self.kind = spec.kind
        self.url = spec.url
        self.model = spec.model
        self.model_path = spec.model_path
        self.mmproj_path = spec.mmproj_path
        self.parallel = max(1, int(spec.parallel))
        self.ctx_per_slot = max(512, int(spec.ctx_per_slot))
        self.files = EngineFiles(
            "",
            Path(spec.model_path).name if spec.model_path else "",
            Path(spec.mmproj_path).name if spec.mmproj_path else "",
            size_mb=0,
        )
        self.license = "Custom user-provided model"
        if spec.description:
            self.accuracy_note = spec.description
        elif spec.kind == "api":
            target = spec.model or spec.url
            self.accuracy_note = f"Custom API · {target}"
        else:
            self.accuracy_note = f"Custom GGUF · {Path(spec.model_path).name}"

    def model_dir(self) -> Path:
        if self.spec.model_path:
            return Path(self.spec.model_path).parent
        return data_dir() / "models" / "custom"

    @property
    def installed(self) -> bool:
        if self.spec.kind == "api":
            return bool(self.spec.url.strip())
        return (
            bool(self.spec.model_path and self.spec.mmproj_path)
            and Path(self.spec.model_path).exists()
            and Path(self.spec.mmproj_path).exists()
        )

    def make_server(self, log: Path | None = None, cfg=None, hw=None):
        if self.spec.kind == "api":
            return RemoteVisionServer(
                url=self.spec.url,
                model=self.spec.model,
                api_key=self.spec.api_key,
                parallel=self.parallel,
            )
        from ..hardware import runtime_for

        rt = runtime_for(self, cfg=cfg, hw=hw)
        return LlamaServer(
            Path(self.spec.model_path),
            Path(self.spec.mmproj_path),
            parallel=rt.parallel,
            ctx_per_slot=rt.ctx_per_slot,
            extra_args=list(rt.extra_args),
            log=log,
            gpu_layers=rt.gpu_layers,
        )

    def read_page(self, server, image: Image.Image) -> list[Block]:
        rgb = image.convert("RGB")
        prompt = self.spec.prompt.strip() or DEFAULT_CUSTOM_OCR_PROMPT
        out = server.chat(
            rgb,
            prompt,
            max_tokens=MAX_NEW_TOKENS,
            temperature=0.0,
            logprobs=self.confidence,
        )
        text = nuqta.clean(out.text)
        blocks = nuqta.markdown_blocks(nuqta.trim_loops(text), text, out.token_logprobs)
        if not blocks and text.strip():
            return [
                Block(
                    "text",
                    (0.0, 0.0, float(rgb.width), float(rgb.height)),
                    text.strip(),
                    mean_prob([lp for _, lp in out.token_logprobs]),
                )
            ]
        nuqta.estimate_boxes(rgb, blocks)
        return blocks


def custom_engine_by_id(engine_id: str) -> CustomEngine | None:
    if not engine_id.startswith("custom:"):
        return None
    for spec in load_custom_engines():
        if spec.id == engine_id:
            return CustomEngine(spec)
    return None
