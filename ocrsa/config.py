"""App settings shared by the window and the command line (data/config.json)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from . import data_dir
from .engines import DEFAULT_ENGINE


@dataclass
class Config:
    ui_lang: str = "ar"  # "ar" | "en"
    engine: str = DEFAULT_ENGINE
    export_formats: list[str] = field(default_factory=lambda: ["docx", "xlsx", "md"])
    last_dir: str = ""
    low_confidence: float = 0.85  # blocks below this are outlined for checking
    check_marks: bool = True  # outline unsure blocks; off = faster reading (Nuqta skips per-token confidence)
    redact: bool = False  # mask personal data (IDs, phones, IBANs, cards, e-mails) when exporting
    # "Ask": a local language model answers from the library. Built-in = OCRSA runs a chat .gguf with its own
    # llama-server; external = any OpenAI-compatible server already running (LM Studio, Ollama, llama-server).
    llm_mode: str = "builtin"  # "builtin" | "external"
    llm_models_dir: str = ""  # folder scanned for .gguf chat models (e.g. LM Studio's models folder)
    llm_gguf: str = ""  # the chosen .gguf (built-in)
    llm_ctx: int = 16384  # context size (built-in)
    llm_gpu_layers: int = 99  # layers on the GPU, 99 = all (built-in)
    llm_extra_args: str = ""  # more llama-server flags, e.g. "--flash-attn on -ctk q8_0" (built-in)
    llm_url: str = "http://localhost:1234/v1"  # external server address
    llm_model: str = ""  # model id on the external server ("" = whatever it has loaded)
    llm_api_key: str = ""  # optional Bearer token for external/cloud OpenAI-compatible servers
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1024  # longest answer
    llm_think: bool = False  # let reasoning models think before answering (slower)
    llm_passages: int = 6  # passages from the library given to the model
    meaning_search: bool = True  # also search by meaning (embeddings) when the search model is downloaded
    table_engine: str = "dots_mocr"  # re-read pages with a table with this engine ("" = off)
    hardware_mode: str = "auto"  # "auto" | "high" | "medium" | "lite" | "cpu"
    ocr_gpu_layers: int = -1  # -1 = auto from hardware profile, 0 = CPU only, 99 = all GPU
    ocr_parallel: int = 0  # 0 = auto from hardware profile
    auto_deskew: bool = False  # straighten tilted scans/photos before reading
    ui_theme: str = "dark"  # "dark" | "light"
    onboarding_done: bool = False  # first-run hardware preset dialog shown or skipped

    @classmethod
    def load(cls) -> Config:
        try:
            raw = json.loads((data_dir() / "config.json").read_text(encoding="utf-8"))
            if "llm_mode" not in raw and raw.get("llm_url") and not raw.get("llm_gguf"):
                raw["llm_mode"] = "external"  # settings from before the mode switch existed
            return cls(**{k: v for k, v in raw.items() if k in cls.__dataclass_fields__})
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self) -> None:
        path = data_dir() / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)
