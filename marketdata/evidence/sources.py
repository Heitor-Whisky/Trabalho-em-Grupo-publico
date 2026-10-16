"""Registry of primary sources of an evidence theme: fontes/ files and fontes.json (one entry per file), re-verifiable by sha256."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

import httpx

from marketdata.sources.snapshot_http import USER_AGENT

RAD = ("https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
       "&numProtocolo={protocol}&numSequencia={sequence}&numVersao={version}")
MAGIC = {b"%PDF": "pdf", b"PK\x03\x04": "zip", b"<!DO": "html", b"<htm": "html", b"<HTM": "html", b"{": "json"}


def checked_type(content: bytes) -> str:
    """Type checked from the first bytes (the server's content type is recorded too, but not trusted)."""
    for magic, kind in MAGIC.items():
        if content.startswith(magic):
            return kind
    return "desconhecido"


def rad_url(protocol: str, sequence: str, version: str = "1") -> str:
    return RAD.format(protocol=protocol, sequence=sequence, version=version)


class SourceRegistry:
    def __init__(self, theme_folder: Path, transport: Optional[httpx.BaseTransport] = None, min_interval: float = 1.0,
                 sleep: Callable[[float], None] = time.sleep):
        self.folder = Path(theme_folder)
        self.files = self.folder / "fontes"
        self.files.mkdir(parents=True, exist_ok=True)
        self.index = self.folder / "fontes.json"
        self.entries = json.loads(self.index.read_text(encoding="utf-8")) if self.index.exists() else []
        self.client = httpx.Client(timeout=120, headers={"User-Agent": USER_AGENT}, transport=transport, follow_redirects=True)
        self.min_interval, self.sleep, self._last = min_interval, sleep, 0.0

    def close(self) -> None:
        self.client.close()

    def entry(self, name: str) -> Optional[dict]:
        return next((e for e in self.entries if Path(e["arquivo"]).name == name), None)

    def fetch(self, url: str, name: str, description: str, available_on: Optional[str] = None, expected: Optional[str] = None) -> dict:
        """Download once into fontes/<name> and register it; an existing entry is returned after re-checking its sha256."""
        existing = self.entry(name)
        if existing:
            content = (self.folder / existing["arquivo"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != existing["sha256"]:
                raise ValueError(f"{name}: arquivo alterado desde o registro (sha256)")
            return existing
        elapsed = time.monotonic() - self._last
        if self._last and elapsed < self.min_interval:
            self.sleep(self.min_interval - elapsed)
        response = self.client.get(url)
        self._last = time.monotonic()
        response.raise_for_status()
        content = response.content
        kind = checked_type(content)
        if expected and kind != expected:
            raise ValueError(f"{name}: esperado {expected}, recebido {kind} ({response.headers.get('content-type')})")
        path = self.files / name
        path.write_bytes(content)
        entry = {"url": url, "arquivo": f"fontes/{name}", "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content),
                 "content_type": response.headers.get("content-type"), "tipo_conferido": kind,
                 "consultado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "data_disponibilidade": available_on,
                 "descricao": description}
        self.entries.append(entry)
        self.save()
        return entry

    def save(self) -> None:
        self.index.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")

    def verify(self) -> dict:
        """Every registered file present with the same sha256 and size, and no file in fontes/ outside the registry."""
        bad, missing = [], []
        for e in self.entries:
            path = self.folder / e["arquivo"]
            if not path.exists():
                missing.append(e["arquivo"])
            elif hashlib.sha256(path.read_bytes()).hexdigest() != e["sha256"] or path.stat().st_size != e["bytes"]:
                bad.append(e["arquivo"])
        registered = {Path(e["arquivo"]).name for e in self.entries}
        extra = sorted(p.name for p in self.files.iterdir() if p.is_file() and p.name not in registered)
        return {"arquivos": len(self.entries), "faltando": missing, "sha256_diferente": bad, "fora_do_registro": extra,
                "ok": not (bad or missing or extra)}
