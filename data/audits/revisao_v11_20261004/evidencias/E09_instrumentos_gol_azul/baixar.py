"""Baixa uma fonte pública para fontes/ e registra em fontes.json (url, arquivo, sha256, consultado_em UTC, data_disponibilidade, descrição).

Executar da raiz do projeto:
  python data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/baixar.py <url> <arquivo> "<descrição>" [data_disponibilidade]
Limites da tarefa: 50 MB por arquivo, 300 MB no tema. Um arquivo já registrado com o mesmo nome não é baixado de novo.
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

O = Path(__file__).resolve().parent
F = O / "fontes"
REG = O / "fontes.json"
MAX_FILE, MAX_THEME = 50 * 2**20, 300 * 2**20
HEADERS = {"User-Agent": "Mozilla/5.0 (pesquisa academica; leitura de fonte publica)"}


def load():
    return json.loads(REG.read_text("utf8")) if REG.exists() else []


def main(url, name, description, available=None):
    F.mkdir(exist_ok=True)
    reg = load()
    if any(r["arquivo"] == f"fontes/{name}" for r in reg):
        print("já registrado:", name)
        return
    used = sum(p.stat().st_size for p in F.iterdir() if p.is_file())
    r = requests.get(url, headers=HEADERS, timeout=120, stream=True)
    r.raise_for_status()
    data = b""
    for chunk in r.iter_content(1 << 16):
        data += chunk
        if len(data) > MAX_FILE:
            raise SystemExit("arquivo acima de 50 MB")
    if used + len(data) > MAX_THEME:
        raise SystemExit("limite de 300 MB do tema")
    (F / name).write_bytes(data)
    reg.append({"url": url, "arquivo": f"fontes/{name}", "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                "content_type": r.headers.get("content-type"),
                "consultado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "data_disponibilidade": available, "descricao": description})
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf8")
    print(name, len(data), reg[-1]["sha256"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
