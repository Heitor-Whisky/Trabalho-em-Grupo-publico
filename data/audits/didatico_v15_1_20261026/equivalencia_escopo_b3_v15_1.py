"""Regra B3 na base v15.1: o teste da v15 (equivalencia_escopo_b3.py) sobre a trilha PIT v15.1 e os metadados v15.1. As contas e o
inventário consultados são os da v15, que contêm os da v15.1 (a v15.1 só tira versões do RAD), com os mesmos valores.
Executar da raiz: python data/audits/didatico_v15_1_20261026/equivalencia_escopo_b3_v15_1.py
Saídas: equivalencia_escopo_b3.csv e equivalencia_escopo_b3_teste.csv nesta pasta."""
from _v15 import O, ROOT, load

M = load("equivalencia_escopo_b3")
M.O = O
M.LONG = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"
M.LINEAGE = O / "metadados_v15_1.parquet"

if __name__ == "__main__":
    M.main()
