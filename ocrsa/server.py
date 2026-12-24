"""Run llama.cpp's llama-server for one OCR model and talk to it (OpenAI-style chat API).

One server per engine, started on demand, on a free local port, with all layers on the GPU. Several pages
go in flight at once (`parallel` slots); that's where most of the speed comes from.
"""

from __future__ import annotations

import base64
import io
import json
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from PIL import Image

from . import llama_server_exe, proc
from .errors import OcrsaError


@dataclass
class Completion:
    text: str
    finish_reason: str
    completion_tokens: int
    token_logprobs: list[tuple[str, float]]  # (token text, logprob) when requested, else []


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def image_data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class LlamaServer:
    def __init__(
        self,
        model: Path,
        mmproj: Path,
        parallel: int = 4,
        ctx_per_slot: int = 12288,
        extra_args: list[str] | None = None,
        log: Path | None = None,
        gpu_layers: int = 99,
    ):
        self.model, self.mmproj = Path(model), Path(mmproj)
        self.parallel = parallel
        self.ctx = ctx_per_slot * parallel
        self.gpu_layers = gpu_layers
        self.extra_args = extra_args or []
        self.log = log
        self.port = 0
        self._proc: subprocess.Popen | None = None
        self._log_fh = None

    # ---- lifecycle
    def start(self, timeout: float = 300) -> None:
        if self.running:
            return
        exe = llama_server_exe()
        for f in (exe, self.model, self.mmproj):
            if not f.exists():
                raise OcrsaError(f"Missing file: {f}")
        self.port = _free_port()
        cmd = [
            str(exe), "-m", str(self.model), "--mmproj", str(self.mmproj),
            "-ngl", str(self.gpu_layers), "--host", "127.0.0.1", "--port", str(self.port),
            "-np", str(self.parallel), "-c", str(self.ctx), "--no-webui", *self.extra_args,
        ]  # fmt: skip
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            self._log_fh = self.log.open("w", encoding="utf-8")
            out = self._log_fh
        else:
            self._log_fh = None
            out = subprocess.DEVNULL
        try:
            self._proc = proc.popen(cmd, stdout=out, stderr=subprocess.STDOUT)
        except Exception:
            self._close_log()
            raise
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._proc.poll() is not None:
                raise OcrsaError(f"The OCR engine stopped while starting (see {self.log or 'its log'}).")
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=2) as r:
                    if r.status == 200:
                        return
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
                pass
            time.sleep(0.5)
        self.stop()
        raise OcrsaError("The OCR engine didn't start in time.")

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
                self._proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        self._close_log()

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    # ---- requests
    def chat(
        self,
        image: Image.Image,
        prompt: str,
        max_tokens: int = 8192,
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
        body = {"messages": messages, "max_tokens": max_tokens, "temperature": temperature, **(extra or {})}
        if logprobs:
            body["logprobs"] = True
        req = urllib.request.Request(
            f"{self.url}/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                resp = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise OcrsaError(f"OCR engine error {e.code}: {e.read()[:300]!r}") from e
        choice = resp["choices"][0]
        lp = (choice.get("logprobs") or {}).get("content") or []
        return Completion(
            text=choice["message"].get("content") or "",
            finish_reason=choice.get("finish_reason") or "",
            completion_tokens=(resp.get("usage") or {}).get("completion_tokens", 0),
            token_logprobs=[(t.get("token", ""), t.get("logprob", 0.0)) for t in lp],
        )
