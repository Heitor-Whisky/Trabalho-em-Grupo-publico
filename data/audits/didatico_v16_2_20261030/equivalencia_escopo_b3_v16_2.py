"""Regra B3 na base v16.2: o script da v16 (data/audits/didatico_v16_20261028/equivalencia_escopo_b3_v16.py, o teste da v15 sem mudança
de critério) sobre a trilha PIT v16.2 e os metadados v16.2; inventário e contas candidatas da v16. A regra continua rotulada B3-v15.
Executar da raiz, depois de preparar_metadados_v16_2.py: python data/audits/didatico_v16_2_20261030/equivalencia_escopo_b3_v16_2.py
Saídas: equivalencia_escopo_b3.csv e equivalencia_escopo_b3_teste.csv nesta pasta (o resumo impresso compara com o catálogo da v15.1,
como o da v16; a trava da base compara as linhas da base com a v16.1).
"""
from _v16_2 import LINEAGE, O, PIT, load

E = load("data/audits/didatico_v16_20261028/equivalencia_escopo_b3_v16.py")
E.M.LONG, E.M.LINEAGE, E.M.O = PIT, LINEAGE, O
E.LINEAGE, E.O = LINEAGE, O

if __name__ == "__main__":
    E.main()
