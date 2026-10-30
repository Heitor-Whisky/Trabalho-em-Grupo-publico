"""Regra B3 na base v17: o script da v16 (data/audits/didatico_v16_20261028/equivalencia_escopo_b3_v16.py, o teste da v15 sem mudança de critério) sobre a trilha PIT
v17, os metadados v17 e as contas candidatas v17; inventário da v16. A regra continua rotulada B3-v15.
Executar da raiz, depois de preparar_metadados_v17.py: python data/audits/didatico_v17_20261030/equivalencia_escopo_b3_v17.py
Saídas: equivalencia_escopo_b3.csv e equivalencia_escopo_b3_teste.csv nesta pasta.
"""
from _v17 import LINEAGE, O, PIT, V17, load

E = load("data/audits/didatico_v16_20261028/equivalencia_escopo_b3_v16.py")
E.M.LONG, E.M.LINEAGE, E.M.O = PIT, LINEAGE, O
E.LINEAGE, E.O = LINEAGE, O
E.ACCOUNTS = [V17 / f"{s}_candidate_accounts_v17.parquet" for s in ("basic", "legacy", "current")]

if __name__ == "__main__":
    E.main()
