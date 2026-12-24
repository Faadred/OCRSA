"""Thin stdlib HTTP client for discovering and calling a running OCRSA daemon."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .daemon import daemon_info_path
from .errors import OcrsaError


def discover_daemon(timeout: float = 0.5) -> str | None:
    """Return the URL of a reachable OCRSA daemon (from OCRSA_DAEMON_URL or data/daemon.json), or None."""
    candidates: list[str] = []
    env_url = os.environ.get("OCRSA_DAEMON_URL", "").strip()
    if env_url:
        candidates.append(env_url.rstrip("/"))
    info_file = daemon_info_path()
    if info_file.is_file():
        try:
            raw = json.loads(info_file.read_text(encoding="utf-8"))
            if raw.get("url"):
                candidates.append(str(raw["url"]).rstrip("/"))
        except (OSError, ValueError):
            pass
    for url in candidates:
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=timeout) as r:
                if r.status == 200:
                    return url
        except OSError:
            continue
    return None


class DaemonClient:
    def __init__(self, url: str, token: str = "", timeout: float = 600.0):
        self.url = url.rstrip("/")
        self.token = token or os.environ.get("OCRSA_DAEMON_TOKEN", "")
        self.timeout = timeout

    def _headers(self, has_body: bool = False) -> dict[str, str]:
        h: dict[str, str] = {}
        if has_body:
            h["Content-Type"] = "application/json"
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        qs = ""
        if params:
            clean = {k: v for k, v in params.items() if v is not None and v != ""}
            if clean:
                qs = "?" + urllib.parse.urlencode(clean)
        req = urllib.request.Request(f"{self.url}{path}{qs}", headers=self._headers())
        return self._send(req)

    def post(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        raw = json.dumps(body or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            f"{self.url}{path}",
            data=raw,
            headers=self._headers(has_body=True),
            method="POST",
        )
        return self._send(req)

    def _send(self, req: urllib.request.Request) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                msg = json.loads(raw).get("error", raw)
            except ValueError:
                msg = raw
            raise OcrsaError(f"OCRSA daemon error ({e.code}): {msg}") from e
        except OSError as e:
            raise OcrsaError(f"Can't reach OCRSA daemon at {self.url}: {e}") from e
