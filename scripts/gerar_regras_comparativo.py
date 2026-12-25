"""Propõe as regras curadas do comparativo sobre a v17 e a safra nova (marketdata/live/regras_comparativo.py), só leitura.

Uso, com MARKETDATA_ROOT na pasta do projeto, pelo conferir (uma por vez, teto 4 GB):
    python -m marketdata conferir --esperar --teto 4 scripts/gerar_regras_comparativo.py <pasta de saída nova> <pasta da safra> [<outra safra> ...]
No lugar da safra vale a pasta safra/ de uma saída anterior, com as linhas já tratadas.
"""
import sys

from marketdata.live import regras_comparativo
from marketdata.utils.paths import project_root

if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    regras_comparativo.run(project_root(), sys.argv[2:], sys.argv[1])
