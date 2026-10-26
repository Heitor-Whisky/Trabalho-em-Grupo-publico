"""Explicação das linhas de escala suspeita do painel v15.1: a regra da v15 (data/audits/v15_20261024/escala/explicar_escala_v15.py),
herdando a explicação da v15 (que já herda a da v12) para a mesma companhia e data quando a linha vem do mesmo documento ou tem o mesmo
ativo. Executar da raiz, depois de uma tentativa do release-panel v15.1:
    python data/audits/v15_1_20261026/escala/explicar_escala_v15_1.py
Saída: explicacao_escala_suspeita_v15_1.csv nesta pasta.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("explicar_v15", ROOT / "data/audits/v15_20261024/escala/explicar_escala_v15.py")
E = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(E)
E.O, E.OUT = O, ROOT / "data/exports/v15_1_20261026"
E.V12 = ROOT / "data/audits/v15_20261024/escala/explicacao_escala_suspeita_v15.csv"


def main():
    E.main()
    (O / "explicacao_escala_suspeita_v15.csv").replace(O / "explicacao_escala_suspeita_v15_1.csv")


if __name__ == "__main__":
    main()
