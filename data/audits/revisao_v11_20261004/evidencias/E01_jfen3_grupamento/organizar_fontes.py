"""Reexecuta os downloads do RAD que voltaram como página HTML vazia e renomeia .bin conforme o conteúdo (.pdf/.zip).
Atualiza fontes.json. Rodar da raiz do projeto.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from baixar import REGISTRO, baixar  # noqa: E402


def tipo(p: Path) -> str:
    cab = p.read_bytes()[:8]
    if cab.startswith(b"%PDF"):
        return ".pdf"
    if cab.startswith(b"PK"):
        return ".zip"
    return ".html"


def main() -> None:
    for tentativa in range(4):
        dados = json.loads(REGISTRO.read_text(encoding="utf-8"))
        falhas = [d for d in dados if d["arquivo"].endswith(".bin") and tipo(PASTA / d["arquivo"]) == ".html"]
        if not falhas:
            break
        for d in falhas:
            time.sleep(4)
            nome = Path(d["arquivo"]).name
            try:
                baixar(d["url"], nome, d["descricao"], d["data_disponibilidade"])
            except Exception as e:  # noqa: BLE001
                print("falhou", nome, e)
        time.sleep(10)
    # renomear conforme conteúdo
    dados = json.loads(REGISTRO.read_text(encoding="utf-8"))
    for d in dados:
        p = PASTA / d["arquivo"]
        if p.suffix == ".bin" and p.exists():
            ext = tipo(p)
            novo = p.with_suffix(ext if ext != ".html" else ".falha.html")
            if novo.exists():
                novo.unlink()
            p.rename(novo)
            d["arquivo"] = f"fontes/{novo.name}"
            if ext == ".html":
                d["observacao"] = "RAD devolveu página HTML sem documento (download não obtido)"
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    for d in dados:
        print(d["arquivo"], d["bytes"])


if __name__ == "__main__":
    main()
