"""Prova as regras curadas e ensaia o motor em poucas companhias (marketdata/live/prova_regras.py). Nada é escrito na v17 nem em versionado/.

Uso no PC, sempre pelo conferir (uma por vez, teto de 4 GB, nunca durante uma rodada):
    python -m marketdata conferir --teto 4 scripts/provar_regras.py <saída nova>                        a prova inteira, cerca de 11 minutos
    ... scripts/provar_regras.py <saída nova> --companhias 019305 002577 --regras DVA_DEPRECIATION_ZEROED_      a prova e o motor sem e com essas regras
    ... scripts/provar_regras.py <saída> --recibo <prova.json> [--companhias ...]                       confere um recibo já gravado, sem refazer a prova

Sai com 0 (aprovada), 1 (reprovada) ou 2 (não rodou ou ficou incompleta por falta de insumo, com a lista do que falta).
"""
import argparse
import sys
from pathlib import Path

from marketdata.live import prova_regras
from marketdata.utils.paths import project_root

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("saida", type=Path)
    parser.add_argument("--recibo", type=Path, help="recibo de uma prova já feita, em vez de provar de novo")
    parser.add_argument("--companhias", nargs="+", default=[], help="códigos CVM do ensaio; uma sem regra do conjunto serve de controle")
    parser.add_argument("--regras", nargs="+", default=[], metavar="PREFIXO", help="prefixos de rule_id do conjunto (sem isto, todas as regras curadas)")
    args = parser.parse_args()
    if args.regras and not args.companhias:
        parser.error("--regras pede --companhias")
    sys.exit(prova_regras.executar(project_root(), args.saida, args.recibo, args.companhias, args.regras))
