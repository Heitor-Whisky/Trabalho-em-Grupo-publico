"""Revisões contábeis já conhecidas na formação e não usadas (marca revisao_conhecida_nao_usada) na base v16.1: o script da v16
(data/audits/didatico_v16_20261028/revisoes_conhecidas_v16.py, o passo 1 da v15.2) sobre a formação v16.1 e os metadados v16.1.
Trava: contra as linhas marcadas da v16, as diferenças só podem estar em companhias com mudança documentada no release-panel v16.1.
Executar da raiz, depois de preparar_metadados_v16_1.py: python data/audits/didatico_v16_1_20261029/revisoes_conhecidas_v16_1.py
Saídas: revisoes_conhecidas_por_linha_v16_1.csv e revisoes_conhecidas_v16_1.json nesta pasta (nos rótulos, "v15_2" é a v16 e "v16" a v16.1).
"""
from _v16_1 import D16, DOCUMENTS, FORMATION, LINEAGE, O, RELEASE, load, rename

R16 = load("data/audits/didatico_v16_20261028/revisoes_conhecidas_v16.py")
R16.R.LINEAGE, R16.R.DOCUMENTS, R16.R.FORMATION = LINEAGE, DOCUMENTS, FORMATION
R16.O, R16.RELEASE, R16.RUMO = O, RELEASE, "__nenhuma__"
R16.PREVIOUS = D16 / "revisoes_conhecidas_por_linha_v16.csv"

if __name__ == "__main__":
    try:
        R16.main()
    finally:
        rename([(a, b) for a, b in (("revisoes_conhecidas_por_linha_v16.csv", "revisoes_conhecidas_por_linha_v16_1.csv"),
                                    ("revisoes_conhecidas_v16.json", "revisoes_conhecidas_v16_1.json")) if (O / a).exists()])
