"""Linhagem das regressoras da base v15.1: o procedimento da v15 (preparar_metadados_v15.py) com a trilha PIT v15.1 e a trava contra os
metadados da v15, aceitando mudança só nas companhias de allowed_changes do release-panel v15.1.
Executar da raiz: python data/audits/didatico_v15_1_20261026/preparar_metadados_v15_1.py
Saídas: metadados_v15_1.parquet, resumo_metadados_v15_1.json."""
from _v15 import O, ROOT, load, rename

M = load("preparar_metadados_v15")
M.O = O
M.PIT = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"
M.PREVIOUS = ROOT / "data/audits/didatico_v15_20261025/metadados_v15.parquet"
M.RELEASE = ROOT / "data/audits/v15_1_20261026/painel/release_panel_v15_1.json"

if __name__ == "__main__":
    M.main()
    rename([("metadados_v15.parquet", "metadados_v15_1.parquet"), ("resumo_metadados_v15.json", "resumo_metadados_v15_1.json")])
