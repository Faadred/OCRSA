"""Ask a question about the library: find the passages, let a local LLM answer from them only, with citations.

    answer = ask("ما مدة الإفصاح للهيئة؟")      # uses the settings in data/config.json
    print(answer.text)                          # "... [1] ... [2]"
    for n, hit in answer.sources: ...           # [n] -> document, page, block

Two ways to run the language model, both on this PC (Config.llm_mode):
- "builtin": OCRSA runs a chat .gguf with its bundled llama-server (`LocalLLM`), with our own settings
  (context, GPU layers, extra flags). The app keeps it loaded between questions and unloads it before reading.
- "external": any OpenAI-compatible server already running (LM Studio, Ollama, llama-server), e.g.
  http://localhost:1234/v1.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Self

from .errors import OcrsaError
from .search import Hit, Index

if TYPE_CHECKING:
    from .config import Config

SYSTEM = (
    "أنت مساعد يجيب عن الأسئلة من مستندات المستخدم فقط. "
    "استخدم المقاطع المرقّمة المعطاة وحدها، ولا تضف معلومات من خارجها. "
    "بعد كل معلومة اذكر رقم المقطع بين قوسين مربعين مثل [1] أو [2][3]. "
    "إذا لم تكن الإجابة في المقاطع فقل ذلك بوضوح. أجب بلغة السؤال، باختصار ودقة."
)


@dataclass
class Answer:
    question: str
    text: str
    sources: list[tuple[int, Hit]] = field(default_factory=list)  # (citation number, hit)


# ---------------------------------------------------------------------------------------------- passages
def build_prompt(question: str, hits: list[Hit]) -> str:
    parts = []
    for n, h in enumerate(hits, start=1):
        where = f"{h.doc_name}، صفحة {h.page + 1}" + (f"، {h.section}" if h.section else "")
        parts.append(f"[{n}] ({where})\n{h.snippet}")
    return "المقاطع:\n\n" + "\n\n".join(parts) + f"\n\nالسؤال: {question}"


PASSAGE_CHARS = 1500


def find_passages(index: Index, question: str, k: int) -> list[Hit]:
    """The k best blocks, each as a passage: the whole block (all rows of a table), then the blocks after it on
    the same page up to PASSAGE_CHARS, so "the following:" comes with the list that follows it."""
    blocks: dict[tuple[str, int], dict[int, list[str]]] = {}  # (doc, page) -> block -> texts (table rows)
    labels: dict[tuple[str, int, int], str] = {}
    for e in index.entries:
        blocks.setdefault((e.doc_folder, e.page), {}).setdefault(e.block, []).append(e.text)
        labels[(e.doc_folder, e.page, e.block)] = e.label
    out: list[Hit] = []
    covered: set[tuple[str, int, int]] = set()  # blocks already inside an earlier passage
    for h in index.search(question, limit=k * 3):
        if len(out) == k:
            break
        if (h.doc_folder, h.page, h.block) in covered:
            continue
        page = blocks.get((h.doc_folder, h.page), {})
        text = "\n".join(page.get(h.block, [h.snippet]))
        covered.add((h.doc_folder, h.page, h.block))
        for b in sorted(i for i in page if i > h.block):
            if len(text) >= PASSAGE_CHARS or labels[(h.doc_folder, h.page, b)] in ("title", "section_header"):
                break
            text += "\n" + "\n".join(page[b])
            covered.add((h.doc_folder, h.page, b))
        h.snippet = text[:PASSAGE_CHARS]
        out.append(h)
    return out


# ---------------------------------------------------------------------------------------------- citations
_CITE = re.compile(r"\[(\d+(?:\s*[,،]\s*\d+)*)\]")


def cited_numbers(text: str) -> list[int]:
    """Citation numbers in the order they first appear: "[2] … [1][2]" -> [2, 1]. Arabic digits count too."""
    seen: list[int] = []
    for m in _CITE.finditer(text):
        for part in re.split(r"[,،]", m.group(1)):
            n = int(part.strip())
            if n not in seen:
                seen.append(n)
    return seen


def link_citations(text: str, valid: set[int]) -> str:
    """Markdown with every [n] (and [1, 2]) turned into a link "cite:n"; numbers not in `valid` stay plain."""

    def repl(m: re.Match) -> str:
        nums = [int(p.strip()) for p in re.split(r"[,،]", m.group(1))]
        if not all(n in valid for n in nums):
            return m.group(0)
        return "".join(f"[\\[{n}\\]](cite:{n})" for n in nums)

    return _CITE.sub(repl, text)


# ---------------------------------------------------------------------------------------------- models
def find_models(folder: str | Path) -> list[Path]:
    """Chat .gguf files under `folder` (any depth), skipping vision projectors and the later parts of split
    models. LM Studio's models folder works as is."""
    root = Path(folder)
    if not folder or not root.is_dir():
        return []
    out = []
    for p in root.rglob("*.gguf"):
        name = p.name.lower()
        if "mmproj" in name or any(part.startswith(".") for part in p.relative_to(root).parts[:-1]):
            continue
        split = re.search(r"-(\d{5})-of-\d{5}\.gguf$", name)
        if split and split.group(1) != "00001":
            continue
        try:
            if p.stat().st_size < 50_000_000:  # tokenizer-only / draft stubs
                continue
        except OSError:
            continue
        out.append(p)
    return sorted(out, key=lambda p: str(p).lower())


