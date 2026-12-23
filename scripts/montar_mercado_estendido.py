"""Estende os insumos de mercado de uma formação até o fim de uma safra nova (marketdata/live/mercado_estendido.py). Não muda arquivo anterior.

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo conferir (uma por vez, teto 4 GB):
    python -m marketdata conferir --esperar --teto 4 scripts/montar_mercado_estendido.py <configuração.json> <pasta de saída nova> [<manifest.json de uma montagem anterior>]
Com o manifest de uma montagem anterior da mesma extensão, confere que os parquets saem com os mesmos bytes.
"""
import json
import sys
from pathlib import Path

from marketdata.live import mercado_estendido
from marketdata.utils.paths import project_root

if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    manifest = mercado_estendido.build(json.loads(Path(sys.argv[1]).read_text("utf8")), project_root(), Path(sys.argv[2]))
    if len(sys.argv) == 4:
        same = mercado_estendido.against(manifest, json.loads(Path(sys.argv[3]).read_text("utf8")))
        print(json.dumps(same, ensure_ascii=False, indent=1))
        if not all(same.values()):
            raise SystemExit("a montagem não devolve os bytes da anterior")
