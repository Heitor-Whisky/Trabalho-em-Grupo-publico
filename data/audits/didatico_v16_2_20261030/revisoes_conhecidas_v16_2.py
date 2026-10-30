"""Revisões contábeis já conhecidas na formação e não usadas (marca revisao_conhecida_nao_usada) na base v16.2: o script da v16
(data/audits/didatico_v16_20261028/revisoes_conhecidas_v16.py, o passo 1 da v15.2) sobre a formação v16.2 e os metadados v16.2.
Trava: contra as linhas marcadas da v16.1, as diferenças só podem estar em companhias com mudança documentada no release-panel v16.2.
Executar da raiz, depois de preparar_metadados_v16_2.py: python data/audits/didatico_v16_2_20261030/revisoes_conhecidas_v16_2.py
Saídas: revisoes_conhecidas_por_linha_v16_2.csv e revisoes_conhecidas_v16_2.json nesta pasta (nos rótulos, "v15_2" é a v16.1 e "v16" a
v16.2).
"""
from _v16_2 import D161, DOCUMENTS, FORMATION, LINEAGE, O, RELEASE, load, rename

R16 = load("data/audits/didatico_v16_20261028/revisoes_conhecidas_v16.py")
R16.R.LINEAGE, R16.R.DOCUMENTS, R16.R.FORMATION = LINEAGE, DOCUMENTS, FORMATION
R16.O, R16.RELEASE, R16.RUMO = O, RELEASE, "__nenhuma__"
R16.PREVIOUS = D161 / "revisoes_conhecidas_por_linha_v16_1.csv"

if __name__ == "__main__":
    try:
        R16.main()
    finally:
        rename([(a, b) for a, b in (("revisoes_conhecidas_por_linha_v16.csv", "revisoes_conhecidas_por_linha_v16_2.csv"),
                                    ("revisoes_conhecidas_v16.json", "revisoes_conhecidas_v16_2.json")) if (O / a).exists()])