def lmstudio_models_dir() -> str:
    """LM Studio's models folder, if LM Studio is installed (so its downloads can be reused), else ""."""
    home_dir = Path.home()
    homes = []
    try:
        homes.append(Path((home_dir / ".lmstudio-home-pointer").read_text(encoding="utf-8").strip()))
    except OSError:
        pass
    homes += [home_dir / ".lmstudio", home_dir / ".cache" / "lm-studio"]
    for home in homes:
        try:
            folder = json.loads((home / "settings.json").read_text(encoding="utf-8")).get(
                "downloadsFolder", ""
            )
        except (OSError, ValueError, AttributeError):
            folder = ""
        for d in (folder, home / "models"):
            if d and Path(d).is_dir():
                return str(d)
    return ""


def server_models(url: str, timeout: float = 5, api_key: str = "") -> list[str]:
    """Model ids an OpenAI-compatible server offers (also a connection test)."""
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    req = urllib.request.Request(url.rstrip("/") + "/models", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
    except (OSError, ValueError) as e:
        raise OcrsaError(f"Can't reach {url}: {e}") from e
    return [m.get("id", "") for m in data.get("data", []) if m.get("id")]


# ---------------------------------------------------------------------------------------------- chat
def chat(
    url: str,
    system: str,
    user: str,
    model: str = "",
    max_tokens: int = 1024,
    temperature: float = 0.1,
    think: bool | None = None,
    on_text: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    timeout: float = 600,
    api_key: str = "",
    history: list[tuple[str, str]] | None = None,
) -> str:
    """One chat request, streamed. Returns the answer without any thinking; `on_text` gets the answer so far each
    time it grows. `think=False` asks reasoning models to answer straight away."""
    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    if history:
        for prev_q, prev_a in history[-3:]:
            messages.append({"role": "user", "content": prev_q})
            messages.append({"role": "assistant", "content": prev_a})
    messages.append({"role": "user", "content": user})
    body: dict = {
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    if model:
        body["model"] = model
    if think is False:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers=headers,
    )
    shown, raw, finish = "", "", ""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for line in r:
                if cancel is not None and cancel.is_set():
                    break
                line = line.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    choice = json.loads(data)["choices"][0]
                except (ValueError, KeyError, IndexError):
                    continue
                finish = choice.get("finish_reason") or finish
                raw += (choice.get("delta") or {}).get("content") or ""  # reasoning_content is skipped
                visible = _visible(raw)
                if on_text and visible != shown:
                    on_text(visible)
                    shown = visible
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        raise OcrsaError(f"The language model at {url} refused the request ({e.code}): {detail}") from e
    except OSError as e:
        raise OcrsaError(f"Can't reach the language model at {url}: {e}") from e
    text = _visible(raw).strip()
    if not text and finish == "length":
        raise OcrsaError(
            "The model used up the answer length while thinking. Raise the answer length or turn thinking off."
        )
    return text


def _visible(raw: str) -> str:
    """Text without <think>…</think> (servers that leave thinking in the content, e.g. some LM Studio setups)."""
    s = raw.lstrip()
    if s.startswith("<think>"):
        return s.split("</think>", 1)[1] if "</think>" in s else ""
    if "</think>" in s:  # template opened the think tag itself
        return s.split("</think>", 1)[1]
    return raw


# ---------------------------------------------------------------------------------------------- built-in server
class LocalLLM:
    """A chat .gguf served by the bundled llama-server (text only, one conversation at a time)."""

    def __init__(
        self,
        gguf: str | Path,
        ctx: int = 16384,
        gpu_layers: int = 99,
        extra_args: str = "",
        think: bool = False,
        log: Path | None = None,
    ):
        self.gguf, self.ctx, self.gpu_layers = Path(gguf), ctx, gpu_layers
        self.extra_args, self.think, self.log = extra_args, think, log
        self._proc: subprocess.Popen | None = None
        self._log_fh = None
        self.url = ""

    @classmethod
    def from_config(cls, cfg: Config) -> LocalLLM:
        from . import data_dir

        logs = data_dir() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        return cls(cfg.llm_gguf, cfg.llm_ctx, cfg.llm_gpu_layers, cfg.llm_extra_args, cfg.llm_think,
                   log=logs / "llama-llm.log")  # fmt: skip

    @property
    def key(self) -> tuple:
        """Settings that need a restart when they change."""
        return (str(self.gguf), self.ctx, self.gpu_layers, self.extra_args, self.think)

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def command(self, port: int) -> list[str]:
        from . import llama_server_exe

        cmd = [str(llama_server_exe()), "-m", str(self.gguf), "-ngl", str(self.gpu_layers),
               "--host", "127.0.0.1", "--port", str(port), "-c", str(self.ctx), "-np", "1",
               "--no-webui", "--jinja"]  # fmt: skip
        if not self.think:
            cmd += ["--reasoning", "off"]
        return cmd + split_args(self.extra_args)

    def start(self, timeout: float = 900) -> None:
        from . import llama_server_exe, proc
        from .server import _free_port

        if self.running:
            return
        if not self.gguf.is_file():
            raise OcrsaError(f"Language model file not found: {self.gguf}")
        if not llama_server_exe().exists():
            raise OcrsaError(f"Missing file: {llama_server_exe()}")
        port = _free_port()
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            self._log_fh = self.log.open("w", encoding="utf-8")
            out = self._log_fh
        else:
            self._log_fh = None
            out = subprocess.DEVNULL
        try:
            self._proc = proc.popen(self.command(port), stdout=out, stderr=subprocess.STDOUT)
        except Exception:
            self._close_log()
            raise
        self.url = f"http://127.0.0.1:{port}/v1"
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc.poll() is not None:
                self._proc = None
                raise OcrsaError("The language model stopped while loading." + self._log_tail())
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                    if r.status == 200:
                        return
            except OSError:
                pass
            time.sleep(0.5)
        self.stop()
        raise OcrsaError("The language model didn't start in time.")

    def _close_log(self) -> None:
        if self._log_fh is not None:
            try:
                self._log_fh.close()
            except OSError:
                pass
            self._log_fh = None

    def stop(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()  # TerminateProcess on Windows (never a console-wide Ctrl+C)
            try:
                self._proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        self._close_log()

    def _log_tail(self) -> str:
        try:
            lines = [
                ln for ln in self.log.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()
            ]
        except (OSError, AttributeError):
            return ""
        errors = [ln for ln in lines if " E " in ln or "error" in ln.lower()] or lines
        return "\n" + "\n".join(errors[-3:])

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()


def split_args(text: str) -> list[str]:
    """Extra flags typed by the user; keeps Windows paths (backslashes) intact, strips quotes."""
    return [a.strip("\"'") for a in shlex.split(text, posix=False)] if text.strip() else []


# ---------------------------------------------------------------------------------------------- asking
def answer(
    question: str,
    index: Index,
    cfg: Config,
    llm: LocalLLM | None = None,
    on_status: Callable[[str], None] | None = None,
    on_text: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    history: list[tuple[str, str]] | None = None,
) -> Answer:
    """Find passages and let the configured model answer from them. `llm`: a built-in server to reuse (it's
    started if needed and left running); without one, a temporary server is started and stopped.
    `on_status` gets "searching", "loading" (built-in model starting) and "answering"."""
    status = on_status or (lambda _: None)
    status("searching")
    hits = find_passages(index, question, cfg.llm_passages)
    if not hits:
        return Answer(question, "لم أجد في المستندات ما يتعلق بهذا السؤال." if _is_ar(question) else
                      "I found nothing about this in your documents.")  # fmt: skip
    prompt = build_prompt(question, hits)
    kw = {"max_tokens": cfg.llm_max_tokens, "temperature": cfg.llm_temperature, "think": cfg.llm_think,
          "on_text": on_text, "cancel": cancel, "history": history}  # fmt: skip
    if cfg.llm_mode == "external":
        if not cfg.llm_url.strip():
            raise OcrsaError("No server address set for the language model (Settings).")
        status("answering")
        text = chat(cfg.llm_url.strip(), SYSTEM, prompt, model=cfg.llm_model, api_key=cfg.llm_api_key, **kw)
    else:
        if not cfg.llm_gguf:
            raise OcrsaError("No language model chosen yet: pick a .gguf file in Settings.")
        own = llm is None
        llm = llm or LocalLLM.from_config(cfg)
        try:
            if not llm.running:
                status("loading")
                llm.start()
            status("answering")
            text = chat(llm.url, SYSTEM, prompt, **kw)
        finally:
            if own:
                llm.stop()
    return Answer(question, text, list(enumerate(hits, start=1)))


def ask(
    question: str,
    index: Index | None = None,
    url: str | None = None,
    gguf: str | None = None,
    k: int | None = None,
) -> Answer:
    """Command-line entry: the saved settings, with optional overrides (`url` -> external, `gguf` -> built-in)."""
    from .config import Config

    cfg = Config.load()
    if url:
        cfg.llm_mode, cfg.llm_url = "external", url
    elif gguf:
        cfg.llm_mode, cfg.llm_gguf = "builtin", gguf
    if k:
        cfg.llm_passages = k
    from .embed import attach

    index = index or Index.from_library()
    emb = attach(index)  # meaning search too, when its model is downloaded
    try:
        return answer(question, index, cfg)
    finally:
        if emb:
            emb.stop()


def _is_ar(text: str) -> bool:
    return any("؀" <= ch <= "ۿ" for ch in text)
