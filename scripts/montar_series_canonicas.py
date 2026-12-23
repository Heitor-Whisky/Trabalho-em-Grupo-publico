"""Refaz inteiras as séries de retorno total da B3 que ``retornos_novos`` lê (marketdata/live/series_canonicas.py). Não muda arquivo anterior.

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo conferir (uma por vez, teto 4 GB):
    python -m marketdata conferir --esperar --teto 4 scripts/montar_series_canonicas.py config/fase_f/series_canonicas.json <pasta de saída nova>
"""
import json
import sys
from pathlib import Path

from marketdata.live import series_canonicas
from marketdata.utils.paths import project_root

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    series_canonicas.build(json.loads(Path(sys.argv[1]).read_text("utf8")), project_root(), Path(sys.argv[2]))
