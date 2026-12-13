"""HTTP client for research collections: every response kept as it came, with sha256 in a manifest, resumable and polite.

Shared by the B3 listed-companies events and the BCB SGS series (and any later collector). Before this module each collector in
versionado/research/*/coletar_*.py had its own copy of these rules:
- responses saved as received under <folder>/respostas/<name>.json, only after checking they are JSON and with an atomic write; a saved
  response is reused unless the caller asks for a fresh one (reuse=False, for a period still open), so a collection resumes without
  repeating requests (the manifest lists every file with its sha256);
- a minimum interval between requests;
- retries: HTTP 429 waits the server's Retry-After when given (else a long, growing wait); 5xx and network errors wait a short,
  growing time; other 4xx are not retried; every retry is recorded.
"""
from __future__ import annotations

import base64
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from marketdata.utils.files import atomic_write_bytes

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MarketData/1.0 (pesquisa academica)"


def _is_json(body: bytes) -> bool:
    """Readable by get_json; an empty body is a valid answer of these services (no data)."""
    try:
        text = body.decode("utf-8").strip()
        if text:
            json.loads(text)
    except ValueError:
        return False
    return True


class SnapshotClient:
    def __init__(self, folder: Path, min_interval: float = 0.6, attempts: int = 6, timeout: float = 60.0,
                 transport: Optional[httpx.BaseTransport] = None, sleep: Callable[[float], None] = time.sleep):
        self.folder = Path(folder)
        self.responses = self.folder / "respostas"
        self.responses.mkdir(parents=True, exist_ok=True)
        self.min_interval, self.attempts, self.sleep = min_interval, attempts, sleep
        self.client = httpx.Client(timeout=timeout, headers={"User-Agent": USER_AGENT}, transport=transport, follow_redirects=True)
        self.retries: list[dict] = []
        self.requests = 0
        self._last = 0.0

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _wait_between(self) -> None:
        elapsed = time.monotonic() - self._last
        if self._last and elapsed < self.min_interval:
            self.sleep(self.min_interval - elapsed)

    def get_bytes(self, url: str, name: str, params: Optional[dict] = None, reuse: bool = True) -> tuple[bytes, bool]:
        """Response body for the request (saved under ``name``); the flag says it came from a saved response."""
        path = self.responses / f"{name}.json"
        if reuse and path.exists():
            body = path.read_bytes()
            if _is_json(body):
                return body, True
        last_error = None
        for attempt in range(1, self.attempts + 1):
            self._wait_between()
            try:
                response = self.client.get(url, params=params)
                self._last = time.monotonic()
                self.requests += 1
            except httpx.TransportError as exc:
                last_error, wait = str(exc), 3.0 * attempt
                self.retries.append({"name": name, "status": "erro_de_rede", "attempt": attempt, "wait_s": wait})
                self.sleep(wait)
                continue
            if response.status_code == 200:
                if _is_json(response.content):
                    atomic_write_bytes(path, response.content)
                    return response.content, False
                last_error, wait = "resposta 200 que não é JSON", 3.0 * attempt
                self.retries.append({"name": name, "status": "conteudo_invalido", "attempt": attempt, "wait_s": wait})
                self.sleep(wait)
                continue
            if response.status_code == 429:
                header = response.headers.get("Retry-After")
                wait = float(header) if header and header.isdigit() else 60.0 * attempt
            elif response.status_code >= 500:
                wait = 3.0 * attempt
            else:
                response.raise_for_status()
            last_error = f"HTTP {response.status_code}"
            self.retries.append({"name": name, "status": response.status_code, "attempt": attempt, "wait_s": wait})
            self.sleep(wait)
        raise RuntimeError(f"{name}: sem resposta válida depois de {self.attempts} tentativas ({last_error})")

    def get_json(self, url: str, name: str, params: Optional[dict] = None, reuse: bool = True) -> Any:
        body, _ = self.get_bytes(url, name, params, reuse)
        text = body.decode("utf-8").strip()
        return json.loads(text) if text else None

    def manifest(self, **extra) -> dict:
        files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(self.responses.glob("*.json"))}
        return {"obtained_at": datetime.now(timezone.utc).isoformat(), "requests_this_run": self.requests, "retries_this_run": self.retries,
                "files": files, **extra}

    def write_manifest(self, **extra) -> dict:
        data = self.manifest(**extra)
        atomic_write_bytes(self.folder / "manifest.json", json.dumps(data, ensure_ascii=False, indent=2, default=str).encode("utf-8"))
        return data


def b64_payload(payload: dict) -> str:
    return base64.b64encode(json.dumps(payload).encode()).decode()
