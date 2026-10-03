"""Onde fica a pasta de saída de cada variante.

Desde 03/10/2026 as rodadas pesadas gravam fora do OneDrive (que, mesmo pausado, bloqueia e relê os arquivos recém-gravados;
ver LEIA_ME). `locais.json`, nesta pasta, registra variante -> pasta absoluta; variantes sem registro ficam aqui dentro, como
as primeiras (base, base_repeticao, novo1, novo1b, novo2).

Uso em Python: from pastas import pasta; pasta("novo2b") -> Path
Uso no shell:  python data/audits/desempenho_20261003/pastas.py <variante>  (imprime a pasta)
"""
import json
import sys
from pathlib import Path

O = Path(__file__).resolve().parent
REGISTRO = O / "locais.json"
RAIZ_PADRAO = Path("C:/motor_execucoes/desempenho_20261003")


def registro():
    return json.loads(REGISTRO.read_text("utf8")) if REGISTRO.exists() else {}


def pasta(variante):
    local = registro().get(variante)
    return Path(local) if local else O / variante


def registrar(variante, raiz=RAIZ_PADRAO):
    destino = Path(raiz) / variante
    dados = registro()
    dados[variante] = str(destino)
    REGISTRO.write_text(json.dumps(dados, ensure_ascii=False, indent=2), "utf8")
    destino.mkdir(parents=True, exist_ok=True)
    return destino


if __name__ == "__main__":
    print(pasta(sys.argv[1]).as_posix())
