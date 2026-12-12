"""Marcas por linha da base v15.1: as da v15 (montar_marcas_v15.py), refeitas sobre a formação e o PIT v15.1.
Executar da raiz: python data/audits/didatico_v15_1_20261026/montar_marcas_v15_1.py
Saídas: marcas_v15_1.csv, resumo_marcas_v15_1.json."""
from _v15 import O, ROOT, load, rename

M = load("montar_marcas_v15")
M.O = O
M.FORMATION = ROOT / "data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet"
M.PIT = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"

if __name__ == "__main__":
    M.main()
    rename([("marcas_v15.csv", "marcas_v15_1.csv"), ("resumo_marcas_v15.json", "resumo_marcas_v15_1.json")])
