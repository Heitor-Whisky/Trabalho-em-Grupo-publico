"""Insumos que moram em pasta datada, pedidos por nome (fase C4 do plano de 12/12/2026).

O código do pacote não escreve o caminho de uma pasta datada (``versionado/audits/v17_20261030/...``): pede o insumo pelo nome em
``config/insumos.json``, e mudar uma pasta de lugar (a reorganização, o arquivo morto) é mudar uma linha do registro. O caminho volta
como o código o escrevia, relativo à raiz do projeto; quem lê continua a passá-lo por ``localizar``. tests/test_sem_pasta_datada.py
reprova o pacote que volte a escrever o caminho.

Fora do fecho de imports da rodada: nenhum módulo do fecho importa este (tests/test_sem_pasta_datada.py confere)."""
import json
from functools import lru_cache
from pathlib import Path

REGISTRO = Path(__file__).resolve().parents[2] / "config" / "insumos.json"


@lru_cache(maxsize=None)
def _registro() -> dict:
    return json.loads(REGISTRO.read_text(encoding="utf-8"))


def insumo(nome: str):
    """O caminho (texto, ou lista de textos, ou dicionário) registrado em ``nome``; ``a.b`` desce um nível. KeyError para nome fora do registro."""
    valor = _registro()
    for parte in nome.split("."):
        if not isinstance(valor, dict) or parte not in valor:
            raise KeyError(f"insumo fora de config/insumos.json: {nome}")
        valor = valor[parte]
    return json.loads(json.dumps(valor))  # cópia: quem recebe pode mudar a sua sem mexer no registro
