"""OCR engines: each turns one page image into blocks, using a GGUF model served by llama-server
or a user-configured external vision API.

Add an engine by subclassing `Engine` and listing it in ENGINES. The rest of the app (pipeline, exports, UI)
only sees `Block`s, so engines are interchangeable.

Community engines display their real model names (Nuqta, ATHR-OCR-v1, Surya 2, dots.mocr); the user's
fine-tuned model keeps the `OCRSA` brand. A build to sell sets OCRSA_COMMERCIAL=1, which hides the
engines whose licence doesn't allow it (Surya, ATHR).
"""

from __future__ import annotations

import os

from .athr import Athr08B, Athr08BLite
from .base import Engine, EngineFiles
from .custom import CustomEngine, custom_engine_by_id, load_custom_engines
from .dots import DotsMocr
from .nuqta import Nuqta08B, Nuqta08BLite, Nuqta4B, Nuqta4BLite
from .surya import Surya2, SuryaTuned

ENGINES: dict[str, type[Engine]] = {
    e.id: e
    for e in (
        Nuqta4B,
        Nuqta4BLite,
        Athr08B,
        Athr08BLite,
        SuryaTuned,
        Nuqta08B,
        Nuqta08BLite,
        Surya2,
        DotsMocr,
    )
}
# Nuqta 4B since 2026-11-06: the most accurate here (public 95.2, Saudi 94.2, tables, bank statements) and Apache-2.0,
# so it can ship in a paid product. Downloaded on first use.
DEFAULT_ENGINE = Nuqta4B.id


def commercial_build() -> bool:
    return os.environ.get("OCRSA_COMMERCIAL", "") not in ("", "0")


def all_engines() -> dict[str, Engine]:
    """Return all instantiated built-in engines followed by user-configured custom engines."""
    out: dict[str, Engine] = {eid: cls() for eid, cls in ENGINES.items()}
    for spec in load_custom_engines():
        out[spec.id] = CustomEngine(spec)
    return out


def get_engine(engine_id: str) -> Engine:
    if engine_id in ENGINES:
        return ENGINES[engine_id]()
    custom = custom_engine_by_id(engine_id)
    if custom is not None:
        return custom
    raise KeyError(f"Unknown engine {engine_id!r}; choose from {', '.join(ENGINES)}")


def shown_engines() -> list[str]:
    """The engines the user can choose in Settings, best first. Hidden: engines that ship with OCRSA only and aren't
    here (the tuned Surya unless OCRSA_MODEL_REPO is set), the original Surya when the tuned one is here (same job,
    less accurate), dots.mocr (only the table helper of the original Surya now), and in a build to sell, engines not
    licensed for it."""
    out = []
    for eid, cls in ENGINES.items():
        e = cls()
        if eid == DotsMocr.id or (commercial_build() and not cls.commercial):
            continue
        if not e.installed and not e.files.repo:
            continue
        if eid == Surya2.id and SuryaTuned().installed and not commercial_build():
            continue
        out.append(eid)
    return out


def ui_engines(hw=None) -> list[str]:
    """At most 2-3 clean built-in engine choices for the UI (auto-picking Q4 vs Q8 from hardware),
    followed by any user-configured custom engines (`custom:*`):
    - Fast / Normal PC: athr08b (or athr08b_q4 on CPU; nuqta08b/nuqta08b_q4 when commercial_build())
    - Most Accurate: nuqta4b (on 10+ GB GPU) or nuqta4b_q4 (on smaller machines)
    - Charts: surya2_ocrsa (only when locally installed and not commercial_build())
    Ordered with the hardware-recommended tier first."""
    from ..hardware import detect_hardware

    hw = hw or detect_hardware()
    comm = commercial_build()
    fast_id = (
        ("nuqta08b_q4" if comm else "athr08b_q4")
        if hw.profile == "cpu"
        else ("nuqta08b" if comm else "athr08b")
    )
    accurate_id = "nuqta4b" if hw.profile == "high" else "nuqta4b_q4"
    order = [accurate_id, fast_id] if hw.profile in ("high", "medium") else [fast_id, accurate_id]
    if not comm and SuryaTuned().installed:
        order.append(SuryaTuned.id)
    picks = [eid for eid in order if eid in ENGINES]
    for spec in load_custom_engines():
        picks.append(spec.id)
    return list(dict.fromkeys(picks))


__all__ = [
    "DEFAULT_ENGINE",
    "ENGINES",
    "Engine",
    "EngineFiles",
    "all_engines",
    "commercial_build",
    "get_engine",
    "shown_engines",
    "ui_engines",
]
